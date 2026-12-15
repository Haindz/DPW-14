"""Render transkrip perintah + output menjadi PNG bergaya Windows Terminal.

Tampilan: tab bar (judul tab, tombol + / v, kontrol jendela), latar hitam,
prompt + perintah terang, output abu, hard-wrap per kolom seperti terminal asli.

Pakai:
  python evidence_snapshot.py --tab "DPW_CAP_M332460013" \
      --prompt "PS C:\\...\\DPW-14>" \
      --command-file cmd.txt --source hasil.txt --body-file hasil.txt --out x.png
"""
import argparse
import pathlib
import re

from PIL import Image, ImageDraw, ImageFont

BG = (12, 12, 12)
FG = (204, 204, 204)
CMD = (240, 240, 240)
DIM = (140, 140, 140)
TABBAR = (32, 32, 32)
TABACTIVE = (48, 48, 48)
TABTEXT = (225, 225, 225)
CYAN = (97, 214, 214)
GREEN = (22, 198, 12)
RED = (231, 72, 86)
YELLOW = (249, 241, 165)
COMMENT = (106, 153, 85)

TAGS = [
    (re.compile(r"^\[(SUCCESS|PASS|OK)\]"), GREEN),
    (re.compile(r"^\[(FAIL|ERROR)\]"), RED),
    (re.compile(r"^\[(WARN|BLOCKED|INFO)\]"), YELLOW),
    (re.compile(r"^=+$|CAMPUSFLOW UAS"), CYAN),
]


def body_color(raw):
    for pattern, color in TAGS:
        if pattern.search(raw):
            return color
    return FG

MONO = r"C:\Windows\Fonts\consola.ttf"
UI = r"C:\Windows\Fonts\segoeui.ttf"


def chunks(chars, cols):
    return [chars[i:i + cols] for i in range(0, len(chars), cols)] or [[]]


def transcript(prompt, command, body, cols):
    lines = []
    for idx, ln in enumerate(ln for ln in command.splitlines() if ln.strip()):
        prefix = ">> " if idx else prompt + " "
        color = COMMENT if ln.lstrip().startswith("#") else CMD
        chars = [(c, CMD) for c in prefix] + [(c, color) for c in ln]
        lines.extend(chunks(chars, cols))
    if lines:
        lines.append([])
    for raw in body.splitlines():
        text = raw.rstrip().expandtabs(8)
        lines.extend(chunks([(c, body_color(text)) for c in text], cols))
    if lines:
        lines.append([])
        lines.append([(c, FG) for c in f"{prompt} "] + [("\u2588", DIM)])
    return lines


def controls(d, width, top, h, color):
    cy = top + h // 2
    for i, kind in enumerate(("-", "square", "x")):
        cx = width - 40 - (2 - i) * 44
        if kind == "-":
            d.line([cx - 6, cy, cx + 6, cy], fill=color, width=1)
        elif kind == "square":
            d.rectangle([cx - 5, cy - 5, cx + 5, cy + 5], outline=color, width=1)
        else:
            d.line([cx - 5, cy - 5, cx + 5, cy + 5], fill=color, width=1)
            d.line([cx - 5, cy + 5, cx + 5, cy - 5], fill=color, width=1)


def render(prompt, command, body, out, tab="DPW_CAP_M332460013", width=1400, size=16):
    pad, lh, bar = 20, 24, 32
    font = ImageFont.truetype(MONO, size)
    font_ui = ImageFont.truetype(UI, 12)
    cols = max(40, int((width - 2 * pad) / font.getlength("0")))

    lines = transcript(prompt, command, body, cols)
    height = bar + pad + lh * len(lines) + pad
    img = Image.new("RGB", (width, height), BG)
    d = ImageDraw.Draw(img)

    d.rectangle([0, 0, width, bar], fill=TABBAR)
    tw = int(font_ui.getlength(tab)) + 46
    d.rounded_rectangle([0, 0, tw, bar], radius=6, fill=TABACTIVE, corners=(True, True, False, False))
    d.text((14, bar // 2 - 6), ">_", font=font_ui, fill=DIM)
    d.text((36, bar // 2 - 7), tab, font=font_ui, fill=TABTEXT)
    d.text((tw + 12, bar // 2 - 8), "+", font=font_ui, fill=DIM)
    d.text((tw + 32, bar // 2 - 9), "v", font=font_ui, fill=DIM)
    controls(d, width, 0, bar, (200, 200, 200))

    y = bar + pad
    for line in lines:
        if line:
            x = pad
            run, run_color = "", line[0][1]
            for ch, color in line + [("\0", None)]:
                if color != run_color:
                    d.text((x, y), run, font=font, fill=run_color)
                    x += font.getlength(run)
                    run, run_color = "", color
                run += ch
        y += lh

    out = pathlib.Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, "PNG", optimize=True)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--caption", default="")
    ap.add_argument("--tab", default="DPW_CAP_M332460013")
    ap.add_argument("--prompt", default="PS C:\\...\\DATA PROCESSING WORKFLOW\\DPW-14>")
    ap.add_argument("--command", default="")
    ap.add_argument("--command-file", default="")
    ap.add_argument("--source", default="")
    ap.add_argument("--body-file", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    command = pathlib.Path(a.command_file).read_text(encoding="utf-8") if a.command_file else a.command
    body = pathlib.Path(a.body_file).read_text(encoding="utf-8")
    print(render(a.prompt, command, body, a.out, a.tab))
