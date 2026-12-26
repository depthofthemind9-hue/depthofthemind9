import base64, json, os, sys, time
import requests

ACCOUNT = os.environ['CLOUDFLARE_ACCOUNT_ID']
TOKEN = os.environ['CLOUDFLARE_API_TOKEN']
BASE = 'https://api.cloudflare.com/client/v4/accounts/' + ACCOUNT + '/ai/run/@cf/black-forest-labs/'
HEAD = {'Authorization': 'Bearer ' + TOKEN}
STYLE = 'Dark moody cinematic psychology illustration, dramatic lighting, no text, no letters, no words. '
PER_PART = 3


class DailyLimit(Exception):
    pass


def save(r, path):
    if r.status_code == 429 and 'daily free allocation' in r.text:
        raise DailyLimit()
    if r.status_code == 200:
        j = r.json()
        img = (j.get('result') or j).get('image')
        if img:
            with open(path, 'wb') as f:
                f.write(base64.b64decode(img))
            return True
    print('image error', r.status_code, r.text[:150])
    return False


def make_image(prompt, path):
    wait = 10
    for attempt in range(6):
        try:
            r = requests.post(BASE + 'flux-1-schnell', headers=HEAD, timeout=180,
                              json={'prompt': (STYLE + prompt)[:1900], 'steps': 4})
            if save(r, path):
                return True
        except requests.RequestException as e:
            print('retry', str(e)[:100])
        time.sleep(wait)
        wait = min(wait * 2, 120)
    return False


def make_thumb(prompt, path):
    face = '' if 'no people' in STYLE else 'expressive human face with intense eyes, '
    full = ('YouTube thumbnail, ' + face + 'one clear focal subject, dramatic rim light, strong color contrast, '
            'ultra sharp, darker lower third. ' + prompt + '. ' + STYLE)[:1900]
    for model in ['flux-2-klein-9b', 'flux-2-klein-4b']:
        try:
            r = requests.post(BASE + model, headers=HEAD, timeout=240,
                              files={'prompt': (None, full), 'width': (None, '1280'), 'height': (None, '720')})
            if save(r, path):
                return True
        except requests.RequestException as e:
            print('thumb', str(e)[:100])
    return make_image(face + prompt, path)


def main(folder):
    data = json.load(open(folder + '/episode.json', encoding='utf-8'))
    os.makedirs(folder + '/images', exist_ok=True)
    jobs = []
    thumb = data.get('thumbnail')
    if isinstance(thumb, dict) and thumb.get('image_prompt'):
        jobs.append(('thumbnail.jpg', str(thumb['image_prompt'])))
    for n, sc in enumerate(data.get('scenes', []), 1):
        if isinstance(sc, str):
            part, prompts = n, [sc]
        else:
            part = sc.get('part', n)
            prompts = sc.get('prompts') or ([sc['image_prompt']] if 'image_prompt' in sc else [])
        for k, pr in enumerate(prompts[:PER_PART], 1):
            jobs.append(('p' + str(part).zfill(2) + '_' + str(k) + '.jpg', str(pr)))
    failed = 0
    for name, pr in jobs:
        path = folder + '/images/' + name
        if os.path.exists(path) and os.path.getsize(path) > 5000:
            continue
        try:
            ok = make_thumb(pr, path) if name == 'thumbnail.jpg' else make_image(pr, path)
        except DailyLimit:
            sys.exit('Cloudflare daily free limit reached. Run again after 02:00 Cairo time.')
        print(name, 'ok' if ok else 'FAILED')
        failed += 0 if ok else 1
        time.sleep(2)
    print('done:', len(jobs) - failed, 'of', len(jobs))
    if failed:
        sys.exit(1)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'episode')
