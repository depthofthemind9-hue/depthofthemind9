import glob, json, os, sys
from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps
import arabic_reshaper
from bidi.algorithm import get_display


def main(folder):
    path = folder + '/episode.json'
    data = json.load(open(path, encoding='utf-8'))
    if not data.get('polished'):
        data['description'] = (str(data.get('title', '')) + '\n\n' + str(data.get('description', ''))
                               + '\n\nاشترك وفعّل الجرس ليصلك كل جديد.')
        data['polished'] = True
        json.dump(data, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    th = data.get('thumbnail') if isinstance(data.get('thumbnail'), dict) else {}
    words = str(th.get('text') or data.get('title') or '').split()[:3]
    img = ImageOps.fit(Image.open(folder + '/images/thumbnail.jpg').convert('RGB'), (1280, 720), Image.LANCZOS)
    img = ImageEnhance.Color(img).enhance(1.25)
    img = ImageEnhance.Contrast(img).enhance(1.15)
    img = ImageEnhance.Sharpness(img).enhance(1.5)
    grad = Image.new('L', (1, 720))
    for y in range(720):
        grad.putpixel((0, y), max(0, int(230 * (y - 270) / 450)))
    img.paste((0, 0, 0), (0, 0), grad.resize((1280, 720)))
    draw = ImageDraw.Draw(img)
    fonts = glob.glob('/usr/share/fonts/**/NotoSansArabic*Bold*.ttf', recursive=True)
    fonts += glob.glob('/usr/share/fonts/**/*Arabic*.ttf', recursive=True)
    lines = [' '.join(words[:-1]), words[-1]] if len(words) > 1 else words
    lines = [get_display(arabic_reshaper.reshape(t)) for t in lines]
    size = 220
    while True:
        font = ImageFont.truetype(fonts[0], size, layout_engine=ImageFont.Layout.BASIC)
        if (all(draw.textlength(t, font=font) <= 1180 for t in lines) and size * 1.3 * len(lines) <= 450) or size <= 60:
            break
        size -= 8
    y = 700 - size * 1.3 * len(lines)
    for i, t in enumerate(lines):
        x = (1280 - draw.textlength(t, font=font)) / 2
        color = (255, 214, 0) if i == len(lines) - 1 else (255, 255, 255)
        draw.text((x + 8, y + 10), t, font=font, fill=(0, 0, 0), stroke_width=14, stroke_fill=(0, 0, 0))
        draw.text((x, y), t, font=font, fill=color, stroke_width=10, stroke_fill=(0, 0, 0))
        y += size * 1.3
    img.save(folder + '/thumbnail_1280.jpg', quality=93)
    print('saved thumbnail', size)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'episode')
