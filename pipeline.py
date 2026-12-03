#!/usr/bin/env python3
"""Daily Quran ayah video. Text and audio come from a Quran API, never from an AI.
AI (optional) only writes title, description and hashtags. Nothing is published unless
PUBLISH=true and publish.py is configured (it is OFF by default)."""
import json, os, re, subprocess, sys, unicodedata, urllib.request, urllib.parse, random, pathlib

API = "https://api.alquran.cloud/v1"
RECITER = os.environ.get("RECITER", "ar.minshawi")
OUT = pathlib.Path(os.environ.get("OUT_DIR", "out")); OUT.mkdir(exist_ok=True)
FONTDIR = str(pathlib.Path(__file__).parent / "fonts")
LEAD, TAIL, GROUP = 0.8, 1.2, 3
TARGET_MIN, TARGET_MAX = 20.0, 28.0  # video length: combine full ayahs until >= TARGET_MIN
W, H = 1080, 1920

FONT_URLS = {
    "Amiri-Regular.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/amiri/Amiri-Regular.ttf",
    "Amiri-Bold.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/amiri/Amiri-Bold.ttf",
}

def ensure_fonts():
    """Download the Amiri fonts into ./fonts if they are not already there."""
    fd = pathlib.Path(FONTDIR); fd.mkdir(exist_ok=True)
    for name, url in FONT_URLS.items():
        p = fd / name
        if not p.exists():
            print(f"downloading font {name}")
            p.write_bytes(get(url))

def get(url, headers=None, data=None):
    req = urllib.request.Request(url, headers={"User-Agent": "quran-ayah-daily", **(headers or {})}, data=data)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()

def run(cmd): subprocess.check_call(cmd)

def pick_ayah():
    forced = os.environ.get("AYAH")  # e.g. "55:27" or a number 1..6236
    state = json.load(open("state.json"))
    ref = forced or str(state["next"])
    return ref, (forced is None), state

def fetch_ayah(ref):
    d = json.loads(get(f"{API}/ayah/{ref}/editions/quran-uthmani,{RECITER}"))["data"]
    t, a = d[0], d[1]
    return {"text": t["text"], "number": t["number"], "surah": t["surah"]["number"],
            "surah_name": t["surah"]["name"], "surah_en": t["surah"]["englishName"],
            "ayah": t["numberInSurah"], "surah_ayahs": t["surah"]["numberOfAyahs"], "audio": a["audio"]}

def ar_digits(n): return str(n).translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))
def letters(w): return max(1, sum(1 for c in w if unicodedata.category(c).startswith("L")))

