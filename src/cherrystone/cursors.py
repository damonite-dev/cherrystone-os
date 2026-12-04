#!/usr/bin/env python3
# Cherrystone's cursors: flat, square-cornered shapes (white with a dark
# outline), drawn with cairo and written straight to Xcursor files, so no
# image editor or xcursorgen is needed. Run at build time:
#
#   python3 cursors.py OUTDIR            the theme (OUTDIR/cursors + index.theme)
#   python3 cursors.py --preview FILE    a PNG sheet of every cursor, big
#
# Shapes are drawn on a 24-unit grid and rendered at 24, 32, 48 and 64 px
# (the bigger sizes for big screens).
import math
import os
import struct
import sys

import cairo

SIZES = (24, 32, 48, 64)
INK = (0.13, 0.13, 0.14)      # outline (and the text beam)
PAPER = (1, 1, 1)             # fill
CHERRY = (0.847, 0.118, 0.235)
LINE = 1.5                    # outline width, in grid units
FRAMES, DELAY = 24, 110       # the busy dots: frames (fits 4 and 5 dots), ms each


def poly(*pts):
    return ("poly", pts)


def rect(x, y, w, h):
    return ("poly", ((x, y), (x + w, y), (x + w, y + h), (x, y + h)))


def path(cr, shape):
    kind, pts = shape
    if kind == "poly":
        cr.move_to(*pts[0])
        for p in pts[1:]:
            cr.line_to(*p)
        cr.close_path()
    elif kind == "ring":
        cx, cy, r = pts
        cr.new_sub_path()
        cr.arc(cx, cy, r, 0, 2 * math.pi)


def outlined(cr, shapes, fill=PAPER, ink=INK, line=LINE):
    # every piece stroked thick first, then every piece filled: the pieces
    # join into one shape with one outline
    cr.set_line_join(cairo.LINE_JOIN_MITER)
    cr.set_miter_limit(10)
    cr.set_source_rgb(*ink)
    cr.set_line_width(line * 2)
    for s in shapes:
        path(cr, s)
        cr.stroke()
    cr.set_source_rgb(*fill)
    for s in shapes:
        path(cr, s)
        cr.fill()


# The path's point sits in from the corner: the outline's sharp corner
# sticks out past it (up and left), and lands exactly on the hotspot (2, 1.5)
ARROW = poly((3.5, 5), (3.5, 19.45), (7.07, 16.1), (9.62, 21.7), (12, 20.7), (9.5, 15.3),
             (14.4, 15.3))


def arrow(cr, f):
    outlined(cr, [ARROW])


def busy_dots(cr, f, x, y, n=5, size=2.6, gap=1.4):
    # the goodbye screen's dots: a cherry square running along a row
    run = list(range(n)) + list(range(n - 2, 0, -1))      # there and back
    lead = run[f % len(run)]
    for i in range(n):
        dx = x + i * (size + gap)
        cr.set_source_rgb(*INK)
        cr.rectangle(dx - 0.8, y - 0.8, size + 1.6, size + 1.6)
        cr.fill()
        on = i == lead
        cr.set_source_rgb(*(CHERRY if on else PAPER))
        cr.rectangle(dx, y, size, size)
        cr.fill()


def progress(cr, f):
    arrow(cr, f)
    busy_dots(cr, f, 13.5, 20, n=3, size=2.2, gap=1.2)


def wait(cr, f):
    busy_dots(cr, f, 2.3, 10.7, n=5, size=2.6, gap=1.3)


def text(cr, f):
    beam = [rect(11, 4, 2, 16), rect(7.5, 3, 9, 2), rect(7.5, 19, 9, 2)]
    outlined(cr, beam, fill=INK, ink=PAPER, line=1)


def hand(cr, f, closed=False):
    # one blocky outline, then the lines between fingers at the same weight
    # the thumb steps down into a narrower wrist, in pixel-sized steps
    # clean straight edges: the palm narrows into the wrist, the thumb is one diagonal
    wrist = [(18.5, 16.5), (17, 18.5), (17, 21.5), (9, 21.5), (9, 20), (3, 14)]
    if closed:
        shape = poly((6.5, 9.5), (9.5, 9.5), (9.5, 8), (15.5, 8), (15.5, 9.5), (18.5, 9.5),
                     *wrist, (3, 12))
        gaps = [(9.5, 8, 12), (12.5, 8, 12), (15.5, 9.5, 12)]
    else:
        shape = poly((7.5, 1.5), (10.5, 1.5), (10.5, 7), (13.5, 7), (13.5, 8.5), (16, 8.5),
                     (16, 10), (18.5, 10), *wrist, (3, 11), (5, 11), (7.5, 13.5))
        gaps = [(10.5, 7, 12), (13.5, 8.5, 12.5), (16, 10, 12.5)]
    outlined(cr, [shape])
    cr.set_source_rgb(*INK)
    for x, top, bottom in gaps:
        cr.rectangle(x - LINE / 2, top, LINE, bottom - top)
        cr.fill()


