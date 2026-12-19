"""Generate complete Chinese fables offline. Handwritten tales are a separate fallback."""

import re
import secrets
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path


MAX_PAGE = 80

# Only used when the player selects the fallback or offline inference fails.
TALES = {
    ("遇到了一个大山，他坚持不懈", "翻过了大山"): (
        "从前有座山，山上有座庙……咦？{hero}在{place}收到了一封从庙里寄来的信。",
        "“快来救救我！这个故事我已经听了九十九遍啦！”山路长得看不到头。{hero}走十步，歇一歇，又走十步。",
        "终于翻过了大山。小和尚急忙问：“然后呢？”{hero}说：“然后咱俩下山，去找第一百个故事！”",
    ),
    ("路过了一条大河", "他坐船渡过了河"): (
        "{era}，{hero}在{place}捡到了一只纸船。船底有一行小字：“请送我回家。”",
        "路过一条大河时，纸船一个劲儿地往对岸点头。可它的肚皮都湿透了，再下水就要散架了！",
        "{hero}把纸船放进帽子里，坐船渡过了河。岸边，一个小姑娘跳了起来：“快看，我的小船也会坐船啦！”",
    ),
    ("遇到了一个恐龙", "他急中生智，绕过了恐龙"): (
        "{era}，{hero}在{place}发现了一排大脚印。每个脚印里，都躺着一只睡着的小鸭子。",
        "脚印尽头趴着一头恐龙。它一睁眼，{hero}连忙捂住嘴。恐龙也伸出一根爪子，轻轻地“嘘”了一声。",
        "{hero}踮起脚尖，绕过了恐龙。走出老远，他才听见身后传来一阵低低的摇篮曲。",
    ),
    ("碰到了一个小朋友不会写作业", "他耐心教会小朋友做作业"): (
        "{era}，{hero}来到{place}，看见一个小朋友正对着作业本叹气。窗台上蹲着五只麻雀。",
        "“五减二等于几呀？”{hero}没急着说答案。他请小朋友数数麻雀，又轻轻拍了拍手。两只飞走了。",
        "“三只！”小朋友写好了作业。刚放下笔，那两只又飞了回来。“这回我会啦，三加二等于五！”",
    ),
    ("遇到了一个饥肠辘辘的老婆婆", "他给老婆婆做了一顿丰盛的大餐"): (
        "{era}，{hero}在{place}听见一阵咕噜声。他找遍了屋里屋外，才知道是老婆婆的肚子在叫。",
        "老婆婆饿得走不动了。{hero}卷起袖子，土豆在锅里跳舞，胡萝卜在砧板上打鼓。",
        "一顿丰盛的大餐上桌了。吃着吃着，又响起了咕噜声。这回呀，是桌子底下那只小猫！",
    ),
    ("要造一条船，他砍树获得木材", "做了一个帆船"): (
        "{era}，{hero}在{place}看见湖心的小岛上，开出了第一朵花。他想去闻闻它是什么味道。",
        "湖边没有船。{hero}找来木头，一块块拼好，试了三次，木头终于稳稳地浮在水上。可拿什么做帆呢？",
        "他把花手绢系上树枝，做成了一条小帆船。风一吹，船还没到，花香先到了。",
    ),
    ("需要一把武器，他用树干做了一把长矛", "造出了武器"): (
        "{era}，{hero}在{place}参加了一场比武大会。别人的武器亮闪闪的，他两手空空。",
        "他捡起一截小树干，磨出一把木头长矛。比赛刚要开始，一阵风把裁判的帽子吹上了树梢。",
        "{hero}举起长矛，轻轻一挑，帽子稳稳落回裁判头上。全场第一阵掌声就这样响了起来。",
    ),
}


@dataclass(frozen=True)
class Story:
    era: str
    place: str
    hero: str
    obstacle: str
    solution: str
    recent_endings: tuple[str, ...] = ()

    def template(self):
        tale = TALES.get((self.obstacle, self.solution))
        if tale:
            return tuple(page.format(era=self.era, hero=self.hero, place=self.place) for page in tale)
        obstacle = self.obstacle.rstrip("。！？")
        solution = self.solution.rstrip("。！？")
        return (
            f"{self.era}，{self.hero}来到{self.place}，捡到一本会说话的小书。书的最后一页是空白的。",
            f"小书念到一半，突然停住了。“{obstacle}。接下来怎么办呀？”",
            f"{self.hero}拿起笔，写下了自己的办法：“{solution}。”小书打了个饱嗝，终于有结尾啦！",
        )


