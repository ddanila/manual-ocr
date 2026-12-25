"""Prepare known samples without running inference."""

import argparse
import re
from pathlib import Path

from manual import prepare


def iskra_reference(text, scan, page):
    sections = re.split(r"(?m)^\[Скан (\d+)\]\s*$", text)
    scans = dict(zip(sections[1::2], sections[2::2], strict=True))
    pages = re.split(r"(?m)^\[С\. (\d+)\]\s*$", scans[str(scan)])
    return dict(zip(pages[1::2], pages[2::2], strict=True))[str(page)].strip()


def example(name, folder, out):
    if name == "iskra":
        src = folder / "3.030.002 ТО.djvu"
        ref = iskra_reference((folder / "OCR.txt").read_text(encoding="utf-8"), 25, 45)
        prepare(
            src,
            25,
            out,
            crop="840x1160+840+0",
            expected="f66d5ef0b0ae7899ac4dad9583640b95df43a9f60f10bb30e59fda7cc9c504c7",
        )
    else:
        src = folder / "zhdanyuk_ural_pult.djvu"
        ref = (
            (folder / "wiki/zhdanyuk_pult.md")
            .read_text(encoding="utf-8")
            .split("---")[1]
            .strip()
        )
        prepare(
            src,
            3,
            out,
            width=960,
            crop="960x500+0+0",
            expected="4c0a23913afcdd4e7c562de501ad048d03029abf70bafee5bdbf12b579d7da84",
        )
    (out / "reference.txt").write_text(ref + "\n", encoding="utf-8")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("name", choices=["iskra", "ural"])
    p.add_argument("folder", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    example(a.name, a.folder, a.out)
