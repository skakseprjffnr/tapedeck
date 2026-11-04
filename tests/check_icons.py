"""Checks the Android app's own icons (Icons.kt): their path data parses the way Android's
PathParser reads it, stays in the 24x24 box, and draws something with the nonzero rule (Compose's
default). python tests/check_icons.py --png writes a preview sheet next to it, to look at."""
import re, sys

import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ICONS_KT = os.path.join(ROOT, "android", "app", "src", "main", "java", "app", "tapedeck", "player", "Icons.kt")
ICONS = dict(re.findall(r'icon\("(\w+)", "([^"]+)"\)', open(ICONS_KT).read()))
ARGS = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2, "A": 7, "Z": 0}
TOKEN = re.compile(r"([MmLlHhVvCcSsQqTtAaZz])|([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)|([\s,]+)|(.)")

def parse(data):
    """Like Android's PathParser: commands with numbers; extra numbers repeat the command."""
    tokens = []
    for cmd, num, space, bad in TOKEN.findall(data):
        if bad:
            raise ValueError(f"unexpected {bad!r}")
        if cmd:
            tokens.append(cmd)
        elif num:
            tokens.append(float(num))
    if not tokens or tokens[0] not in "Mm":
        raise ValueError("must start with M")
    commands, i = [], 0
    while i < len(tokens):
        cmd = tokens[i]; i += 1
        if not isinstance(cmd, str):
            raise ValueError("number without a command")
        n = ARGS[cmd.upper()]
        if n == 0:
            commands.append((cmd, [])); continue
        first = True
        while i < len(tokens) and not isinstance(tokens[i], str):
            group = tokens[i:i + n]
            if len(group) < n or any(isinstance(x, str) for x in group):
                raise ValueError(f"{cmd} needs {n} numbers")
            use = cmd if first else ({"M": "L", "m": "l"}.get(cmd, cmd))
            commands.append((use, group)); i += n; first = False
        if first:
            raise ValueError(f"{cmd} without numbers")
    return commands

def polylines(commands, steps=16):
    """Absolute points per subpath, with curves flattened."""
    paths, pts = [], []
    x = y = sx = sy = 0.0
    last_ctrl = None
    for cmd, a in commands:
        rel = cmd.islower(); C = cmd.upper()
        def P(px, py):
            return (x + px, y + py) if rel else (px, py)
        if C == "M":
            if pts: paths.append(pts)
            x, y = P(*a); sx, sy = x, y; pts = [(x, y)]; last_ctrl = None
        elif C == "L":
            x, y = P(*a); pts.append((x, y)); last_ctrl = None
        elif C == "H":
            x = x + a[0] if rel else a[0]; pts.append((x, y)); last_ctrl = None
        elif C == "V":
            y = y + a[0] if rel else a[0]; pts.append((x, y)); last_ctrl = None
        elif C in "CS":
            if C == "C":
                c1 = P(a[0], a[1]); c2 = P(a[2], a[3]); end = P(a[4], a[5])
            else:
                c1 = (2 * x - last_ctrl[0], 2 * y - last_ctrl[1]) if last_ctrl else (x, y)
                c2 = P(a[0], a[1]); end = P(a[2], a[3])
            x0, y0 = x, y
            for k in range(1, steps + 1):
                t = k / steps
                bx = (1-t)**3*x0 + 3*(1-t)**2*t*c1[0] + 3*(1-t)*t**2*c2[0] + t**3*end[0]
                by = (1-t)**3*y0 + 3*(1-t)**2*t*c1[1] + 3*(1-t)*t**2*c2[1] + t**3*end[1]
                pts.append((bx, by))
            x, y = end; last_ctrl = c2
        elif C == "Z":
            pts.append((sx, sy)); x, y = sx, sy; last_ctrl = None
        else:
            raise ValueError(f"{C} isn't used by these icons")
    if pts: paths.append(pts)
    return paths

def winding(px, py, paths):
    w = 0
    for pts in paths:
        ring = pts if pts[0] == pts[-1] else pts + [pts[0]]
        for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
            if y1 <= py < y2 and (x2 - x1) * (py - y1) - (px - x1) * (y2 - y1) > 0: w += 1
            elif y2 <= py < y1 and (x2 - x1) * (py - y1) - (px - x1) * (y2 - y1) < 0: w -= 1
    return w

size, scale = 24, 6
preview = "--png" in sys.argv
if preview:
    from PIL import Image, ImageDraw
    sheet = Image.new("L", (len(ICONS) * (size * scale + 20) + 20, size * scale + 60), 255)
    draw = ImageDraw.Draw(sheet)
if len(ICONS) < 8:
    print(f"only {len(ICONS)} icons found in Icons.kt"); sys.exit(1)
problems = 0
for n, (name, data) in enumerate(ICONS.items()):
    try:
        commands = parse(data)
        paths = polylines(commands)
    except ValueError as exc:
        print(f"{name}: INVALID ({exc})"); problems += 1; continue
    xs = [p[0] for pts in paths for p in pts]; ys = [p[1] for pts in paths for p in pts]
    inside = min(xs) >= -0.01 and min(ys) >= -0.01 and max(xs) <= 24.01 and max(ys) <= 24.01
    if not inside:
        problems += 1
    ox = 20 + n * (size * scale + 20)
    filled = 0
    for py in range(size * scale):
        for px in range(size * scale):
            if winding((px + 0.5) / scale, (py + 0.5) / scale, paths) != 0:
                filled += 1
                if preview:
                    sheet.putpixel((ox + px, 20 + py), 0)
    if preview:
        draw.rectangle([ox - 1, 19, ox + size * scale, 20 + size * scale], outline=170)
        draw.text((ox, size * scale + 30), name, fill=0)
    if filled * 100 // (size * scale) ** 2 < 5:
        problems += 1
    print(f"{name}: {len(commands)} commands, {len(paths)} shapes, box {min(xs):.1f}..{max(xs):.1f} x {min(ys):.1f}..{max(ys):.1f}"
          f" {'ok' if inside else 'OUTSIDE 24x24'}, {filled * 100 // (size * scale) ** 2}% inked")
if preview:
    sheet.save(os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons.png"))
print("problems:", problems)
sys.exit(1 if problems else 0)
