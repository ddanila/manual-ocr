# Local model setup

Run these commands from the repository root on Linux. Only setup needs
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