def speech_start(mp3):
    log = subprocess.run(["ffmpeg", "-hide_banner", "-i", mp3, "-af", "silencedetect=n=-35dB:d=0.1", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    m = re.search(r"silence_start: ([\d.]+)\D+?silence_end: ([\d.]+)", log, re.S)
    return float(m.group(2)) if m and float(m.group(1)) < 0.05 and float(m.group(2)) < 0.6 else 0.0

def make_ass(parts, ref_line, total_span, path):
    """parts: list of (text, abs_start, span, ayah_number). abs_start/span are seconds in the combined audio."""
    ts = lambda x: f"0:{int((x+LEAD)//60):02d}:{(x+LEAD)%60:05.2f}"
    ass = ("[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 2\n[V4+ Styles]\n"
      "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding\n"
      "Style: Ayah,Amiri,150,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,4,3,5,60,60,0,1\n"
      "Style: Ref,Amiri,64,&H00B8D4F0,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,2,1,5,60,60,0,1\n"
      "[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n")
    for text, a0, span, ayah_no in parts:
        words = text.split()
        groups = [words[i:i+GROUP] for i in range(0, len(words), GROUP)]
        if len(groups) > 1 and len(groups[-1]) == 1:
            last_g = groups.pop()  # pop first, THEN extend (subscript is evaluated after the pop)
            groups[-1] = groups[-1] + last_g
        # ayah end marker, wrapped in RTL isolate so FriBidi keeps brackets+digits together
        groups[-1] = groups[-1] + ["\u2067\uFD3F" + ar_digits(ayah_no) + "\uFD3E\u2069"]
        tot = sum(letters(w) for w in words); t = a0
        for g in groups:
            d = span * sum(letters(w) for w in g) / tot
            ass += f"Dialogue: 0,{ts(max(0,t-0.05))},{ts(t+d+0.05)},Ayah,,0,0,0,,{{\\pos(540,900)\\fad(350,350)}}" + " ".join(g) + "\n"
            t += d
    ass += f"Dialogue: 0,{ts(0)},{ts(total_span)},Ref,,0,0,0,,{{\\pos(540,1290)\\fad(500,500)}}{ref_line}\n"
    open(path, "w", encoding="utf-8").write(ass)

def background_clips(total):
    """Return list of 2 local video paths (vertical nature, darkened later) or []"""
    key = os.environ.get("PIXABAY_API_KEY")
    if not key: return []
    queries = ["nature forest", "ocean waves", "mountains clouds", "night sky stars", "river waterfall", "desert dunes", "rain leaves"]
    random.shuffle(queries); clips = []
    for q in queries:
        url = f"https://pixabay.com/api/videos/?key={key}&q={urllib.parse.quote(q)}&per_page=20&safesearch=true"
        try: hits = json.loads(get(url)).get("hits", [])
        except Exception as e: print("pixabay error", e); continue
        random.shuffle(hits)
        for h in hits:
            v = h["videos"].get("large") or h["videos"].get("medium")
            if not v or not v.get("url") or h.get("duration", 0) < 6: continue
            p = OUT / f"bg{len(clips)}.mp4"
            open(p, "wb").write(get(v["url"])); clips.append(str(p)); break
        if len(clips) == 2: break
    return clips

def render(parts, audio_files, combined, out):
    """parts: list of (info, dur, s0); audio_files: per-ayah mp3 paths. Concat, then render."""
    if len(audio_files) > 1:
        ins = []
        for f in audio_files: ins += ["-i", f]
        fc_in = "".join(f"[{i}:a]" for i in range(len(audio_files)))
        run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *ins,
             "-filter_complex", f"{fc_in}concat=n={len(audio_files)}:v=0:a=1[a]",
             "-map", "[a]", "-c:a", "libmp3lame", "-q:a", "3", combined])
    else:
        combined = audio_files[0]
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", combined]))
    total = LEAD + dur + TAIL; half = total / 2
    # absolute timing per ayah: file j starts at sum of previous durations; speech starts s0 into it
    timed, off = [], 0.0
    for info, d, s0 in parts:
        timed.append((info["text"], off + s0, d - s0, info["ayah"])); off += d
    first, last = parts[0][0], parts[-1][0]
    # ref line: LRI around the digits keeps the range order and glues the ornate brackets
    if first["number"] == last["number"]:
        ref_line = f"{first['surah_name']} \uFD3F\u2066{ar_digits(first['ayah'])}\u2069\uFD3E"
    else:
        ref_line = f"{first['surah_name']} \uFD3F\u2066{ar_digits(first['ayah'])}-{ar_digits(last['ayah'])}\u2069\uFD3E"
    make_ass(timed, ref_line, dur, "auto.ass")
    clips = background_clips(total)
    inputs, fc = [], ""
    seg = half + 1.5
    for i in range(2):
        if clips:
            c = clips[min(i, len(clips)-1)]
            inputs += ["-stream_loop", "-1", "-t", f"{seg}", "-i", c]
            fc += (f"[{i}:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps=30,"
                   f"eq=brightness=-0.28:saturation=0.8,format=yuv420p[a{i}];")
        else:
            cols = [("0x06101e", "0x12475c", "0x03080f"), ("0x0a0f26", "0x2b3f6b", "0x04060f")][i]
            inputs += ["-f", "lavfi", "-i", f"gradients=s={W}x{H}:c0={cols[0]}:c1={cols[1]}:c2={cols[2]}:speed=0.03:d={seg}"]
            fc += f"[{i}:v]noise=alls=7:allf=t,format=yuv420p[a{i}];"
    fc += (f"[a0][a1]xfade=transition=fade:duration=2:offset={half-1}[bg];"
           f"[bg]vignette=PI/2.4,eq=brightness=-0.04[d];[d]subtitles=auto.ass:fontsdir={FONTDIR}[v];"
           f"[{2}:a]adelay={int(LEAD*1000)}|{int(LEAD*1000)},apad=pad_dur={TAIL+1},afade=t=out:st={total-0.8}:d=0.8[a]")
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *inputs, "-i", combined, "-filter_complex", fc,
         "-map", "[v]", "-map", "[a]", "-t", f"{total}", "-r", "30", "-c:v", "libx264", "-crf", "21",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(out)])
    return {"duration": total, "background": "pixabay" if clips else "gradient"}

