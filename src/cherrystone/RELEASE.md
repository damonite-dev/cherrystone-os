This is still a beta. Try it from the USB stick first, and don't install it on a computer you rely on yet.

## What's new

- **Easier home page.** There's one button now, "Add or change tiles". Type in any website or pick a popular one, and rename, move or remove your tiles in the same window. Clicking the star in Firefox puts the page on your home page too.
- **Clock app**, with alarms, a timer and a stopwatch. They ring even if you close the window, as long as the computer is on and awake.
- **Windows side by side.** Super (the Windows key) with the left or right arrow puts a window on that half of the screen. Up makes it full size.
- **Night light by itself**, from 7 pm to 7 am if you want. It's in Settings > Display, and quick settings has a button for it.
- **12 or 24-hour clock**, in Settings > Keyboard and time.
- **More languages show up.** Chinese, Japanese, Korean, Hindi, Bengali, Tamil and Thai used to be empty boxes. There's colour emoji now too.
- **Notes** has search.

## Fixed

- Windows could be left half drawn when you moved, opened or closed another one.
- Shortcuts with the Windows key also opened the start menu.
- The calculator added on to your last answer when you started typing a new number, didn't understand 50%, and stretched off the screen with big numbers.
- The cherry sometimes didn't open Start in tablet mode.
- After an update, parts of the desktop kept running the old version.
- In Notes, the wrong note could be highlighted after you switched.
- Super+E opens Files. It didn't do anything before.

## Good to know

- Tablet mode hasn't been tried on a real tablet yet, only with a pretend touchscreen. If you try it on one, [tell me how it goes](https://github.com/damonite-dev/cherrystone-os/issues).
- Touch should work on the Surface 3, Surface Pro 1 to 3, Surface Go and Laptop Go. Newer Surfaces need a special kernel that Cherrystone doesn't have.
- The screen doesn't rotate by itself.
- Some very early EFI computers, like Macs from 2006 and 2007, may not show the boot menu.

## Updating

Write this version to a USB stick, start from it, choose **Recovery**, then **Update**. It's meant to keep your settings and files, but it hasn't been tested on a real install, so back up your stuff first.

## Downloads

- **cherrystone-x86_64.iso**: most computers from about 2012 on
- **cherrystone-x86.iso**: older 32-bit computers, like the first netbooks

Write it to a USB stick with the [Cherrystone USB Maker](https://github.com/damonite-dev/cherrystone-os/releases/download/v0.5.1-beta/Cherrystone-USB-Maker.exe), Rufus (keep the normal ISO mode) or balenaEtcher, then start the computer from the stick.