def double_arrow(cr, f, angle):
    cr.save()
    cr.translate(12, 12)
    cr.rotate(angle)
    cr.translate(-12, -12)
    outlined(cr, [poly((2, 12), (7.5, 6.5), (7.5, 10.4), (16.5, 10.4), (16.5, 6.5), (22, 12),
                       (16.5, 17.5), (16.5, 13.6), (7.5, 13.6), (7.5, 17.5))])
    cr.restore()


def move(cr, f):
    # one arrow (pointing up), turned four ways, on a plus
    parts = [rect(10.7, 4.5, 2.6, 15), rect(4.5, 10.7, 15, 2.6)]
    for k in range(4):
        c, s = math.cos(k * math.pi / 2), math.sin(k * math.pi / 2)
        pts = [(12, 1), (15, 5.5), (9, 5.5)]
        parts.append(poly(*[(12 + (x - 12) * c - (y - 12) * s, 12 + (x - 12) * s + (y - 12) * c)
                            for x, y in pts]))
    outlined(cr, parts)


def crosshair(cr, f):
    outlined(cr, [rect(11, 2, 2, 8), rect(11, 14, 2, 8), rect(2, 11, 8, 2), rect(14, 11, 8, 2)], line=1)


def not_allowed(cr, f):
    # ring and slash: both outlines first, then both filled, so they join
    def ring(width):
        cr.set_line_width(width)
        cr.new_path()
        cr.arc(12, 12, 7.5, 0, 2 * math.pi)
        cr.stroke()

    def slash(grow):
        cr.save()
        cr.translate(12, 12)
        cr.rotate(math.pi / 4)
        cr.rectangle(-7.5 - grow, -1.8 - grow, 15 + grow * 2, 3.6 + grow * 2)
        cr.fill()
        cr.restore()

    cr.set_source_rgb(*INK)
    ring(3.6 + LINE * 2)
    slash(LINE)
    cr.set_source_rgb(*CHERRY)
    ring(3.6)
    slash(0)


