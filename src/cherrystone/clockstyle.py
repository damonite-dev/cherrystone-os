# The 12 or 24-hour clock, for Cherrystone's own apps (Settings > Keyboard
# and time). Until you pick one, it's 12-hour in time zones in the US.
# Shell scripts ask cherrystone-clockstyle. Installed in /usr/lib/cherrystone.
import os
import time

CONF = os.path.expanduser("~/.config/cherrystone/clock-style")
US = ("America/New_York", "America/Chicago", "America/Denver", "America/Los_Angeles", "America/Phoenix",
      "America/Anchorage", "America/Detroit", "America/Boise", "America/Indiana", "America/Kentucky",
      "America/North_Dakota", "America/Juneau", "America/Sitka", "America/Nome", "America/Adak",
      "America/Menominee", "America/Metlakatla", "America/Yakutat", "Pacific/Honolulu")


def read(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return ""


def twelve():
    pick = read(CONF)
    return pick == "12" if pick in ("12", "24") else read("/etc/timezone").startswith(US)


def text(h, m, ampm=True):
    """2:45 pm (without ampm, 2:45) or 14:45"""
    if not twelve():
        return "%02d:%02d" % (h, m)
    return "%d:%02d" % (h % 12 or 12, m) + ((" am" if h < 12 else " pm") if ampm else "")


def hm(when=None, ampm=True):
    t = time.localtime(when)
    return text(t.tm_hour, t.tm_min, ampm)


if __name__ == "__main__":
    print("12" if twelve() else "24")
