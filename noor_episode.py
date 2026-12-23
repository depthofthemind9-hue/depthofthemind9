import asyncio, json, os, subprocess, sys, time
from datetime import date
import requests

MODELS = ['gemini-3.5-flash-lite', 'gemini-3.1-flash-lite', 'gemini-3.5-flash']
API = 'https://api.alquran.cloud/v1/surah'
CACHE = {}


def S(n, *ranges):
    return [(n, a, b) for a, b in ranges]


STORIES = [
    ('قصة يوسف عليه السلام', S(12, (4, 10), (11, 20), (21, 34), (35, 42), (43, 53), (54, 68), (69, 87), (88, 101))),
    ('قصة موسى عليه السلام', S(28, (3, 9), (10, 14), (15, 21), (22, 28), (29, 35), (36, 43))),
    ('قصة سليمان عليه السلام وملكة سبأ', S(27, (15, 19), (20, 28), (29, 37), (38, 44))),
    ('قصة أصحاب الكهف', S(18, (9, 12), (13, 16), (17, 20), (21, 26))),
    ('قصة موسى والخضر', S(18, (60, 65), (66, 73), (74, 78), (79, 82))),
    ('قصة نوح عليه السلام', S(71, (1, 4), (5, 12), (13, 20), (21, 28))),
    ('قصة مريم عليها السلام', S(19, (16, 21), (22, 26), (27, 33), (34, 36))),
    ('قصة إبراهيم عليه السلام والأصنام', S(21, (51, 56), (57, 63), (64, 70))),
    ('قصة ذي القرنين', S(18, (83, 88), (89, 93), (94, 98))),
    ('قصة آدم عليه السلام', S(2, (30, 33), (34, 39)) + S(7, (11, 18), (19, 25))),
    ('من السيرة: الهجرة وغزوة بدر', S(8, (30, 30)) + S(9, (40, 40)) + S(8, (5, 14), (15, 19), (41, 48)) + S(3, (123, 127))),
    ('قصة هود وصالح عليهما السلام', S(11, (50, 60), (61, 68))),
    ('من السيرة: غزوة أحد', S(3, (121, 129), (139, 148), (149, 158), (159, 168), (169, 175))),
    ('قصة لوط وشعيب عليهما السلام', S(11, (69, 76), (77, 83), (84, 95))),
    ('من السيرة: غزوة الأحزاب', S(33, (9, 15), (16, 20), (21, 27))),
    ('قصة داود وأيوب عليهما السلام', S(38, (17, 26), (41, 44))),
    ('من السيرة: صلح الحديبية', S(48, (1, 10), (11, 17), (18, 26), (27, 29))),
    ('قصة طالوت وجالوت', S(2, (246, 248), (249, 252))),
    ('من السيرة: حنين وتبوك', S(9, (25, 27), (38, 42), (117, 118))),
    ('قصة زكريا ويحيى وعيسى عليهم السلام', S(19, (2, 15)) + S(3, (42, 51), (52, 59))),
    ('من السيرة: الإسراء والمعراج', S(17, (1, 1)) + S(53, (1, 12), (13, 18))),
    ('قصة قارون وصاحب الجنتين', S(28, (76, 83)) + S(18, (32, 44))),
    ('مؤمن آل فرعون', S(40, (28, 35), (36, 45))),
    ('قصة يونس وأصحاب الجنة', S(37, (139, 148)) + S(68, (17, 33))),
]
SYSTEM = ('You narrate Quran stories and lessons in Modern Standard Arabic for the Islamic channel Noor Al-Qalb. '
          'Use ONLY what the given tafsir says. Never add names, numbers, dialogue, places or events that are not in it. '
          'No hadith, no Israelite narrations, no religious rulings of your own. Do not quote Quran text. '
          'Calm narration, plain paragraphs, no headings. Image prompts are in English and never show people.')
STYLE = ('Serene cinematic landscape, golden light, desert, sea, sky or ancient architecture, '
         'empty scene, no people, no faces, no figures, no silhouettes, no text. ')


def get_json(url):
    for attempt in range(5):
        try:
            r = requests.get(url, timeout=90)
            if r.status_code == 200:
                return r.json()['data']
            print('quran api', r.status_code)
        except requests.RequestException as e:
            print('quran api', str(e)[:80])
        time.sleep(20)
    sys.exit('could not reach the quran api')


def get_surah(n):
    if n not in CACHE:
        data = get_json(API + '/' + str(n) + '/editions/quran-uthmani,ar.muyassar,ar.alafasy')
        CACHE[n] = [e['ayahs'] for e in data]
    return CACHE[n]


def pick(index):
    if index < len(STORIES):
        return STORIES[index]
    units, cur, count, names = [], [], 0, {}
    for s in get_json(API):
        n, total = s['number'], s['numberOfAyahs']
        names[n] = s['name']
        a = 1
        while a <= total:
            b = min(total, a + 9)
            if total - b < 4:
                b = total
            cur.append((n, a, b))
            count += b - a + 1
            a = b + 1
            if count >= 40 or len(cur) == 8:
                units.append(cur)
                cur, count = [], 0
    if cur:
        units.append(cur)
    parts = units[(index - len(STORIES)) % len(units)]
    first, last = names[parts[0][0]], names[parts[-1][0]]
    name = 'دروس وعبر من ' + first + ('' if first == last else ' إلى ' + last)
    return name, parts


