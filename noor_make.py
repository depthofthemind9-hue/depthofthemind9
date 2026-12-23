import json, os, sys
import reel_make as rm

rm.RATE = '-8%'
rm.STYLE = ('Serene spiritual landscape, soft golden light, nature or mosque architecture, '
            'empty scene, no people, no faces, no figures, no text. ')

folder = sys.argv[1]
data = json.load(open(folder + '/reel.json', encoding='utf-8'))
if os.path.exists(folder + '/reel.mp4') and os.path.getsize(folder + '/reel.mp4') > 10000:
    print('reel already built')
    sys.exit(0)
if not os.path.exists(folder + '/voice.mp3'):
    rm.make_voice(folder, data['script'])
    os.replace(folder + '/voice.mp3', folder + '/reflection.mp3')
    rm.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', folder + '/recitation.mp3', '-i', folder + '/reflection.mp3',
            '-filter_complex',
            '[0:a]aresample=44100,aformat=channel_layouts=mono,apad=pad_dur=0.6[a0];'
            '[1:a]aresample=44100,aformat=channel_layouts=mono[a1];[a0][a1]concat=n=2:v=0:a=1[a]',
            '-map', '[a]', '-b:a', '128k', folder + '/voice.mp3'])
images = rm.make_images(folder, data['prompts'])
total = rm.duration(folder + '/voice.mp3') + 0.5
print('seconds:', round(total))
rm.build(folder, images, total)
