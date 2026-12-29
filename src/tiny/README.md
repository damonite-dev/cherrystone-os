# Cherrystone Tiny

A separate, very small Cherrystone for computers from the Windows 95 to XP years. It has a web browser,
files, notes, a terminal and settings, and it starts from a CD or a USB stick. The ISO is about 16 MB.

It isn't built on Alpine like the normal one, because Alpine's 32-bit packages need newer processors.
Everything here is compiled for a 486: Linux 6.12, BusyBox, the TinyX screen server, JWM and the Dillo browser.

## What it needs

- A 486 DX or newer. A 486 SX won't work, because it can't do decimal math by itself
- 32 MB of memory. With 24 MB it doesn't start
- A CD drive or USB port the computer can start from, and a graphics card that knows VESA (most from 1995 on)

This was checked in an emulator (QEMU) with a 486, a Pentium and a Pentium 3. It hasn't been tried on a real old computer yet.

## What doesn't work

- No JavaScript in the browser, so no YouTube, Gmail or most big sites
- No sound and no installing to the hard disk
- Wi-Fi has drivers for some old cards, but hasn't been tried
- Network cards on ISA aren't found by themselves

What you save is gone when you turn it off, unless you pick a USB drive in Settings > Keep my files.
The computer's own disks can only be read.

## Build

On Ubuntu 24.04 with Docker running, `deb-src` turned on, and as root:

    apt-get install build-essential flex bison bc libelf-dev gperf libtool cmake pkgconf xutils-dev gettext autopoint \
        nasm squashfs-tools xorriso isolinux syslinux-common cpio kmod libssl-dev fonts-dejavu
    W=/some/folder bash build.sh

## What's where

- `tiny.cxx` is the desktop: home, files, notes, settings and the turn off window
- `root/` goes on the system as it is. `root/usr/bin/doer` does the few things that need root
- `initramfs-init` finds the CD or stick, `image.sh` makes the ISO
- `kernel.config`, `libs.sh` and `apps.sh` are how the rest is compiled
