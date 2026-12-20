import asyncio, base64, glob, json, os, re, subprocess, sys, time
import requests
import edge_tts

VOICE = 'ar-EG-ShakirNeural'
RATE = '+8%'
ACCOUNT = os.environ['CLOUDFLARE_ACCOUNT_ID']
TOKEN = os.environ['CLOUDFLARE_API_TOKEN']
URL = 'https://api.cloudflare.com/client/v4/accounts/' + ACCOUNT + '/ai/run/@cf/black-forest-labs/flux-1-schnell'
STYLE = 'Dark moody cinematic psychology illustration, dramatic lighting, vertical composition, no text, no letters, no words. '
FPS = 25


class DailyLimit(Exception):
    pass


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr[-1500:])
        sys.exit(1)
    return r.stdout


def duration(path):
    return float(run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path]).strip())


async def speak(text, path):
    wait = 15
    for attempt in range(8):
        if os.path.exists(path):
            os.remove(path)
        try:
            await edge_tts.Communicate(text, VOICE, rate=RATE).save(path)
            if os.path.exists(path) and os.path.getsize(path) > 1000:
                return
        except Exception as e:
            print('voice retry', attempt + 1, str(e)[:60])
        await asyncio.sleep(wait)
        wait = min(wait * 2, 180)
    sys.exit('voice failed')


def make_voice(folder, script):
    pieces = re.split(r'(?<=[.!?؟])\s+', script.strip())
    chunks, cur = [], ''
    for s in pieces:
        if cur and len(cur) + len(s) + 1 > 700:
            chunks.append(cur)
            cur = s
        else:
            cur = (cur + ' ' + s).strip()
    if cur:
        chunks.append(cur)
    os.makedirs(folder + '/audio', exist_ok=True)
    files = []
    for i, c in enumerate(chunks, 1):
        p = folder + '/audio/v' + str(i).zfill(2) + '.mp3'
        if not (os.path.exists(p) and os.path.getsize(p) > 1000):
            asyncio.run(speak(c, p))
            time.sleep(3)
        files.append(p)
    with open(folder + '/list.txt', 'w') as f:
        for p in files:
            f.write('file ' + chr(39) + os.path.abspath(p) + chr(39) + '\n')
    run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', folder + '/list.txt', '-c', 'copy', folder + '/voice.mp3'])
    print('voice ok')


def make_image(prompt, path):
    wait = 10
    for attempt in range(6):
        try:
            r = requests.post(URL, headers={'Authorization': 'Bearer ' + TOKEN},
                              json={'prompt': (STYLE + prompt)[:1900], 'steps': 4}, timeout=180)
            if r.status_code in (401, 403):
                sys.exit('Cloudflare refused the token: ' + r.text[:200])
            if r.status_code == 429 and 'daily free allocation' in r.text:
                raise DailyLimit()
            if r.status_code == 200:
                j = r.json()
                img = (j.get('result') or j).get('image')
                if img:
                    open(path, 'wb').write(base64.b64decode(img))
                    return True
            print('image retry', attempt + 1, r.status_code, r.text[:120])
        except requests.RequestException as e:
            print('image retry', attempt + 1, str(e)[:80])
        time.sleep(wait)
        wait = min(wait * 2, 120)
    return False


def make_images(folder, prompts):
    os.makedirs(folder + '/images', exist_ok=True)
    out = []
    for i, pr in enumerate(prompts, 1):
        p = folder + '/images/r' + str(i).zfill(2) + '.jpg'
        if not (os.path.exists(p) and os.path.getsize(p) > 5000):
            try:
                ok = make_image(pr, p)
            except DailyLimit:
                sys.exit('Cloudflare daily free limit reached. Run again after 02:00 Cairo time.')
            if not ok:
                sys.exit('image failed: ' + p)
            time.sleep(2)
        out.append(p)
    print('images ok')
    return out


def build(folder, images, total):
    per = total / len(images)
    frames = max(int(per * FPS), 1)
    os.makedirs(folder + '/clips', exist_ok=True)
    lines = []
    for k, im in enumerate(images):
        clip = folder + '/clips/c' + str(k) + '.mp4'
        vf = ('split[a][b];[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=40:5[bg];'
              '[b]scale=1080:-2,zoompan=z=\'min(zoom+0.0006,1.12)\':d=' + str(frames) + ':x=\'iw/2-(iw/zoom/2)\':y=\'ih/2-(ih/zoom/2)\':s=1080x1080:fps=' + str(FPS) + '[fg];'
              '[bg]trim=end_frame=' + str(frames) + ',setpts=PTS-STARTPTS[bg2];'
              '[bg2][fg]overlay=(W-w)/2:(H-h)/2,format=yuv420p')
        run(['ffmpeg', '-y', '-loglevel', 'error', '-loop', '1', '-framerate', str(FPS), '-t', '%.2f' % per, '-i', im,
             '-vf', vf, '-frames:v', str(frames), '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '23', clip])
        lines.append('file ' + chr(39) + os.path.abspath(clip) + chr(39))
    open(folder + '/clips.txt', 'w').write('\n'.join(lines) + '\n')
    run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', folder + '/clips.txt',
         '-i', folder + '/voice.mp3', '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '128k',
         '-shortest', folder + '/reel.mp4'])
    print('saved', folder + '/reel.mp4')


if __name__ == '__main__':
    folder = sys.argv[1] if len(sys.argv) > 1 else 'reel'
    data = json.load(open(folder + '/reel.json', encoding='utf-8'))
    if os.path.exists(folder + '/reel.mp4') and os.path.getsize(folder + '/reel.mp4') > 10000:
        print('reel already built')
        sys.exit(0)
    if not os.path.exists(folder + '/voice.mp3'):
        make_voice(folder, data['script'])
    imgs = make_images(folder, data['prompts'][:5])
    total = duration(folder + '/voice.mp3') + 0.5
    if total > 59:
        print('warning: reel is longer than 59 seconds:', round(total))
    build(folder, imgs, total)
