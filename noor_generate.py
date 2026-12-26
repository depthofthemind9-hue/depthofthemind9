import json, os, sys, time
import requests
from google import genai
from google.genai import types

client = genai.Client(api_key=os.environ['GEMINI_API_KEY'])
MODELS = ['gemini-3.5-flash-lite', 'gemini-3.1-flash-lite', 'gemini-3.5-flash']
VERSES = ['13:28', '94:5', '93:3', '93:5', '2:152', '2:186', '2:153', '39:53', '40:60', '20:46', '14:7', '3:139',
          '3:173', '50:16', '65:3', '64:11', '2:216', '29:69', '11:115', '16:128', '33:3', '25:58', '52:48', '7:56',
          '42:19', '9:51', '2:45', '2:155', '2:156', '2:222', '3:134', '3:159', '3:160', '3:200', '4:28', '4:110',
          '6:54', '7:156', '8:2', '8:46', '10:57', '10:62', '11:3', '11:114', '12:87', '12:90', '13:11', '14:12',
          '15:49', '15:98', '16:97', '17:9', '17:82', '18:10', '18:46', '20:114', '21:87', '21:88', '22:38',
          '23:62', '24:22', '25:70', '27:62', '28:24', '31:17', '33:41', '35:2', '39:10', '40:44', '41:30', '42:25',
          '42:28', '47:7', '50:39', '58:11', '59:18', '61:13', '64:16', '65:2', '67:1', '73:8', '89:27', '93:11',
          '94:8', '103:3', '110:3']
SYSTEM = ('You write short, gentle Arabic reminders for the Islamic channel Noor Al-Qalb. '
          'Modern Standard Arabic. Follow only the meaning given in the tafsir. '
          'Do not quote any Quran text, do not mention any hadith, do not attribute any saying to the Prophet or anyone else, '
          'do not tell stories, do not give religious rulings, do not promise specific worldly results. '
          'Image prompts are in English and show only nature, sky, light, desert, sea or mosque architecture, never people.')


def get_verse(ref):
    url = 'https://api.alquran.cloud/v1/ayah/' + ref + '/editions/quran-uthmani,ar.muyassar,ar.alafasy'
    for attempt in range(4):
        try:
            r = requests.get(url, timeout=60)
            if r.status_code == 200:
                return r.json()['data']
            print('quran api', r.status_code)
        except requests.RequestException as e:
            print('quran api', str(e)[:80])
        time.sleep(15)
    sys.exit('could not get the verse')


def ask(prompt):
    cfg = types.GenerateContentConfig(system_instruction=SYSTEM, temperature=0.8, response_mime_type='application/json')
    for model in MODELS:
        wait = 20
        for attempt in range(4):
            try:
                d = json.loads(client.models.generate_content(model=model, contents=prompt, config=cfg).text)
                if isinstance(d, list):
                    d = d[0]
                if d.get('reflection') and d.get('title') and len(d.get('prompts') or []) >= 3:
                    return d
                print('incomplete reply')
            except Exception as e:
                print(model, str(e)[:120])
                if 'PerDay' in str(e) or 'NOT_FOUND' in str(e):
                    break
                time.sleep(wait)
                wait *= 2
    sys.exit('Gemini failed')


if __name__ == '__main__':
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    used = open('noor_used.txt').read().split() if os.path.exists('noor_used.txt') else []
    ref = min(VERSES, key=used.count)
    text, tafsir, audio = get_verse(ref)
    name = text['surah']['name']
    number = str(text['numberInSurah'])
    d = ask('Verse reference: ' + name + ' ' + number + '\nTafsir: ' + tafsir['text'] + '\n'
            'Return JSON with keys: reflection (Arabic, 45 to 60 words, calming and warm, addressed to the listener), '
            'title (Arabic, under 60 characters), prompts (list of exactly 5 English image descriptions), '
            'hashtags (list of 4 Arabic hashtags)')
    open(out + '/recitation.mp3', 'wb').write(requests.get(audio['audio'], timeout=120).content)
    data = {
        'script': d['reflection'],
        'title': str(d['title']),
        'description': '﴿' + text['text'] + '﴾\n' + name + ' - ' + number + '\n\n' + d['reflection'],
        'hashtags': d.get('hashtags') or ['#shorts'],
        'prompts': [str(p) for p in d['prompts']][:5],
    }
    json.dump(data, open(out + '/reel.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    open('noor_used.txt', 'a').write(ref + '\n')
    print('verse', ref, '|', data['title'])
