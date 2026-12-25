"""One-page OCR trials for scanned manuals. No automatic downloads."""

import argparse
import difflib
import hashlib
import json
import os
import re
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROMPT = "Перепиши весь напечатанный русский текст со скана дословно. Сохрани регистр букв, пунктуацию, кавычки, переносы строк и дефисы. Не исправляй текст. Выведи только текст без пояснений."


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def write(path, data):
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def prepare(src, number, out, *, width=None, crop=None, expected=None, clockwise=False):
    if number < 1:
        raise ValueError("Scan numbers start at 1")
    checksum = digest(src)
    if expected and checksum != expected:
        raise ValueError("Source checksum differs from the recorded edition")
    raw = subprocess.check_output(["ddjvu", "-format=pgm", f"-page={number}", src, "-"])
    args = ["convert", "-"]
    if width:
        args += ["-resize", f"{width}x"]
    if clockwise:
        args += ["-rotate", "90"]
    if crop:
        if not re.fullmatch(r"\d+x\d+\+\d+\+\d+", crop):
            raise ValueError("Use WIDTHxHEIGHT+X+Y")
        args += ["-crop", crop, "+repage"]
    png = subprocess.check_output([*args, "-depth", "8", "png:-"], input=raw)
    out.mkdir(parents=True, exist_ok=False)
    image = out / "input.png"
    image.write_bytes(png)
    write(
        out / "source.json",
        {
            "source": src.name,
            "sha256": checksum,
            "scan": number,
            "width": width,
            "clockwise": clockwise,
            "crop": crop,
            "image_sha256": digest(image),
        },
    )


def read(out, model, models, cli=None, tokens=420):
    image = out / "input.png"
    if digest(image) != json.loads((out / "source.json").read_text())["image_sha256"]:
        raise ValueError("Rendered scan has changed")
    files = {}
    for line in (ROOT / f"{model}.sha256").read_text().splitlines():
        checksum, name = line.split()
        if digest(models / name) != checksum:
            raise ValueError(f"Checksum mismatch for {name}")
        files[name] = checksum
    result = out / model
    result.mkdir()
    start = time.monotonic()
    info = {"model": model, "weights": files}
    if model == "qwen":
        weights, projector = files
        args = [
            str(cli),
            "-m",
            str(models / weights),
            "--mmproj",
            str(models / projector),
            "--image",
            str(image),
            "-t",
            "6",
            "-tb",
            "6",
            "-c",
            "2048",
            "-n",
            str(tokens),
            "--temp",
            "0",
            "--no-warmup",
            "-p",
            PROMPT,
        ]
        env = os.environ.copy()
        env["LD_LIBRARY_PATH"] = (
            str(cli.resolve().parent) + os.pathsep + env.get("LD_LIBRARY_PATH", "")
        )
        info.update(command=args, cli_sha256=digest(cli))
        with (result / "stderr.log").open("wb") as log:
            text = subprocess.check_output(args, stderr=log, env=env).decode()
    else:
        import ppocr

        text, boxes = ppocr.read(image, models)
        write(result / "regions.json", boxes)
    if not text.strip():
        raise ValueError("No recognized text")
    info["seconds"] = round(time.monotonic() - start, 3)
    (result / "text.txt").write_text(text, encoding="utf-8")
    write(result / "run.json", info)
    print(result, info["seconds"], "seconds")


def normalize(s):
    return " ".join(re.sub(r"(?<=\w)-[ \t]*\r?\n(?=\w)", "", s).split())


def distance(a, b):
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        row = [i]
        for j, y in enumerate(b, 1):
            row.append(min(row[-1] + 1, prev[j] + 1, prev[j - 1] + (x != y)))
        prev = row
    return prev[-1]


def score(ref, pred, prose=False):
    a, b = (normalize(ref), normalize(pred)) if prose else (ref.strip(), pred.strip())
    if not a:
        raise ValueError("Empty reference")
    changes = [
        {"offset": i, "expected": a[i:j], "observed": b[k:l]}
        for tag, i, j, k, l in difflib.SequenceMatcher(
            None, a, b, autojunk=False
        ).get_opcodes()
        if tag != "equal"
    ]
    edits = distance(a, b)
    return {
        "characters": len(a),
        "edits": edits,
        "cer": edits / len(a),
        "differences": changes,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("source", type=Path)
    p.add_argument("scan", type=int)
    p.add_argument("out", type=Path)
    p.add_argument("--width", type=int)
    p.add_argument("--crop")
    p.add_argument("--clockwise", action="store_true")
    p = sub.add_parser("read")
    p.add_argument("out", type=Path)
    p.add_argument("model", choices=["qwen", "ppocr"])
    p.add_argument("--models", type=Path, default=Path("models"))
    p.add_argument("--tokens", type=int, default=420)
    p.add_argument("--cli", type=Path, default=Path("models/bin/llama-mtmd-cli"))
    p = sub.add_parser("score")
    p.add_argument("reference", type=Path)
    p.add_argument("predictions", nargs="+", type=Path)
    p.add_argument("--prose", action="store_true")
    a = parser.parse_args()
    if a.action == "prepare":
        prepare(
            a.source, a.scan, a.out, width=a.width, crop=a.crop, clockwise=a.clockwise
        )
    elif a.action == "read":
        read(a.out, a.model, a.models, a.cli, a.tokens)
    else:
        ref = a.reference.read_text(encoding="utf-8")
        print(
            json.dumps(
                {
                    str(p): score(ref, p.read_text(encoding="utf-8"), a.prose)
                    for p in a.predictions
                },
                ensure_ascii=False,
                indent=2,
            )
        )


if __name__ == "__main__":
    main()
