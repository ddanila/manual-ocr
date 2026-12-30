"""Read one region with several independent local engines and vote per word.

Each model family has one vote, however many passes it makes. Words need two
families, names and numbers three. The result is a draft: everything below
quorum is listed for a check against the scan.
"""

import argparse
import base64
import csv
import difflib
import json
import os
import re
import subprocess
import time
import unicodedata
import urllib.request
from collections import Counter
from pathlib import Path

import manual

OLLAMA = "http://127.0.0.1:11434"
# llama.cpp servers: pass engine -> address and the prompt its model expects
SERVERS = {
    "uocr": ("http://127.0.0.1:8089", "document parsing."),
    "glm": ("http://127.0.0.1:8090", "OCR:"),
}
# No example names or abbreviations: a prior in the prompt comes back as a reading.
PROMPT = """Перепиши текст с этого изображения дословно. Это распознавание текста, а не пересказ.
Сохраняй абзацы и нумерацию пунктов. Каждый элемент перечня пиши с новой строки. Сокращения, обозначения, формулы и числа переписывай точно по буквам и цифрам, не исправляй, не расшифровывай и не заменяй похожими. Таблицы оформляй как Markdown. Нечитаемое место помечай [?], не угадывай. Выведи только текст."""

# pass: (family, engine, model, vertical part of the image)
PASSES = {
    "qwen8": ("qwen", "ollama", "qwen3-vl:8b-instruct", None),
    "qwen8-top": ("qwen", "ollama", "qwen3-vl:8b-instruct", (0, 0.58)),
    "qwen8-bottom": ("qwen", "ollama", "qwen3-vl:8b-instruct", (0.42, 1)),
    "gemma": ("gemma", "ollama", "gemma3:12b", None),
    "uocr": ("uocr", "uocr", "Unlimited-OCR", None),
    "glm": ("glm", "glm", "GLM-OCR", None),
    "ppocr": ("ppocr", "ppocr", None, None),
    "tesseract": ("tesseract", "tesseract", None, None),
    "qwen": ("qwen", "llama.cpp", None, None),  # written by manual.py read
}
FAMILY = {name: p[0] for name, p in PASSES.items()}
CROPS = {name for name, p in PASSES.items() if p[3]}
DEFAULT = "ppocr,tesseract,qwen8,glm,uocr"

SCRIPT = str.maketrans("aeopcxkmtbhyurnAEOPCXKMTBHY", "аеорсхкмтвнуигпАЕОРСХКМТВНУ")
FOLD = str.maketrans("il|зoоёйъ—–−→«»“”", '111300еиь--->""""')
STRICT = r"\d|^\W*[А-ЯЁA-Z]{2,}|^\W*[А-ЯЁA-Z][а-яёa-z]{1,2}[А-ЯЁA-Z]"


