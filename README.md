# Cherrystone

Cherrystone is an OS for computers that got left behind by modern companies. It's basically a fast
browser plus the bits you need around it, and it runs off a USB stick. It's Alpine Linux underneath.

You can download it at https://cherrystone.damonite.com. It's still a beta, so don't install it on
anything you wanna keep yet, because installing erases the whole disk.

You need a PC from about 2012 or newer (2008 might work, just slow) with 1 GB of RAM. There's a 64-bit
one and a 32-bit one.

## Build

On Linux or WSL, as root:

    sh run-build.sh x86_64 x86      # both ISOs (same as a release)
    sh run-build.sh quick           # fast 32-bit test build

The ISOs end up in `~/cherrystone-build/out`. See [src/cherrystone/README.md](src/cherrystone/README.md)
for more, including building with Docker.

## Release

Change `src/cherrystone/VERSION` and write what's new in `src/cherrystone/RELEASE.md`. Then on GitHub, go to
Actions > Release Cherrystone > Run workflow. It builds both ISOs and publishes them. After that, change the
download links on the website (`src/cherrystone/site`).

## What's where

- `src/cherrystone/mkiso.sh` builds the ISO; `rootfs-config.sh`, `extras*.sh` and `features.sh` set up the system
- `src/cherrystone/ui.py` and `settings.py` are the Cherrystone screens (GTK 3)
- `src/cherrystone/badwolf-cherrystone.patch` is the browser's changes
- `src/cherrystone/site` is the website
- `src/tiny` is Cherrystone Tiny, a separate 17 MB version for computers with as little as 32 MB of RAM

## License

The code is [GNU GPL v3](LICENSE), so you can use it and change it. That doesn't include the
Cherrystone name, the logo or the drawings of Stony.
