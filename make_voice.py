import asyncio, json, os, re, sys
import edge_tts

VOICE = 'ar-EG-ShakirNeural'
RATE = '-5%'
MAX_CHARS = 900


def split_text(text):
    pieces = re.split(r'(?<=[.!?؟])\s+', text.strip())
    chunks = []
    cur = ''
    for s in pieces:
        if cur and len(cur) + len(s) + 1 > MAX_CHARS:
            chunks.append(cur)
            cur = s
        else:
            cur = (cur + ' ' + s).strip()
    if cur:
        chunks.append(cur)
    return chunks


async def speak(text, path):
    wait = 15
    for attempt in range(8):
        if os.path.exists(path):
            os.remove(path)
        try:
            comm = edge_tts.Communicate(text, VOICE, rate=RATE)
            await comm.save(path)
            if os.path.exists(path) and os.path.getsize(path) > 1000:
                return
        except Exception as e:
            print('retry', attempt + 1, 'in', wait, 's:', str(e)[:60])
        await asyncio.sleep(wait)
        wait = min(wait * 2, 180)
    raise RuntimeError('voice failed for ' + path)


async def main(folder):
    data = json.load(open(folder + '/episode.json', encoding='utf-8'))
    os.makedirs(folder + '/audio', exist_ok=True)
    files = []
    for i, text in enumerate(data['script_parts'], 1):
        for j, chunk in enumerate(split_text(text), 1):
            path = folder + '/audio/p' + str(i).zfill(2) + '_' + str(j).zfill(2) + '.mp3'
            if not (os.path.exists(path) and os.path.getsize(path) > 1000):
                await speak(chunk, path)
                await asyncio.sleep(3)
            files.append(path)
        print('part', i, 'done')
    with open(folder + '/list.txt', 'w') as f:
        for p in files:
            f.write("file '" + os.path.abspath(p) + "'\n")
    code = os.system('ffmpeg -y -loglevel error -f concat -safe 0 -i ' + folder + '/list.txt -c copy ' + folder + '/voice.mp3')
    if code != 0:
        sys.exit(1)
    print('saved', folder + '/voice.mp3')


if __name__ == '__main__':
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else 'episode'))
