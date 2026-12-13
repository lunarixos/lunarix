# Lunarix

Lunarix is a minimal x86-64 Linux system with a BusyBox userspace. The live image
boots to a shell. Choose ext4 (default), Btrfs, XFS, or F2FS under **Root filesystem**.
The kernel also supports mounting exFAT storage. The installed system boots to a login on tty1, with
ttyS0 available for serial debugging.

## Build the live ISO

On an x86-64 glibc Linux host, install the Linux and BusyBox build tools
(GCC, binutils, make, Git, curl, flex, bison, bc, and libelf and OpenSSL development
headers), kmod, rsync, cpio, gzip, util-linux with cfdisk, sfdisk, blkid, and wipefs,
efibootmgr, e2fsprogs, btrfs-progs, xfsprogs, f2fs-tools, xorriso,
squashfs-tools, CMake, mtools, GRUB with x86-64 EFI modules, tzdata, kbd with
console keymaps, and `localedef` with glibc locale definitions and UTF-8 character
maps. Also install the WPA supplicant tools (`wpa_supplicant`, `wpa_cli`, and
`wpa_passphrase`), OpenSSL, trusted CA
certificates, and the Realtek RTL8852AE firmware. Install zstd or xz if your host
compresses firmware with it. Then run:

```sh
scripts/build-iso
```

The result is `build/lunarix.iso`. The build downloads pinned Linux and BusyBox
sources when their local checkouts are missing. It also fetches the base package
source revisions listed in `config/base-sources`. The system installer needs pkgr
0.5.3 or newer. The build uses the published revision in `config/pkgr.commit`
unless `PKGR_WORKTREE` selects local changes. Set `PKGR_SOURCE_DIR` for another checkout,
`LUNARIX_FIRMWARE_DIR` for a firmware directory other than `/lib/firmware`,
or `LUNARIX_CA_BUNDLE` for a CA file other than
`/etc/ssl/certs/ca-certificates.crt`. To use GRUB modules installed
outside `/usr/lib/grub/x86_64-efi`, set `GRUB_EFI_DIR`.

To build the ISO with local pkgr changes, point `PKGR_WORKTREE` at that
checkout. The live image and installed system track the version reported
by the compiled binary. The build uses the pinned Fastfetch recipe from `pkgr-repos`. To reuse
a previously downloaded Fastfetch source tarball, point `PKGR_SOURCE_CACHE`
at its directory.

```sh
PKGR_WORKTREE="$PWD/../pkgr" ./scripts/build-iso
```

### Base package sources

| Binary package | Source repository under `lunarixos` |
| --- | --- |
| `pkgr` | `pkgr` |
| `lunarix-busybox` | `lunarix-busybox` |
| `lunarix-base` | `lunarix-base` |
| `netwkr` and the `lunarix-net` compatibility package | `netwkr` |
| `lunarix-ca-certificates` | `lunarix-ca-certificates` |
| `lunarix-firmware` | `lunarix-firmware` |
| `lunarix-boot` | `lunarix-boot` |
| `linux-lunarix` | `linux-lunarix` |
| `sudo` and optional `opendoas` | `lunarix-sudo` |
| Fastfetch and optional package recipes | `pkgr-repos` |

The build uses a sibling clone when it contains the pinned commit. Otherwise it
fetches that commit from GitHub and caches a checkout under `build/base-sources/`.
To test uncommitted source changes, set `LUNARIX_BASE_SOURCES` to a directory
containing the working checkouts listed in `config/base-sources`. Update the pin
for a source repository when its changes are ready for the next Lunarix build.
The signed binary packages are still published together through `pkgr-repos`.

Set `PKGR_SEED_DIR` to include additional trusted package archives on the ISO,
such as Git. The live repo reads these archives from the boot media, and the
installer copies them to the installed repo. Install any of them by name
with `pkgr install`. Set `LUNARIX_ISO` to choose the output path. For the
optional developer image, build the `base-devel`, `git`, and `make` recipes
from the `pkgr-repos/packages/` directory on an x86-64 Arch host and put the resulting archives in the
seed directory.

```sh
LUNARIX_ISO="$PWD/build/lunarix-devel.iso" PKGR_WORKTREE="$PWD/../pkgr" \
  PKGR_SEED_DIR="$PWD/build/devel-repo" ./scripts/build-iso
```

