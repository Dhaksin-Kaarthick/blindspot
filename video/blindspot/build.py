"""Writes index.html and the subtitle file from the phrase timings. Run again after changing either."""
import json, re, pathlib
END = 117.0
P = json.load(open("phrases.json", encoding="utf-8"))
cues = []
for p in P:
    c = cues[-1] if cues else None
    if c and c["scene"] == p["scene"] and len(c["text"]) + len(p["text"]) < 62 and p["start"] - c["end"] < .5 and not (c["text"][-1] in ".?" and len(c["text"]) > 14 and c["text"][-3:] != "..."):
        c["text"] += " " + p["text"]; c["end"] = p["end"]
    else: cues.append(dict(p))
for a, b in zip(cues, cues[1:]): a["end"] = min(a["end"] + .45, b["start"] - .04)
cues[-1]["end"] += .8
stamp = lambda t: f"{int(t//3600):02}:{int(t//60)%60:02}:{int(t)%60:02},{int(round(t%1*1000))%1000:03}"
pathlib.Path("blindspot.srt").write_text("\n".join(f"{n}\n{stamp(c['start'])} --> {stamp(c['end'])}\n{c['text']}\n" for n, c in enumerate(cues, 1)), encoding="utf-8")
site = pathlib.Path("../../blindspot/web/index.html").read_text(encoding="utf-8")
records = re.search(r'id="records" type="application/json">(.*?)</script>', site)[1]
esc = lambda s: s.replace("&", "&amp;").replace("'", "\u2019")
caps = "\n".join(f'<div class="cap clip" id="cap{n}" data-start="{c["start"]}" data-duration="{c["end"]-c["start"]:.2f}" data-track-index="8"><span>{esc(c["text"])}</span></div>' for n, c in enumerate(cues))
music = '<audio id="music" src="assets/music-mix.wav" data-start="0" data-duration="%s" data-track-index="11" data-volume="1"></audio>' % END if pathlib.Path("assets/music-mix.wav").exists() else ""
html = pathlib.Path("template.tpl").read_text(encoding="utf-8").replace("{{records}}", records).replace("{{captions}}", caps).replace("{{music}}", music).replace("{{end}}", str(END))
pathlib.Path("index.html").write_text(html, encoding="utf-8")
print(len(cues), "subtitles, longest", max(len(c["text"]) for c in cues))