def model_directory():
    root = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[1]
    return root / "model"


# The original list contains fragments such as “翻过了大山”. Give the
# completion model the problem and the solution as separate, grammatical cues.
CUES = {
    "翻过了大山": ("一座大山挡住了去路", "他终于翻过了大山"),
    "他坐船渡过了河": ("一条大河挡住了去路", "他坐船渡过了河"),
    "他急中生智，绕过了恐龙": ("一头恐龙挡住了去路", "他急中生智，绕过了恐龙"),
    "他耐心教会小朋友做作业": ("有个小朋友不会写作业", "他耐心地教小朋友做完了作业"),
    "他给老婆婆做了一顿丰盛的大餐": ("他遇到了一位饥肠辘辘的老婆婆", "他给老婆婆做了一顿丰盛的大餐"),
    "做了一个帆船": ("他想造一条船，可是没有木材", "他用木头做了一艘帆船"),
    "造出了武器": ("他需要一件武器来保护自己", "他用树干做了一把长矛"),
}

# Reuse a subject from the chosen problem if the first page wanders off topic.
SUBJECTS = {
    "翻过了大山": "他沿着山路", "他坐船渡过了河": "他望着河水，",
    "他急中生智，绕过了恐龙": "那头恐龙", "他耐心教会小朋友做作业": "小朋友",
    "他给老婆婆做了一顿丰盛的大餐": "老婆婆", "做了一个帆船": "他想找些木头",
    "造出了武器": "他看见一根",
}


def tiny_lead(story, stage, variant):
    trouble = story.obstacle.rstrip("。！？")
    solution = story.solution.rstrip("。！？")
    if (story.obstacle, story.solution) in TALES:
        trouble, solution = CUES[story.solution]
    if stage == 2:
        if solution.startswith(("翻过", "坐", "把", "用", "做", "拿", "打", "绕", "找", "带")):
            solution = story.hero + solution
        return solution + "。" + ("他高兴地", "他和朋友们", "他开心地", "他很高兴，因为")[variant]

    start = f"{story.era}，{story.hero}来到了{story.place}。"
    # Long custom inputs can use the second page instead of crowding out prose.
    early = len(start + trouble) <= MAX_PAGE - 32
    if stage == 0:
        if early:
            return start + trouble + "。" + ("他很", "他看见", "他想", "他发现")[variant]
        return start + ("他发现了", "他看见了", "他正在", "他找到了一")[variant]
    if (story.obstacle, story.solution) in TALES and variant in (0, 2):
        return SUBJECTS[story.solution]
    return ("" if early else trouble + "。") + (
        "他想", "这时，他看见", story.hero + "决定", "他发现")[variant]


BAD_TEXT = re.compile(
    r"作为.{0,5}模型|提示词|用户要求|以下是|故事正文|第一段|第二段|第三段|抱歉|指令|"
    r"编写|暴力|自杀|色情|杀死|流血|尸体|腐烂|吃掉他|写作文|<\||�"
)


def sentences(text):
    return re.findall(r"[^。！？]+[。！？]+[”’」]*", text)


def repetitive(text):
    parts = [p for p in re.split(r"[。！？、，]", text) if len(p) > 3]
    return len(set(parts)) != len(parts) or bool(re.search(r"(.{2,12})\1\1|(.{3,})[，、]\2", text))