## Install

1. Boot the ISO in x86-64 UEFI mode with Secure Boot disabled. Use **Lunarix Live
   (serial)** for a serial-only VM.
2. Run `lunarix-install` and open **Install target**. For dual boot, use the
   partition editor to create a Linux filesystem partition in unallocated
   space on the GPT disk. Select **Write** and **Quit**, then choose **Use an
   empty partition alongside another OS**. Select the new partition (at least
   1 GiB, without an existing filesystem) and the existing FAT EFI System
   Partition on the same disk. cfdisk edits partition boundaries. Shrink any
   existing filesystem with its own tools before freeing space in its partition.
3. For a dedicated disk, choose **Erase a whole disk**. Set your login username,
   and optionally enable **Administrator (sudo)**. Review the target before
   confirming. The installer requests `FORMAT /dev/...` for a partition or
   `ERASE /dev/...` for a whole disk. Then set the user and root passwords.
4. Remove the live media and boot through UEFI. Shared EFI installs place
   their loader in `EFI/Lunarix/BOOTX64.EFI` and append Lunarix to the existing
   firmware boot order. Select **Lunarix** in the firmware boot menu. Dedicated
   disk installs boot through the standard UEFI fallback entry. Log in on tty1
   or the serial console.

The installed system records these choices in `/etc/vconsole.conf`,
`/etc/hostname`, `/etc/locale.conf`, and `/etc/localtime`. The installer
copies the selected data from the ISO, so setup works offline.

## Boot in QEMU

Install QEMU with `qemu-system-x86_64` and `qemu-img`, and the x86-64 OVMF firmware.
From the repository root, open the live ISO in a QEMU window with:

```sh
./scripts/boot-iso
```

Run `lunarix-install` inside the guest and select `/dev/vda`. When it finishes,
close the QEMU window, or press **Ctrl+A**, then **X** in serial mode. Boot the
installed disk with:

```sh
./scripts/boot-iso --installed
```

Both commands attach the same virtual disk under `build/qemu/`. Live boots use
temporary UEFI settings and give the ISO boot priority. Set `LUNARIX_VM_DIR` to
use a separate virtual disk, for example:

```sh
LUNARIX_VM_DIR="$PWD/build/qemu-live" ./scripts/boot-iso
```

To erase the saved QEMU installation, shut down the VM and run
`./scripts/reset-vm`. It lists the virtual disk and saved UEFI settings it
will remove and asks you to type `RESET`. The next live boot creates a blank
disk. The reset command uses the same `LUNARIX_VM_DIR` override.
For terminal-only use, append `--serial` and select **Lunarix Live (serial)** when
booting the ISO. Run `ip link` to find the VirtIO interface, then use
`netwkr ethernet eth0` as root, substituting the actual interface name.
DHCP runs on demand.

## Networking and packages

The live ISO and installed system include `netwkr`, `pkgr`, and a CA
bundle for HTTPS. Run connection commands as root. Use `netwkr status`
to list the interfaces and routes.

```sh
netwkr ethernet eth0
netwkr wifi list
netwkr wifi connect 'My Wi-Fi'
netwkr wifi disconnect
pkgr --version
pkgr list
```

`lunarix-net` became `netwkr` in 0.5.0-9. Run `sudo pkgr upgrade --all` to
install the renamed package. Existing `lunarix-net` commands and sudo or
OpenDoas rules continue to work through the compatibility package.

Replace `eth0` with your Ethernet interface. For Wi-Fi, the first supported
adapter is the Realtek RTL8852AE. Use `rfkill list` to check its radio state
if the adapter appears but scanning fails. If several Wi-Fi adapters are
present, append the interface name. The command prompts for a WPA2 or WPA3
Personal passphrase, obtains an IPv4 DHCP lease, and keeps credentials in
memory for the session. It starts the connection only when requested.
Fresh installs use the signed binary repository at
https://github.com/lunarixos/pkgr-repos/releases/latest/download.
Connect to the network and run:

~~~sh
pkgr install fastfetch
pkgr install mangowm
pkgr install foot
~~~

