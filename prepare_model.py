"""Download and verify the small story model used by the application."""

import shutil
from pathlib import Path

from build_windows import (
    ENGINE_SOURCE,
    HF,
    MODEL,
    MODEL_SHA256,
    TOKENIZER,
    TOKENIZER_SHA256,
    fetch,
)


def main():
    root = Path(__file__).resolve().parent
    model_dir = root / "model"
    fetch(model_dir, MODEL, f"{HF}/{MODEL}", MODEL_SHA256)
    fetch(model_dir, TOKENIZER, f"{HF}/{TOKENIZER}", TOKENIZER_SHA256)
    shutil.copyfile(ENGINE_SOURCE, model_dir / "story_engine.exe")
    print(f"Model ready in {model_dir}")


if __name__ == "__main__":
    main()
