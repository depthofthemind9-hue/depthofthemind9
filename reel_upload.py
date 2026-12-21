import json, os, sys, time
import requests

CLIENT_ID = os.environ['YT_CLIENT_ID'].strip()
CLIENT_SECRET = os.environ['YT_CLIENT_SECRET'].strip()
REFRESH = os.environ['YT_REFRESH_TOKEN'].strip()
PRIVACY = os.environ.get('PRIVACY', 'private')
START = 'https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status'


def access_token():
    r = requests.post('https://oauth2.googleapis.com/token', data={
        'client_id': CLIENT_ID, 'client_secret': CLIENT_SECRET,
        'refresh_token': REFRESH, 'grant_type': 'refresh_token'}, timeout=60)
    if r.status_code != 200:
        print('token error', r.status_code, r.text[:300])
        sys.exit(1)
    return r.json()['access_token']


def main(folder):
    done = folder + '/uploaded.json'
    if os.path.exists(done):
        print('already uploaded:', open(done).read())
        return
    data = json.load(open(folder + '/reel.json', encoding='utf-8'))
    tags = data.get('hashtags') or []
    if isinstance(tags, str):
        tags = tags.split()
    tags = [t if str(t).startswith('#') else '#' + str(t) for t in tags]
    if '#shorts' not in [t.lower() for t in tags]:
        tags.append('#shorts')
    title = str(data['title'])
    if '#shorts' not in title.lower():
        title = (title[:88] + ' #shorts')
    description = (str(data.get('description', '')) + '\n\n' + ' '.join(tags)).strip()
    body = {
        'snippet': {'title': title[:100], 'description': description[:4800],
                    'tags': [t.lstrip('#') for t in tags][:15], 'categoryId': '27',
                    'defaultLanguage': 'ar', 'defaultAudioLanguage': 'ar'},
        'status': {'privacyStatus': PRIVACY, 'selfDeclaredMadeForKids': False},
    }
    video = folder + '/reel.mp4'
    size = os.path.getsize(video)
    token = access_token()
    headers = {'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json; charset=UTF-8',
               'X-Upload-Content-Type': 'video/mp4', 'X-Upload-Content-Length': str(size)}
    payload = json.dumps(body, ensure_ascii=False).encode('utf-8')
    for attempt in range(3):
        try:
            r = requests.post(START, headers=headers, data=payload, timeout=60)
            if r.status_code != 200:
                print('start error', r.status_code, r.text[:400])
                if r.status_code in (400, 401, 403):
                    sys.exit(1)
                time.sleep(30)
                continue
            with open(video, 'rb') as f:
                up = requests.put(r.headers['Location'], data=f,
                                  headers={'Content-Type': 'video/mp4', 'Content-Length': str(size)}, timeout=1800)
            if up.status_code in (200, 201):
                vid = up.json()['id']
                print('uploaded https://youtu.be/' + vid, 'as', PRIVACY)
                json.dump({'id': vid, 'privacy': PRIVACY}, open(done, 'w'))
                return
            print('upload error', up.status_code, up.text[:300])
        except requests.RequestException as e:
            print('retry', attempt + 1, str(e)[:100])
        time.sleep(30)
    sys.exit(1)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'reel')
