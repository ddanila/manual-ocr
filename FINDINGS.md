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
