import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from examples import iskra_reference
from manual import distance, normalize, prepare, score


class Tests(unittest.TestCase):
    def test_distance(self):
        for a, b, n in [
            ("", "abc", 3),
            ("kitten", "sitting", 3),
            ("0100", "010", 1),
            ("Н", "H", 1),
        ]:
            self.assertEqual(distance(a, b), n)
            self.assertEqual(distance(b, a), n)

    def test_prose(self):
        self.assertEqual(normalize("ЭЦ-\nВМ  «Урал»"), "ЭЦВМ «Урал»")
        self.assertEqual(score("ЭЦВМ «Урал»", "ЭцВМ Урал»", True)["edits"], 2)
        self.assertEqual(score("a-\nb", "ab")["edits"], 2)
        with self.assertRaises(ValueError):
            score("", "a")

    def test_spread(self):
        sample = "[Скан 1]\n[С. 1]\ntext\n[Скан 2]\n[С. 2]\nБИФ\n[С. 3]\nРгИО\n[Скан 3]\nmore"
        self.assertEqual(iskra_reference(sample, 2, 2), "БИФ")
        self.assertEqual(iskra_reference(sample, 2, 3), "РгИО")
        with self.assertRaises(KeyError):
            iskra_reference(sample, 1, 3)

    def test_guardrails(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "trial"
            with self.assertRaises(ValueError):
                prepare(Path(__file__), 1, out, expected="wrong")
            with patch("manual.subprocess.check_output", return_value=b"image"):
                prepare(Path(__file__), 1, out)
                with self.assertRaises(FileExistsError):
                    prepare(Path(__file__), 1, out)


class ReviewTests(unittest.TestCase):
    def test_numeric(self):
        from review import align

        diffs = list(align("А\n0011 37 0000", "A\n011 37 0000 φ"))
        self.assertEqual(diffs[0]["anchor"], ["А", "0011"])
        self.assertEqual(diffs[-1]["reading"], ["φ"])
        self.assertEqual(diffs[-1]["line"], 2)

    def test_empty(self):
        from review import align

        self.assertEqual(next(align("", "00"))["offset"], 0)
        self.assertEqual(list(align("1  2", "1\n2")), [])


class QuorumTests(unittest.TestCase):
    def test_quorum(self):
        from quorum import vote

        a = "адрес РгА равен 100"
        draft, rows = vote({"qwen8": a, "gemma": a, "ppocr": a})
        self.assertEqual((" ".join(draft), rows), (a, []))
        # One family agreeing with itself is not a quorum.
        same = {"qwen8": a, "qwen8-top": a, "qwen8-bottom": a}
        self.assertEqual(len(vote(same)[1]), 4)
        # Two families settle a word but not a name or number.
        rows = vote({"qwen8": a, "qwen8-top": a, "gemma": a})[1]
        self.assertEqual([(r[1], r[3]) for r in rows], [("РгА", 2), ("100", 2)])

    def test_strict(self):
        from quorum import vote

        # Loose alignment merges О and 0. A number still needs an exact match.
        rows = vote({"qwen8": "код 1О0", "gemma": "код 100", "ppocr": "код 100"})[1]
        self.assertEqual([(r[2], r[3], r[4]) for r in rows], [("100", 2, "strict")])
        # Latin and Cyrillic capitals look the same on paper.
        self.assertEqual(
            vote({"qwen8": "код РА1", "gemma": "код PA1", "ppocr": "код РА1"})[1], []
        )

    def test_gaps(self):
        from quorum import vote

        readings = {"qwen8": "б в", "gemma": "а б в", "ppocr": "а б в"}
        draft, rows = vote(readings)
        self.assertEqual(draft, ["б", "в"])
        self.assertEqual((rows[0][0], rows[0][4]), (0, "missing"))

    def test_deletion(self):
        from quorum import vote

        readings = {"qwen8": "а ША б", "gemma": "а б", "ppocr": "а б"}
        self.assertEqual(vote(readings)[0], ["а", "ША", "б"])
        draft, rows = vote({**readings, "uocr": "а б"})
        self.assertEqual(draft, ["а", "б"])
        self.assertEqual(len(rows), 1)

    def test_crop_abstains(self):
        from quorum import vote

        a = "один два три четыре"
        readings = {"qwen8": a, "gemma": a, "ppocr": a, "qwen8-top": "один два"}
        self.assertEqual(vote(readings)[1], [])

    def test_cut_answer(self):
        import quorum

        with TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / "input.png").write_bytes(b"image")
            checksum = quorum.manual.digest(out / "input.png")
            (out / "source.json").write_text(f'{{"image_sha256": "{checksum}"}}')
            with (
                patch("quorum.ollama_digest", return_value="0"),
                patch("quorum.ollama", return_value=("а а а", "length", {})),
            ):
                quorum.read(out, "qwen8")
            self.assertTrue((out / "qwen8/runaway.txt").exists())
            self.assertFalse((out / "qwen8/text.txt").exists())
            with self.assertRaises(ValueError):
                quorum.report(out)
