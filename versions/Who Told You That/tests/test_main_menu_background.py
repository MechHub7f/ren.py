"""Regression test: the main menu must draw its background full-screen.

Rule guarded: ``screens.rpy`` draws ``add gui.main_menu_background`` inside
``screen main_menu`` on a 1280x720 screen.  ``add`` draws a displayable at its
native size in the top-left corner; it does not scale.  So whatever
``gui.main_menu_background`` holds must already be screen-sized, or the image is
cropped and part of it never appears.  On this tree ``script.rpy`` (init 1)
assigns the raw ``GameCover.png`` (1920x1080) to ``gui.main_menu_background``,
so the rightmost 640 px and bottom 360 px of the cover are invisible on every
main-menu frame.

The test reads the game's real values - the virtual size from ``gui.init()``,
the ``init 1 python:`` block in script.rpy, gui.rpy's default, the main_menu
screen line, and PNG/JPEG headers - and computes the size at which the assigned
displayable would be drawn.  A fix is accepted when the art is explicitly
fitted or scaled to the screen: ``Transform(fit=..., xysize=..., size=...,
zoom=...)``, ``im.FactorScale``/``im.Scale``/``im.Crop``, an ``image``
definition holding one of those, or an ``at`` ATL transform that sets ``fit``,
``xysize``/``size`` or ``zoom``.  A raw path that is not the screen size is
rejected, and so is dropping the cover art for the stock placeholder while a
gamecover file exists.  If the fix moves into screens.rpy, the wrapper on the
``add`` line is read too.

Run: python3 -m unittest discover -s "versions/Who Told You That/tests" -v
"""

import os
import re
import struct
import unittest
from pathlib import Path
from types import SimpleNamespace

PROJECT = Path(__file__).resolve().parent.parent
GAME = PROJECT / "game"
SCRIPT = GAME / "script.rpy"
GUI = GAME / "gui.rpy"
SCREENS = GAME / "screens.rpy"

VIDEO_EXTS = (".webm", ".mp4", ".mov", ".mkv")


class _ScreenSized:
    """A displayable that always fills the screen (e.g. Solid())."""


class _Drawn:
    """Stub for Transform/im.* that records how the child would be drawn."""

    def __init__(self, child, **props):
        self.child = child
        self.props = props


class _ImModule:
    """Stub for renpy.display.im used by gui assignments."""

    @staticmethod
    def FactorScale(child, factor, **kw):
        return _Drawn(child, zoom=factor)

    @staticmethod
    def Scale(child, width, height=None, **kw):
        size = (width, height) if height is not None else (width, width)
        return _Drawn(child, xysize=size)

    @staticmethod
    def Crop(child, rect, **kw):
        return _Drawn(child, crop=rect)


def _art_key(path):
    stem = path.name.rsplit(".", 1)[0]
    return "".join(ch for ch in stem.lower() if ch.isalnum())


def _art_index():
    """Map art stem key -> file, mirroring script.rpy's _stem_key matching."""
    index = {}
    images = GAME / "images"
    if not images.is_dir():
        return index
    for dirpath, dirnames, filenames in os.walk(images):
        dirnames.sort()
        for name in sorted(filenames):
            # Dot-prefixed files are macOS metadata, not art; script.rpy skips them.
            if name.startswith("."):
                continue
            path = Path(dirpath) / name
            index.setdefault(_art_key(path), []).append(path)
    return index


def _image_header_size(path):
    data = path.read_bytes()
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", data[16:24])
    if data[:2] == b"\xff\xd8":
        i = 2
        while i + 9 <= len(data):
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
                i += 2
                continue
            seg = struct.unpack(">H", data[i + 2:i + 4])[0]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
                          0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                height, width = struct.unpack(">HH", data[i + 5:i + 9])
                return width, height
            i += 2 + seg
    raise AssertionError("cannot read image size from %s (PNG or JPEG expected)" % path)


def _screen_size(gui_text):
    match = re.search(r"gui\.init\(\s*(\d+)\s*,\s*(\d+)\s*\)", gui_text)
    if not match:
        raise AssertionError("gui.rpy: no gui.init(width, height) found")
    return int(match.group(1)), int(match.group(2))


