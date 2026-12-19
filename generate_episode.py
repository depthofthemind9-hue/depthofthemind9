import os, json, sys, time
from google import genai
from google.genai import types

client = genai.Client(api_key=os.environ['GEMINI_API_KEY'])

MODELS = ['gemini-3.5-flash-lite', 'gemini-3.1-flash-lite', 'gemini-3.5-flash', 'gemini-3.6-flash']
CUR = {'i': 0}

CHANNEL = 'Depths of the Mind'
LANGUAGE = 'Arabic'

SYSTEM = f"""You are the head writer of the YouTube channel '{CHANNEL}', a deep-dive psychology channel about personality types, narcissism, shadow work and the human mind.
Write in {LANGUAGE}. Style: cinematic storytelling, strong emotional hook, second person, calm and intimate narrator voice.
FACT RULES: Only cite real psychologists and real concepts (Carl Jung, Freud, Alfred Adler, Karen Horney, Heinz Kohut, Otto Kernberg, Kristin Neff, etc). Never invent studies, statistics or quotes. If unsure, describe the idea in your own words instead of quoting. Do not give medical diagnosis. Add a short gentle disclaimer near the end.
No stage directions inside the narration. Narration only, plain paragraphs. Write all narration, titles, description, tags and hashtags in Modern Standard Arabic, simple and clear. Keep image prompts in English."""


class QuotaDone(Exception):
    pass


def ask(prompt, as_json=False):
    cfg = types.GenerateContentConfig(
        system_instruction=SYSTEM,
        temperature=0.9,
        response_mime_type='application/json' if as_json else 'text/plain',
    )
    wait = 20
    tries = 0
    while True:
        model = MODELS[CUR['i']]
        try:
            r = client.models.generate_content(model=model, contents=prompt, config=cfg)
            return r.text
        except Exception as e:
            msg = str(e)
            gone = 'PerDay' in msg or 'per day' in msg or 'NOT_FOUND' in msg
            if gone:
                print('model skipped:', model)
                CUR['i'] += 1
                if CUR['i'] >= len(MODELS):
                    raise QuotaDone()
                continue
            busy = '503' in msg or 'UNAVAILABLE' in msg or '429' in msg or 'RESOURCE_EXHAUSTED' in msg
            tries += 1
            if not busy or tries >= 8:
                raise
            print(f'server busy, retry {tries} in {wait}s')
            time.sleep(wait)
            wait = min(wait * 2, 240)


def parse_json(text):
    t = text.strip()
    if t.startswith('```'):
        t = t.strip('`')
        if t.startswith('json'):
            t = t[4:]
    return json.loads(t)


def first_of(data, kind):
    if isinstance(data, kind):
        return data
    if isinstance(data, list):
        return data[0]
    if not isinstance(data, dict):
        raise ValueError('unexpected reply type')
    for v in data.values():
        if isinstance(v, kind):
            return v
    raise ValueError('reply has no ' + kind.__name__)


def ask_json(prompt, kind=None):
    last = None
    for _ in range(3):
        try:
            data = parse_json(ask(prompt, True))
            if kind is None:
                return data
            return first_of(data, kind)
        except ValueError as e:
            last = e
            print('bad reply, asking again')
    raise last


def pick_topic(done):
    p = 'Suggest ONE fresh episode topic for the channel, written in Arabic. Already done: ' + done + '. Return JSON: {"topic": "..."}'
    return ask_json(p, str)


def write_outline(topic):
    p = ('Topic: ' + topic + '\n'
         'Create an outline for a 25 minute video as 8 parts. '
         'Return JSON: {"parts": [{"title": "...", "summary": "..."}]}\n'
         'Part 1 must be a powerful hook and a story. Last part must be a hopeful conclusion.')
    return ask_json(p, list)


def write_part(topic, parts, chunks, i):
    part = parts[i]
    if not isinstance(part, dict):
        part = {'title': str(part), 'summary': ''}
    so_far = '\n'.join(chunks)[-1500:]
    p = ('Topic: ' + topic + '\n'
         'Full outline: ' + json.dumps(parts, ensure_ascii=False) + '\n'
         'Script written so far (last 1500 characters): ' + so_far + '\n'
         'Now write ONLY part ' + str(i + 1) + ': ' + str(part.get('title', '')) + ' - ' + str(part.get('summary', '')) + '\n'
         'Length: 550 to 650 words of narration. Continue smoothly, no repeated intro.')
    return ask(p).strip()


def write_package(topic, chunks):
    full = '\n\n'.join(chunks)
    p = ('Topic: ' + topic + '\n'
         'The script has ' + str(len(chunks)) + ' parts. Here it is:\n' + full[:60000] + '\n\n'
         'Return JSON with exactly these keys:\n'
         '- title: clickable but honest YouTube title under 70 characters\n'
         '- hook: first 2 sentences of the video\n'
         '- scenes: a list with one item per script part, each {"part": number, "prompts": ["...", "...", "..."]}. Each prompt is a detailed still image description in English that matches what the narration of that part says, cinematic, dark moody psychology art style, no text in the image.\n'
         '- description: full YouTube description 250+ words, with keywords woven in naturally\n'
         '- tags: list of 15 keywords\n'
         '- hashtags: list of 3 to 5 hashtags\n'
         '- thumbnail: {"text": "2 to 4 words", "image_prompt": "detailed thumbnail image description in English"}')
    return ask_json(p)


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else 'episode'
    os.makedirs(out, exist_ok=True)
    spath = out + '/state.json'
    st = {}
    if os.path.exists(spath):
        st = json.load(open(spath, encoding='utf-8'))

    def save():
        json.dump(st, open(spath, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)

    try:
        if 'topic' not in st:
            done = 'none'
            if os.path.exists('topics_done.txt'):
                done = open('topics_done.txt', encoding='utf-8').read()
            st['topic'] = pick_topic(done)
            save()
        print('Topic:', st['topic'])
        if 'parts' not in st:
            st['parts'] = write_outline(st['topic'])
            save()
        st.setdefault('chunks', [])
        while len(st['chunks']) < len(st['parts']):
            i = len(st['chunks'])
            text = write_part(st['topic'], st['parts'], st['chunks'], i)
            st['chunks'].append(text)
            save()
            print('part', i + 1, 'done,', len(text.split()), 'words, model', MODELS[CUR['i']])
        if 'package' not in st:
            st['package'] = write_package(st['topic'], st['chunks'])
            save()
    except QuotaDone:
        print('All daily quotas are finished. Run again after midnight Pacific time.')
        sys.exit(1)

    package = dict(st['package'])
    package['topic'] = st['topic']
    package['script_parts'] = st['chunks']
    json.dump(package, open(out + '/episode.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    open(out + '/script.txt', 'w', encoding='utf-8').write('\n\n'.join(st['chunks']))
    open('topics_done.txt', 'a', encoding='utf-8').write(st['topic'] + '\n')
    print('Saved to', out)
