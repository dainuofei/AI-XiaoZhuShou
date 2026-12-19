"""Bundle the Windows CPU release and a separate source archive."""

import argparse
import hashlib
import importlib.metadata
import os
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

from panda import TITLE, VERSION


ROOT = Path(__file__).resolve().parent
ARCHIVE_NAME = f"AI-XiaoZhuShou-V{VERSION}"
MODEL = "stories15M.bin"
TOKENIZER = "tok5000.bin"
REVISION = "83a85822917ff5c10d9178e4ce3ea189c70c37c3"
HF = f"https://huggingface.co/adam89/tinyllamas-chinese/resolve/{REVISION}"
MODEL_SHA256 = "a09d7587c3c40ced04a6e969c6d52c1a5cbbd9103fc7c3e066eb33d47d2e162e"
TOKENIZER_SHA256 = "dc89b480fa6abf631bfde4581b4ad1f238c0db4bc0b4f6451047dc5d016d435a"
ENGINE_SOURCE = ROOT / "vendor" / "story_engine.exe"


def digest(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def fetch(directory, name, url, sha256=None):
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    if path.is_file() and (sha256 is None or digest(path) == sha256):
        return path
    temporary = path.with_suffix(path.suffix + ".part")
    with urllib.request.urlopen(url, timeout=45) as response, temporary.open("wb") as output:
        shutil.copyfileobj(response, output, 1024 * 1024)
    if sha256 and digest(temporary) != sha256:
        raise ValueError(f"SHA-256 mismatch for {name}")
    temporary.replace(path)
    return path


def bundle_model(app, model, tokenizer):
    if not ENGINE_SOURCE.is_file():
        raise FileNotFoundError(ENGINE_SOURCE)
    model_dir = app / "model"
    model_dir.mkdir()
    shutil.copyfile(model, model_dir / MODEL)
    shutil.copyfile(tokenizer, model_dir / TOKENIZER)
    shutil.copyfile(ENGINE_SOURCE, model_dir / "story_engine.exe")

    licenses = app / "licenses"
    licenses.mkdir()
    shutil.copyfile(ROOT / "LICENSE", licenses / "AI-XiaoZhuShou-MIT.txt")
    shutil.copyfile(ROOT / "vendor" / "LICENSE", licenses / "TinyStories-Chinese-MIT.txt")
    shutil.copyfile(ROOT / "vendor" / "LICENSE", licenses / "chinese-llama2.c-MIT.txt")
    for project in ("pyspellchecker", "pygame"):
        distribution = importlib.metadata.distribution(project)
        for file in distribution.files or ():
            if file.name.upper().startswith(("LICENSE", "COPYING", "LGPL")):
                shutil.copyfile(distribution.locate_file(file), licenses / f"{project}-{file.name}")
    (licenses / "sources.txt").write_text(
        "TinyStories Chinese 15M\n"
        "https://huggingface.co/adam89/tinyllamas-chinese\n"
        f"Revision {REVISION}\n{MODEL}\nSHA-256 {digest(model)}\nLicense MIT\n\n"
        "TinyStories Chinese tokenizer\n"
        f"{HF}/{TOKENIZER}\n"
        f"SHA-256 {digest(tokenizer)}\nLicense MIT\n\n"
        "chinese-llama2.c inference source and Windows engine\n"
        "https://github.com/jia-zhuang/chinese-llama2.c\n"
        f"story_engine.exe SHA-256 {digest(ENGINE_SOURCE)}\nLicense MIT\n\n"
        "pygame 2.5.2\nhttps://www.pygame.org/\n\n"
        "pyspellchecker 0.9.1\nhttps://pypi.org/project/pyspellchecker/0.9.1/\n",
        encoding="utf-8",
    )


def zip_files(destination, origin, files):
    partial = destination.with_suffix(".zip.part")
    with zipfile.ZipFile(partial, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for file in sorted(files):
            archive.write(file, (Path(TITLE) / file.relative_to(origin)).as_posix())
    partial.replace(destination)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--downloads", type=Path)
    args = parser.parse_args()
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    downloads = args.downloads.resolve() if args.downloads else work / "downloads"
    model = fetch(downloads, MODEL, f"{HF}/{MODEL}", MODEL_SHA256)
    tokenizer = fetch(downloads, TOKENIZER, f"{HF}/{TOKENIZER}", TOKENIZER_SHA256)

    dist = work / "pyinstaller-dist"
    build_env = dict(os.environ, PYINSTALLER_CONFIG_DIR=str(work / "pyinstaller-cache"))
    subprocess.run(
        [sys.executable, "-m", "PyInstaller", "--clean", "--noconfirm", "--windowed", "--onedir",
         "--name", "AIHelper", "--distpath", str(dist), "--workpath", str(work / "pyinstaller-build"),
         "--specpath", str(work), "--paths", str(ROOT),
         "--icon", str(ROOT / "panda" / "assets" / "app.ico"),
         "--add-data", f"{ROOT / 'panda' / 'assets'}{os.pathsep}panda/assets",
         "--collect-data", "spellchecker", "--exclude-module", "numpy", str(ROOT / "__main__.py")],
        cwd=ROOT, env=build_env, check=True,
    )
    app = dist / "AIHelper"
    (app / "AIHelper.exe").rename(app / f"{TITLE}.exe")
    shutil.copyfile(ROOT / "README.txt", app / "使用说明.txt")
    bundle_model(app, model, tokenizer)
    zip_files(output / f"{ARCHIVE_NAME}-Windows-x64.zip", app, (file for file in app.rglob("*") if file.is_file()))
    source = [ROOT / name for name in (
        "__main__.py", "README.md", "README.txt", "requirements.txt", "build_windows.py",
        "prepare_model.py", "LICENSE", "THIRD_PARTY_NOTICES.md",
    )]
    source.extend((ROOT / "panda").glob("*.py"))
    source.extend((ROOT / "tests").glob("*.py"))
    source.extend((ROOT / "docs").glob("*.png"))
    source.extend(file for file in (ROOT / "licenses").iterdir() if file.is_file())
    source.extend(file for file in (ROOT / "panda" / "assets").iterdir() if file.is_file())
    source.extend(file for file in (ROOT / "vendor").iterdir() if file.is_file())
    zip_files(output / f"{ARCHIVE_NAME}-Source.zip", ROOT, source)


if __name__ == "__main__":
    main()
