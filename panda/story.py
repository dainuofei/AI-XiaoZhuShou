"""Generate a short story ending with the bundled offline CPU model."""

import re
import secrets
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Story:
    era: str
    place: str
    hero: str
    obstacle: str
    solution: str

    def paragraphs(self, detail=None):
        obstacle = self.obstacle.rstrip("。！？")
        solution = self.solution.rstrip("。！？")
        return (
            f"{self.era}，{self.hero}来到{self.place}。"
            "这里有许多没见过的东西，正好可以去探个究竟。",
            f"在途中，{self.hero}遇到了一件难事。{obstacle}。"
            "起初心里有点慌，深吸一口气后，才静下来想办法。",
            f"终于找到了解决办法。{solution}。"
            + (detail or "难题解决后，大家松了口气，又开开心心地继续赶路。"),
        )


def opening(story):
    return f"忙完这一切，{story.hero}"


def prompt(story):
    obstacle = story.obstacle.rstrip("。！？")
    solution = story.solution.rstrip("。！？")
    return (
        f"从前，{story.hero}来到了{story.place}。"
        f"{obstacle}。{solution}。最后，{story.hero}开心地"
    )


def story_detail(content, story):
    """Turn the first complete generated sentence into a closing paragraph."""
    if not isinstance(content, str) or "。" not in content:
        return None
    sentence = content.split("。", 1)[0]
    sentence = re.sub(r"\s+", "", sentence)
    if not 3 <= len(sentence) <= 50:
        return None
    if not re.fullmatch(r"[\u3400-\u9fff，、]+", sentence):
        return None
    if re.search(
        r"作为|语言模型|您提供|提示词|以下是|应该写|抱歉|指令|儿童童话|"
        r"编写|暴力|自杀|色情|加入我|写作文",
        sentence,
    ):
        return None
    obstacle = story.obstacle.rstrip("。！？")
    solution = story.solution.rstrip("。！？")
    if sentence == obstacle or sentence == solution:
        return None
    if sentence.startswith((story.hero, "忙完", "从前")):
        return None
    return opening(story) + sentence + "。"


def model_directory():
    root = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[1]
    return root / "model"


def continuation(output, rendered):
    """Remove the echoed prompt and any line break before the generated text."""
    if output.startswith(rendered):
        return output[len(rendered):]
    position = output.find(rendered)
    if position >= 0:
        return output[position + len(rendered):]
    return output


class StoryJob:
    def __init__(self, story, directory=None, seconds=20, seed=None):
        self.story = story
        self.directory = Path(directory) if directory is not None else model_directory()
        self.seconds = seconds
        self.seed = secrets.randbelow(2**31) if seed is None else seed
        self.result = None
        self.raw = ""
        self.failure = None
        self.done = threading.Event()
        self.stopped = threading.Event()
        self.lock = threading.Lock()
        self.process = None
        self.worker = threading.Thread(target=self._run, name="offline-story", daemon=True)
        self.worker.start()

    def cancel(self):
        self.stopped.set()
        with self.lock:
            if self.process and self.process.poll() is None:
                self.process.terminate()

    def close(self):
        self.cancel()
        self.worker.join(2)

    def _run(self):
        try:
            self.result = self._generate()
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            self.failure = str(exc)
        finally:
            with self.lock:
                process = self.process
            if process:
                if process.poll() is None:
                    process.kill()
                process.wait()
            self.done.set()

    def _generate(self):
        deadline = time.monotonic() + self.seconds
        executable = self.directory / "story_engine.exe"
        model = self.directory / "stories15M.bin"
        tokenizer = self.directory / "tok5000.bin"
        if not executable.is_file() or not model.is_file() or not tokenizer.is_file():
            raise FileNotFoundError("离线故事模型不可用")

        rendered = prompt(self.story)
        arguments = [
            str(executable.resolve()),
            str(model.resolve()),
            "-z", str(tokenizer.resolve()),
            "-n", "85",
            "-t", "0.65",
        ]
        last_error = ""
        for attempt in range(3):
            remaining = deadline - time.monotonic()
            if remaining <= 0 or self.stopped.is_set():
                return None
            with self.lock:
                if self.stopped.is_set():
                    return None
                self.process = subprocess.Popen(
                    arguments + [
                        "-s", str((self.seed + attempt) % 2**31),
                        "-i", rendered,
                    ],
                    cwd=executable.resolve().parent,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            process = self.process
            try:
                output, error = process.communicate(timeout=remaining)
            except subprocess.TimeoutExpired:
                process.kill()
                process.communicate()
                raise TimeoutError("离线故事模型生成超时")
            if self.stopped.is_set():
                return None
            if process.returncode != 0:
                last_error = error.decode("utf-8", "replace").strip()[-300:]
                continue
            self.raw = output.decode("utf-8", "replace")
            detail = story_detail(continuation(self.raw, rendered), self.story)
            if detail:
                return detail
        if last_error:
            raise OSError(last_error)
        return None
