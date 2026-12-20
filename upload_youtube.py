import json, os, sys, time
import requests

CLIENT_ID = os.environ['YT_CLIENT_ID'].strip()
CLIENT_SECRET = os.environ['YT_CLIENT_SECRET'].strip()
REFRESH = os.environ['YT_REFRESH_TOKEN'].strip()
PRIVACY = os.environ.get('PRIVACY', 'private')
START = 'https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status'


def access_token():
    r = requests.post('https://oauth2.googleapis.com/token', data={
        'client_id': CLIENT_ID,
        'client_secret': CLIENT_SECRET,
        'refresh_token': REFRESH,
        'grant_type': 'refresh_token',
    }, timeout=60)
    if r.status_code != 200:
        print('token error', r.status_code, r.text[:300])
        sys.exit(1)
    return r.json()['access_token']


def clean_tags(tags):
    if isinstance(tags, str):
        tags = tags.split(',')
    out = []
    total = 0
    for t in tags or []:
        t = str(t).strip().lstrip('#')
        if not t or len(t) > 60:
            continue
        if total + len(t) + 1 > 450:
            break
        out.append(t)
        total += len(t) + 1
    return out


def main(folder):
    done = folder + '/uploaded.json'
    if os.path.exists(done):
        print('already uploaded:', open(done).read())
        return
    data = json.load(open(folder + '/episode.json', encoding='utf-8'))
    title = str(data.get('title') or data.get('topic'))[:100]
    desc = str(data.get('description') or '')
    hashtags = data.get('hashtags') or []
    if isinstance(hashtags, str):
        hashtags = hashtags.split()
    tags_line = ' '.join(h if str(h).startswith('#') else '#' + str(h) for h in hashtags)
    description = (desc + '\n\n' + tags_line).strip()
    description = description.encode('utf-8')[:4800].decode('utf-8', 'ignore')
    body = {
        'snippet': {
            'title': title,
            'description': description,
            'tags': clean_tags(data.get('tags')),
            'categoryId': '27',
            'defaultLanguage': 'ar',
            'defaultAudioLanguage': 'ar',
        },
        'status': {'privacyStatus': PRIVACY, 'selfDeclaredMadeForKids': False},
    }
    payload = json.dumps(body, ensure_ascii=False).encode('utf-8')
    video = folder + '/final.mp4'
    size = os.path.getsize(video)
    token = access_token()
    headers = {
        'Authorization': 'Bearer ' + token,
        'Content-Type': 'application/json; charset=UTF-8',
        'X-Upload-Content-Type': 'video/mp4',
        'X-Upload-Content-Length': str(size),
    }
    vid = None
    for attempt in range(3):
        try:
            r = requests.post(START, headers=headers, data=payload, timeout=60)
            if r.status_code != 200:
                print('start error', r.status_code, r.text[:500])
                if r.status_code in (400, 401, 403):
                    sys.exit(1)
                time.sleep(30)
                continue
            url = r.headers['Location']
            with open(video, 'rb') as f:
                up = requests.put(url, data=f, headers={'Content-Type': 'video/mp4', 'Content-Length': str(size)}, timeout=3600)
            if up.status_code in (200, 201):
                vid = up.json()['id']
                break
            print('upload error', up.status_code, up.text[:300])
        except requests.RequestException as e:
            print('upload retry', attempt + 1, str(e)[:100])
        time.sleep(30)
    if not vid:
        sys.exit(1)
    link = 'https://youtu.be/' + vid
    print('uploaded', link, 'as', PRIVACY)
    json.dump({'id': vid, 'url': link, 'privacy': PRIVACY}, open(done, 'w'))
    th = folder + '/thumbnail_1280.jpg'
    if os.path.exists(th):
        t = requests.post(
            'https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId=' + vid + '&uploadType=media',
            headers={'Authorization': 'Bearer ' + token, 'Content-Type': 'image/jpeg'},
            data=open(th, 'rb').read(),
            timeout=120,
        )
        print('thumbnail', t.status_code, t.text[:200])


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'episode')
