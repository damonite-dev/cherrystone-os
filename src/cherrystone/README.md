# Cherrystone

This is the long version, with how to build Cherrystone and what everything in it does. If you just
want to try it, get it from https://cherrystone.damonite.com.

It's Alpine Linux (musl, busybox, OpenRC) with a small desktop made for it, and it opens the browser
when you sign in. It runs from a USB stick without touching the computer's disk, or you can install
it, which erases the disk (it can copy the files from Windows to a USB drive first, and put them
back after). You don't need an account.

It needs a PC from about 2012 or newer (2008 might work, just slow), 32-bit or 64-bit, with 1 GB of RAM.

## Build

    ./build.sh            # 64-bit ISO  -> out/cherrystone-x86_64.iso   (needs docker)
    ./build.sh x86        # 32-bit ISO  -> out/cherrystone-x86.iso      (Atom N270, Pentium 4 and older)

    ./build-wsl.sh        # same, without docker (WSL or any Linux; asks for sudo)
    ./build-wsl.sh x86

Needs internet. Set `ALPINE_VERSION=3.xx` to pick a release.

## Test

    qemu-system-x86_64 -m 1024 -cdrom out/cherrystone-x86_64.iso     # 64-bit
    qemu-system-i386   -m 1024 -cdrom out/cherrystone-x86.iso        # 32-bit

Write to USB with `dd` or balenaEtcher.

