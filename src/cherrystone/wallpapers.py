#!/usr/bin/env python3
# The 0.5 wallpapers: a few big, calm shapes in two or three close colours
# each, drawn with cairo at build time (mkiso.sh runs this inside the new
# system, like cursors.py). The middle stays quiet, because the sign-in box
# and the home page sit there.
#   python3 wallpapers.py OUTDIR
# writes OUTDIR/<name>.png (1920x1080) and OUTDIR/.<name>-thumb.png (120x68)
import math, os, sys
import cairo

W, H = 1920, 1080


def rgb(h):
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (1, 3, 5))


def paint(cr, colour):
    cr.set_source_rgb(*rgb(colour))
    cr.paint()


def fill(cr, colour):
    cr.set_source_rgb(*rgb(colour))
    cr.fill()


def fade(cr, x0, y0, x1, y1, a, b):
    """Fill the current path with a soft gradient from colour a to b."""
    g = cairo.LinearGradient(x0, y0, x1, y1)
    g.add_color_stop_rgb(0, *rgb(a))
    g.add_color_stop_rgb(1, *rgb(b))
    cr.set_source(g)
    cr.fill()


def arc(cr):
    # deep cherry, with one huge circle rising from the bottom right
    paint(cr, "#7a0f24")
    cr.arc(W * 0.92, H * 1.15, H * 0.95, 0, 2 * math.pi)
    fade(cr, W, H * 0.2, W * 0.5, H, "#a8162f", "#8c1229")
    cr.arc(W * 0.92, H * 1.15, H * 0.62, 0, 2 * math.pi)
    fade(cr, W, H * 0.5, W * 0.6, H, "#c41d38", "#a8162f")


def fold(cr):
    # two greys meeting on a sharp diagonal, like folded paper
    paint(cr, "#e9e9ec")
    cr.move_to(W * 0.58, 0); cr.line_to(W, 0); cr.line_to(W, H); cr.line_to(W * 0.34, H); cr.close_path()
    fade(cr, W * 0.5, 0, W, H, "#d9d9de", "#cfcfd6")
    # the red corner sits bottom left, away from the widgets on the right
    cr.move_to(0, H * 0.58); cr.line_to(W * 0.22, H); cr.line_to(0, H); cr.close_path()
    fill(cr, "#d81e3c")


def horizon(cr):
    # night blue, one smooth hill line low down
    cr.rectangle(0, 0, W, H)
    fade(cr, 0, 0, 0, H, "#141a2e", "#222b4a")
    cr.move_to(0, H)
    cr.line_to(0, H * 0.78)
    cr.curve_to(W * 0.35, H * 0.66, W * 0.65, H * 0.92, W, H * 0.74)
    cr.line_to(W, H)
    cr.close_path()
    fill(cr, "#0d1222")


def stone(cr):
    # one big smooth stone, tone on tone, off to the left
    paint(cr, "#efe9e3")
    cr.save()
    cr.translate(W * 0.12, H * 0.86)
    cr.rotate(-0.18)
    cr.scale(620, 360)
    cr.arc(0, 0, 1, 0, 2 * math.pi)
    cr.restore()
    fade(cr, 0, H * 0.5, W * 0.4, H, "#ddd3c9", "#d2c6ba")


def bands(cr):
    # three wide diagonal bands of nearly the same green
    paint(cr, "#123d2a")
    for i, colour in enumerate(["#15472f", "#195436", "#1d613e"]):
        x = W * (0.55 + i * 0.16)
        cr.move_to(x, 0); cr.line_to(x + W * 0.16, 0); cr.line_to(x - W * 0.12, H); cr.line_to(x - W * 0.28, H)
        cr.close_path()
        fill(cr, colour)


def ball(cr, x, y, r, colour):
    """A flat circle with a soft shadow under it, down and to the right."""
    shadow = cairo.RadialGradient(x + r * 0.12, y + r * 0.22, r * 0.6, x + r * 0.12, y + r * 0.22, r * 1.25)
    shadow.add_color_stop_rgba(0, 0, 0, 0, 0.16)
    shadow.add_color_stop_rgba(1, 0, 0, 0, 0)
    cr.arc(x + r * 0.12, y + r * 0.22, r * 1.25, 0, 2 * math.pi)
    cr.set_source(shadow)
    cr.fill()
    cr.arc(x, y, r, 0, 2 * math.pi)
    fill(cr, colour)


def dot(cr):
    # almost white, with a little group of circles in the bottom right:
    # one cherry-red, the rest soft greys, each with a soft shadow
    paint(cr, "#f6f5f3")
    for x, y, r, colour in ((0.80, 0.70, 120, "#ebe9e6"), (0.91, 0.62, 64, "#e2dfdb"),
                            (0.72, 0.86, 52, "#e6e3df"), (0.93, 0.86, 92, "#efedea"),
                            (0.85, 0.80, 40, "#d81e3c"), (0.66, 0.64, 22, "#dedad5")):
        ball(cr, W * x, H * y, r, colour)


