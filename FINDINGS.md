# OCR trials

## Ural control-panel manual, scan 3

The test covers two Russian paragraphs in Zhdanyuk's 1961 manual.
The reference comes from the [wiki transcription](https://github.com/starling13/emural/wiki/zhdanyuk_pult)
at wiki revision `4ea0e04ec1cab3adfe06f60cda15bc14713c00f6`. There are
469 characters after joining printed word breaks and normalizing whitespace.
The scan was visually checked. The comparison preserves punctuation and case.

| Reading | Input | Edits | Character error rate | Seconds |
| --- | --- | ---: | ---: | ---: |
| Qwen3-VL-4B | 960 × 500 crop | 0 | 0% | 34.160 and 67.084 |
| PP-OCRv5 | Same crop | 1 | 0.21% | 2.748 |
| PP-OCRv5 | Full 1308 × 2367 scan | 2 | 0.43% | 3.612 |
| Tesseract 5.5.0 Russian, archived comparison | Full scan | 0 | 0% | Unrecorded |

The CPU was a Ryzen 5 5600G. Qwen used llama.cpp b13710, six threads,
temperature zero and no warmup. The two Qwen runs used pixel-identical
images. Elapsed times include loading the model and exclude downloads
and page preparation. Machine load was uncontrolled.

Qwen reflowed the paragraphs despite a request to keep printed lines.
PP-OCR omitted the opening guillemet in «Урал» on both inputs and
lowercased Ц in ЭЦВМ on the full scan. One short passage cannot establish
a model ranking or a throughput estimate for whole books. In particular,
binary tables and schematic lettering were problematic in the earlier
[Ural PP-OCR run](https://github.com/ddanila/emural/tree/958cebdec52ee2a17ba1019aa90a91cd89e64c58/reference).
Tesseract is retained only as a historical comparison.

## Iskra-1256 logic unit, printed page 45

The [Iskra review record](https://github.com/ddanila/iskra-1256-schematics/blob/6749c4c3f8a7d5751302bee5dd6a17efa2816667/Документация/3.030.002%20ТО/README.md)
describes comparisons across Qwen3-VL on a full page and two crops,
Gemma 3, Unlimited-OCR, PP-OCR and Tesseract. A majority could be wrong,
especially on signal labels. The original local voting scripts are absent
from that revision.

The shared example verifies the DjVu digest, crops the right page of scan
25 and extracts the matching abbreviation list. The crop and reference
selection were checked. No new Iskra inference is claimed. The reviewed
text corrects two source misprints and preserves a duplicate РгИО row.
A literal reading may differ from that edited text. Check disagreements
against the image before changing any designation.

## Two numerical strips

The following inputs use the same local Ural editions as the
[scan register](https://github.com/ddanila/emural/tree/master/reference).
Run the commands from this repository and use the read and review commands
in the README on each trial.

```sh
python3 manual.py prepare ../emural/reference/zhdanyuk_ural_pult.djvu 13 runs/decimal --width 1240 --crop 960x65+120+975
python3 manual.py prepare ../emural/reference/tu2.djvu 34 runs/binary --width 930 --clockwise --crop 765x42+415+164
```

The Qwen output limit was 70 tokens. Both engines saw identical pixels
within each trial. The metric counts character edits including spaces
and punctuation after trimming outer whitespace.

| Input | Checked characters | PP-OCR edits | Qwen edits |
| --- | ---: | ---: | ---: |
| Zhdanyuk p. 12, decimal digits in binary groups | 47 | 0 | 0 |
| Volume 2 p. 33, first memory operand | 48 | 10 | 30 |

The first strip reads `1,1001 0011 0111 0110 1000 1001 0100 0011 0010.`
The second uses typewritten I-shaped ones. The digit reference, checked
against the following register row, is
`0,11 101 010 101 101 001 000 011 101 111 100 110`.
Substituting ASCII I→1 and O→0 only for diagnosis leaves two PP-OCR edits
and one Qwen edit. Qwen still reads the penultimate triad as 000 where
the repeated operand shows 100. No translation of lookalikes is applied
by the scorer. Numeric review needs an independent check of group lengths
and bit values even when prose recognition is excellent.

Several wider readings were interrupted under load. The completed Qwen
runs took 114 s and 163 s respectively, with other CPU work in progress.
Use these results for error analysis only. They are unsuitable for
predicting sustained throughput.

## Quorum voting

The voting scripts from the Iskra-1256 work were generalized into `quorum.py`
and replayed on their cached readings: 34 pages of two manuals, 5782 anchor
words. The original flagged 739 words. The new version flags all of those and
97 more, and lists 17 places where the anchor missed text. The additions
come from exact matching of names and numbers, which the original described
but did not enforce, and from reporting text that only two families saw.

Iskra printed page 45 has a transcription checked against the scan. Its
archived Tesseract text is that transcription, so Tesseract was left out.
The other six passes gave 202 words, with 33 rows to check.

| Reading | Edits in 1373 characters |
| --- | ---: |
| Qwen3-VL-8B, whole page | 13 |
| Quorum draft | 12 |
| Unlimited-OCR | 69 |
| Gemma 3 12B | 146 |
| PP-OCRv5 | 337 |

The draft is barely better than the best single model. The value is
the review list: it contained 10 of the 12 places where Qwen differed from
the checked text. The other two, ШФА read as ША and Выз read as Внз, **passed
the quorum with a wrong reading**. This is one page; do not extrapolate a rate.

Dropping passes on four pages (975 words) with the original scripts:

| Left out | Flagged words |
| --- | ---: |
| Nothing | 118 |
| PP-OCR | 134 |
| Tesseract | 134 |
| Gemma | 153 |
| Unlimited-OCR | 176 |
| Both Qwen crops | 235 |

More flags mean more review work, not more errors found.

A live run of all seven passes on a 1640 × 560 crop of page 45 took 76 s
of recognition on an M3 Pro. Whole pages took about 4.5 minutes earlier.

The numbers above describe the first version, which counted passes. The next
section replaced that rule.

### Which passes earn their time

The Qwen passes were one model used three times: the whole page and two
overlapping crops. On 34 cached pages the crops agreed with the whole page
on 96% and 93% of the words they covered. When they differed, other engines
backed the crop more often (145 words against 86), so crops do fix some
errors. Their extra votes were the problem: with "three passes from two
families" they settled a word with a single outside vote. Both wrong
names accepted on page 45 went through that way.

`quorum.py` now counts families, two for words and three for names and numbers:

| Set, same cached pages | Flags on 34 pages | Page 45 flags | Qwen errors caught |
| --- | ---: | ---: | ---: |
| All seven passes | 1096 | 48 | 10 of 12 |
| Without both Qwen crops | 1084 | 48 | 10 of 12 |
| Without Gemma | 1787 | 66 | 10 of 12 |
| Without Unlimited-OCR | 1673 | 64 | 9 of 12 |

Under this rule the crops are redundant. Another family is not.
Three families for every word caught 12 of 12, with 75 flags on that page
and 1672 in total. Page 45 is the only page with a checked reference, so
differences of one or two errors mean little.

New candidates on the same page, whole image, M3 Pro:

| Model | Runtime | Seconds | Edits in 1373 |
| --- | --- | ---: | ---: |
| Qwen3-VL-8B, 4-bit | Ollama 0.33.3 | 63 and 103 | 17 |
| Qwen3-VL-8B, 4-bit | Ollama 0.40.26 | 46 | 18 |
| Qwen3-VL-8B, 4-bit | mlx-vlm 0.8.6 | 49 | 18 |
| Qwen3.5-9B | Ollama 0.33.3 | 79 | 25 |
| GLM-OCR, Q8 | llama.cpp | 25 | 68 |
| Unlimited-OCR, Q8 | llama.cpp | 9 | 69 |
| PaddleOCR-VL-1.8 | llama.cpp | 8 | 125 |
| Gemma 3 12B | Ollama 0.33.3 | 50 | 277 |

GLM-OCR replaced Gemma: half the time, 1.4 GB instead of 8 GB and fewer
errors. In the vote it cut page 45 flags from 48 to 37 and caught 9 instead
of 10. PaddleOCR-VL is a cheap candidate for a further family.

Halving the page image cut Qwen to 31 s but raised its edits from 17 to 72.
At 70% it took 37 s with 23 edits. Keep the 2x enlargement.

Timings are single runs with uncontrolled load. The two Ollama timings show
the spread. MLX was faster than Ollama 0.33.3 here and equally accurate.

Use Ollama 0.40.26 or later. It closed that gap, still running this model on
its bundled llama.cpp. The full-page prompt fell from 4096 to 2221 tokens,
so it scales large images down further. On printed page 20 some words improved
(ПЗУ, Стэк) and others got worse (ЦИКЛ, разряда). Readings differ between
versions, so compare models only within one version.

### Lessons from other local projects

- Crop before raising the resolution. On one dense Russian spread, paragraph
  crops fixed both known errors at 300 dpi and 600 dpi added nothing.
- Crop number tables into columns or half-tables. Whole pages of a
  handwritten octal listing came back with misaligned columns. Even with
  crops, 57 of 448 rows differed from the reviewed values.
- Valid syntax does not prove a digit. Use group lengths, checksums or
  recalculation where the source allows it.
- Turn sideways pages upright. Unrotated ones sent Qwen into repetition loops.
- Joining pages to repair page breaks worked for two or three pages with
  Qwen3-VL-30B. Four pages produced invented text.
- Models silently correct the source. Qwen changed a typist's М06 to the
  expected М07, while Unlimited-OCR kept it.
- Engines that answer in Latin letters write И03 as H03. Two families can
  then agree on the wrong letter. Fold such pairs only where the notation
  rules out the other letter.
- Word voting fails on logic formulas, because each engine writes and joins
  the operators differently.