def _indented_block(text, header):
    """Lines indented under the first line matching `header`."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if not re.match(header, line):
            continue
        base = len(line) - len(line.lstrip())
        block = []
        for nxt in lines[i + 1:]:
            if not nxt.strip():
                block.append("")
                continue
            if len(nxt) - len(nxt.lstrip()) <= base:
                break
            block.append(nxt)
        return block
    return []


def _strip_comment(rhs):
    return re.sub(r"\s+#.*$", "", rhs).strip()


def _atl_props(script_text, name):
    """Properties from a `transform <name>:` ATL block that change the size."""
    block = _indented_block(script_text, r"^transform\s+" + re.escape(name) + r"\s*:\s*$")
    props = {}
    for line in block:
        text = line.strip()
        fit = re.match(r'fit\s+["\']?([\w-]+)["\']?', text)
        if fit:
            props["fit"] = fit.group(1)
            continue
        size = re.match(r"(?:xysize|size)\s*\(?\s*(\d+)\s*[, ]\s*(\d+)\s*\)?", text)
        if size:
            props["xysize"] = (int(size.group(1)), int(size.group(2)))
            continue
        zoom = re.match(r"zoom\s+([\d.]+)", text)
        if zoom:
            props["zoom"] = float(zoom.group(1))
    return props


def _make_env(art, script_text):
    def at(child, *transforms):
        props = {}
        for transform in transforms:
            if isinstance(transform, _Drawn):
                props.update(transform.props)
            elif isinstance(transform, str):
                props.update(_atl_props(script_text, transform))
            elif isinstance(transform, (list, tuple)):
                for item in transform:
                    if isinstance(item, _Drawn):
                        props.update(item.props)
                    elif isinstance(item, str):
                        props.update(_atl_props(script_text, item))
                    else:
                        raise AssertionError("unsupported At() transform %r" % (item,))
            else:
                raise AssertionError("unsupported At() transform %r" % (transform,))
        return _Drawn(child, **props)

    def find_art(key):
        matches = art.get(key)
        return str(matches[0]) if matches else None

    return {
        "_cover_art": find_art("gamecover"),
        "_cafe_art": find_art("cafe"),
        "_train_art": find_art("trainanim"),
        "_train_still": find_art("trainstill"),
        "_find_art": find_art,
        "_is_video": lambda path: bool(path) and path.lower().endswith(VIDEO_EXTS),
        "Transform": lambda child, **kw: _Drawn(child, **kw),
        "At": at,
        "Solid": lambda *a, **kw: _ScreenSized(),
        "Image": lambda child: _Drawn(child),
        "Fixed": lambda *children, **kw: _Drawn(children[0] if children else None, **kw),
        "Frame": lambda child, *a, **kw: _Drawn(child),
        "Movie": lambda **kw: _Drawn(kw.get("image")),
        "im": _ImModule,
    }


def _fit_size(fit, native, screen):
    nw, nh = native
    sw, sh = screen
    if nw <= 0 or nh <= 0:
        raise AssertionError("art has a zero dimension: %r" % (native,))
    scale_x, scale_y = sw / nw, sh / nh
    if fit == "fill":
        return float(sw), float(sh)
    if fit == "cover":
        scale = max(scale_x, scale_y)
    elif fit == "contain":
        scale = min(scale_x, scale_y)
    elif fit == "scale-down":
        scale = min(scale_x, scale_y, 1.0)
    elif fit == "scale-up":
        scale = max(scale_x, scale_y, 1.0)
    else:
        raise AssertionError("unknown fit value %r" % (fit,))
    return nw * scale, nh * scale


def _drawn_size(obj, ctx, depth=0):
    if depth > 8:
        raise AssertionError("displayable chain too deep: %r" % (obj,))
    screen = ctx["screen"]
    if isinstance(obj, _ScreenSized):
        return float(screen[0]), float(screen[1])
    if isinstance(obj, _Drawn):
        width, height = _drawn_size(obj.child, ctx, depth + 1)
        props = obj.props
        if props.get("fit"):
            width, height = _fit_size(props["fit"], (width, height), screen)
        size = props.get("xysize") or props.get("size")
        if size:
            width, height = float(size[0]), float(size[1])
        if props.get("zoom"):
            width, height = width * float(props["zoom"]), height * float(props["zoom"])
        if props.get("crop"):
            rect = props["crop"]
            width, height = float(rect[2]), float(rect[3])
        return width, height
    if isinstance(obj, (tuple, list)) and len(obj) == 2 and all(
            isinstance(n, (int, float)) for n in obj):
        return float(obj[0]), float(obj[1])
    if isinstance(obj, str):
        path = Path(obj)
        if not path.is_absolute():
            path = GAME / path
        if path.is_file():
            width, height = _image_header_size(path)
            return float(width), float(height)
        expr = ctx["image_defs"].get(obj)
        if expr is not None:
            value = eval(expr, {"__builtins__": {}}, ctx["env"])
            return _drawn_size(value, ctx, depth + 1)
        raise AssertionError(
            "%r is not a file under the game and not an `image` definition" % (obj,))
    raise AssertionError("cannot size %r" % (obj,))


def _leaf_file(obj, ctx, depth=0):
    """The image file a displayable chain ultimately draws, or None."""
    if depth > 8:
        raise AssertionError("displayable chain too deep: %r" % (obj,))
    if isinstance(obj, _Drawn):
        return _leaf_file(obj.child, ctx, depth + 1)
    if isinstance(obj, str):
        path = Path(obj)
        if not path.is_absolute():
            path = GAME / path
        if path.is_file():
            return path.resolve()
        expr = ctx["image_defs"].get(obj)
        if expr is not None:
            value = eval(expr, {"__builtins__": {}}, ctx["env"])
            return _leaf_file(value, ctx, depth + 1)
    return None


def _image_defs(script_text):
    defs = {}
    for match in re.finditer(r"^image\s+(.+?)\s*=\s*(.+?)\s*$", script_text, re.M):
        defs[match.group(1)] = _strip_comment(match.group(2))
    return defs


def _main_menu_add_expr(screens_text):
    """The displayable expression the main_menu screen draws as background."""
    block = _indented_block(screens_text, r"^screen\s+main_menu\s*\(\s*\)\s*:\s*$")
    if not block:
        raise AssertionError("screens.rpy: no `screen main_menu():` found")
    for line in block:
        if "gui.main_menu_background" not in line:
            continue
        match = re.search(r"\badd\s+(.+)$", line)
        if not match:
            continue
        expr, _, at_part = match.group(1).partition(" at ")
        at_names = [n.strip() for n in at_part.split(",") if n.strip()] if at_part else []
        return expr.strip(), at_names
    raise AssertionError(
        "screens.rpy main_menu no longer draws gui.main_menu_background")


class MainMenuBackgroundTest(unittest.TestCase):
    maxDiff = None

    def test_main_menu_background_fills_the_screen(self):
        script_text = SCRIPT.read_text(encoding="utf-8")
        gui_text = GUI.read_text(encoding="utf-8")
        screens_text = SCREENS.read_text(encoding="utf-8")

        screen = _screen_size(gui_text)
        # Precondition: the documented project resolution.  The defect was
        # measured here; a different size means the expectation changed.
        self.assertEqual(screen, (1280, 720),
                         "project resolution is %dx%d, not the 1280x720 this test documents"
                         % screen)

        index = _art_index()
        env = _make_env(index, script_text)
        image_defs = _image_defs(script_text)
        ctx = {"screen": screen, "image_defs": image_defs, "env": env}

        # Whatever ends up in gui.main_menu_background: the init 1 block in
        # script.rpy when it is present, gui.rpy's default otherwise.
        block = _indented_block(script_text, r"^init\s+1\s+python\s*:\s*$")
        rhs_list = [m.group(1).strip() for m in re.finditer(
            r"^\s*gui\.main_menu_background\s*=\s*(.+?)\s*$", "\n".join(block), re.M)]
        rhs_labels = []
        if rhs_list and index.get("gamecover"):
            for rhs in rhs_list:
                rhs_labels.append(_strip_comment(rhs))
        else:
            default = re.search(r"^define\s+gui\.main_menu_background\s*=\s*(.+?)\s*$",
                                gui_text, re.M)
            if not default:
                self.fail("gui.rpy has no gui.main_menu_background default and "
                          "script.rpy does not assign it")
            rhs_list = [_strip_comment(default.group(1))]
            rhs_labels = rhs_list

        self.assertTrue(rhs_list, "no main-menu background assignment found at all")
        values = [eval(rhs, {"__builtins__": {}}, env) for rhs in rhs_labels]

        screen_expr, at_names = _main_menu_add_expr(screens_text)

        # Controls from the same machinery.  A raw oversized displayable must be
        # rejected and the same one fitted with cover must be accepted, so this
        # test cannot pass by rejecting everything or by scaling nothing.
        oversized = _Drawn((1920, 1080))
        self.assertNotEqual(
            _drawn_size(oversized, ctx),
            (float(screen[0]), float(screen[1])),
            "control failed: a raw 1920x1080 displayable was measured as screen-sized")
        self.assertEqual(
            _drawn_size(_Drawn((1920, 1080), fit="cover"), ctx),
            (float(screen[0]), float(screen[1])),
            "control failed: Transform(fit='cover') on 1920x1080 was not screen-sized")

        for value, label in zip(values, rhs_labels):
            screen_env = dict(env)
            screen_env["gui"] = SimpleNamespace(main_menu_background=value)
            drawn = eval(screen_expr, {"__builtins__": {}}, screen_env)
            if at_names:
                props = {}
                for name in at_names:
                    props.update(_atl_props(script_text, name))
                drawn = _Drawn(drawn, **props)
            width, height = _drawn_size(drawn, ctx)
            self.assertTrue(
                abs(width - screen[0]) <= 2 and abs(height - screen[1]) <= 2,
                "main-menu background %r would be drawn at %gx%g on a %dx%d screen. "
                "`add` in screens.rpy does not scale, so the art is cropped instead "
                "of fitted to the screen." % (label, width, height, screen[0], screen[1]))

            # Control for the other way to dodge the rule: dropping the cover art
            # leaves a full-screen placeholder, which is still not the requested
            # background.  When a cover file exists the menu must still draw it.
            cover_files = index.get("gamecover") or []
            if cover_files:
                self.assertIn(
                    _leaf_file(drawn, ctx),
                    {path.resolve() for path in cover_files},
                    "main menu no longer draws the cover art %r; fit it to the "
                    "screen instead of dropping it" % (cover_files[0].name,))


if __name__ == "__main__":
    unittest.main()
