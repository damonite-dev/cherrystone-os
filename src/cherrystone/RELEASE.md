This is still a beta. Try it from the USB stick first, and don't install it on a computer you rely on yet.

## What's new

- **Tablet mode**, for Surfaces and other tablets. It's off until you turn it on in Settings > Tablet mode, or in quick settings if the computer has a touchscreen.
  - **Full screen:** apps fill the screen. Drag from the left edge for a bar with your open apps, window mode, the keyboard and Start.
  - **Windows:** the normal desktop, with taller title bars that are easier to drag with a finger.
  - Hold your finger still to right-click.
- **A new on-screen keyboard** for tablet mode. It comes up when you tap a text box, and it works on the sign-in screen too.
- **A new look.** Buttons, tiles and cards have round corners and small shadows.
- **Newer browsers.** Firefox goes from 140 to 153, and the built-in browser got a newer engine too. They come from Alpine Linux 3.25, which still gets browser updates. The version in 0.6 stopped getting them.

## Good to know

- Tablet mode hasn't been tried on a real tablet yet, only with a pretend touchscreen. If you try it on one, [tell me how it goes](https://github.com/damonite-dev/cherrystone-os/issues).
- Touch should work on the Surface 3, Surface Pro 1 to 3, Surface Go and Laptop Go. Newer Surfaces need a special kernel that Cherrystone doesn't have.
- The screen doesn't rotate by itself.
- Tablet mode uses more of the processor than the normal desktop.
- Some very early EFI computers, like Macs from 2006 and 2007, may not show the boot menu anymore.

## Updating from 0.6

Write this version to a USB stick, start from it, choose **Recovery**, then **Update**. It's meant to keep your settings and files, but going from 0.6 to 0.7 hasn't been tested, so back up your stuff first.

## Downloads

- **cherrystone-x86_64.iso**: most computers from about 2012 on
- **cherrystone-x86.iso**: older 32-bit computers, like the first netbooks

Write it to a USB stick with the [Cherrystone USB Maker](https://github.com/damonite-dev/cherrystone-os/releases/download/v0.5.1-beta/Cherrystone-USB-Maker.exe), Rufus (keep the normal ISO mode) or balenaEtcher, then start the computer from the stick.
