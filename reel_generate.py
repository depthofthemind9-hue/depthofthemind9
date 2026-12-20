import os, json, sys, time
from google import genai
from google.genai import types

client = genai.Client(api_key=os.environ['GEMINI_API_KEY'])
MODELS = ['gemini-3.5-flash-lite', 'gemini-3.1-flash-lite', 'gemini-3.5-flash', 'gemini-3.6-flash']
CUR = {'i': 0}

SYSTEM = """You write daily vertical short videos (reels) for the Arabic YouTube channel 'Depths of the Mind', about psychology, personality types, narcissism, shadow work and the human mind.
Write in Modern Standard Arabic, simple, clear and intimate, second person. Keep image prompts in English.
FACT RULES: Only real psychology concepts and real psychologists (Carl Jung, Freud, Adler, Karen Horney, Kohut, Kristin Neff, etc). Never invent studies, numbers or quotes. No medical diagnosis.
Style: the first sentence is a strong hook that makes people stop scrolling, then one clear idea, then one small insight to take away. No stage directions."""


class QuotaDone(Exception):
    pass


def ask(prompt):
    cfg = types.GenerateContentConfig(system_instruction=SYSTEM, temperature=0.9, response_mime_type='application/json')
    wait = 20
    tries = 0
    while True:
        model = MODELS[CUR['i']]
        try:
            return client.models.generate_content(model=model, contents=prompt, config=cfg).text
        except Exception as e:
            msg = str(e)
            if 'PerDay' in msg or 'per day' in msg or 'NOT_FOUND' in msg:
                print('model skipped:', model)
                CUR['i'] += 1
                if CUR['i'] >= len(MODELS):
                    raise QuotaDone()
                continue
            busy = '503' in msg or 'UNAVAILABLE' in msg or '429' in msg or 'RESOURCE_EXHAUSTED' in msg
            tries += 1
            if not busy or tries >= 8:
                raise
            print('server busy, retry', tries, 'in', wait, 's')
            time.sleep(wait)
            wait = min(wait * 2, 240)


def parse(text):
    t = text.strip()
    if t.startswith('```'):
        t = t.strip('`')
        if t.startswith('json'):
            t = t[4:]
    return json.loads(t)


def text_of(d, *names):
    if isinstance(d, list) and d:
        d = d[0]
    for n in names:
        if isinstance(d, dict) and d.get(n):
            return d[n]
    if isinstance(d, dict):
        for v in d.values():
            if isinstance(v, str) and len(v) > 40:
                return v
    raise ValueError('missing ' + names[0])


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else 'reel'
    os.makedirs(out, exist_ok=True)
    done = open('reel_topics_done.txt', encoding='utf-8').read() if os.path.exists('reel_topics_done.txt') else 'none'
    prompt = ('Create ONE new reel. Topics already used, do not repeat: ' + done[-3000:] + '\n'
              'Return JSON with exactly these keys:\n'
              '- topic: the idea in a few Arabic words\n'
              '- script: the spoken narration, 100 to 120 words, starts with a strong hook\n'
              '- title: Arabic title under 60 characters\n'
              '- description: 2 or 3 Arabic sentences, and at the end: الحلقة الكاملة على القناة\n'
              '- hashtags: list of 4 hashtags, one of them #shorts\n'
              '- prompts: list of exactly 5 detailed English image descriptions that follow the script in order, cinematic dark moody psychology art style, vertical composition, no text in the image')
    data = None
    for _ in range(3):
        try:
            d = parse(ask(prompt))
            if isinstance(d, list) and d:
                d = d[0]
            data = {
                'topic': str(text_of(d, 'topic', 'title')),
                'script': str(text_of(d, 'script', 'narration')),
                'title': str(text_of(d, 'title', 'topic'))[:95],
                'description': str(d.get('description', '')),
                'hashtags': d.get('hashtags') or ['#shorts'],
                'prompts': [str(p) for p in (d.get('prompts') or [])][:5],
            }
            if len(data['prompts']) < 3:
                raise ValueError('too few prompts')
            break
        except QuotaDone:
            print('All daily quotas are finished. Run again later.')
            sys.exit(1)
        except (ValueError, KeyError, TypeError):
            print('bad reply, asking again')
    if not data:
        sys.exit(1)
    json.dump(data, open(out + '/reel.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    open('reel_topics_done.txt', 'a', encoding='utf-8').write(data['topic'] + '\n')
    print('Topic:', data['topic'], '|', len(data['script'].split()), 'words')
