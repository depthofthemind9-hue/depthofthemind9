import glob, json, os, sys
from PIL import Image, ImageDraw, ImageFont
import arabic_reshaper
from bidi.algorithm import get_display

W, H = 1280, 720


def find_font():
    names = glob.glob('/usr/share/fonts/**/NotoSansArabic*Bold*.ttf', recursive=True)
    names += glob.glob('/usr/share/fonts/**/NotoSansArabic*.ttf', recursive=True)
    names += glob.glob('/usr/share/fonts/**/*Amiri*Bold*.ttf', recursive=True)
    names += glob.glob('/usr/share/fonts/**/*Arabic*.ttf', recursive=True)
    if not names:
        sys.exit('no Arabic font found')
    return names[0]


def get_font(path, size):
    f = ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.BASIC)
    try:
        f.set_variation_by_name('Bold')
    except Exception:
        pass
    return f


def shape(text):
    return get_display(arabic_reshaper.reshape(text))


def wrap(words, font, draw, maxw):
    lines = []
    cur = ''
    for w in words:
        t = (cur + ' ' + w).strip()
        if cur and draw.textlength(shape(t), font=font) > maxw:
            lines.append(cur)
            cur = w
        else:
            cur = t
    if cur:
        lines.append(cur)
    return lines


def main(folder):
    data = json.load(open(folder + '/episode.json', encoding='utf-8'))
    th = data.get('thumbnail')
    if not isinstance(th, dict):
        th = {}
    text = str(th.get('text') or data.get('title') or data.get('hook') or '').strip()
    words = text.split()[:6]
    img = Image.open(folder + '/images/thumbnail.jpg').convert('RGB')
    scale = max(W / img.width, H / img.height)
    img = img.resize((int(img.width * scale) + 1, int(img.height * scale) + 1))
    left = (img.width - W) // 2
    top = int((img.height - H) * 0.4)
    img = img.crop((left, top, left + W, top + H))
    grad = Image.new('L', (1, H))
    for y in range(H):
        a = 0 if y < H * 0.35 else int(215 * (y - H * 0.35) / (H * 0.65))
        grad.putpixel((0, y), a)
    grad = grad.resize((W, H))
    img.paste(Image.new('RGB', (W, H), (0, 0, 0)), (0, 0), grad)
    draw = ImageDraw.Draw(img)
    path = find_font()
    size = 180
    while True:
        font = get_font(path, size)
        lines = wrap(words, font, draw, W - 140)
        line_h = int(size * 1.35)
        if (len(lines) <= 2 and line_h * len(lines) <= 360) or size <= 50:
            break
        size -= 8
    y = H - line_h * len(lines) - 50
    for ln in lines:
        s = shape(ln)
        w = draw.textlength(s, font=font)
        draw.text(((W - w) / 2, y), s, font=font, fill=(255, 214, 0),
                  stroke_width=max(6, size // 18), stroke_fill=(0, 0, 0))
        y += line_h
    out = folder + '/thumbnail_1280.jpg'
    img.save(out, quality=92)
    print('saved', out, 'font size', size, 'lines', len(lines))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'episode')
