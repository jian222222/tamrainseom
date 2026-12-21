"""대본.txt → 문장별 음성(mp3) + 낱말 시간표(timing.js)
사용: python make_voice.py <영상 폴더> [<docs 폴더>]
"""
import asyncio, sys, subprocess, pathlib, json, shutil
import edge_tts

VOICE, PITCH = "ko-KR-SunHiNeural", "+12Hz"
root = pathlib.Path(sys.argv[1])
docs = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else None
out = root / "대본음성"
out.mkdir(exist_ok=True)
lines = [l.split("|", 1) for l in (root / "대본.txt").read_text(encoding="utf-8").splitlines() if l.strip()]


def strip_quotes(s):
    return s.replace('"', '').replace('“', '').replace('”', '')


async def make(n, shown):
    f = out / f"{n}.mp3"
    words = []
    com = edge_tts.Communicate(strip_quotes(shown), VOICE, pitch=PITCH, boundary="WordBoundary")
    with open(f, "wb") as fp:
        async for ch in com.stream():
            if ch["type"] == "audio":
                fp.write(ch["data"])
            elif ch["type"] == "WordBoundary":
                words.append((ch["offset"] / 1e7, ch["text"]))
    d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                              "-of", "csv=p=0", str(f)], capture_output=True, text=True).stdout)
    # 낱말마다 화면용 문장(따옴표 포함) 안의 글자 위치를 찾아 둬요
    cur, w2 = 0, []
    for t, w in words:
        k = shown.find(w, cur)
        if k < 0:
            continue
        w2.append([round(t, 2), k])
        cur = k + len(w)
    return {"n": n, "text": shown, "dur": round(d, 2), "words": w2}


async def main():
    data = []
    for n, txt in lines:
        data.append(await make(n, txt))
        print(f"{n}\t{data[-1]['dur']:.1f}\t낱말 {len(data[-1]['words'])}")
    print(f"TOTAL\t{sum(x['dur'] for x in data):.1f}")
    if docs:
        dst = docs / "audio" / "pitch"
        dst.mkdir(parents=True, exist_ok=True)
        for x in data:
            shutil.copyfile(out / f"{x['n']}.mp3", dst / f"{x['n']}.mp3")
        (dst / "timing.js").write_text(
            "/* make_voice.py가 만든 파일: 문장별 음성 길이(초)와 낱말 시작 시각 [초, 글자 위치] */\n"
            "window.PITCH_TIMING = " + json.dumps(data, ensure_ascii=False) + ";\n", encoding="utf-8")
        print("copied to", dst)

asyncio.run(main())