## Boot menu
- **Cherrystone** (starts after 2 seconds).
- **Recovery (repair an installed Cherrystone):** a repair kit, like a recovery USB.
  Instead of the browser it starts the Recovery app, which finds Cherrystone installed on the
  computer's disk (and any Save my stuff drive). It shows just two things:
  - **Fix Cherrystone:** checks the disk for errors, puts fresh system files on it from the USB stick
    (which also updates it) and fixes how it starts. Your settings and files are kept. (Not offered
    when Cherrystone is running from that same disk: it can't fix itself.)
  - **Get my files** off it (read-only, in Files) to copy onto another USB stick.
  - **Advanced options:** erase everything and start fresh (after a "Woah there!" warning and typing
    `ERASE`), other drives if there's more than one, and a terminal. Restart and Shut down are always there.

  Anything that touches the installation asks for its password, if it has one.

Cherrystone needs about **1 GB of memory**. On a computer with less it says so and shuts down
(press T on that screen to start anyway). Recovery works on less.

Started from the USB stick, Cherrystone always uses the USB stick's system, even when Cherrystone is
also installed on the computer's disk.

## The browser and the desktop
The browser opens by itself when you sign in. To make that faster, its files are
read into memory while the sign-in screen is up (nothing opens before you've signed in). While it's starting, a note says it's on its way, and clicking it again doesn't open a second
one. It's also on the shelf and in the launcher. (`~/.config/cherrystone/open-browser` saying `off`
stops it opening by itself.)
- **Sign-in screen:** your picture with your name and
  password under it, **Browse as Guest** and **Shut down** along the bottom, the time and battery in
  the top-right corner, on your wallpaper. A guest's session runs in RAM and is thrown away when they sign out, even when your
  stuff is being saved. Sign out from the power button, quick settings or the right-click menu.
- **Tour:** the first time you sign in, the home page links to a short tour.
- **Home page** (also every new tab): "Good morning, *your name*", the date, a search box and big tiles for web apps (Gmail, YouTube,
  Docs, Drive, Calendar, Maps, News, Wikipedia). Add, rename, move and remove them with
  **Add or change tiles** on the page (or Settings > Home page), or click the star in the browser. When you're offline it says so, with a
  Connect to Wi-Fi button. (When a page won't load, there's a secret: click the sad grey cherry
  to play **Cherry Run**, a little pixel-art game.)
- **Light and simple,** with one set of flat icons (Papirus).
- **Browser: Firefox** (ESR) on computers with 1.5 GB of memory or more, so every site works. It
  opens on the Cherrystone home page, with no welcome pages, ads or telemetry, and unloads tabs
  when memory runs low. On smaller computers Cherrystone uses **Badwolf** instead, a small WebKit
  browser (Safari's engine) with built-in ad and tracker blocking (EasyList), Back, Forward, Reload
  (Stop while a page loads) and Home buttons, a star in the address bar for bookmarks, and a menu
  with new tab, find, zoom, bookmarks, history, downloads and print. To pick one
  yourself: **Settings > Browser** (Automatic, Firefox or Badwolf).
- **Side bar** along the left: the cherry launcher button at the top, then pinned apps (browser,
  Gmail, Docs, YouTube, Files, Settings) and open windows; network, volume, battery,
  the clock (quick settings) and your picture (shut down, restart, sign out) at the bottom.
- **Start menu** (cherry button or the **Super/Windows key**): slides out of the side bar, with your
  greeting, a search box and app tiles. Type
  an app's name, a web address, or anything else to search the web. Web apps open as tabs.
- **Quick settings** (click the clock): Wi-Fi, Bluetooth, volume and brightness sliders,
  notifications, battery saver (on computers with a battery), Settings, Lock, Sign out, Restart,
  Shut down.
- **Start menu apps:** the browser, Files, Notes, Phone transfer and Settings, then YouTube, Gmail,
  Docs, Wikipedia and any popular sites you add to the home page. Pictures, videos and songs open from Files. Backup is in Settings >
  Backup and reset. Switch between windows with Alt+Tab or the side bar. Terminal and Task Manager are hidden
  unless you turn on **Settings > Advanced > Advanced tools** (off by default).
- **Welcome screen:** keyboard layout and time zone. It shows at every start until your stuff is saved.
- **Settings:** ten categories down the left: Connections (Wi-Fi, Bluetooth, USB drives, Phone transfer),
  Display, Sound and notifications, Personalize, Account, Browser, Keyboard and touch, System (Updates,
  Date and time, Battery and memory, About), Backup and reset, Advanced. Volume, brightness, night light,
  dark mode and Do not disturb are right there.
- **Notifications:** the latest three show in quick settings under the clock, with Clear all; the
  rest and Do not disturb are in quick settings > Notifications.
- **Right-click the desktop:** web browser, Files, Settings, change wallpaper, display,
  notifications, widgets, a screenshot, and lock, sign out, restart or shut down.
- **Lock screen:** Ctrl+Alt+L, quick settings, or closing the lid. With no password set, Enter
  unlocks it; set one in Settings > Password (it's the sign-in password too).
- **Password:** once set, it also locks the rescue console (Ctrl+Alt+F2, log in as `root` with it)
  and the rescue shell on the "couldn't start" screen, and it still applies when starting with
  `cherrystone.nosave`. Recovery asks for it too.
  It keeps people out of your session; by itself it isn't encryption, so someone who boots the computer
  from their own USB stick can still read the saved files. **Encrypt my files** in the installer stops that
  (see Encrypted files).
- **USB sticks and SD cards** mount by themselves; a notification offers to open them in Files.
- **Battery:** warnings at 20% and 10%; at 4% Cherrystone shuts down safely after a minute unless
  you plug in the charger.
- **Battery saver:** dims the screen to 40%, stops animations, slows the processor and lets the
  screen go dark sooner. It comes on at 20% (Settings > Battery and memory: or whenever it's
  unplugged, or never), there's a button in quick settings, and it goes off when you plug in.
- **Tab saver:** the browser puts tabs you haven't looked at for 10 minutes to sleep, which frees
  their memory; clicking one wakes it up where it was, back button and all. Tabs playing sound stay
  awake, and nothing sleeps while more than 1.5 GB is free. Off in Settings > Battery and memory.
- **Snipping tool** (Print Screen or Super+Shift+S): the screen freezes and dims, and a bar at the
  top picks **Part of it** (drag a box), **Window** (click one) or **Whole screen**. Esc cancels.
  Every screenshot is saved
  to Pictures > Screenshots and copied, so Ctrl+V pastes it.
- **Media Player:** a plain window with big controls under the video (play/pause, the time bar,
  back/on 10 seconds, volume, full screen). Click the video to pause, double-click for full screen;
  songs show their name. Videos and songs opened from Files play in it. mpv plays them inside
  (`media.py`).
- **Phone transfer** (launcher): shows a QR code. Scan it with the phone's camera (same Wi-Fi,
  no app) to send photos and files to Downloads > From phone, or to pick up files added on the
  computer. It only works while the window is open, and the address has a secret part.
- **Bluetooth:** mice, keyboards and other devices (Settings or quick settings > Bluetooth).
  Bluetooth headphones and speakers don't work yet.
- **Snapping:** drag a window to the left or right edge for half of the screen, to a corner for a
  quarter, or to the top for all of it. Drag it away and it gets its old size back. Super with the
  arrow keys works too.
- **Touchpad:** tap to click is on; natural scrolling is in Settings > Touchpad.
- **Wallpapers:** twelve built-in ones, calm flat designs drawn by `wallpapers.py` (Arc is the
  default), or your own picture (Settings > Personalize). It shows behind the sign-in screen and
  the home page.
- **Volume and brightness keys** show a cherry-red level bar.
- **Small screens:** on 600-pixel-tall netbook screens (like the Aspire One's) text and controls
  are a little smaller so more fits.
- **Sounds:** `branding/startup.wav` plays when the sign-in screen comes up and
  `branding/shutdown.wav` when Cherrystone shuts down or restarts. Replace them before building to
  change them; `touch ~/.config/cherrystone/no-sound` turns both off.

- **Reset Cherrystone** in Settings: restarts and erases your stuff, after a
  "Woah there!" warning, your password and typing `ERASE`. Forgot the password? Then nothing in
  Cherrystone can reset it: reinstall (Install to disk from the USB stick) or reformat the save drive.

## Classroom & Library mode

For a school or library: set a computer up in a few minutes, and it starts
clean for every person. No website or server needed.

- **Turn it on:** pick "Classroom or library" in the first setup, or later in
  Settings > Advanced > Classroom mode. Five steps: Normal or
  Classroom/Library, the start page, Wi-Fi (optional), how many idle minutes
  before it starts over (5 by default), and a staff PIN.
- **Every session starts clean.** Each one is a guest session whose home folder
  is in memory and wiped at sign-out: no saved logins, history, cookies or
  downloads carry over.
- **Walked away?** After the idle time, a 30-second warning shows, then it
  starts over on the start page. Sound playing (a video) counts as someone
  being there.
- **Locked down:** Phone transfer, Backup, Install, Advanced tools and
  the Terminal are hidden. Staff change the settings from Settings > Classroom
  mode with the PIN.
- **Start Page Maker:** an offline page (`/usr/share/cherrystone/startpage-maker.html`)
  with a form and a live preview: name, welcome message, colour, logo, up to 8
  links, opening hours or rules, and a search box. It saves one
  `startpage.html` with no scripts in it; the setup looks for it in
  Downloads, your home folder, Desktop and Documents.
- **Wi-Fi sign-in pages** (hotels, libraries, schools) open in the browser by
  themselves. This works in every mode.
- **More computers:** the setup's last page has *Export settings to USB*. Plug
  that stick into a new computer before its first sign-in and it asks *Found
  Classroom settings. Use these?* The Wi-Fi password is plain text on the stick,
  so use a guest network's password.
- **Where it's kept:** `/etc/cherrystone/classroom.conf` (root only) and
  `/etc/cherrystone/startpage.html`. The PIN is stored as a salted PBKDF2 hash.
  `cherrystone-classroom-admin` reads and writes them.
- Updates still work: the update check is left to staff (Settings > About), so
  students don't see update popups.

## Updates
An installed Cherrystone updates itself. When a new release is out it says so when you start the computer, and
Settings > Updates does the rest: it downloads the new version, checks it against the release's
checksum and puts it next to the one that's running. Restart to start using it. Files and settings stay.

- **Two versions, one disk:** version a is `/cherrystone.sfs` with its kernel in `/boot`, version b is all in `/b`.
  An update always goes where the running one isn't. `cherrystone.slot=b` on the kernel command line
  means b is running.
- **If the new one doesn't start:** it only gets one try. It becomes the usual one after the desktop
  has come up, so turning the computer off and on again brings the old version back. The Updates
  window then says the new one didn't start.
- **Room:** it needs about twice the size of the download free on the disk while it works.
- **On the USB stick** there's nothing to update, so it offers the download instead.
- 0.8 and older can't do this. Write a new USB stick and pick Recovery > Fix Cherrystone once.
- `selfupdate.py` is the program (`cherrystone-selfupdate check`, `start` and `good`).

## Tablet mode
For Surfaces and other tablets with a touchscreen. It's off until you turn it on (Settings >
Tablet mode, or the button in quick settings on computers with a touchscreen), and it comes in two
kinds:

- **Full screen:** one app at a time, over the whole screen. Swipe up from the bottom left
  corner for an L-shaped bar with your open apps, a button for window mode, the keyboard, the clock and the
  cherry, which opens a full-screen Start. The button on an app's picture puts it side by side
  with the one you're in. Settings, Notes, Media Player and the
  other Cherrystone apps get bigger buttons and fill the screen.
- **Windows:** the normal desktop with taller title bars, so windows are easy to drag. Snapping
  needs less aim here than with a mouse.

In both, holding your finger still is a right click, and the on-screen keyboard comes up when you
tap a text box. The sign-in and lock screens have their own keys on computers with a touchscreen.

Touch works with the normal Linux kernel on the Surface 3, Surface Pro 1 to 3, Surface Go and
Laptop Go. Newer Surface Pros, Books and Laptops need the
[linux-surface](https://github.com/linux-surface/linux-surface/wiki/Supported-Devices-and-Features)
kernel for touch, which Cherrystone doesn't have. The screen doesn't turn by itself yet.

## Keeping your stuff
Running from a USB stick, Cherrystone forgets everything when it shuts down, unless:
- **Install to disk** (Settings): erases a disk in the computer and installs Cherrystone on it. It
  starts faster and keeps settings, Wi-Fi passwords and files automatically. It gets the whole screen
  while it works, and it starts on both older (BIOS) and newer (UEFI) computers. In tablet mode it's a
  window, so the on-screen keyboard has room.
- **Keep the files on it** (a step in the installer): copies everyone's files from Windows to a USB
  drive, reads every one back to check it, and only then erases the disk. After installing they go
  in Documents, Pictures and so on, and the rest in "From Windows". The copy on the USB drive stays.
  It needs a USB drive with enough room, besides the one Cherrystone starts from. It doesn't keep
  programs, saved passwords, bookmarks, or email kept in a program. It can't open a disk locked with
  BitLocker, or get files that are only in OneDrive, and it says so before anything is erased.
- **Encrypt my files** (a box to tick in the installer): see below.
- **Save my stuff** (Settings): pick a second USB stick or SD card; it's erased and used to keep your
  settings and files. Whatever you've already set up this session is copied onto it. Keep it plugged
  in when you start Cherrystone.
- **Backup** (Settings > Backup and reset): copies Documents, Pictures, Music, Videos,
  Downloads, Desktop and your settings to a "Cherrystone backup" folder on any USB stick, without
  erasing it. Later backups only copy what's new. **Get my files back** copies them home again,
  after a reset or on another computer. Plugging the backup stick in offers to back up.

### Encrypted files
Off unless you tick **Encrypt my files** on the installer's account page. It needs a password and a disk of
8 GB or more, and it can only be turned on while installing.

- Your files, settings, Wi-Fi passwords and account go on a part of the disk that's locked with LUKS2. The
  system next to it isn't locked: it's the same for everyone.
- You type the password on a plain screen each time the computer starts, and it signs you in too. There's no
  on-screen keyboard that early, so a tablet needs a real one plugged in. The keys are the layout you picked.
- **If you forget it, your files are gone for good.** There's no spare key. Installing again is the only way on.
- Settings > Password changes it. It can't be removed, and it can only have plain letters, numbers and symbols.
- Recovery and Reset work the same, with the password. Reset erases your stuff, but the computer still starts
  with the same password until you change it.
- Updates don't touch it. Don't use **Fix Cherrystone** from a 0.9 or older USB stick on it: those don't know
  about encryption, so it would start as if it were new (the files are still there; fix it again with a newer one).
- It's for when the computer is lost or stolen while it's off. It doesn't help while it's on or asleep, and it
  can't stop someone who changes the system and then waits for you to type your password.
- Files that were on the disk before can still be dug up from a hard drive until they're written over. (SSDs are
  cleared first.) A **Keep the files on it** copy on a USB drive, a Save my stuff drive and a Backup aren't encrypted.
- `cherrystone-crypt` (in `features.sh`) makes it and changes the password, and `initramfs-init` opens it.

To start once without your saved stuff (if something you changed broke it), add `cherrystone.nosave`
to the kernel command line (press Tab at the boot menu).

Keys:

| Key | Does |
| --- | --- |
| Super (Windows key) | Launcher |
| Super+Left, Super+Right | The window on that half of the screen |
| Super+Up, Super+Down | Full size; back to a window, then minimise |
| Super+E, Super+D | Files; show the desktop |
| Ctrl+Alt+/ | All keyboard shortcuts |
| Ctrl+Alt+T | Terminal (with Advanced tools on) |
| Ctrl+Alt+L | Lock the screen |
| Print Screen | Snipping tool: part, window or whole screen (Shift: whole screen at once, Alt: this window) |
| Volume keys, scroll on the ♪ in the panel | Volume (click the ♪ to mute) |
| Brightness keys | Brightness |
| Alt+Tab, Alt+F4 | Switch / close windows |
| Power button | Shut down |
| Closing the lid | Lock and sleep (also on laptops that never report the lid: it checks every 2 seconds; what happened is in `/run/cherrystone-power.log`) |

## How it works
- `packages`: the package list for the system.
- `rootfs-config.sh`: system config: services, autologin, theme, status strip, launcher, helper scripts.
- `features.sh`: quick settings, Wi-Fi picker, notification history, lock screen, web apps,
  install to disk and Save my stuff (sourced by `rootfs-config.sh`).
- `keepfiles.py`: finds the files on a Windows disk, copies them to a USB drive and puts them back
  (used by the installer).
- `extras.sh`: the home page and its tiles, sign-in and guest mode,
  the shortcut list, the session watcher (offline, battery, USB), Bluetooth, startup sound.
- `extras2.sh`: Reset, the sign-in clock, the tour, touchpad settings,
  wallpapers and the shutdown sound.
- `extras3.sh`: the browser's error and history pages, Notes and the update check.
- `selfupdate.py`: updates an installed Cherrystone (see Updates).
- `extras4.sh` (new in 0.5): battery saver, Backup, Phone transfer
  and the new wallpapers (`wallpapers.py`). The tab saver is in
  `badwolf-cherrystone.patch`.
- `mkiso.sh`: the build. Installs the packages into a directory, applies the config, compresses it
  into `cherrystone.sfs` (squashfs), and wraps kernel + initramfs + image into a BIOS/UEFI-bootable ISO.
  `build.sh` and `build-wsl.sh` just run it inside an Alpine environment. It also compiles
  Badwolf with JavaScript on by default (the packaged one has it off in every tab); that's done
  once per architecture and cached in `/var/tmp`.
- `initramfs-init`: early boot. Finds the boot media, mounts `cherrystone.sfs` read-only and puts a
  writable layer over it: on the installed disk, on a CHERRYSAVE drive, or in RAM.

The system is read from the USB/CD on demand rather than unpacked into RAM, so memory is only used
for what is running and what you change. Swap is compressed RAM (zram), which stretches 1 GB a long
way. Nothing is written to the PC's disk, and everything is forgotten on reboot. Don't unplug the
USB stick while it is running.

Boot messages are hidden behind the splash; press Ctrl+Alt+F12 to see them. Ctrl+Alt+F2 is a rescue
console (log in as `root`: no password, or your password once you've set one).
- `tablet.py` is tablet mode (`cherrystone-tablet full|windows|off`): the bar and Start, and making
  apps fill the screen. `touch.py` is what the other apps use to fit it, `press.py` is the long
  press, and `keyboard/` is the on-screen keyboard's keys and colours (it runs on Onboard).

## Tuning for the oldest hardware
- **Wi-Fi firmware:** included for Intel, Realtek, Atheros, Broadcom and Ralink chips.
- **Graphics:** `vesa`/`fbdev` drivers work everywhere but are slow. Intel/ATI/Nouveau drivers are included for acceleration.
- **Slow USB sticks:** if Cherrystone says it couldn't find the USB stick, add `usbdelay=10` to the
  kernel command line.

## If it can't start
Problems before the desktop (USB stick unreadable, damaged image, broken saved stuff) show a plain white
"Cherrystone couldn't start" screen that says what went wrong and what to try. Press Enter to go
straight into Recovery, R to restart, or S for a rescue shell (it asks for your password, if you've set
one). If the stick itself can't be read, Recovery can't start either, so it's R or Enter for the rescue shell. Add `cherrystone.testerror` to the kernel command line to see the screen.

USB sticks can be written with balenaEtcher, Rufus (either mode) or `dd`.

## About the name
Cherrystone is a nod to Chromium OS Cherry, a hobby build from 2009-2010 that ran on netbooks like
the Acer Aspire One. Cherrystone is an independent project and isn't affiliated with Google. Chrome
OS and Chromium OS are trademarks of Google LLC.