def tiny_sample(raw, prefix, story, stage, room):
    """Keep only complete new sentences. The C runner echoes its entire prompt."""
    if not raw.startswith(prefix):
        return ""
    tail = re.sub(r"\s+", "", raw[len(prefix):]).translate(str.maketrans("個這來", "个这来"))
    picked = ""
    for sentence in sentences(tail)[:2]:
        if not re.fullmatch(r"[\u3400-\u9fff，、。！？；：“”]+", sentence):
            break
        if (len(picked + sentence) > min(50, room) or sentence in prefix or BAD_TEXT.search(sentence)
                or re.search(r"棘手的问题|丧丧|谜团|吃掉它|刻薄|小削|皮肤|刀子|斧头|女郎|亲吻", sentence)
                or re.search(r"小强壮|牛牛奶|鳄牛|涌向|决定在.{1,8}下面。", prefix[-2:] + sentence)
                or sentence.count(story.hero) > 1 or any(sentence[i:i+9] in prefix for i in range(len(sentence)-8))
                or repetitive(picked + sentence) or sentence.count("“") != sentence.count("”")
                or sentence.startswith(("从前", "结束", "故事", "名字叫", "但是随后", "突然，", "名叫"))
                or (picked and not sentence.startswith(("他", "它", "这", "于是", "大家", story.hero)))):
            break
        if stage == 2 and (re.search(r"害怕|难过|伤心|哭|但是|突然|不知所措|直到|不小心", sentence)
                           or sentence in story.recent_endings):
            break
        picked += sentence
        if len(picked) >= 28:
            break
    if len(picked) < 9 or picked.startswith(("的", "，", "。")):
        return ""
    return picked


def sample_score(sample, prefix, story):
    """Prefer topic words over repeated pronouns or boilerplate."""
    pairs = {sample[i:i+2] for i in range(len(sample)-1) if sample[i:i+2].isalpha()}
    ingredients = story.obstacle + story.solution
    keywords = set(ingredients) - set("他她它一个到了用在有把去，的。还又和")
    echoes = min(len(keywords.intersection(sample)), 3)
    shared = {pair for pair in pairs if pair in prefix and not pair.startswith(("他", "一个", "于是"))}
    topic = {pair for pair in pairs if pair in ingredients}
    return min(len(sample), 24) + 5 * min(len(shared), 2) + 9 * min(len(topic), 2) + 4 * echoes


class StoryJob:
    def __init__(self, story, directory=None, seconds=20, seed=None):
        self.story = story
        self.directory = Path(directory) if directory is not None else model_directory()
        self.seconds = seconds
        self.phase = "炼丹炉正在热身…"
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
            deadline = time.monotonic() + self.seconds
            self.result = self._generate(deadline)
            if self.stopped.is_set():
                self.result = None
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

    def _run_engine(self, args, deadline):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("离线故事生成超时")
        with self.lock:
            if self.stopped.is_set():
                return ""
            self.process = subprocess.Popen(
                args, cwd=Path(args[0]).parent, stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        process = self.process
        try:
            output, error = process.communicate(timeout=remaining)
        except subprocess.TimeoutExpired:
            process.kill()
            process.communicate()
            raise TimeoutError("离线故事生成超时")
        if self.stopped.is_set():
            return ""
        if process.returncode:
            raise OSError(error.decode("utf-8", "replace").strip()[-300:] or "本地引擎未能启动")
        self.raw = output.decode("utf-8", "replace")
        return self.raw

    def _generate(self, deadline):
        folder = self.directory.resolve()
        executable = folder / "story_engine.exe"
        model = folder / "stories15M.bin"
        tokenizer = folder / "tok5000.bin"
        if not all(file.is_file() for file in (executable, model, tokenizer)):
            raise FileNotFoundError("离线故事模型不可用")
        pages = []
        for stage, phase in enumerate(("正在想开头", "正在编冒险", "正在写结局")):
            self.phase = f"{phase}  {stage + 1}/3"
            context = "".join(pages)
            best = ""
            best_score = -1
            for attempt in range(5):
                if self.stopped.is_set():
                    return None
                seed = (self.seed + stage * 11 + attempt) % 2**31
                lead = tiny_lead(self.story, stage, seed % 4)
                # Leave room for generated tokens even with long custom inputs.
                previous = context[-95:]
                if len(previous) < len(context) and "。" in previous:
                    previous = previous.split("。", 1)[1]
                prefix = previous + lead
                raw = self._run_engine([
                    str(executable), str(model), "-z", str(tokenizer),
                    "-n", str(min(256, len(prefix) + 68)), "-t", "0.65",
                    "-s", str(seed), "-i", prefix,
                ], deadline)
                sample = tiny_sample(raw, prefix, self.story, stage, MAX_PAGE - len(lead))
                if not sample:
                    continue
                score = sample_score(sample, prefix, self.story)
                if score > best_score:
                    best, best_score = lead + sample, score
                if best_score >= 36 or (attempt >= 2 and best_score >= 28):
                    break
            if not best:
                return None
            pages.append(best)
        return tuple(pages)
