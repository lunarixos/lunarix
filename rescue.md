# Rescue a Lunarix installation

## Boot the previous kernel

Restart and choose **Lunarix (previous kernel)** in the Lunarix boot menu. On a
shared EFI setup, select **Lunarix** in the firmware boot menu first. After
login, run `uname -r` to confirm which kernel is running. The fallback uses the
same installation and home directory, so back up important files while you
have a working boot.

## Finish an interrupted update

From the working kernel, check free space with `df -h`. Recover any interrupted
package transaction, then run the normal signed upgrade.

```sh
sudo pkgr recover
sudo pkgr upgrade --all
```

If boot file preparation failed, repair the EFI boot files from the installed
packages with `sudo /usr/sbin/lunarix-boot-update`. Reboot after it succeeds.

## Repair boot files from live media

Boot **Lunarix Live** in UEFI mode. Use `blkid` to identify the existing Lunarix
root filesystem by its label, UUID, and size. Mount only the Lunarix root
partition. The following example uses `/dev/vda2`, so substitute the actual
device you identified.

```sh
mount -o ro /dev/vda2 /mnt
cat /mnt/etc/os-release /mnt/etc/lunarix/boot.conf
```

After confirming it is the intended installation, remount it read-write and
run the repair inside it. The boot helper identifies the EFI partition by the
UUID in the installed `boot.conf`.

```sh
mount -o remount,rw /mnt
for path in dev proc sys run; do
    mount --bind "/$path" "/mnt/$path"
done
chroot /mnt /bin/sh
pkgr recover && /usr/sbin/lunarix-boot-update
exit
umount /mnt/run /mnt/sys /mnt/proc /mnt/dev
umount /mnt
```

If `boot.conf` is missing or repair reports an EFI error, save the output and
back up your files from the live environment before attempting further repairs.
