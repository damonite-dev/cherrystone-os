This is still a beta. Try it from the USB stick first, and don't install it on a computer you rely on yet.

## What's new

- **It updates itself.** If Cherrystone is installed on your computer, Settings > Updates downloads the new version and puts it in, and you restart to use it. Your files and settings stay. If the new version doesn't start, turn the computer off and on again and the old one comes back. This works from 0.9 on, so you need a USB stick one last time to get here.
- **The installer gets the whole screen** and looks like the first setup. It works on both older (BIOS) and newer (UEFI) computers.
- **Fewer apps.** Cherrystone is supposed to be a fast browser and the stuff you need around it, so Clock, Calculator, Paint, the screenshot timer and the daily tips are gone. Print Screen still takes screenshots.
- **One Cherrystone.** Setup doesn't ask you to pick between two versions anymore. You get Firefox with 1.5 GB of RAM or more, and Badwolf with less. You can still change it in Settings > Browser.
- **A shorter start menu.** Pictures, videos and songs open from Files, and Backup is in Settings > Advanced.
- **There's a [guide](https://cherrystone.damonite.com/guide)** on the website now.

## Fixed

- Settings > About always said the browser was Badwolf, even when it was Firefox.
- The bottom row of Start in tablet mode was cut off on some screens.
- Apps in Start open with one click. It took a double click before.

## Good to know

- Tablet mode hasn't been tried on a real tablet yet, only with a pretend touchscreen. If you try it on one, [tell me how it goes](https://github.com/damonite-dev/cherrystone-os/issues).
- Touch should work on the Surface 3, Surface Pro 1 to 3, Surface Go and Laptop Go. Newer Surfaces need a special kernel that Cherrystone doesn't have.
- The screen doesn't rotate by itself.
- Some very early EFI computers, like Macs from 2006 and 2007, may not show the boot menu.

## Updating

From 0.8 or older: write this version to a USB stick, start from it, choose **Recovery**, then **Fix Cherrystone**. It's meant to keep your settings and files, but it hasn't been tested on a real computer, so back up your stuff first. After that, updates are in Settings > Updates.

If you have alarms set in Clock, they're gone after updating, because the app is.

## Downloads

- **cherrystone-x86_64.iso**: most computers from about 2012 on
- **cherrystone-x86.iso**: older 32-bit computers, like the first netbooks

Write it to a USB stick (or a blank DVD) with the [Cherrystone USB Maker](https://github.com/damonite-dev/cherrystone-os/releases/download/v0.9-beta/Cherrystone-USB-Maker.exe), Rufus (keep the normal ISO mode) or balenaEtcher, then start the computer from it.
