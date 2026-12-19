import os, json, re, sys
import time
from google import genai
from google.genai import types

API_KEY = os.environ["GEMINI_API_KEY"]
client = genai.Client(api_key=API_KEY)
TEXT_MODEL = "gemini-3.5-flash-lite"

CHANNEL = "Depths of the Mind"
LANGUAGE = "Arabic"

SYSTEM = f"""You are the head writer of the YouTube channel '{CHANNEL}', a deep-dive psychology channel about personality types, narcissism, shadow work and the human mind.
Write in {LANGUAGE}. Style: cinematic storytelling, strong emotional hook, second person, calm and intimate narrator voice.
FACT RULES: Only cite real psychologists and real concepts (Carl Jung, Freud, Alfred Adler, Karen Horney, Heinz Kohut, Otto Kernberg, Kristin Neff, etc). Never invent studies, statistics or quotes. If unsure, describe the idea in your own words instead of quoting. Do not give medical diagnosis. Add a short gentle disclaimer near the end.
No stage directions inside the narration. Narration only, plain paragraphs.Write all narration, titles, description, tags and hashtags in Modern Standard Arabic, simple and clear. Keep image prompts in English."""

def ask(prompt, as_json=False):
    cfg = types.GenerateContentConfig(
        system_instruction=SYSTEM,
        temperature=0.9,
        response_mime_type="application/json" if as_json else "text/plain",
    )
    wait = 20
    for attempt in range(8):
        try:
            r = client.models.generate_content(model=TEXT_MODEL, contents=prompt, config=cfg)
            return r.text
        except Exception as e:
            msg = str(e)
            daily = "PerDay" in msg or "per day" in msg
            busy = "503" in msg or "UNAVAILABLE" in msg or "429" in msg or "RESOURCE_EXHAUSTED" in msg
            if daily or not busy or attempt == 7:
                raise
            print(f"server busy, retry {attempt + 1} in {wait}s")
            time.sleep(wait)
            wait = min(wait * 2, 240)
    for attempt in range(8):
        try:
            r = client.models.generate_content(model=TEXT_MODEL, contents=prompt, config=cfg)
            return r.text
        except Exception as e:
            msg = str(e)
            daily = "PerDay" in msg or "per day" in msg
busy = "503" in msg or "UNAVAILABLE" in msg or "429" in msg or "RESOURCE_EXHAUSTED" in msg
if daily or not busy or attempt == 7:
                raise
            print(f"server busy, retry {attempt + 1} in {wait}s")
            time.sleep(wait)
            wait = min(wait * 2, 240)

def pick_topic(done):
    p = f"Suggest ONE fresh episode topic for the channel. Already done: {done}. Return JSON: {{\"topic\": \"...\"}}"
    return json.loads(ask(p, True))["topic"]

def write_outline(topic):
    p = f"""Topic: {topic}
Create an outline for a 25 minute video as 8 parts. Return JSON: {{"parts": [{{"title": "...", "summary": "..."}}]}}
Part 1 must be a powerful hook and a story. Last part must be a hopeful conclusion."""
    return json.loads(ask(p, True))["parts"]

def write_script(topic, parts):
    chunks, so_far = [], ""
    for i, part in enumerate(parts, 1):
        p = f"""Topic: {topic}
Full outline: {json.dumps(parts)}
Script written so far (last 1500 characters): {so_far[-1500:]}
Now write ONLY part {i}: {part['title']} - {part['summary']}
Length: 550 to 650 words of narration. Continue smoothly, no repeated intro."""
        text = ask(p).strip()
        chunks.append(text)
        so_far += "\n" + text
        print(f"part {i} done, {len(text.split())} words")
    return chunks

def write_package(topic, chunks):
    full = "\n\n".join(chunks)
    n = len(chunks)
    p = f"""Topic: {topic}
The script has {n} parts. Here it is:
{full[:30000]}

Return JSON with exactly these keys:
- title: clickable but honest YouTube title under 70 characters
- hook: first 2 sentences of the video
- scenes: a list with one item per script part, each {{"part": number, "image_prompt": "detailed still image description matching what the narration says, cinematic, dark moody psychology art style, no text in image"}}. Give 3 image prompts per part inside a list called prompts instead of image_prompt.
- description: full YouTube description 250+ words, with keywords woven in naturally
- tags: list of 15 keywords
- hashtags: list of 3 to 5 hashtags
- thumbnail: {{"text": "2 to 4 words", "image_prompt": "detailed thumbnail image description"}}"""
    return json.loads(ask(p, True))

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "episode"
    os.makedirs(out, exist_ok=True)
    done = open("topics_done.txt").read() if os.path.exists("topics_done.txt") else "none"
    topic = pick_topic(done)
    print("Topic:", topic)
    parts = write_outline(topic)
    chunks = write_script(topic, parts)
    package = write_package(topic, chunks)
    package["topic"] = topic
    package["script_parts"] = chunks
    json.dump(package, open(f"{out}/episode.json", "w"), ensure_ascii=False, indent=2)
    open(f"{out}/script.txt", "w").write("\n\n".join(chunks))
    open("topics_done.txt", "a").write(topic + "\n")
    print("Saved to", out)
