"""Page state and the original stage actors."""

import re
from collections import deque
from dataclasses import dataclass, replace
from datetime import datetime

from .features import WORD, Problem, Spelling, normalize, reminder_time, spelling_hint
from .runtime import Runtime
from .story import Story, StoryJob, sentences


MENU = {
    "单词纠正器": "spelling",
    "试试谁最强": "math",
    "再也忘不了": "memo",
    "故事制造机": "story",
}

SPRITES = {
    "home": tuple(MENU),
    "spelling": ("猜单词-初始状态",),
    "math": ("数字左侧", "加", "数字右侧", "等于", "答对啦"),
    "memo": ("Clock Face", "Minutes", "Hours", "Seconds", "按钮-添加备忘"),
    "story": ("炼丹炉", "按钮-增加地点", "按钮-增加困难", "按钮-再讲一个"),
}


@dataclass(eq=False)
class Entry:
    actor: object
    text: str
    action: object
    initial: str = ""
    limit: int = 48


class Scenes(Runtime):
    def __init__(self, store, sound=None, clock=datetime.now, rng=None, story_job=StoryJob):
        super().__init__(sound, clock, rng)
        self.store = store
        self.story_job = story_job
        self.job = None
        self.retired_jobs = []
        self.ending_intro = False
        self.scene = "intro"
        self.entry = None
        self.panda = self.actors["熊猫男"]
        self.speller = None
        self.known_word = None
        self.words = self.store.words()
        self.grade = int(store.get("grade", "6"))
        self.look = store.get("look", "女")
        self.message = ""
        self.pending_word = None
        self.candidates = []
        self.problem = None
        self.reviews = deque()
        self.correct = self.wrong = 0
        self.math_answered = False
        self.memos = []
        self.memo_selected = None
        self.memo_form = None
        self.memo_editor = None
        self.confirm_delete = None
        self.memo_check = float("-inf")
        self.notice = None
        self.notice_until = 0
        self.story = None
        self.story_page = 0
        self.story_paragraphs = ()
        self.story_place = None
        self.story_challenge = None
        self.told = set()
        self.last_challenge = None
        self.last_hero = self.last_place = None
        self.endings = deque(maxlen=6)
        self.story_status = ""
        self.story_manager = None
        self.story_manager_index = 0
        self.story_delete = None
        self.list_monitors["单词库"]["visible"] = False
        self.to_front(self.actors["Seconds"])

        self.panda.visible = False
        self.start()

    @property
    def question(self):
        return self.entry

    def ask_now(self, actor, text, action, initial="", limit=48):
        self.entry = Entry(actor, text, action, initial, limit)

    def submit(self, answer):
        entry = self.entry
        if entry:
            self.entry = None
            entry.action(normalize(answer))

    def broadcast(self, message):
        if message == "END BOOT FINE":
            self.ending_intro = True
        return super().broadcast(message)

    def finish_intro(self):
        self.store.settings(intro_seen="1")
        self.open("home")

    def open(self, scene):
        self.stop()
        self.cancel_story()
        self.entry = None
        self.message = ""
        self.pending_word = None
        self.confirm_delete = self.memo_form = self.memo_selected = self.memo_editor = None
        self.story_manager = self.story_delete = None
        self.scene = scene
        self.backdrop("背景-ai")
        for actor in self.sprites:
            actor.visible = actor.name in SPRITES[scene] or actor is self.panda
        self.list_monitors["单词库"]["visible"] = scene == "spelling"
        self.stage.lists["单词库"] = self.words
        self.move(self.panda, *((-160, -6) if scene == "home" else (-208, 135)))
        self.panda.scale = 0.55 if scene == "home" else 0.22
        self.panda.direction = 85
        self.costume(self.panda, "熊猫男" if self.look == "男" else "熊猫女张嘴")
        if scene == "spelling":
            self.move(self.actors["猜单词-初始状态"], -22, -45)
            self.spelling_ready()
        elif scene == "math":
            self.correct = self.wrong = 0
            self.problem = None
            self.reviews.clear()
            self.next_problem()
        elif scene == "memo":
            self.refresh_memos()
            self.update_clock()
        elif scene == "story":
            self.move(self.actors["炼丹炉"], -132, 3)
            self.start_story()

    def back(self, draft=None):
        if self.scene == "intro":
            self.finish_intro()
        elif self.scene == "memo" and self.confirm_delete:
            self.finish_delete(False)
        elif self.scene == "memo" and self.memo_editor:
            self.back_memo(draft)
        elif self.scene == "story" and self.entry:
            self.entry = None
        elif self.scene == "story" and self.story_delete:
            self.story_delete = None
        elif self.scene == "story" and self.story_manager:
            self.manage_story(None)
        elif self.scene != "home":
            self.open("home")
        elif self.entry:
            self.entry = None

    def step(self, elapsed):
        super().step(elapsed)
        if self.scene == "intro" and self.ending_intro:
            self.finish_intro()
        if self.scene == "memo":
            self.update_clock()
        if self.notice and self.time >= self.notice_until:
            self.notice = None
        if self.scene != "intro" and not self.notice and self.time >= self.memo_check:
            self.memo_check = self.time + 0.5
            due = self.store.collect_due(self.clock(), limit=1)
            if due:
                self.notice = due[0]
                self.notice_until = self.time + 6
                self.play(self.panda, "ljs00-o9v1z.mp3")
                if self.scene == "memo":
                    self.refresh_memos()
        if self.job and self.job.done.is_set():
            pages = self.job.result
            if pages:
                self.endings.extend(sentences(pages[-1])[-2:])
                status = "本地模型分段创作"
            else:
                status = "生成未完成，已用模板"
            self.complete_story(pages, status)
            self.job = None
        self.retired_jobs[:] = [job for job in self.retired_jobs if not job.done.is_set()]

    def click_actor(self, actor):
        name = actor.name
        if self.scene == "home":
            if name in MENU:
                self.open(MENU[name])
            elif actor is self.panda:
                self.profile()
        elif self.scene != "intro":
            if self.scene == "story" and (self.story_manager or self.entry) and actor is not self.panda:
                return
            if actor is self.panda:
                self.back()
            elif name == "按钮-添加备忘":
                if not (self.entry or self.memo_form or self.confirm_delete):
                    self.edit_memo()
            elif name == "按钮-增加地点":
                self.add_place()
            elif name == "按钮-增加困难":
                self.add_challenge()
            elif name == "按钮-再讲一个":
                self.start_story()
            elif name == "炼丹炉":
                self.turn_story(1)

    def profile(self):
        def select_look(value):
            if value not in ("男", "女"):
                self.ask_now(self.panda, "请输入「男」或「女」选择熊猫外观。", select_look, limit=2)
                return
            self.look = value
            self.grade = chosen_grade
            self.store.settings(grade=str(self.grade), look=self.look)
            self.costume(self.panda, "熊猫男" if value == "男" else "熊猫女张嘴")
            self.play(self.panda, "bgm")

        def select_grade(value):
            nonlocal chosen_grade
            if value not in "123456" or len(value) != 1:
                self.ask_now(self.panda, "请输入 1 到 6 之间的年级。", select_grade, limit=2)
                return
            chosen_grade = int(value)
            self.ask_now(self.panda, "选哪个熊猫外观？（男／女）", select_look,
                         self.look, limit=2)

        chosen_grade = self.grade
        self.ask_now(self.panda, "你上几年级啦？（1～6）", select_grade, str(self.grade), limit=2)

    def spelling_ready(self):
        actor = self.actors["猜单词-初始状态"]
        self.costume(actor, "猜单词-初始状态")
        self.known_word = None
        self.pending_word = None
        self.candidates = []
        self.ask_now(actor, "输入一个英文单词", self.check_word, limit=32)

    def check_word(self, value):
        word = value.casefold().replace("’", "'")
        if not WORD.fullmatch(word):
            self.spelling_ready()
            self.message = "请输入英文单词，例如 apple。"
            return
        if self.speller is None:
            self.speller = Spelling(self.words)
        candidates = self.speller.check(word)
        if candidates is None:
            self.spelling_ready()
            self.known_word = word
            self.costume(self.actors["猜单词-初始状态"], "猜单词-找到单词了")
            self.message = f"{word} 拼写正确。"
        else:
            self.pending_word = word
            self.candidates = candidates
            if word in self.speller.personal:
                self.message = f"记过 {word}，词典里没找到哦。"
            else:
                self.message = f"没查到 {word}。"
            if candidates:
                self.message += "\n想记住哪个词？"
            self.costume(self.actors["猜单词-初始状态"],
                         "猜单词-是新单词" if candidates else "猜单词-没猜出来")

    def remember_word(self, word):
        if word not in self.speller.personal:
            self.store.add_word(word)
            self.words[:] = self.store.words()
            self.speller.add(word)
        self.message = f"已记住 {word}。"

    def finish_word(self, word=None):
        original = self.pending_word
        self.spelling_ready()
        self.message = ""
        if not word or not original:
            return
        self.remember_word(word)
        if word == original:
            self.message = f"已收下 {word}，拼写还要查一查哦。"
        else:
            self.costume(self.actors["猜单词-初始状态"], "猜单词-找到单词了")
            self.message = f"{original} → {word}\n{spelling_hint(original, word)}"

    def next_problem(self):
        self.math_answered = False
        review = bool(self.reviews) and self.reviews[0][0] <= self.correct + self.wrong
        if review:
            _, self.problem = self.reviews.popleft()
        else:
            # Leave two other questions between a mistake and its next try.
            skip = {problem for _, problem in self.reviews}
            skip.add(self.problem)
            problem = Problem.choose(self.grade, self.rng)
            while problem in skip:
                problem = Problem.choose(self.grade, self.rng)
            self.problem = problem
        self.message = ""
        self.actors["答对啦"].visible = False
        self.costume(self.actors["加"], ("加", "减", "乘", "除")[self.problem.operator - 1])
        # Level the tilted bar of the original division costume so it reads as ÷.
        self.actors["加"].direction = 145 if self.problem.operator == 4 else 90
        self.say(self.actors["数字左侧"], self.problem.left)
        self.say(self.actors["数字右侧"], self.problem.right)
        self.ask_now(self.actors["等于"], "再试一次？" if review else "结果？",
                     self.answer_problem, limit=12)

    def answer_problem(self, value):
        if not re.fullmatch(r"[+-]?[0-9]{1,9}", value):
            self.ask_now(self.actors["等于"], "请输入整数，可以有负号。", self.answer_problem, limit=12)
            return
        self.math_answered = True
        actor = self.actors["答对啦"]
        actor.visible = True
        if int(value) == self.problem.answer:
            self.correct += 1
            self.costume(actor, "答对啦")
            self.play(actor, "dui")
            self.message = "答对啦！"
        else:
            self.wrong += 1
            self.reviews.append((self.correct + self.wrong + 2, self.problem))
            self.costume(actor, "答错啦")
            self.play(actor, "出错")
            self.message = f"正确答案是 {self.problem.answer}。\n{self.problem.explanation()}"

    def update_clock(self):
        now = self.clock()
        self.actors["Hours"].direction = (now.hour + now.minute / 60) * 30
        self.actors["Minutes"].direction = (now.minute + now.second / 60) * 6
        self.actors["Seconds"].direction = now.second * 6

    def refresh_memos(self):
        self.memos = self.store.memos()
        if self.memo_selected not in {memo.id for memo in self.memos}:
            self.memo_selected = None

    def selected_memo(self):
        return next((memo for memo in self.memos if memo.id == self.memo_selected), None)

    def edit_memo(self, memo=None):
        self.memo_form = self.confirm_delete = None
        self.message = ""
        self.memo_editor = {"memo": memo, "name": memo.name if memo else "",
                            "code": memo.code if memo else "", "step": "name"}
        self.ask_memo_name()

    def ask_memo_name(self):
        self.memo_editor["step"] = "name"
        self.ask_now(self.panda, "输入备忘名称", self.submit_memo_name, self.memo_editor["name"])

    def submit_memo_name(self, value):
        if not value:
            self.ask_now(self.panda, "请给这条备忘起个名字。", self.submit_memo_name)
            return
        self.memo_editor["name"] = value
        self.ask_memo_date()

    def ask_memo_date(self, prompt="什么时候？比如明天下午五点半，或 12051730"):
        self.memo_editor["step"] = "date"
        self.ask_now(self.panda, prompt, self.submit_memo_date, self.memo_editor["code"], limit=32)

    def submit_memo_date(self, code):
        self.memo_editor["code"] = code
        try:
            due = reminder_time(code, self.clock())
        except ValueError as exc:
            self.ask_memo_date(str(exc))
            return
        self.memo_editor["step"] = "frequency"
        self.memo_form = (self.memo_editor["name"], due, self.memo_editor["memo"])
        self.message = f"{due:%Y/%m/%d  %H:%M}\n要提醒几次？"

    def back_memo(self, draft=None):
        step = self.memo_editor["step"]
        self.message = ""
        if step == "frequency":
            self.memo_form = None
            self.ask_memo_date()
        elif step == "date":
            if draft is not None:
                self.memo_editor["code"] = draft
            self.ask_memo_name()
        else:
            self.entry = self.memo_editor = None

    def save_memo(self, yearly):
        if self.memo_form:
            name, due, memo = self.memo_form
            now = self.clock()
            if due <= now:
                self.memo_form = None
                self.message = ""
                self.ask_memo_date("这个时间已经过啦，再选一个吧。")
                return
            due = self.store.save_memo(name, due.strftime("%m%d%H%M"), yearly, now, memo)
            self.memo_form = self.memo_editor = None
            self.refresh_memos()
            self.message = f"已保存，下次提醒 {due:%Y-%m-%d %H:%M}。"

    def delete_selected(self):
        memo = self.selected_memo()
        if memo:
            self.confirm_delete = memo.id
            self.message = f"删除「{memo.name}」？"

    def finish_delete(self, confirm):
        if confirm:
            self.store.remove_memo(self.confirm_delete)
            self.refresh_memos()
        self.confirm_delete = None
        self.message = "已删除备忘。" if confirm else ""

    def select_memo(self, id_):
        self.memo_selected = id_
        self.message = ""

    def add_place(self):
        def save(value):
            if not value:
                self.ask_now(self.panda, "地点不能为空。", save, limit=24)
                return
            self.store.add_place(value)
            self.story_place = value
            self.message = "新地点会用在下一篇故事。"

        self.ask_now(self.panda, "还想让故事发生在什么地方？", save, limit=24)

    def add_challenge(self):
        def save(value):
            if not value:
                self.ask_now(self.panda, "解决办法不能为空。", save)
                return
            self.store.add_challenge(obstacle, value)
            self.story_challenge = obstacle, value
            self.message = "新的困难和办法会用在下一篇故事。"

        def ask_solution(value):
            nonlocal obstacle
            if not value:
                self.ask_now(self.panda, "困难不能为空。", ask_solution)
                return
            obstacle = value
            self.ask_now(self.panda, "解决方式是什么？", save)

        obstacle = ""
        self.ask_now(self.panda, "问题内容是什么？", ask_solution)

    def start_story(self):
        self.clear_story()
        self.entry = None
        self.message = ""
        original = self.stage.lists
        options = [tuple(item.split("-", 1)) for item in original["故事制造机-问题列表"]]
        options.extend(self.store.challenges())
        # Deal each problem once before shuffling again. New user choices win.
        remaining = [pair for pair in options if pair not in self.told]
        if not remaining:
            self.told.clear()
            remaining = [pair for pair in options if pair != self.last_challenge] or options
        challenge = self.story_challenge or self.rng.choice(remaining)
        self.told.add(challenge)
        self.last_challenge = challenge
        places = original["故事制造机-地点列表"] + self.store.places()
        place = self.story_place or self.rng.choice([p for p in places if p != self.last_place] or places)
        materials = self.actors["炼丹炉"].lists
        era = self.rng.choice(materials["故事制造机-时间列表"]).strip("\x08")
        heroes = materials["故事制造机-主人公列表"]
        hero = self.rng.choice([h for h in heroes if h != self.last_hero] or heroes)
        self.last_place, self.last_hero = place, hero
        self.story = Story(era, place, hero, *challenge)
        self.story_place = self.story_challenge = None
        self.rewrite_story()

    def rewrite_story(self):
        if self.story is None:
            return
        self.stop_story()
        self.message = self.story_status = ""
        self.story = replace(self.story, recent_endings=tuple(self.endings))
        self.story_page = 0
        self.story_paragraphs = ()
        self.job = self.story_job(self.story)
        self.play(self.actors["炼丹炉"], "伊藤真澄 - メイドラゴンのテーマ.mp3")

    def clear_story(self):
        self.stop_story()
        self.entry = None
        self.message = self.story_status = ""
        self.story = None
        self.story_page = 0
        self.story_paragraphs = ()

    def manage_story(self, kind):
        self.story_manager = kind
        self.story_manager_index = 0
        self.story_delete = None

    def story_materials(self):
        if self.story_manager == "place":
            return self.store.places()
        if self.story_manager == "challenge":
            return self.store.challenges()
        return []

    def move_story_material(self, offset):
        self.story_manager_index = max(0, min(len(self.story_materials()) - 1,
                                              self.story_manager_index + offset))

    def confirm_story_material(self, item):
        self.story_delete = item

    def remove_story_material(self):
        item = self.story_delete
        if item is None:
            return
        if self.story_manager == "place":
            self.store.remove_place(item)
            if self.story_place == item:
                self.story_place = None
        elif self.story_manager == "challenge":
            self.store.remove_challenge(*item)
            if self.story_challenge == item:
                self.story_challenge = None
        self.story_delete = None
        self.move_story_material(0)

    def complete_story(self, pages, status):
        self.story_status = status
        self.story_paragraphs = pages or self.story.template()

    def cancel_story(self):
        if self.job:
            self.job.cancel()
            self.retired_jobs.append(self.job)
            self.job = None

    def stop_story(self):
        self.cancel_story()
        self.stop_sounds()

    def use_template(self):
        self.cancel_story()
        self.stop_sounds()
        self.complete_story(None, "已手动使用模板")

    def turn_story(self, offset):
        if self.story_paragraphs:
            self.story_page = min(len(self.story_paragraphs) - 1, max(0, self.story_page + offset))

    def close(self):
        self.stop()
        self.cancel_story()
        for job in self.retired_jobs:
            job.close()
        self.store.close()