def ask(client, prompt, as_json=False):
    from google.genai import types
    cfg = types.GenerateContentConfig(system_instruction=SYSTEM, temperature=0.5,
                                      response_mime_type='application/json' if as_json else 'text/plain')
    for model in MODELS:
        wait = 20
        for attempt in range(5):
            try:
                text = client.models.generate_content(model=model, contents=prompt, config=cfg).text
                return json.loads(text) if as_json else text.strip()
            except Exception as e:
                print(model, str(e)[:120])
                if 'PerDay' in str(e) or 'NOT_FOUND' in str(e):
                    break
                time.sleep(wait)
                wait = min(wait * 2, 240)
    sys.exit('Gemini failed')


def load(path):
    return json.load(open(path, encoding='utf-8')) if os.path.exists(path) else {}


def dump(obj, path):
    json.dump(obj, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)


def write(folder):
    if os.path.exists(folder + '/episode.json'):
        print('script already written')
        return
    from google import genai
    client = genai.Client(api_key=os.environ['GEMINI_API_KEY'])
    st = load(folder + '/state.json')
    if 'units' not in st:
        index = max(0, (date.today() - date(2026, 12, 18)).days // 7)
        st = {'name': None, 'units': None, 'chunks': []}
        st['name'], st['units'] = pick(index)
        dump(st, folder + '/state.json')
    name, units, chunks = st['name'], st['units'], st['chunks']
    print('episode:', name)
    while len(chunks) < len(units):
        i = len(chunks)
        n, a, b = units[i]
        src = ' '.join(x['text'] for x in get_surah(n)[1][a - 1:b])
        words = min(450, max(150, int(len(src.split()) * 1.3)))
        start = 'Open with a warm hook and greeting.' if i == 0 else 'Continue, no greeting.'
        end = ' Close with lessons drawn from the tafsir only.' if i == len(units) - 1 else ''
        draft = ask(client, 'Episode: ' + name + ', part ' + str(i + 1) + ' of ' + str(len(units)) + '. ' + start + end
                    + ' About ' + str(words) + ' words.\nTafsir:\n' + src)
        checked = ask(client, 'Tafsir:\n' + src + '\n\nNarration:\n' + draft + '\n\nRemove or correct every statement '
                      'that the tafsir does not support. Return only the corrected Arabic narration.')
        chunks.append(checked)
        dump(st, folder + '/state.json')
        print('part', i + 1, 'done,', len(checked.split()), 'words')
    p = ask(client, 'Episode: ' + name + '. Parts:\n' + '\n\n'.join(str(i + 1) + ') ' + c[:700] for i, c in enumerate(chunks))
            + '\n\nReturn JSON with keys: title (Arabic, under 70 characters), description (Arabic, 100 words), '
            'tags (12 Arabic keywords), hashtags (4), thumbnail (object: text = 2 to 4 Arabic words, image_prompt), '
            'scenes (list, one per part: {part: number, prompts: [3 image prompts]})', True)
    refs = '، '.join('سورة رقم ' + str(n) + ' (' + str(a) + ' - ' + str(b) + ')' for n, a, b in units)
    p['script_parts'] = chunks
    p['topic'] = name
    p['description'] = (str(p.get('description', '')) + '\n\nالآيات: ' + refs
                        + '\nالمصدر: التفسير الميسر. التلاوة: مشاري العفاسي.\nالسرد معد بمساعدة الذكاء الاصطناعي.')
    dump(p, folder + '/episode.json')
    open(folder + '/script.txt', 'w', encoding='utf-8').write('\n\n'.join(chunks))


def voice(folder):
    import make_voice as mv
    units = load(folder + '/state.json')['units']
    parts = load(folder + '/episode.json')['script_parts']
    os.makedirs(folder + '/audio', exist_ok=True)
    os.makedirs(folder + '/raw', exist_ok=True)
    files = []
    for i, (text, (s, a, b)) in enumerate(zip(parts, units), 1):
        tag = str(i).zfill(2)
        sources = []
        for n in range(a, min(b, a + 2) + 1):
            path = folder + '/raw/r' + tag + '_' + str(n) + '.mp3'
            if not (os.path.exists(path) and os.path.getsize(path) > 1000):
                r = requests.get(get_surah(s)[2][n - 1]['audio'], timeout=120)
                r.raise_for_status()
                open(path, 'wb').write(r.content)
            sources.append(path)
        for j, chunk in enumerate(mv.split_text(text), 1):
            path = folder + '/raw/t' + tag + '_' + str(j).zfill(3) + '.mp3'
            if not (os.path.exists(path) and os.path.getsize(path) > 1000):
                asyncio.run(mv.speak(chunk, path))
                time.sleep(3)
            sources.append(path)
        for k, src in enumerate(sources):
            out = folder + '/audio/p' + tag + '_' + str(k).zfill(3) + '.mp3'
            subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', src, '-ar', '44100', '-ac', '1', '-b:a', '128k', out], check=True)
            files.append(out)
        print('voice part', i, 'done', flush=True)
    with open(folder + '/list.txt', 'w') as f:
        for p in files:
            f.write('file ' + chr(39) + os.path.abspath(p) + chr(39) + '\n')
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', folder + '/list.txt',
                    '-c', 'copy', folder + '/voice.mp3'], check=True)


def images(folder):
    import make_images as mi
    mi.STYLE = STYLE
    mi.main(folder)


if __name__ == '__main__':
    step = sys.argv[1]
    os.makedirs('noor_episode', exist_ok=True)
    {'write': write, 'voice': voice, 'images': images}[step]('noor_episode')
