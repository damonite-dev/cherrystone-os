# Cherrystone Tiny

A separate, very small Cherrystone for computers from the Windows 95 to XP years. It has a web browser,
files, notes, music, pictures, Paint, a calculator, a simple spreadsheet, chat (IRC), SSH, games, a terminal and
settings, and it starts from a CD or a USB stick. It can also be installed on a hard disk. The ISO is about 17 MB.

It isn't built on Alpine like the normal one, because Alpine's 32-bit packages need newer processors.
Everything here is compiled for a 486: Linux 6.12, BusyBox, the TinyX screen server, JWM and the Dillo browser.

## What it needs

- A 486 DX or newer. A 486 SX won't work, because it can't do decimal math by itself
- 32 MB of memory. With 24 MB it doesn't start
- A CD drive or USB port the computer can start from, and a graphics card that knows VESA (most from 1995 on)

This was checked in an emulator (QEMU) with a 486, a Pentium and a Pentium 3. It hasn't been tried on a real old computer yet.

## Good to know

- Chat isn't encrypted, so don't type passwords there. SSH is
- Sheets are saved as .csv, so formulas are kept but colors and fonts don't exist
- Print Screen saves a picture of the screen in your files. Ctrl+Alt+Delete shows what's open

## Installing

Settings > Install puts it on a hard disk. It takes the whole disk and erases everything on it, and asks you to type
ERASE first. The disk gets three parts: a 64 MB one that starts the computer, swap, and one for your files.
Doing it again from a newer CD shows "Update, keep files", which only replaces the system.

Rescue copies the files on the computer's own disk to a USB drive, without Windows and the installed programs.

## What doesn't work

- No JavaScript in the browser, so no YouTube, Gmail or most big sites
- Installing next to Windows
- Playing music CDs, sound on most real cards and Wi-Fi have code or drivers here but haven't been tried
- Some old ISA cards aren't found by themselves. For sound, open Music and it offers to look

Without installing, what you save is gone when you turn it off, unless you pick a USB drive in Settings > Keep my files.
Other than installing, the computer's own disks can only be read.

## Build

On Ubuntu 24.04 with Docker running, `deb-src` turned on, and as root:

    apt-get install build-essential flex bison bc libelf-dev gperf libtool cmake pkgconf xutils-dev gettext autopoint \
        nasm squashfs-tools xorriso isolinux syslinux syslinux-common dosfstools mtools file cpio kmod libssl-dev fonts-dejavu
    W=/some/folder bash build.sh

## What's where

- `tiny.cxx` is the desktop: home, files, notes, settings and the turn off window. `sound.h`, `rescue.h`, `games.h` and `apps.h` (pictures, Paint, calculator, sheet, chat, SSH window, tasks, screenshots) are parts of it
- `root/` goes on the system as it is. `root/usr/bin/doer` does the few things that need root
- `initramfs-init` finds the CD or stick, `image.sh` makes the ISO
- `kernel.config`, `libs.sh` and `apps.sh` are how the rest is compiled
