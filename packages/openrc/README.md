# OpenRC desktop sessions

OpenRC supervises the optional user services. BusyBox remains PID 1, and the
installer's **Desktop session support** option prepares seatd, udev, and the
login's runtime directory.

Install OpenRC from the signed Lunarix catalog. Run `lunarix-session` from the
regular desktop user's graphical console and pass your compositor and its
arguments. For example, if you installed dwl:

```sh
sudo pkgr install openrc
lunarix-session dwl
```

The launcher uses an existing session bus or starts one for the compositor.
When the optional `pipewire` package is installed, OpenRC starts PipeWire,
WirePlumber, and the PulseAudio-compatible server. The launcher leaves a
preexisting PipeWire server alone. Services it starts stop when the compositor
exits. Use `rc-status --user` or `rc-service --user lunarix-pipewire status` to
inspect them, and follow the [kernel audio setup](https://github.com/lunarixos/linux-lunarix#optional-audio)
for access to sound devices.

Wayland screen sharing also requires `xdg-desktop-portal` and a backend that
supports your compositor. Configure those with the compositor's startup hook
once the portal packages are available.

## Build from source

On an x86-64 glibc build host, install Meson, Ninja, a C compiler, `patchelf`,
and the Arch `libcap` 2.78 build used by the recipe. `LUNARIX_LIBCAP` can point
to the matching `libcap.so.2` from a local package.

```sh
pkgr build ./packages/openrc
```
