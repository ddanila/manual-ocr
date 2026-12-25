"""PP-OCRv5 region detection and East Slavic line recognition adapted from EMURAL."""

import itertools
import re

import cv2
from rapidocr import EngineType, LangRec, ModelType, OCRVersion, RapidOCR


def initialize(models):
    global engine
    cv2.setNumThreads(1)
    engine = RapidOCR(
        params={
            "Global.use_cls": False,
            "Global.text_score": 0.3,
            "Global.max_side_len": 3200,
            "EngineConfig.openvino.inference_num_threads": 1,
            "EngineConfig.openvino.enable_cpu_pinning": False,
            "Det.engine_type": EngineType.OPENVINO,
            "Rec.engine_type": EngineType.OPENVINO,
            "Rec.rec_batch_num": 1,
            "Det.ocr_version": OCRVersion.PPOCRV5,
            "Rec.ocr_version": OCRVersion.PPOCRV5,
            "Det.model_type": ModelType.MOBILE,
            "Rec.model_type": ModelType.MOBILE,
            "Det.model_path": str(models / "ch_PP-OCRv5_det_mobile.onnx"),
            "Rec.model_path": str(models / "eslav_PP-OCRv5_rec_mobile.onnx"),
            "Rec.lang_type": LangRec.ESLAV,
            "Det.limit_side_len": 1440,
            "Det.limit_type": "max",
        }
    )


def rows(lines):
    """Join fragments at the same baseline without flattening table rows."""
    boxes = []
    for line in lines:
        x, y = zip(*line["box"])
        text = line["text"].strip()
        if text:
            boxes.append((min(x), min(y), max(x), max(y), text, line["score"]))
    row = []
    for box in sorted(boxes, key=lambda b: b[1] + b[3]):
        if row:
            _, top, _, bottom, *_ = row[0]
            if abs((box[1] + box[3]) - (top + bottom)) > 0.85 * min(
                bottom - top, box[3] - box[1]
            ):
                yield sorted(row)
                row = []
        row.append(box)
    if row:
        yield sorted(row)


def refine(gray, lines):
    """Retry split prose as one image, preserving separate table cells."""
    result = []
    for row in rows(lines):
        x = min(b[0] for b in row)
        y = min(b[1] for b in row)
        right = max(b[2] for b in row)
        bottom = max(b[3] for b in row)
        original = " ".join(b[4] for b in row)
        if (
            len(row) > 1
            and len(re.findall("[А-Яа-яЁё]", original)) >= 15
            and not re.search(r"\d{3}", original)
            and all(b[0] - a[2] < bottom - y for a, b in itertools.pairwise(row))
        ):
            crop = gray[max(y, 0) : bottom, max(x, 0) : right]
            res = engine(cv2.cvtColor(crop, cv2.COLOR_GRAY2BGR), use_det=False)
            if res.txts:
                text = " ".join(res.txts[0].split())
                score = float(res.scores[0])
                weighted = sum(len(b[4]) * b[5] for b in row) / sum(
                    len(b[4]) for b in row
                )
                if (
                    score > weighted
                    and 0.9 <= len(text) / len(original) <= 1.1
                    and score >= 0.85
                ):
                    row = [(x, y, right, bottom, text, round(score, 5))]
        result.append(row)
    return result


def read(image, models):
    initialize(models)
    gray = cv2.imread(str(image), cv2.IMREAD_GRAYSCALE)
    if gray is None:
        raise ValueError(f"Cannot read {image}")
    result = engine(cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR), use_det=True)
    lines = []
    if result.txts:
        for box, text, score in zip(
            result.boxes, result.txts, result.scores, strict=True
        ):
            lines.append(
                {
                    "box": box.round().astype(int).tolist(),
                    "text": text,
                    "score": round(float(score), 5),
                }
            )
    grouped = refine(gray, lines)
    text = "\n".join(" ".join(b[4] for b in row) for row in grouped)
    return text, {"shape": gray.shape, "lines": lines, "rows": grouped}
