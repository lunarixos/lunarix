#!/usr/bin/env python3
"""Exercise the stock installer, signed upgrade, and GRUB fallback in QEMU."""

import argparse
from contextlib import contextmanager
import os
from pathlib import Path
import re
import select
import shlex
import shutil
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parent.parent
PASSWORD = "test-recovery-pass"
USERNAME = "tester"
USER_PROMPT = "~ $"
FALLBACK = "Lunarix (previous kernel)"


class Guest:
    def __init__(self, process, log):
        self.process = process
        self.log = log
        self.pending = b""

    def expect(self, text, timeout=60):
        marker = text.encode()
        deadline = time.monotonic() + timeout
        while marker not in self.pending:
            remaining = deadline - time.monotonic()
            if remaining <= 0 or not select.select([self.process.stdout], [], [], remaining)[0]:
                raise RuntimeError(f"Timed out waiting for {text!r}. See {self.log.name}")
            chunk = os.read(self.process.stdout.fileno(), 8192)
            if not chunk:
                raise RuntimeError(f"Guest exited waiting for {text!r}. See {self.log.name}")
            self.log.write(chunk)
            self.log.flush()
            self.pending += chunk
        before, self.pending = self.pending.split(marker, 1)
        return before.decode(errors="replace")

    def line(self, text):
        self.process.stdin.write(text.encode() + b"\r")
        self.process.stdin.flush()

    def command(self, command, timeout=60, confirm=False, prompt=USER_PROMPT):
        self.line(command + r"; printf '\n__recovery_status:%s\n' $?")
        output = ""
        if confirm:
            output = self.expect("[Y/n]", timeout)
            self.line("y")
        output += self.expect("\r\n__recovery_status:", timeout)
        status = self.expect("\r\n")
        self.expect(prompt)
        if status != "0":
            raise RuntimeError(f"Guest command failed with status {status}: {command}. See {self.log.name}")
        return output

    def login(self):
        self.expect("lunarix login:", 90)
        self.line(USERNAME)
        self.expect("Password:")
        self.line(PASSWORD)
        self.expect(USER_PROMPT)

    def authenticate_sudo(self):
        self.line("sudo -p 'Recovery sudo password: ' -v")
        self.expect("\r\nRecovery sudo password: ")
        self.line(PASSWORD)
        self.expect(USER_PROMPT)
        self.command('test "$(sudo -n id -u)" = 0')

    def poweroff(self, privileged=False):
        self.line("sync; poweroff -f" if privileged else "sudo -n sh -c 'sync; poweroff -f'")
        self.expect("Power down", 35)
        self.process.wait(timeout=10)


def qemu_path(path):
    return str(path).replace(",", ",,")


@contextmanager
def boot(args, run, phase, live=False):
    disk = qemu_path(run / "disk.qcow2")
    code = qemu_path(args.ovmf_code)
    variables = qemu_path(run / "vars.fd")
    command = [
        "qemu-system-x86_64", "-machine", f"q35,accel={args.accel}",
        "-m", "1536", "-smp", "2", "-display", "none", "-monitor", "none",
        "-serial", "stdio", "-no-reboot",
        "-drive", f"if=pflash,format=raw,readonly=on,file={code}",
        "-drive", f"if=pflash,format=raw,file={variables}",
        "-drive", f"if=virtio,format=qcow2,file={disk}",
    ]
    if live:
        command += ["-nic", "none", "-cdrom", str(args.iso), "-boot", "order=d"]
    elif phase == "upgrade":
        command += ["-nic", "user,model=virtio-net-pci", "-boot", "order=c"]
    else:
        command += ["-nic", "none", "-boot", "order=c"]
    with (run / f"{phase}.log").open("wb") as log:
        child = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT)
        try:
            yield Guest(child, log)
        finally:
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
            child.stdin.close()
            child.stdout.close()


def install(guest):
    guest.expect("Lunarix Live (serial)", 90)
    guest.line("\x1b[B")
    guest.expect("Welcome to Lunarix Live", 90)
    guest.expect("~ #")
    guest.line("lunarix-install")
    guest.expect("Choose an option: ")
    guest.line("1")
    guest.expect("Choose an option (Enter to go back): ")
    guest.line("3")
    guest.expect("Disk number or path")
    guest.line("/dev/vda")
    guest.expect("Choose an option: ")
    guest.line("6")
    guest.expect("Login username")
    guest.line(USERNAME)
    guest.expect("Choose an option: ")
    guest.line("7")
    guest.expect("Allow the login user to run any command with sudo?")
    guest.line("yes")
    guest.expect("Choose an option: ")
    guest.line("8")
    guest.expect("Review installation")
    guest.expect("Type ERASE /dev/vda to install")
    guest.line("ERASE /dev/vda")
    guest.expect(f"Set the password for {USERNAME}.", 150)
    for _ in range(2):
        guest.expect("New password:")
        guest.line(PASSWORD)
        guest.expect("Retype password:")
        guest.line(PASSWORD)
    guest.expect("Lunarix is installed.")
    guest.expect("~ #")
    guest.poweroff(privileged=True)