Enable administrator access for your login in the installer. Named installs
use sudo when needed, refresh the signed index, and install dependencies.
In pkgr 0.6.3 and newer, the terminal shows download progress and the packages
selected for an install, upgrade, or removal. Press Enter at `[Y/n]` to accept
or type `n` to cancel. From pkgr 0.6.4, `pkgr install -y NAME` and
`pkgr install --yes NAME` both skip the confirmation.
Install `mango-desktop` for both applications, or install each separately.
Run `mango` from your regular login on the graphical console.

For offline Fastfetch installation as root, use
`pkgr --repo /usr/share/pkgr/repo install fastfetch`. Live media selects
this local repository by default. On an installed system,
`sudo pkgr upgrade --all` uses the signed online catalog and prepares any
installed kernel update for the next reboot.

To compare idle memory across builds, look at `MemAvailable` in
`/proc/meminfo` after login on the same VM or physical machine. To check disk
usage after installation, run `df -h /`.

## Network access as a regular user

New installations include sudo. The installer adds the first user to
`netadmin`, which may run `lunarix-net` as root after authenticating with the
user's own password.

```sh
sudo /usr/sbin/lunarix-net ethernet eth0
sudo /usr/sbin/lunarix-net wifi connect 'My Wi-Fi'
```

The installer can also grant the first user general sudo access. To enable
that access on an existing installation, log in as root and run
`EDITOR=vi /usr/sbin/visudo`. Add this line with your login name in place of
`sol`, then save and exit.

```sudoers
sol ALL=(ALL:ALL) ALL
```

From your normal login, run `sudo id -u` and enter your own password. A result
of `0` confirms the command ran as root. To use OpenDoas instead, install
the optional `opendoas` package and run `doas /usr/sbin/lunarix-net` with
the same arguments.

## Development tools

Install `base-devel` to build from source on Lunarix. It provides GCC,
G++, headers, binutils, CMake, Ninja, and common build tools. Git and GNU Make
come in as dependencies. The developer ISO provides all three archives
for offline installation. Run this as root with those packages available.

```sh
pkgr install base-devel
```

With pkgr 0.6.0 or newer, build as your regular user. pkgr loads the
toolchain environment and detects CMake, Meson, or Make projects without
a recipe. Install Meson separately for Meson builds. Some projects need
additional libraries or project-specific instructions.

```sh
pkgr build ./project
pkgr build https://example.org/project.git
```

Install the archive printed by the build with `pkgr install ./FILE.pkgr.tar.gz`
as root. The `lunarix-devel` command remains available for running build tools
directly, for example `lunarix-devel make`.

