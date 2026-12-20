import glob, json, os, subprocess, sys

FPS = 25
BG = 'split[a][b];[a]scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,boxblur=30:5[bg];[b]scale=-2:1080[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,format=yuv420p'
TH = 'split[a][b];[a]scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,boxblur=20:5[bg];[b]scale=-2:720[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2'


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr[-1500:])
        sys.exit(1)
    return r.stdout


def duration(path):
    out = run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path])
    return float(out.strip())


def main(folder):
    data = json.load(open(folder + '/episode.json', encoding='utf-8'))
    segments = []
    for i in range(1, len(data['script_parts']) + 1):
        tag = str(i).zfill(2)
        dur = sum(duration(f) for f in sorted(glob.glob(folder + '/audio/p' + tag + '_*.mp3')))
        imgs = sorted(glob.glob(folder + '/images/p' + tag + '_*.jpg'))
        if dur <= 0:
            continue
        if not imgs:
            if segments:
                segments[-1][1] += dur
            continue
        for im in imgs:
            segments.append([im, dur / len(imgs)])
    if not segments:
        print('no pictures or audio found')
        sys.exit(1)
    segments[-1][1] += 3
    os.makedirs(folder + '/clips', exist_ok=True)
    lines = []
    for k, seg in enumerate(segments):
        clip = folder + '/clips/c' + str(k).zfill(3) + '.mp4'
        if not (os.path.exists(clip) and os.path.getsize(clip) > 1000):
            run(['ffmpeg', '-y', '-loglevel', 'error', '-loop', '1', '-framerate', str(FPS),
                 '-t', '%.2f' % seg[1], '-i', seg[0], '-vf', BG,
                 '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '23', '-r', str(FPS), clip])
        lines.append('file ' + chr(39) + os.path.abspath(clip) + chr(39))
        print('clip', k + 1, 'of', len(segments))
    with open(folder + '/clips.txt', 'w') as f:
        f.write('\n'.join(lines) + '\n')
    run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', folder + '/clips.txt',
         '-i', folder + '/voice.mp3', '-map', '0:v', '-map', '1:a',
         '-c:v', 'copy', '-c:a', 'aac', '-b:a', '128k', '-shortest', folder + '/final.mp4'])
    print('saved', folder + '/final.mp4')
    th = folder + '/images/thumbnail.jpg'
    if os.path.exists(th):
        run(['ffmpeg', '-y', '-loglevel', 'error', '-i', th, '-vf', TH, '-frames:v', '1', '-q:v', '2', folder + '/thumbnail_1280.jpg'])
        print('saved', folder + '/thumbnail_1280.jpg')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'episode')