def dune(cr):
    # warm sand, two long soft hills low down
    paint(cr, "#f3e6d6")
    cr.move_to(0, H)
    cr.line_to(0, H * 0.70)
    cr.curve_to(W * 0.30, H * 0.58, W * 0.55, H * 0.80, W, H * 0.66)
    cr.line_to(W, H)
    cr.close_path()
    fade(cr, 0, H * 0.6, 0, H, "#ecd3b6", "#e6c7a4")
    cr.move_to(0, H)
    cr.line_to(0, H * 0.86)
    cr.curve_to(W * 0.40, H * 0.76, W * 0.70, H * 0.96, W, H * 0.84)
    cr.line_to(W, H)
    cr.close_path()
    fill(cr, "#ddb68c")


def tide(cr):
    # deep teal, three calm waves stacked at the bottom
    cr.rectangle(0, 0, W, H)
    fade(cr, 0, 0, 0, H, "#0f4c55", "#0b3a42")
    for i, colour in enumerate(["#0f5d66", "#127079", "#16838b"]):
        top = H * (0.62 + i * 0.11)
        cr.move_to(0, H)
        cr.line_to(0, top)
        cr.curve_to(W * 0.25, top - H * 0.06, W * 0.55, top + H * 0.06, W, top - H * 0.02)
        cr.line_to(W, H)
        cr.close_path()
        fill(cr, colour)


def sheet(cr, x, y, w, h, colour, angle):
    """A flat sheet of paper with a soft shadow under it (Material)."""
    cr.save()
    cr.translate(x, y)
    cr.rotate(angle)
    for grow, alpha in ((26, 0.03), (16, 0.04), (8, 0.05)):
        cr.rectangle(-grow + 6, -grow + 14, w + 2 * grow, h + 2 * grow)
        cr.set_source_rgba(0, 0, 0, alpha)
        cr.fill()
    cr.rectangle(0, 0, w, h)
    fill(cr, colour)
    cr.restore()


def paper(cr):
    # light grey, a few sheets of paper lying on each other, bottom left
    paint(cr, "#ececee")
    sheet(cr, -120, H * 0.62, 760, 520, "#f6f6f7", -0.10)
    sheet(cr, -60, H * 0.74, 620, 420, "#fbfbfc", 0.05)
    sheet(cr, 180, H * 0.86, 420, 300, "#d81e3c", -0.04)


def dusk(cr):
    # purple evening, a big low sun half gone behind the hill
    cr.rectangle(0, 0, W, H)
    fade(cr, 0, 0, 0, H, "#2a1f3d", "#4a2c55")
    cr.arc(W * 0.28, H * 0.80, H * 0.26, 0, 2 * math.pi)
    fade(cr, 0, H * 0.54, 0, H * 0.9, "#f07a6a", "#d8506a")
    cr.move_to(0, H)
    cr.line_to(0, H * 0.80)
    cr.curve_to(W * 0.35, H * 0.74, W * 0.65, H * 0.88, W, H * 0.78)
    cr.line_to(W, H)
    cr.close_path()
    fill(cr, "#1d1529")


def slate(cr):
    # charcoal, two huge soft circles in near-black, bottom left
    paint(cr, "#26272b")
    cr.arc(W * 0.05, H * 1.05, H * 0.85, 0, 2 * math.pi)
    fill(cr, "#2d2e33")
    cr.arc(W * 0.05, H * 1.05, H * 0.52, 0, 2 * math.pi)
    fill(cr, "#34363c")
    cr.arc(W * 0.05, H * 1.05, H * 0.22, 0, 2 * math.pi)
    fill(cr, "#d81e3c")


def petal(cr):
    # soft blush, overlapping quarter circles in the corners like petals
    paint(cr, "#fbeef0")
    cr.arc(0, H, H * 0.70, 0, 2 * math.pi)
    fill(cr, "#f6dde2")
    cr.arc(0, H, H * 0.44, 0, 2 * math.pi)
    fill(cr, "#f1c9d1")
    cr.arc(W, H, H * 0.30, 0, 2 * math.pi)
    fill(cr, "#f6dde2")


PICTURES = {"arc": arc, "fold": fold, "horizon": horizon, "stone": stone, "bands": bands, "dot": dot,
            "dune": dune, "tide": tide, "paper": paper, "dusk": dusk, "slate": slate, "petal": petal}


def main(out):
    os.makedirs(out, exist_ok=True)
    for name, draw in PICTURES.items():
        surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
        cr = cairo.Context(surf)
        cr.set_antialias(cairo.ANTIALIAS_GOOD)
        draw(cr)
        surf.write_to_png(os.path.join(out, name + ".png"))
        thumb = cairo.ImageSurface(cairo.FORMAT_RGB24, 120, 68)
        tc = cairo.Context(thumb)
        tc.scale(120 / W, 68 / H)
        tc.set_source_surface(surf, 0, 0)
        tc.get_source().set_filter(cairo.FILTER_BEST)
        tc.paint()
        thumb.write_to_png(os.path.join(out, "." + name + "-thumb.png"))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "wallpapers")