def help_(cr, f):
    arrow(cr, f)
    cr.set_source_rgb(*INK)
    cr.rectangle(13, 14, 9.5, 9.5)
    cr.fill()
    cr.set_source_rgb(*PAPER)
    cr.select_font_face("sans-serif", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    cr.set_font_size(8.5)
    cr.move_to(15.4, 21.7)
    cr.show_text("?")


# name: (draw, hotspot on the 24 grid, animated, other names it answers to)
CURSORS = {
    "left_ptr": (arrow, (2, 1.5), False,
                 ["default", "arrow", "top_left_arrow", "left_arrow", "right_ptr", "draft",
                  "context-menu", "copy", "alias", "dnd-none", "dnd-move", "dnd-copy", "dnd-link",
                  "cell", "vertical-text", "zoom-in", "zoom-out", "center_ptr"]),
    "left_ptr_watch": (progress, (2, 1.5), True,
                       ["progress", "half-busy", "08e8e1c95fe2fc01f976f1e063a24ccd",
                        "3ecb610c1bf2410f44200f48c40d3599"]),
    "watch": (wait, (12, 12), True, ["wait"]),
    "xterm": (text, (12, 12), False, ["text", "ibeam"]),
    "hand2": (hand, (9, 1.5), False,
              ["pointer", "hand1", "hand", "pointing_hand", "e29285e634086352946a0e7090d73106",
               "9d800788f1b08800ae810202380a0822"]),
    "grabbing": (lambda cr, f: hand(cr, f, True), (12, 12), False,
                 ["closedhand", "grab", "openhand", "dnd-grab", "fcf21c00b30f7e3f83fe0dfd12e71cff"]),
    "fleur": (move, (12, 12), False, ["move", "all-scroll", "size_all"]),
    "crosshair": (crosshair, (12, 12), False, ["cross", "tcross", "cross_reverse", "diamond_cross"]),
    "sb_h_double_arrow": (lambda cr, f: double_arrow(cr, f, 0), (12, 12), False,
                          ["ew-resize", "col-resize", "h_double_arrow", "size_hor", "split_h",
                           "left_side", "right_side", "e-resize", "w-resize",
                           "14fef782d02440884392942c11205230", "028006030e0e7ebffc7f7070c0600140"]),
    "sb_v_double_arrow": (lambda cr, f: double_arrow(cr, f, math.pi / 2), (12, 12), False,
                          ["ns-resize", "row-resize", "v_double_arrow", "size_ver", "split_v",
                           "top_side", "bottom_side", "n-resize", "s-resize",
                           "2870a09082c103050810ffdffffe0204", "00008160000006810000408080010102"]),
    "fd_double_arrow": (lambda cr, f: double_arrow(cr, f, -math.pi / 4), (12, 12), False,
                        ["nesw-resize", "size_bdiag", "top_right_corner", "bottom_left_corner",
                         "ne-resize", "sw-resize", "fcf1c3c7cd4491d801f1e1c78f100000"]),
    "bd_double_arrow": (lambda cr, f: double_arrow(cr, f, math.pi / 4), (12, 12), False,
                        ["nwse-resize", "size_fdiag", "top_left_corner", "bottom_right_corner",
                         "nw-resize", "se-resize", "c7088f0f3e6c8088236ef8e1e3e70000"]),
    "not-allowed": (not_allowed, (12, 12), False,
                    ["no-drop", "forbidden", "circle", "crossed_circle", "dnd-no-drop",
                     "03b6e0fcb3499374a867c041f52298f0"]),
    "question_arrow": (help_, (2, 1.5), False, ["help", "whats_this", "left_ptr_help",
                                                 "d9ce0ab605698f320427677b458ad60b",
                                                 "5c6cd98b3f3ebcb1f9c7f1c204630408"]),
}


def render(draw, size, frame):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    cr = cairo.Context(s)
    cr.scale(size / 24, size / 24)
    draw(cr, frame)
    s.flush()
    return s


def xcursor(draw, hot, animated):
    # Xcursor format: header, table of contents, then one image chunk per
    # (size, frame), ARGB32 premultiplied, which is what cairo gives
    frames = FRAMES if animated else 1
    chunks = []
    for size in SIZES:
        for f in range(frames):
            s = render(draw, size, f)
            stride = s.get_stride()
            raw = bytes(s.get_data())
            px = b"".join(raw[y * stride:y * stride + size * 4] for y in range(size))
            hx = min(size - 1, int(round(hot[0] * size / 24)))
            hy = min(size - 1, int(round(hot[1] * size / 24)))
            chunks.append((size, struct.pack("<9I", 36, 0xfffd0002, size, 1, size, size, hx, hy,
                                             DELAY if animated else 0) + px))
    head = 16 + 12 * len(chunks)
    out = [struct.pack("<4sIII", b"Xcur", 16, 0x10000, len(chunks))]
    pos = head
    for size, data in chunks:
        out.append(struct.pack("<III", 0xfffd0002, size, pos))
        pos += len(data)
    out.extend(data for _, data in chunks)
    return b"".join(out)


def theme(outdir):
    cur = os.path.join(outdir, "cursors")
    os.makedirs(cur, exist_ok=True)
    for name, (draw, hot, animated, aliases) in CURSORS.items():
        with open(os.path.join(cur, name), "wb") as fh:
            fh.write(xcursor(draw, hot, animated))
        for a in aliases:
            link = os.path.join(cur, a)
            if os.path.lexists(link):
                os.remove(link)
            os.symlink(name, link)
    with open(os.path.join(outdir, "index.theme"), "w") as fh:
        fh.write("[Icon Theme]\nName=Cherrystone\nComment=Flat cursors for Cherrystone\n")


def preview(path):
    big, pad = 96, 28
    names = list(CURSORS)
    cols = 7
    rows = (len(names) + cols - 1) // cols
    W, H = cols * (big + pad) + pad, rows * (big + pad + 18) + pad
    sheet = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    cr = cairo.Context(sheet)
    cr.set_source_rgb(0.93, 0.94, 0.95)
    cr.paint()
    for i, name in enumerate(names):
        draw, hot, animated, _ = CURSORS[name]
        x = pad + (i % cols) * (big + pad)
        y = pad + (i // cols) * (big + pad + 18)
        cr.set_source_rgb(0.84, 0.85, 0.87)
        cr.rectangle(x, y, big, big)
        cr.fill()
        cr.set_source_surface(render(draw, big, 2), x, y)
        cr.paint()
        cr.set_source_rgb(0.3, 0.3, 0.32)
        cr.select_font_face("sans-serif")
        cr.set_font_size(11)
        cr.move_to(x, y + big + 14)
        cr.show_text(name)
    sheet.write_to_png(path)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--preview":
        preview(sys.argv[2])
    elif len(sys.argv) == 2:
        theme(sys.argv[1])
    else:
        sys.exit("usage: cursors.py OUTDIR | --preview FILE")