def ai_meta(group):
    first, last = group[0], group[-1]
    if first["number"] == last["number"]:
        ref = f"سورة {first['surah_name'].replace('سُورَةُ','').strip()} آية {first['ayah']}"
    else:
        ref = f"سورة {first['surah_name'].replace('سُورَةُ','').strip()} الآيات {first['ayah']}-{last['ayah']}"
    fallback = {"title": f"{ref} | تلاوة خاشعة", "description": f"{ref}\nتلاوة بصوت الشيخ المنشاوي.",
                "hashtags": ["#قرآن", "#القرآن_الكريم", "#تلاوة", "#المنشاوي", "#shorts", "#quran"]}
    key = os.environ.get("GEMINI_API_KEY")
    if not key: return fallback, "template (no AI key)"
    prompt = ("اكتب بيانات فيديو قصير لتلاوة آيات قرآنية. المطلوب فقط JSON بهذه المفاتيح: title (عنوان عربي جذاب أقل من 60 حرفا)، "
              "description (جملتان قصيرتان بأسلوب هادئ بدون تفسير ولا أحاديث ولا فتاوى ولا ترجمة للآيات)، hashtags (8 وسوم عربية وإنجليزية). "
              "لا تعد كتابة نص الآيات ولا تغيره. المرجع: " + ref)
    try:
        base = "https://generativelanguage.googleapis.com/v1beta"
        models = json.loads(get(f"{base}/models?key={key}"))["models"]
        names = [m["name"] for m in models if "generateContent" in m.get("supportedGenerationMethods", []) and "flash" in m["name"] and "lite" in m["name"]] or \
                [m["name"] for m in models if "generateContent" in m.get("supportedGenerationMethods", []) and "flash" in m["name"]]
        body = json.dumps({"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"responseMimeType": "application/json"}}).encode()
        res = json.loads(get(f"{base}/{names[0]}:generateContent?key={key}", {"Content-Type": "application/json"}, body))
        meta = json.loads(res["candidates"][0]["content"]["parts"][0]["text"])
        meta["hashtags"] = [h if h.startswith("#") else "#" + h for h in meta["hashtags"]][:10]
        meta["title"] = meta["title"][:95]
        return meta, f"gemini ({names[0]})"
    except Exception as e:
        print("AI step failed, using template:", e); return fallback, "template (AI error)"

def pick_group(ref):
    """Fetch consecutive full ayahs (never cut mid-ayah, never cross a surah boundary)
    until the combined audio is at least TARGET_MIN seconds."""
    group, audio_files, parts, total = [], [], [], 0.0
    while True:
        info = fetch_ayah(ref)
        f = OUT / f"ayah_{info['number']}.mp3"; open(f, "wb").write(get(info["audio"]))
        d = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)]))
        s0 = speech_start(str(f))
        group.append(info); audio_files.append(str(f)); parts.append((info, d, s0)); total += d
        if total >= TARGET_MIN or info["ayah"] >= info["surah_ayahs"]:
            break
        nxt = info["number"] + 1
        # avoid overshooting far past TARGET_MAX when we already have a decent length
        if total >= 15:
            nd = json.loads(get(f"{API}/ayah/{nxt}/{RECITER}"))["data"]
            af = nd.get("audio") or (nd.get("audioSecondary") or [None])[0]
            if af:
                import io, contextlib
                p = OUT / "peek.mp3"; open(p, "wb").write(get(af))
                ndur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)]))
                if total + ndur > TARGET_MAX: break
        ref = str(nxt)
    return group, audio_files, parts, total

def main():
    ensure_fonts()
    ref, advance, state = pick_ayah()
    group, audio_files, parts, speech_total = pick_group(ref)
    combined = str(OUT / "combined.mp3")
    video = OUT / "video.mp4"
    r = render(parts, audio_files, combined, video)
    meta, how = ai_meta(group)
    first, last = group[0], group[-1]
    # description: reference line is code-generated; Quran text is inserted verbatim from the API
    body = " ".join(f"{g['text']} \uFD3F{ar_digits(g['ayah'])}\uFD3E" for g in group)
    loc = f"{first['ayah']}" if first["number"] == last["number"] else f"{first['ayah']}-{last['ayah']}"
    meta["description"] = f"{body}\n[{first['surah_name']}: {loc}]\n\n" + meta["description"] + \
        "\n\nالنص: AlQuran Cloud (api.alquran.cloud) | التلاوة: محمد صديق المنشاوي (مرتل)\n" + " ".join(meta["hashtags"])
    json.dump({"ayahs": group, "render": r, "meta": meta, "meta_source": how}, open(OUT / "meta.json", "w"), ensure_ascii=False, indent=2)
    if advance:
        state["next"] = 1 if last["number"] >= 6236 else last["number"] + 1
        json.dump(state, open("state.json", "w"))
    print(json.dumps({"ref": ref, "ayahs": len(group), "how": how, **r}, ensure_ascii=False))

if __name__ == "__main__": main()
