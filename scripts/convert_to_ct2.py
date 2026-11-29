"""Convert a Hugging Face Whisper fine-tune into a CTranslate2 model faster-whisper can load.

Run with the converter's extra packages added just for this command (they are not project deps):

    uv run --with transformers --with "torch>=2.6" python scripts/convert_to_ct2.py <hf_dir> <out_dir>

torch>=2.6 matters: it loads .bin weights with weights_only=True, so a pickle file from a
third-party model cannot run code during loading.
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path


def main() -> int:
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    from ctranslate2.converters import TransformersConverter

    # Whisper tokenizer and feature-extractor files faster-whisper reads next to model.bin.
    copy = [f for f in ("tokenizer.json", "preprocessor_config.json", "vocabulary.json")
            if (src / f).exists()]
    TransformersConverter(str(src), copy_files=copy).convert(str(out), quantization="float16", force=True)
    if not (out / "tokenizer.json").exists():
        # Older fine-tunes ship only vocab.json/merges.txt; build tokenizer.json from them.
        from transformers import WhisperTokenizerFast

        WhisperTokenizerFast.from_pretrained(str(src)).backend_tokenizer.save(str(out / "tokenizer.json"))
    if not (out / "preprocessor_config.json").exists() and (src / "preprocessor_config.json").exists():
        shutil.copy(src / "preprocessor_config.json", out)
    print(f"Converted {src} -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
