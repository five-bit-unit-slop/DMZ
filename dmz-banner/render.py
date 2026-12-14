"""Render an ANSI truecolor MOTD (.ans) to PNG + HTML + plain text."""
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SRC = Path(__file__).with_name("motd.ans")
OUT_PNG = Path(__file__).with_name("motd.png")
OUT_HTML = Path(__file__).with_name("motd.html")
OUT_TXT = Path(__file__).with_name("motd.txt")

CSI = re.compile(r"\x1b\[([0-9;]*)m")
DEFAULT = (224, 224, 224)

def parse(text: str):
    """Return list of lines, each a list of (char, (r,g,b))."""
    lines = [[]]
    color = DEFAULT
    i = 0
    while i < len(text):
        if text[i] == "\x1b":
            m = CSI.match(text, i)
            if m:
                params = [p for p in m.group(1).split(";") if p != ""]
                if not params or params == ["0"]:
                    color = DEFAULT
                elif params[0] == "38" and len(params) >= 5 and params[1] == "2":
                    color = tuple(int(x) for x in params[2:5])
                i = m.end()
                continue
            i += 1
            continue
        ch = text[i]
        if ch == "\n":
            lines.append([])
        elif ch != "\r":
            lines[-1].append((ch, color))
        i += 1
    return lines

def load_font(size: int):
    for name in ("consola.ttf", "cour.ttf", "lucon.ttf"):
        p = Path(r"C:\Windows\Fonts") / name
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()

def render_png(lines):
    rows = len(lines)
    cols = max(len(line) for line in lines) if lines else 0

    font = load_font(30)
    adv = font.getlength("M")
    cell_w, cell_h = adv, adv * 2.05
    pad = int(cell_w * 0.4)

    W = int(cols * cell_w + pad * 2)
    H = int(rows * cell_h + pad * 2)
    img = Image.new("RGB", (W, H), (0, 0, 0))
    draw = ImageDraw.Draw(img)

    for r, line in enumerate(lines):
        for c, (ch, color) in enumerate(line):
            if ch == " ":
                continue
            draw.text((pad + c * cell_w, pad + r * cell_h), ch, font=font, fill=color)

    img.save(OUT_PNG)
    return W, H

def render_html(lines):
    def esc(ch):
        return {"&": "&amp;", "<": "&lt;", ">": "&gt;"}.get(ch, ch)

    out = [
        "<!doctype html><meta charset='utf-8'>",
        "<title>DMZ login banner</title>",
        "<body style='margin:0;background:#000'>",
        "<pre style=\"margin:0;padding:16px;background:#000;color:#e0e0e0;"
        "font:16px/1.15 Consolas,'DejaVu Sans Mono',monospace;display:inline-block\">",
    ]
    for line in lines:
        parts = []
        for ch, (r, g, b) in line:
            parts.append(f"<span style='color:#{r:02x}{g:02x}{b:02x}'>{esc(ch)}</span>")
        out.append("".join(parts))
    out.append("</pre></body>")
    OUT_HTML.write_text("\n".join(out), encoding="utf-8")

def render_txt(lines):
    OUT_TXT.write_text("\n".join("".join(ch for ch, _ in line) for line in lines) + "\n",
                       encoding="utf-8")

def main():
    raw = SRC.read_text(encoding="utf-8", errors="replace")
    lines = parse(raw)
    w, h = render_png(lines)
    render_html(lines)
    render_txt(lines)
    print(f"lines: {len(lines)}  cols: {max(len(l) for l in lines)}")
    print(f"png: {w}x{h}")
    print("wrote:", OUT_PNG.name, OUT_HTML.name, OUT_TXT.name)

if __name__ == "__main__":
    sys.exit(main())
