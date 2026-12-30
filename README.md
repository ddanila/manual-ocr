# manual-ocr

Run one page of a Russian technical manual through local OCR and compare
the reading with a checked transcription. The first examples cover the
Ural control panel and Iskra-1256 logic unit. See [measurements and limitations](FINDINGS.md).

Use Python 3.11 or later, DjVuLibre (`ddjvu`) and ImageMagick (`convert`).
Only the PP-OCR backend needs Python packages. Scans, weights and run
directories stay local. The scripts do not download models.

## Prepare a trial

From this checkout, using the [Ural reference folder](https://github.com/ddanila/emural/tree/master/reference)
with its local DjVu and offline wiki, or the [Iskra manual on main](https://github.com/ddanila/iskra-1256-schematics/tree/main/Документация/3.030.002%20ТО),
run the applicable example.

```sh
python3 examples.py ural ../emural/reference runs/ural
python3 examples.py iskra '../iskra-1256/third_party/schematics/Документация/3.030.002 ТО' runs/iskra
```

These commands check the edition, extract the reference and render an image.
Inspect `input.png` before inference. Only the image goes to the model.
Iskra scan 25 contains printed page 45 on the right. The example crops that
half and extracts its section of `OCR.txt`. Ural uses the first passage
between dividers in `wiki/zhdanyuk_pult.md`.

For a different DjVu, use a one-based scan number. Cropping follows resizing.

```sh
python3 manual.py prepare book.djvu 3 runs/sample --width 960 --crop 960x500+0+0
```

## Read and compare

[Install the desired backend](SETUP.md) once. Run either or both commands
below, then score the available readings.

```sh
python3 manual.py read runs/ural qwen
.venv/bin/python manual.py read runs/ural ppocr
python3 manual.py score runs/ural/reference.txt runs/ural/*/text.txt --prose
```

For the longer Iskra list, use `python3 manual.py read runs/iskra qwen --tokens 1200`
and omit `--prose` when scoring. Check the last line for truncation.
The default output limit is 420 tokens with a 2048-token context.
Use smaller crops if a page exceeds the context.

Each trial records the input checksum, rendering parameters and image hash.
The backend subdirectory holds text, wall time and weight hashes, plus
region coordinates for PP-OCR or command and diagnostic log for Qwen.
Use a fresh output directory to repeat a trial. Existing readings are
never overwritten.

The score is Levenshtein edits divided by reference characters. By default
only leading and trailing whitespace is stripped. Prose mode also collapses
whitespace and joins words split by a hyphen and newline. That can erase a
meaningful hyphen. Case, punctuation and lookalike scripts remain distinct.
The JSON differences use zero-based offsets into the scored reference and
are for review. Their grouping may differ from the minimum edit path.

Check uncertain readings against the scan. Make corrections in the owning
project after review. Keep raw readings unchanged.

## Quorum of local engines

Use this for pages where names and numbers matter. Five engines from
different model families read the same `input.png`, then vote on each word.

```sh
.venv/bin/python quorum.py read runs/iskra     # resumable, one pass at a time
python3 quorum.py vote runs/iskra              # consensus.txt and check.tsv
python3 quorum.py vote runs/iskra --skip glm   # what does one pass add?
```

| Pass | Family | Engine |
| --- | --- | --- |
| `qwen8` | qwen | `qwen3-vl:8b-instruct` in Ollama, whole image; the anchor |
| `uocr` | uocr | Unlimited-OCR in a llama.cpp server |
| `glm` | glm | GLM-OCR in a second llama.cpp server |
| `ppocr` | ppocr | PP-OCRv5 East Slavic |
| `tesseract` | tesseract | Tesseract, Russian model |

Choose a subset with `--passes`. An existing `qwen` reading from `manual.py`
votes too, as part of the qwen family. So do the optional passes `gemma`,
`qwen8-top` and `qwen8-bottom`, which [cost more than they add](FINDINGS.md#which-passes-earn-their-time). [Setup](SETUP.md#quorum-engines) is needed once.

Rules:

- Each family has one vote. Several passes of one model misread alike, so
  their agreement proves nothing.
- A word needs two families. A name or number needs three.
- Names and numbers must also match in case and in pairs such as 0/О and 3/З.
  Latin and Cyrillic lookalikes count as equal. `--strict` changes the pattern.
- Dropping a word needs three families. Text missing from the anchor is
  listed when two families see it, but is not inserted.
- The prompt gives no sample names. Listing expected abbreviations makes
  models return them. Keep this rule when supplying `--prompt`.
- Answers cut at the token limit are retried once with a repeat penalty,
  then saved as `runaway.txt` and excluded.

`consensus.txt` is a draft without line breaks. **An accepted word can still
be wrong**, so check every name and number against the scan before
publishing, starting with `check.tsv`. The vote suits prose and
lists. For wide tables, sideways pages and formulas, first turn the page
upright and cut it into rows or cells. See the [quorum results](FINDINGS.md#quorum-voting).

## Development

Run `python3 -m unittest -v` without models or scans. The PP-OCR adapter
derives from [EMURAL's scanner](https://github.com/ddanila/emural/blob/958cebdec52ee2a17ba1019aa90a91cd89e64c58/reference/recognize.py).
The [full-volume PDF exporter](https://github.com/ddanila/emural/blob/958cebdec52ee2a17ba1019aa90a91cd89e64c58/reference/export_ocr.py)
and book-specific orientation rules remain in EMURAL.

Code is distributed under [GPL v3](LICENSE). Models and manuals retain their
own terms and are not distributed here.

## Build a disagreement queue

Supply plain UTF-8 readings of the same region. The first file anchors
line numbers and zero-based character offsets. Additional files may include
a matched passage from a full page, a crop, or historical OCR. Keep page
and crop identities in the input paths.

```sh
python3 review.py runs/ural/ppocr/text.txt runs/ural/qwen/text.txt > runs/ural/queue.json
```

The queue records input hashes and each difference in context. Alignment
ignores whitespace but preserves leading zeros, punctuation and script
differences. Inspect the image even when all readings agree. For wide
tables, compare individual rows. `review.py` never votes or rewrites a source.
Reuse the files in an existing trial to resume review. After an interrupted
`manual.py` read, move the incomplete backend directory aside before retrying.

For sideways rows use `prepare --clockwise`. Coordinates refer to the
image **after** resizing and clockwise rotation. See the [technical
benchmark](FINDINGS.md#two-numerical-strips) for examples.
