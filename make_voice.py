import asyncio, json, os, sys
import edge_tts

VOICE = "ar-EG-ShakirNeural"
RATE = "-5%"

async def speak(text, path):
    for attempt in range(5):
        try:
            comm = edge_tts.Communicate(text, VOICE, rate=RATE)
            await comm.save(path)
            return
        except Exception as e:
            print("retry", attempt + 1, e)
            await asyncio.sleep(10 * (attempt + 1))
    raise RuntimeError("voice failed for " + path)

async def main(folder):
    data = json.load(open(f"{folder}/episode.json", encoding="utf-8"))
    parts = data["script_parts"]
    os.makedirs(f"{folder}/audio", exist_ok=True)
    files = []
    for i, text in enumerate(parts, 1):
        path = f"{folder}/audio/part_{i:02d}.mp3"
        if os.path.exists(path) and os.path.getsize(path) > 1000:
            print("part", i, "already done")
        else:
            await speak(text, path)
            print("part", i, "done")
        files.append(path)
    with open(f"{folder}/list.txt", "w") as f:
        for p in files:
            f.write("file '" + os.path.abspath(p) + "'\n")
    os.system(f"ffmpeg -y -f concat -safe 0 -i {folder}/list.txt -c copy {folder}/voice.mp3")
    print("saved", f"{folder}/voice.mp3")

if __name__ == "__main__":
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "episode"))
