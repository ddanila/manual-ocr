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
