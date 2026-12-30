# Local model setup

The working machine is an Apple Silicon Mac: start with
[Quorum engines](#quorum-engines). The PP-OCRv5 commands work on both
systems. The Qwen3-VL-4B section is a record of the Linux benchmark.
Run commands from the repository root. Only setup needs
network access. Existing model directories can be supplied with `--models`
and a local llama.cpp executable with `--cli`. Each reading checks its model
files against the committed SHA-256 manifest before inference.

## PP-OCRv5

The detector and East Slavic recognizer run on CPU with OpenVINO.
The hashes come from RapidOCR 3.10.1's model manifest.

```sh
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
mkdir -p models
base=https://www.modelscope.cn/models/RapidAI/RapidOCR/resolve/v3.10.0/onnx/PP-OCRv5
curl -fSL --output-dir models -O "$base/det/ch_PP-OCRv5_det_mobile.onnx"
curl -fSL --output-dir models -O "$base/rec/eslav_PP-OCRv5_rec_mobile.onnx"
(cd models && sha256sum -c ../ppocr.sha256)
```

PP-OCR retries nearby fragments of Russian prose as a single line.
It keeps the second reading only when its confidence rises to at least
0.85 and its length stays within 10% of the original. Raw detections and
selected rows remain available in `regions.json`.

## Qwen3-VL

The benchmark used [Qwen3-VL-4B-Instruct](https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct-GGUF)
with the Q4_K_M language model and Q8_0 projector. The following commands
fetch about 3 GB and the Ubuntu x86-64 build of llama.cpp.

```sh
set -e
mkdir -p models/bin
base=https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct-GGUF/resolve/1cd86afb9a95c410a6038ab3b40d8b578c892266
curl -fSL --output-dir models -O "$base/Qwen3VL-4B-Instruct-Q4_K_M.gguf"
curl -fSL --output-dir models -O "$base/mmproj-Qwen3VL-4B-Instruct-Q8_0.gguf"
(cd models && sha256sum -c ../qwen.sha256)
curl -fSL -o models/runtime.tar.gz https://github.com/ggml-org/llama.cpp/releases/download/b13710/llama-b13710-bin-ubuntu-x64.tar.gz
echo '6ba5cdcfdaba4168a839c376a87619314eaa0fa2722d8e2653572556d8387c1c  models/runtime.tar.gz' | sha256sum -c
tar -xzf models/runtime.tar.gz --strip-components=1 -C models/bin
```

## Quorum engines

These steps were checked on an Apple M3 Pro with 36 GB of memory, Python 3.14
and Homebrew. PP-OCRv5 works there with the commands above. If uv is missing,
use `python3 -m venv .venv` and `.venv/bin/pip install -r requirements.txt`.
Use `shasum -a 256 -c` where `sha256sum` is missing.

```sh
ollama pull qwen3-vl:8b-instruct
```

Ollama must be running on port 11434. Each reading records the model digest.

Tesseract needs `rus.traineddata`. Give its folder with `--tessdata` or the
`TESSDATA` variable if it is not in the default location.

Unlimited-OCR and [GLM-OCR](https://huggingface.co/ggml-org/GLM-OCR-GGUF) run in
separate terminals while the passes are being read:

```sh
llama-server --jinja --special -m Unlimited-OCR-Q8_0.gguf \
  --mmproj mmproj-Unlimited-OCR-F16.gguf \
  --host 127.0.0.1 --port 8089 -c 16384 --temp 0 -np 1 --cache-ram 0
llama-server --jinja -m GLM-OCR-Q8_0.gguf --mmproj mmproj-GLM-OCR-Q8_0.gguf \
  --host 127.0.0.1 --port 8090 -c 16384 --temp 0 -np 1 --cache-ram 0
```

`--cache-ram 0` matters for batches. By default `llama-server` keeps old
prompts in up to 8 GB of memory per server, and OCR never reuses them. Ollama
runs the same server. For a long batch, start a separate instance with the
cache off and point `quorum.OLLAMA` at it:

```sh
LLAMA_ARG_CACHE_RAM=0 OLLAMA_HOST=127.0.0.1:11435 ollama serve
```

On 40 pages the three servers grew to 30 GB with the cache. Without it they
stayed at 1.9 GB (Unlimited-OCR), 1.6 GB (GLM-OCR) and 3.3 GB (Qwen3-VL-8B)
of process footprint, which leaves out most of the memory-mapped weights.

The tested files have these SHA-256 hashes:

```text
4f28c295e1fcf67a97488e356f2b4372da4702b77fdfad0fa138b5821325743c  mmproj-Unlimited-OCR-F16.gguf
234c36f679a3768f5564e9e02c2c1deacbd5677b9c8558a57133f1813f6dd3b8  Unlimited-OCR-Q8_0.gguf
45bc244a6446aff850521dc41f18bc8d7105ad5f0c2c8c28af04e7cc4f4d50b1  GLM-OCR-Q8_0.gguf
9c4b58e33e316ed142eb5dcb41abec3844d3e6e5dc361ffb782c3fa9d175141f  mmproj-GLM-OCR-Q8_0.gguf
```

Leave out an engine that is not installed, for example
`--passes ppocr,tesseract,qwen8,glm`.