def check_kernel(guest, kernel, package):
    guest.command(f'test "$(uname -r)" = {shlex.quote(kernel)} && '
                  f'pkgr list | grep -Fx {shlex.quote("linux-lunarix " + package)}')


def select_repository(guest, url):
    write = f"printf '%s\\n' {shlex.quote(url)} > /etc/pkgr/repository"
    guest.command(f"sudo -n sh -c {shlex.quote(write)}")


def upgrade(guest, args):
    guest.login()
    check_kernel(guest, args.previous_kernel, args.previous_package)
    guest.authenticate_sudo()
    guest.command('sudo -n netwkr ethernet eth0')
    guest.command('printf "%s\\n" keep-me > "$HOME/recovery-test"')
    if args.previous_repo:
        select_repository(guest, args.previous_repo)
        previous_output = guest.command("sudo -n pkgr upgrade --all -y", timeout=150)
        if "Verified OK" not in previous_output:
            raise RuntimeError("Previous catalog signature verification was not observed")
        check_kernel(guest, args.previous_kernel, args.previous_package)

    select_repository(guest, args.repo)
    output = guest.command("sudo pkgr upgrade --all", timeout=150, confirm=True)
    if "Verified OK" not in output or f"Prepared Lunarix kernel {args.new_kernel}" not in output:
        raise RuntimeError("Expected a verified catalog and preparation of the new boot files")
    check_kernel(guest, args.previous_kernel, args.new_package)
    guest.poweroff()


def run_test(args, run):
    with boot(args, run, "install", live=True) as guest:
        install(guest)
    print("Fresh UEFI install completed.", flush=True)

    with boot(args, run, "upgrade") as guest:
        upgrade(guest, args)
    print("Signed sudo pkgr upgrade --all installed the new kernel.", flush=True)

    with boot(args, run, "new-kernel") as guest:
        guest.login()
        check_kernel(guest, args.new_kernel, args.new_package)
        guest.command('grep -Fx keep-me "$HOME/recovery-test"')
        guest.authenticate_sudo()
        guest.poweroff()
    print(f"Default boot reached login on {args.new_kernel}.", flush=True)

    with boot(args, run, "fallback") as guest:
        guest.expect(FALLBACK, 90)
        guest.line("\x1b[B")
        guest.login()
        check_kernel(guest, args.previous_kernel, args.new_package)
        guest.command('grep -Fx keep-me "$HOME/recovery-test"')
        guest.authenticate_sudo()
        guest.poweroff()
    print(f"GRUB fallback reached login on {args.previous_kernel}.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("iso", type=Path, help="live installer ISO for the previous kernel")
    parser.add_argument("--previous-kernel", required=True)
    parser.add_argument("--previous-package", required=True)
    parser.add_argument("--new-kernel", required=True)
    parser.add_argument("--new-package", required=True)
    parser.add_argument("--previous-repo", help="optional HTTPS catalog to bring the fresh install up to the previous snapshot")
    parser.add_argument("--repo", required=True, help="signed HTTPS catalog for the release being tested")
    parser.add_argument("--ovmf-code", type=Path, default=Path("/usr/share/edk2/x64/OVMF_CODE.4m.fd"))
    parser.add_argument("--ovmf-vars", type=Path, default=Path("/usr/share/edk2/x64/OVMF_VARS.4m.fd"))
    parser.add_argument("--accel", choices=("tcg", "kvm"), default="tcg")
    parser.add_argument("--output", type=Path, default=ROOT / "build/recovery-smoke")
    parser.add_argument("--keep-disk", action="store_true")
    args = parser.parse_args()
    for name in ("iso", "ovmf_code", "ovmf_vars"):
        file = getattr(args, name).resolve()
        if not file.is_file():
            parser.error(f"{name} does not exist: {file}")
        setattr(args, name, file)
    for url in (args.repo, args.previous_repo):
        if url is not None and (not url.startswith("https://") or re.search(r"\s", url)):
            parser.error("catalog URLs must use HTTPS and contain no whitespace")
    if args.previous_kernel == args.new_kernel or args.previous_package == args.new_package:
        parser.error("previous and new kernel and package versions must differ")

    args.output.mkdir(parents=True, exist_ok=True)
    run = Path(tempfile.mkdtemp(prefix="run-", dir=args.output.resolve()))
    print(f"Release test logs: {run}", flush=True)
    subprocess.run(["qemu-img", "create", "-f", "qcow2", str(run / "disk.qcow2"), "3G"], check=True)
    shutil.copyfile(args.ovmf_vars, run / "vars.fd")
    run_test(args, run)
    if not args.keep_disk:
        (run / "disk.qcow2").unlink()
        (run / "vars.fd").unlink()


if __name__ == "__main__":
    main()