Optional recipes live in [pkgr-repos](https://github.com/lunarixos/pkgr-repos/tree/main/packages).
From a checkout of that repository, run `pkgr build packages/fastfetch`. The
Fastfetch recipe needs internet access for its pinned source or a source
cache. Keep the built archives in a package repository to make them
available through `pkgr install NAME`.

A pkgr recipe uses `package.info` for metadata and `build.sh` to build and
stage the files. The split base repos supply inputs to the Lunarix build.
`linux-lunarix` pins upstream Linux and supplies its configuration,
`netwkr` contains Lunarix shell commands and stages the networking runtime,
and `lunarix-base` supplies init and login files. Their `stage-package` scripts
take a prepared filesystem or build artifacts. Use `scripts/build-iso` from
this checkout to build and package that set together.

For development builds in QEMU, use the expanded CPU model and allow more
guest memory. From the Lunarix source checkout on the host:

```sh
LUNARIX_VM_CPU=max LUNARIX_VM_MEMORY=2G ./scripts/boot-iso --installed
```

To update an existing QEMU install, set `LUNARIX_ISO=$PWD/build/lunarix-devel.iso`
when running the installed-disk command above. This attaches the image as a
read-only CD. In the guest, run as root

```sh
mount -t iso9660 -o ro /dev/sr0 /mnt
pkgr upgrade /mnt/packages/pkgr-update.pkgr.tar.gz
pkgr --repo /mnt/packages install base-devel
```

The upgrade command is only needed if the installed pkgr is older. If you
want the development archives available after removing the media, copy
the Git, Make, and base-devel archives into `/usr/share/pkgr/repo`.

## Run a desktop

Install your compositor from the signed catalog and launch it from your regular
login on the graphical console. The compositor's dependencies provide device
and seat access. On existing installs, run `sudo pkgr upgrade --all` first to
get the package manager and login support for direct launch. If you already
installed a compositor, reboot once after this upgrade to activate its services.

```sh
sudo pkgr install dwl
dwl
```

For Mango, install `mangowm` and run `mango`. To use audio, install
`pipewire` and start your compositor normally. Its audio services start with
the session and stop when it exits.

Install `xdg-desktop-portal-wlr` to share a display from Mango or dwl.
Restart the compositor if it was running during installation. When an app
asks to share, select a display. Firefox includes the data needed by its
native GTK file picker. Install `xdg-desktop-portal-gtk` when applications
request the XDG file chooser portal.

The optional `nvidia` package supplies drivers for Turing and newer NVIDIA
GPUs. Run `sudo pkgr upgrade --all` before installing, then reboot to load
the driver. [NVIDIA package instructions](https://github.com/lunarixos/pkgr-repos/tree/main/packages/nvidia)

The kernel includes Intel's i915 driver. Newer Intel GPUs that require Xe
and AMD GPUs that require AMDGPU or Radeon still need those kernel drivers,
firmware and matching Mesa support.

OpenRC is available as a separate user service manager. Custom services for
your login go in `~/.config/rc/init.d`.
[OpenRC setup](https://github.com/lunarixos/pkgr-repos/tree/main/packages/openrc)

## Optional Mango desktop

Keep the pkgr-repos checkout alongside Lunarix for the desktop packaging recipe. The Mango profile includes Mango, foot, a font, graphics libraries, and seat
and input setup. It is built on x86-64 Arch from a pinned Mango release, pinned
Arch package archives, and libraries from the build host. On the build host
install the Arch packages `mesa`, `seatd`, `adwaita-fonts`, `xkeyboard-config`,
`gperf`, and the development headers needed by Mango. The builder also builds
the optional device manager from upstream eudev. Use a built pkgr executable
from the adjacent checkout or set `PKGR_BIN` to its path.

```sh
./scripts/build-mango-repo
```

To test the desktop in QEMU, set `LUNARIX_ISO` to your desktop-ready ISO and boot with
`scripts/boot-iso --graphics-gl`. Set `LUNARIX_VM_DIR` to a new directory for
a disposable QEMU disk. After installing Lunarix, keep the same VM directory
and run `scripts/boot-iso --installed --graphics-gl`. This mode uses VirGL and
requires a QEMU build with GTK and OpenGL display support. If OpenGL fails to
initialize on your host, boot with `--graphics` for 2D VirtIO graphics.
Both modes default to 1536 MiB and four vCPUs. They prefer KVM when your user
has access to `/dev/kvm` and fall back to CPU emulation (TCG). Set
`LUNARIX_VM_ACCEL=tcg` to select emulation explicitly.

Install `mango-desktop` with pkgr, then run `mango` from your regular login
on the graphical console. To open Foot when the session starts, run:

```sh
mango -s foot
```

With the `--graphics` fallback, enable software rendering.

```sh
LIBGL_ALWAYS_SOFTWARE=1 WLR_RENDERER_ALLOW_SOFTWARE=1 WLR_RENDERER=pixman mango -s foot
```

Press **Super+Enter** to open another terminal and **Super+M** to return to the text
console. The initial profile targets native Wayland applications and Intel or VirtIO
graphics. For an RTX 3060 Ti with a GA104 GPU, install the optional
Nouveau package on the installed system and deploy the updated kernel:

~~~sh
sudo pkgr install nouveau
sudo pkgr upgrade --all
sudo reboot
~~~

After reboot, verify the running kernel with `uname -r` and check
`lsmod` and `dmesg | grep -i nouveau`. The package adds GA104 firmware,
Mesa NVK, and the Zink and Nouveau DRI entry points to the desktop.
The previous kernel remains available in the Lunarix boot menu.

See [Rolling releases](rolling-release.md) for the base package layout, in-place
migration, signed repository build, and recovery smoke test. See the
[rescue guide](rescue.md) for fallback boot and EFI repair.

The original `scripts/build` and `scripts/boot` commands are available for direct
QEMU kernel boots during development.