def post(url, body):
    request = urllib.request.Request(
        url, json.dumps(body).encode(), {"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=3600) as response:
        return json.load(response)


def ollama(model, image, prompt, penalty=1.0):
    """Return text, completion reason and the options used."""
    options = {
        "temperature": 0,
        "num_ctx": 16384,
        "num_predict": 3500,
        "repeat_penalty": penalty,
        "repeat_last_n": 256,
    }
    r = post(
        OLLAMA + "/api/chat",
        {
            "model": model,
            "stream": False,
            "keep_alive": "10m",
            "think": False,
            "options": options,
            "messages": [{"role": "user", "content": prompt, "images": [image]}],
        },
    )
    if r.get("done_reason") == "length" and penalty == 1.0:
        return ollama(model, image, prompt, 1.2)  # one retry for a repetition loop
    return r["message"]["content"], r.get("done_reason"), options


def ollama_digest(model):
    with urllib.request.urlopen(OLLAMA + "/api/tags", timeout=30) as response:
        for m in json.load(response)["models"]:
            if m["name"] == model:
                return m["digest"]
    raise ValueError(f"{model} is not installed in Ollama")


def server(engine, image):
    url, prompt = SERVERS[engine]
    options = {"temperature": 0, "max_tokens": 6000, "repeat_penalty": 1.0}
    content = [
        {
            "type": "image_url",
            "image_url": {"url": "data:image/png;base64," + image},
        },
        {"type": "text", "text": prompt},
    ]
    r = post(
        url + "/v1/chat/completions",
        {**options, "messages": [{"role": "user", "content": content}]},
    )["choices"][0]
    return r["message"]["content"], r.get("finish_reason"), options


def part(image, span):
    """Overlapping crop, enlarged so the model sees more pixels per letter."""
    size = subprocess.check_output(["identify", "-format", "%w %h", str(image)])
    width, height = map(int, size.split())
    top, bottom = int(height * span[0]), int(height * span[1])
    return subprocess.check_output(
        ["convert", str(image), "-crop", f"{width}x{bottom - top}+0+{top}"]
        + ["+repage", "-resize", "150%", "png:-"]
    )


def read(out, name, models=Path("models"), prompt=PROMPT, tessdata=None):
    """Save one completed reading. Cut answers are kept but never vote."""
    result = out / name
    if result.exists():
        print(name, "already read")
        return
    family, engine, model, span = PASSES[name]
    if engine == "ppocr":
        manual.read(out, "ppocr", models)
        return
    if engine == "llama.cpp":
        raise ValueError("Use manual.py read for the llama.cpp pass")
    image = out / "input.png"
    source = json.loads((out / "source.json").read_text())
    if manual.digest(image) != source["image_sha256"]:
        raise ValueError("Rendered scan has changed")
    info = {"model": model or engine, "family": family, "part": span}
    start = time.monotonic()
    if engine == "tesseract":
        args = ["tesseract", str(image), "-", "-l", "rus"]
        if tessdata:
            args += ["--tessdata-dir", str(tessdata)]
        text, reason = subprocess.check_output(args).decode(), "stop"
        info["command"] = args
    else:
        data = part(image, span) if span else image.read_bytes()
        encoded = base64.b64encode(data).decode()
        if engine == "ollama":
            info.update(digest=ollama_digest(model), prompt=prompt)
            text, reason, options = ollama(model, encoded, prompt)
        else:
            text, reason, options = server(engine, encoded)
        info["options"] = options
    if not text.strip():
        raise ValueError(f"No recognized text from {name}")
    info.update(finish=reason, seconds=round(time.monotonic() - start, 3))
    result.mkdir()
    manual.write(result / "run.json", info)
    file = "text.txt" if reason != "length" else "runaway.txt"
    (result / file).write_text(text, encoding="utf-8")
    print(name, info["seconds"], "seconds", reason, flush=True)


def shape(token):
    """What is visible on paper: ignore the script and edge punctuation only."""
    t = unicodedata.normalize("NFKC", token).translate(SCRIPT)
    return re.sub(r"[*_`#\\]", "", t).strip('.,;:()[]"«»“”') or t


def norm(token):
    """Loose form for alignment. Also merges case and pairs such as 0/О and 3/З."""
    t = unicodedata.normalize("NFKC", token).translate(SCRIPT)
    t = re.sub(r"[*_`#\\]", "", t.casefold().translate(FOLD))
    return t.strip('.,;:()[]"') or t


def tokens(text):
    text = re.sub(r"^\s*\|?[\s:|-]+\|?\s*$", "", text, flags=re.M)  # table rules
    text = re.sub(r"<\|det\|>.*?<\|/det\|>", " ", text)  # Unlimited-OCR boxes
    text = re.sub(r"<[^>]+>", " ", text).replace("|", " ")
    return [t for t in text.split() if re.search(r"\w", t)]


def vote(readings, anchor="qwen8", family=FAMILY, crops=CROPS, strict=STRICT):
    """Vote on each word of the anchor. Return the draft words and doubtful rows."""
    ref = tokens(readings[anchor])
    keys = [norm(t) for t in ref]
    seen = [{anchor: t} for t in ref]
    gaps = [{} for _ in range(len(ref) + 1)]
    for name, text in readings.items():
        if name == anchor:
            continue
        got = tokens(text)
        ops = difflib.SequenceMatcher(
            None, keys, [norm(t) for t in got], autojunk=False
        ).get_opcodes()
        equal = [op for op in ops if op[0] == "equal"]
        low, high = (equal[0][1], equal[-1][2]) if equal else (0, 0)
        for tag, i, j, k, l in ops:
            if name in crops and not (low <= i and j <= high):
                continue  # a crop abstains outside the part it covers
            if tag == "insert":
                gaps[i][name] = " ".join(got[k:l])
            elif tag == "delete":
                for n in range(i, j):
                    seen[n][name] = ""
            elif j - i == l - k:
                for n in range(j - i):
                    seen[i + n][name] = got[k + n]
            else:  # unequal spans cannot vote word by word; keep for the reviewer
                seen[i][name] = " ".join(got[k:l])

    def context(i):
        return " ".join(ref[max(0, i - 4) : i + 5])

    draft, rows = [], []
    for i in range(len(ref) + 1):
        if len({family[n] for n in gaps[i]}) >= 2:
            support = len({family[n] for n in gaps[i]})
            rows.append([i, "", "", support, "missing", context(i), gaps[i]])
        if i == len(ref):
            break
        groups = {}
        for name, raw in seen[i].items():
            groups.setdefault(norm(raw) if raw else "", []).append(name)
        absent = groups.get("", [])
        if len({family[n] for n in absent}) < 3:
            groups.pop("", None)  # dropping a word also needs a quorum
        key, names = max(
            groups.items(),
            key=lambda g: (len({family[n] for n in g[1]}), anchor in g[1]),
        )
        raw = Counter(seen[i][n] for n in names).most_common(1)[0][0]
        kind = "word"
        agree = names
        if re.search(strict, ref[i]) or re.search(strict, raw):
            # Names and numbers must match in case and in 0/О, 3/З and 1/l.
            kind = "strict"
            forms = {}
            for n in names if raw else []:
                forms.setdefault(shape(seen[i][n]), []).append(n)
            if forms:
                agree = max(forms.values(), key=lambda f: len({family[n] for n in f}))
                raw = next(seen[i][n] for n in agree)
        if raw:
            draft.append(raw)
        support = len({family[n] for n in agree})
        accepted = support >= (3 if kind == "strict" or not raw else 2)
        changed = key != keys[i] or (kind == "strict" and shape(raw) != shape(ref[i]))
        if not accepted or changed:
            rows.append([i, ref[i], raw, support, kind, context(i), seen[i]])
    return draft, rows


def report(out, anchor="qwen8", skip=(), strict=STRICT):
    readings = {}
    for name in PASSES:
        path = out / name / "text.txt"
        if name not in skip and path.exists():
            readings[name] = path.read_text(encoding="utf-8")
    if anchor not in readings:
        raise ValueError(f"The anchor reading {anchor} is missing")
    if len({FAMILY[n] for n in readings}) < 3:
        raise ValueError("A quorum needs readings from three model families")
    draft, rows = vote(readings, anchor, strict=strict)
    (out / "consensus.txt").write_text(" ".join(draft) + "\n", encoding="utf-8")
    with (out / "check.tsv").open("w", newline="", encoding="utf-8") as f:
        table = csv.writer(f, delimiter="\t", lineterminator="\n")
        table.writerow("position anchor voted support kind context readings".split())
        for *row, seen in rows:
            table.writerow([*row, json.dumps(seen, ensure_ascii=False)])
    print(", ".join(readings))
    kinds = Counter(row[4] for row in rows)
    print(len(draft), "words,", len(rows), "to check:", dict(kinds))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    p = sub.add_parser("read", help="run the engines one after another; resumable")
    p.add_argument("out", type=Path)
    p.add_argument("--passes", default=DEFAULT)
    p.add_argument("--models", type=Path, default=Path("models"))
    p.add_argument("--prompt", type=Path, help="UTF-8 file replacing the prompt")
    p.add_argument("--tessdata", type=Path, default=os.environ.get("TESSDATA"))
    p = sub.add_parser("vote", help="write consensus.txt and check.tsv")
    p.add_argument("out", type=Path)
    p.add_argument("--anchor", default="qwen8", choices=PASSES)
    p.add_argument("--skip", default="", help="passes to leave out, comma-separated")
    p.add_argument("--strict", default=STRICT, help="regex for names and numbers")
    a = parser.parse_args()
    if a.action == "vote":
        report(a.out, a.anchor, a.skip.split(","), a.strict)
        return
    names = a.passes.split(",")
    if unknown := set(names) - set(PASSES):
        parser.error(f"Unknown passes: {', '.join(sorted(unknown))}")
    prompt = a.prompt.read_text(encoding="utf-8") if a.prompt else PROMPT
    for name in names:
        read(a.out, name, a.models, prompt, a.tessdata)


if __name__ == "__main__":
    main()
