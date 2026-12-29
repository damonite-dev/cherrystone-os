# Cherrystone USB Maker

A small Windows program (about 120 KB) that puts Cherrystone on a USB stick or a DVD:

1. Picks the version: 64-bit, or 32-bit if Windows is 32-bit. A link switches it for an older computer.
   A tick box makes it go straight to the full-screen installer (see below).
2. Lists USB drives and disc drives. For USB, it lists USB drives only. It asks the disk itself whether it's on USB, and skips the disk Windows or the program runs from.
   A tick box saying "everything will be erased" must be ticked first.
3. Downloads the newest release (betas count) from GitHub, resumes if the connection drops, and checks the SHA-256 GitHub gives.
4. Writes the ISO to the stick like `dd`, reads it all back to compare, and clears the end of the stick (old backup GPT).
   DVDs are burned by Windows itself (IMAPI2, in Windows 7 and later), which then reads the whole disc back and compares it.
   Blank discs and rewritable ones work. A used disc that can't be erased is turned down. The 32-bit version also fits on a CD.
5. Explains how to start from it:
   - UEFI, Secure Boot off: **Restart** opens Windows' "Use a device" screen.
   - UEFI, Secure Boot on: steps for turning it off, and **Open setup** restarts into the firmware screen.
     If BitLocker is on, it's paused for 3 restarts first, so Windows doesn't ask for the recovery key.
     If the pause fails, it doesn't restart.
   - Old BIOS: tap F12/F11/F9/Esc.
   - "I already made one" goes straight to these steps. It also has "Turn Secure Boot back on", which pauses BitLocker the same way.

It asks for admin rights when it opens (it needs them to write to the stick). The download is deleted when it closes.

## Straight to the installer

The ISO's boot menu has an "Install for someone else (OEM)" entry: a full-screen installer that only asks which disk
to use. The new owner makes their account the first time the computer starts. With the tick box on, the program makes
that entry the one that starts by itself, by changing `boot/syslinux/syslinux.cfg` and `boot/grub/grub.cfg` inside the
ISO. If the boot menu in `mkiso.sh` changes, check that `SetInstaller` in `Engine.cs` still finds what it looks for.

## Build

```powershell
powershell -ExecutionPolicy Bypass -File build.ps1
```

This uses the C# compiler that comes with Windows (.NET Framework 4, C# 5) and Python for the icon. Output: `out\Cherrystone-USB-Maker.exe`.
It runs on Windows 7 SP1 with .NET 4.5 or later, and on Windows 8, 10 and 11 (32 or 64-bit).

## Testing switches

- `--test-file PATH`: adds a "Test file" entry that writes to PATH instead of a stick.
- `--iso PATH`: use a local ISO, no download (for trying a new build).
- `--32`: start on the 32-bit version.
- `--keep-download`: don't delete the download on close.
- `--disc-check PATH`: write what Windows says about the disc drives to PATH and quit. It also tries out the burning
  parts without a drive, and exits with 1 if one is missing. It never writes to a disc.
- `--shots DIR`: save every page as a PNG and quit.

## Releasing

Actions > "USB Maker" > Run workflow builds it and puts it on the newest release. It also builds on every pull
request that changes this folder. After a new one is out, change its checksum on the website (`src/cherrystone/site/index.html`).
