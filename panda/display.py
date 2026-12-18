"""Render the original 480 × 360 project stage and Scratch-style input."""

import io
import os
import re
from functools import lru_cache
from pathlib import Path

import pygame as pg

from .runtime import ASSETS


WIDTH, HEIGHT = 480, 360
INK = "#575e75"
EDGE = "#c4c9d4"
ORANGE = "#fc662c"
GREEN = "#4cbf56"


class Sounds:
    def __init__(self):
        self.cache = {}
        self.active = {}
        if pg.mixer.get_init():
            pg.mixer.set_num_channels(32)

    def play(self, actor, index):
        if not pg.mixer.get_init():
            return None
        key = actor.name, index
        if current := self.active.get(key):
            if self.playing(current):
                current[0].stop()
        if index not in self.cache:
            data = ASSETS.joinpath(f"{index}.wav").read_bytes()
            self.cache[index] = pg.mixer.Sound(file=io.BytesIO(data))
        sample = self.cache[index]
        channel = sample.play()
        if channel is None:
            return None
        token = channel, sample
        self.active[key] = token
        return token

    @staticmethod
    def playing(token):
        channel, sound = token
        return channel.get_sound() is sound and channel.get_busy()

    def stop(self):
        if pg.mixer.get_init():
            pg.mixer.stop()
        self.active.clear()


def chinese_font():
    windows = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    paths = (
        windows / "msyh.ttc",
        windows / "simhei.ttf",
        Path("/System/Library/Fonts/PingFang.ttc"),
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
        Path("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"),
    )
    return next((str(path) for path in paths if path.is_file()), None)


class Display:
    def __init__(self, runtime):
        self.runtime = runtime
        self.stage = pg.Surface((WIDTH, HEIGHT)).convert()
        family = chinese_font()
        self.font = pg.font.Font(family, 14)
        self.small = pg.font.Font(family, 11)
        self.bold = pg.font.Font(family, 12)
        self.bold.set_bold(True)
        self.composited = {}
        self.list_scroll = {}
        self.list_areas = {}
        self.controls = []
        self.focusables = []
        self.focus_key = None
        self.memo_scroll = 0
        self.memo_view = pg.Rect(8, 109, 149, 141)
        self.control_scene = None
        self.question = None
        self.input_text = ""
        self.composition = ""
        self.cursor = 0
        self.select_all = False
        self.target = pg.Rect(0, 0, WIDTH, HEIGHT)
        self.input_area = pg.Rect(7, 323, 466, 32)
        self.send_area = pg.Rect(439, 326, 30, 26)

    @lru_cache(maxsize=68)
    def image(self, index, extension):
        name = f"{index}.{extension}"
        return pg.image.load(io.BytesIO(ASSETS.joinpath(name).read_bytes()), name).convert_alpha()

    @lru_cache(maxsize=100)
    def scaled(self, index, extension, width, height, flipped):
        picture = self.image(index, extension)
        if picture.get_size() != (width, height):
            picture = pg.transform.smoothscale(picture, (width, height))
        return pg.transform.flip(picture, True, False) if flipped else picture

    def pose(self, actor):
        costume = actor.costumes[actor.costume]
        index = costume["baseLayerID"]
        extension = costume["baseLayerMD5"].rsplit(".", 1)[-1]
        resolution = costume.get("bitmapResolution", 1)
        scale = actor.scale / resolution
        base = self.image(index, extension)
        size = max(1, round(base.get_width() * scale)), max(1, round(base.get_height() * scale))
        flipped = actor.rotation == "leftRight" and (actor.direction + 180) % 360 - 180 < 0
        picture = self.scaled(index, extension, *size, flipped)
        dx = size[0] / 2 - costume["rotationCenterX"] * scale
        dy = size[1] / 2 - costume["rotationCenterY"] * scale
        if flipped:
            dx = -dx
        angle = (90 - actor.direction) % 360 if actor.rotation == "normal" else 0
        if angle:
            picture = pg.transform.rotozoom(picture, angle, 1)
            offset = pg.Vector2(dx, dy).rotate(-angle)
            dx, dy = offset
        rect = picture.get_rect(center=(round(WIDTH / 2 + actor.x + dx), round(HEIGHT / 2 - actor.y + dy)))
        return picture, rect

    def text(self, surface, text, x, y, color=INK, face=None, center=False):
        rendered = (face or self.font).render(text, True, color)
        rect = rendered.get_rect(topleft=(x, y))
        if center:
            rect.centerx = x
        surface.blit(rendered, rect)

    @lru_cache(maxsize=128)
    def lines(self, text, max_width=170):
        lines, line = [], ""
        for word in re.findall(r"[a-zA-Z0-9]+(?:[-'][a-zA-Z0-9]+)*|[\s\S]", text):
            if word == "\n":
                lines.append(line.rstrip())
                line = ""
                continue
            if word < " ":
                continue
            units = (word,) if self.font.size(word)[0] <= max_width else word
            for unit in units:
                if line and self.font.size(line + unit)[0] > max_width:
                    lines.append(line.rstrip())
                    line = ""
                line += unit if line else unit.lstrip()
        lines.append(line.rstrip())
        return lines

    def bubble(self, lines, pose, thinking):
        picture, rect = pose
        opaque = picture.get_bounding_rect()
        if not opaque.height:
            return
        cap = picture.subsurface((0, opaque.top, picture.get_width(), min(8, opaque.height))).get_bounding_rect()
        left, right = rect.x + cap.left, rect.x + cap.right
        padding, line_height = 10, 16
        content_width = max(self.font.size(line)[0] for line in lines)
        w = max(50, content_width) + 2 * padding
        h = len(lines) * line_height + 2 * padding
        on_right = right + w + 4 <= WIDTH or left < w + 4
        x = max(0, min(WIDTH - w - 4, right if on_right else left - w - 4))
        y = max(0, min(HEIGHT - h - 16, rect.y + opaque.top + cap.bottom - h - 16))
        bubble = pg.Surface((w + 4, h + 16), pg.SRCALPHA)
        stroke = (0, 0, 0, 46)

        def mirrored(offset):
            return 2 + (w - offset if on_right else offset)

        tip = w - 16
        if thinking:
            for dx, dy, radius in ((-16, 0, 4), (-9, 7, 2), (-2, 10, 2)):
                center = mirrored(tip + dx), h + 2 + dy
                pg.draw.circle(bubble, stroke, center, radius + 1)
                pg.draw.circle(bubble, "#ffffff", center, radius)
        else:
            tail = [(mirrored(tip + dx), h + 2 + dy)
                    for dx, dy in ((-16, -1), (-11, 4), (-5, 8), (1, 11), (4, 10), (3, 7), (0, 2), (0, -1))]
            pg.draw.polygon(bubble, "#ffffff", tail)
            pg.draw.lines(bubble, stroke, False, tail, 2)
        pg.draw.rect(bubble, stroke, (0, 0, w + 4, h + 4), border_radius=17)
        pg.draw.rect(bubble, "#ffffff", (2, 2, w, h), border_radius=16)
        self.stage.blit(bubble, (x, y))
        for index, line in enumerate(lines):
            self.text(self.stage, line, x + 2 + padding, y + padding + index * line_height)

    def list_monitor(self, name, watcher):
        rect = pg.Rect(watcher["x"], watcher["y"], watcher["width"], watcher["height"])
        items = self.runtime.list_items(self.runtime.stage, name)
        self.list_areas[name] = rect
        # Scratch shows the original list size and each item in an orange row.
        pg.draw.rect(self.stage, "#e9eef6", rect, border_radius=5)
        pg.draw.rect(self.stage, EDGE, rect, 1, border_radius=5)
        self.text(self.stage, name, rect.centerx, rect.y + 3, face=self.bold, center=True)
        view = pg.Rect(rect.x + 3, rect.y + 22, rect.width - 6, rect.height - 43)
        visible_rows = max(1, view.height // 23)
        first = min(max(len(items) - visible_rows, 0), max(0, self.list_scroll.get(name, 0)))
        self.list_scroll[name] = first
        self.stage.set_clip(view)
        pg.draw.rect(self.stage, "#ffffff", view)
        for index, item in enumerate(items[first:first + visible_rows + 1], start=first):
            y = view.top + (index - first) * 23
            self.text(self.stage, str(index + 1), rect.x + 6, y + 4, face=self.small)
            row = pg.Rect(rect.x + 23, y + 1, rect.width - 28, 20)
            pg.draw.rect(self.stage, ORANGE, row, border_radius=4)
            self.stage.set_clip(view.clip(row))
            self.text(self.stage, self.runtime.text(item), row.x + 4, y + 4, "#ffffff", self.small)
            self.stage.set_clip(view)
        self.stage.set_clip(None)
        self.text(self.stage, f"长度 {len(items)}", rect.centerx, rect.bottom - 16, face=self.small, center=True)

    def box(self, rect, color="#ffffff"):
        pg.draw.rect(self.stage, color, rect, border_radius=8)
        pg.draw.rect(self.stage, EDGE, rect, 1, border_radius=8)

    def version_digit(self):
        # The original backdrop paints the version into the artwork.
        # Cover only the two numerals, keeping the artwork and palette intact.
        ink = self.stage.get_at((230, 41))
        for y in range(33, 47):
            color = self.stage.get_at((234, y))
            pg.draw.line(self.stage, color, (226, y), (233, y))
            color = self.stage.get_at((250, y))
            pg.draw.line(self.stage, color, (239, y), (248, y))
        pg.draw.lines(self.stage, ink, False,
                      [(227, 36), (229, 34), (231, 34), (232, 37), (227, 44), (232, 44)], 2)
        pg.draw.lines(self.stage, ink, False,
                      [(241, 37), (244, 34), (244, 44)], 2)
        pg.draw.line(self.stage, ink, (241, 44), (247, 44), 2)

    def button(self, label, x, y, width, action, accent=False):
        rect = pg.Rect(x, y, width, 25)
        self.box(rect, GREEN if accent else "#ffffff")
        self.text(self.stage, label, rect.centerx, y + 4, "#ffffff" if accent else INK,
                  self.bold, center=True)
        self.controls.append((rect, action))
        key = (label, x, y)
        self.focusables.append((key, action))
        if self.focus_key == key and not self.question:
            pg.draw.rect(self.stage, '#24262d', rect, 2, border_radius=5)

    def panel(self, text, x, y, width):
        lines = self.lines(text, width - 20)
        height = 20 + 17 * len(lines)
        self.box(pg.Rect(x, y, width, height))
        for index, line in enumerate(lines):
            self.text(self.stage, line, x + 10, y + 8 + index * 17)
        return y + height

    def ellipsis(self, text, width, font):
        if font.size(text)[0] <= width:
            return text
        while text and font.size(text + "…")[0] > width:
            text = text[:-1]
        return text + "…"

    def draw_memos(self):
        rt = self.runtime
        outer = pg.Rect(5, 87, 155, 197)
        self.box(outer, "#e9eef6")
        self.text(self.stage, "备忘列表", outer.centerx, 90, face=self.bold, center=True)
        max_first = max(0, len(rt.memos) - 5)
        self.memo_scroll = min(max_first, max(0, self.memo_scroll))
        if not rt.memos:
            self.text(self.stage, "点「添加备忘」记一件事", outer.centerx, 116,
                      face=self.small, center=True)
        for index, memo in enumerate(rt.memos[self.memo_scroll:self.memo_scroll + 5]):
            row = pg.Rect(self.memo_view.x, self.memo_view.y + 28 * index, self.memo_view.w, 27)
            self.box(row, "#ffe1bf" if rt.memo_selected == memo.id else "#ffffff")
            title = self.ellipsis(memo.name, row.w - 12, self.bold)
            self.text(self.stage, title, row.x + 6, row.y, face=self.bold)
            kind = {"delivered": "已提醒", "expired": "已过期"}.get(
                memo.state, "每年" if memo.yearly else "一次")
            label = f"{memo.due:%Y/%m/%d %H:%M}  {kind}"
            self.text(self.stage, label, row.x + 6, row.y + 13, face=self.small)
            if not (rt.entry or rt.memo_form or rt.confirm_delete):
                self.controls.append((row, lambda memo_id=memo.id: rt.select_memo(memo_id)))
        if rt.selected_memo() and not (rt.entry or rt.memo_form or rt.confirm_delete):
            self.button("编辑", 8, 254, 43, lambda: rt.edit_memo(rt.selected_memo()))
            self.button("删除", 54, 254, 43, rt.delete_selected)
        if max_first:
            if self.memo_scroll:
                self.button("↑", 102, 254, 25, lambda: self.scroll_memos(-1))
            if self.memo_scroll < max_first:
                self.button("↓", 131, 254, 25, lambda: self.scroll_memos(1))
        if rt.message:
            end = self.panel(rt.message, 304, 110, 168)
            if rt.memo_form:
                self.button("仅一次", 305, end + 7, 74, lambda: rt.save_memo(False), True)
                self.button("每年", 385, end + 7, 74, lambda: rt.save_memo(True))
            elif rt.confirm_delete:
                self.button("删除", 305, end + 7, 74, lambda: rt.finish_delete(True))
                self.button("取消", 385, end + 7, 74, lambda: rt.finish_delete(False), True)

    def draw_story(self):
        rt = self.runtime
        if rt.story_manager:
            self.draw_story_manager()
            return
        if not rt.entry:
            self.button("管理地点", 8, 290, 78, lambda: rt.manage_story("place"))
            self.button("管理困难", 90, 290, 78, lambda: rt.manage_story("challenge"))
            if rt.job or rt.story_paragraphs:
                self.button("清空故事", 174, 290, 78, rt.clear_story)
        if rt.job:
            end = self.panel("咕噜咕噜造故事啦…", 248, 89, 218)
            self.button("用模板", 249, end + 5, 67, rt.use_template)
            self.button("取消", 323, end + 5, 57, rt.stop_story)
        elif rt.story_paragraphs:
            end = self.panel(rt.story_paragraphs[rt.story_page], 248, 89, 218)
            if rt.story_page:
                self.button("上一段", 249, end + 5, 65, lambda: rt.turn_story(-1))
            if rt.story_page < len(rt.story_paragraphs) - 1:
                self.button("下一段", 400, end + 5, 65, lambda: rt.turn_story(1), True)
            self.text(self.stage, f"{rt.story_page + 1}/{len(rt.story_paragraphs)}",
                      357, end + 10, center=True)
        elif not rt.entry:
            self.panel("点「再讲一个」造新故事。", 248, 89, 218)
        status = rt.message or rt.story_status
        if status:
            self.panel(status, 215, 43, 251)

    def draw_story_manager(self):
        rt = self.runtime
        items = rt.story_materials()
        if not items:
            self.panel("还没有自定义素材。", 170, 90, 290)
            return
        current = items[rt.story_manager_index]
        title = current if isinstance(current, str) else "困难：" + current[0] + "　办法：" + current[1]
        self.panel(f"{rt.story_manager_index + 1}/{len(items)}  {title}", 160, 86, 307)
        if rt.story_delete is not None:
            self.panel("删除这条自定义素材？", 160, 212, 300)
            self.button("确认删除", 173, 265, 94, rt.remove_story_material)
            self.button("取消", 278, 265, 70, rt.back, True)
            return
        if rt.story_manager_index:
            self.button("上一条", 162, 265, 65, lambda: rt.move_story_material(-1))
        if rt.story_manager_index + 1 < len(items):
            self.button("下一条", 232, 265, 65, lambda: rt.move_story_material(1))
        self.button("删除", 320, 265, 65, lambda: rt.confirm_story_material(current))

    def page_controls(self):
        rt = self.runtime
        if rt.scene == "intro":
            self.button("跳过", 420, 8, 52, rt.finish_intro)
        elif rt.scene != "home":
            self.button("返回", 420, 8, 52,
                        lambda: rt.back(self.input_text if self.question else None))
        if rt.scene == "spelling" and rt.message:
            end = self.panel(rt.message, 219, 81, 249)
            if rt.pending_word:
                self.button("记到单词库", 220, end + 6, 82, lambda: rt.finish_word(True), True)
                self.button("再试一个", 310, end + 6, 75, lambda: rt.finish_word(False))
        elif rt.scene == "math":
            self.box(pg.Rect(71, 60, 122, 25))
            self.text(self.stage, f"答对 {rt.correct}  ·  答错 {rt.wrong}", 132, 64, face=self.bold, center=True)
            if rt.math_answered:
                end = self.panel(rt.message, 150, 241, 316)
                self.button("下一题", 389, end + 5, 77, rt.next_problem, True)
        elif rt.scene == "memo":
            self.draw_memos()
        elif rt.scene == "story":
            self.draw_story()
        if rt.notice:
            toast = pg.Rect(193, 8, 222, 28)
            self.box(toast, "#fff2cf")
            label = self.ellipsis(f"备忘提醒  {rt.notice}", 197, self.bold)
            self.text(self.stage, label, toast.x + 8, toast.y + 5, face=self.bold)
            self.text(self.stage, "×", toast.right - 12, toast.y + 5, face=self.bold)
            self.controls.append((toast, self.dismiss_notice))

    def dismiss_notice(self):
        self.runtime.notice = None

    def scroll_memos(self, offset):
        self.memo_scroll += offset

    def compose(self):
        rt = self.runtime
        self.composited.clear()
        self.list_areas.clear()
        self.controls.clear()
        self.focusables.clear()
        if self.control_scene != rt.scene:
            self.focus_key = None
        self.control_scene = rt.scene
        self.stage.fill("#ffffff")
        backdrop, rect = self.pose(rt.stage)
        self.stage.blit(backdrop, rect)
        if rt.scene != "intro":
            self.version_digit()
        for actor in rt.sprites:
            if actor.visible and actor.scale > 0:
                pose = self.pose(actor)
                self.stage.blit(*pose)
                self.composited[actor] = pose
        for name, watcher in rt.list_monitors.items():
            if watcher.get("visible"):
                self.list_monitor(name, watcher)
        for actor, pose in self.composited.items():
            prompt = self.question
            if prompt and prompt.actor is actor:
                self.bubble(self.lines(prompt.text), pose, False)
            elif actor.bubble:
                text, thinking = actor.bubble
                self.bubble(self.lines(text), pose, thinking)

        self.page_controls()
        if self.question:
            self.draw_input()
            if rt.scene == 'story':
                self.button('清空输入', 8, 290, 75, self.clear_input)
        return self.stage

    def draw_input(self):
        area = self.input_area
        if self.question.actor not in self.composited:
            prompt = pg.Rect(area.x, area.y - 23, area.width, 27)
            pg.draw.rect(self.stage, "#ffffff", prompt, border_radius=6)
            self.text(self.stage, self.question.text, prompt.x + 9, prompt.y + 4)
        pg.draw.rect(self.stage, "#ffffff", area, border_radius=7)
        pg.draw.rect(self.stage, "#4c97ff", area, 2, border_radius=7)
        pg.draw.rect(self.stage, "#4c97ff", self.send_area, border_radius=7)
        x, y = self.send_area.center
        pg.draw.lines(self.stage, "#ffffff", False, [(x - 6, y), (x - 2, y + 4), (x + 6, y - 5)], 2)
        view = self.input_view()
        before = self.input_text[:self.cursor]
        remaining = self.input_text[self.cursor:]
        shift = max(0, self.font.size(before + self.composition)[0] - view.width + 2)
        self.stage.set_clip(view)
        x = view.x - shift
        if self.select_all and not self.composition:
            width = self.font.size(self.input_text)[0]
            pg.draw.rect(self.stage, "#dcecff", (x, area.y + 6, width, 19))
        self.text(self.stage, before + self.composition + remaining, x, area.y + 6)
        at = x + self.font.size(before + self.composition)[0]
        pg.draw.line(self.stage, INK, (at, area.y + 7), (at, area.bottom - 7))
        self.stage.set_clip(None)

    def input_view(self):
        area = self.input_area
        return pg.Rect(area.x + 8, area.y + 3, self.send_area.x - area.x - 13, area.height - 6)

    def clear_input(self):
        if not self.composition:
            self.input_text, self.cursor, self.select_all = "", 0, False

    def set_caret(self, x):
        if self.composition:
            return
        view = self.input_view()
        shift = max(0, self.font.size(self.input_text[:self.cursor])[0] - view.width + 2)
        target = x - view.x + shift
        self.cursor = min(range(len(self.input_text) + 1),
                          key=lambda i: abs(self.font.size(self.input_text[:i])[0] - target))
        self.select_all = False

    def tab(self, reverse=False):
        self.compose()
        keys = [key for key, _ in self.focusables]
        if keys:
            start = keys.index(self.focus_key) if self.focus_key in keys else (0 if reverse else -1)
            self.focus_key = keys[(start + (-1 if reverse else 1)) % len(keys)]

    def activate_focus(self):
        self.compose()
        action = dict(self.focusables).get(self.focus_key)
        self.focus_key = None
        if action:
            action()
            self.sync_input()
            return True
        return False

    def draw(self, window):
        scale = min(window.get_width() / WIDTH, window.get_height() / HEIGHT)
        size = max(1, round(WIDTH * scale)), max(1, round(HEIGHT * scale))
        self.target = pg.Rect(0, 0, *size)
        self.target.center = window.get_rect().center
        window.fill("#24262d")
        window.blit(pg.transform.smoothscale(self.compose(), size), self.target)
        if self.question:
            pg.key.set_text_input_rect(pg.Rect(
                self.target.x + round(self.input_area.x * scale),
                self.target.y + round(self.input_area.y * scale),
                max(1, round(self.input_area.width * scale)),
                max(1, round(self.input_area.height * scale)),
            ))

    def point(self, position):
        x, y = position
        return ((x - self.target.x) * WIDTH // self.target.width,
                (y - self.target.y) * HEIGHT // self.target.height)

    def actor_at(self, point):
        for actor, (image, rect) in reversed(self.composited.items()):
            if rect.collidepoint(point) and image.get_at((point[0] - rect.x, point[1] - rect.y)).a:
                return actor
        return None

    def sync_input(self):
        if self.runtime.question is self.question:
            return
        self.focus_key = None
        self.question = self.runtime.question
        self.input_text = self.question.initial if self.question else ""
        self.composition, self.cursor = "", len(self.input_text)
        self.select_all = bool(self.input_text)
        if self.question:
            pg.key.start_text_input()
        else:
            pg.key.stop_text_input()

    def submit(self):
        if self.question is not None:
            self.runtime.submit(self.input_text)
            self.sync_input()

    def insert(self, text):
        if self.select_all:
            self.input_text, self.cursor = "", 0
            self.select_all = False
        text = text[:max(0, self.question.limit - len(self.input_text))]
        self.input_text = self.input_text[:self.cursor] + text + self.input_text[self.cursor:]
        self.cursor += len(text)
        self.composition = ""

    def edit(self, key, modifiers=0):
        if self.composition:
            return
        if modifiers & (pg.KMOD_CTRL | pg.KMOD_META) and key == pg.K_a:
            self.select_all = True
            return
        if self.select_all and key in (pg.K_BACKSPACE, pg.K_DELETE):
            self.input_text, self.cursor = "", 0
            self.select_all = False
            return
        if key in (pg.K_LEFT, pg.K_RIGHT, pg.K_HOME, pg.K_END):
            self.select_all = False
        if key in (pg.K_RETURN, pg.K_KP_ENTER) and not self.composition:
            self.submit()
        elif key == pg.K_LEFT:
            self.cursor = max(self.cursor - 1, 0)
        elif key == pg.K_RIGHT:
            self.cursor = min(self.cursor + 1, len(self.input_text))
        elif key == pg.K_HOME:
            self.cursor = 0
        elif key == pg.K_END:
            self.cursor = len(self.input_text)
        elif key == pg.K_BACKSPACE and self.cursor:
            self.input_text = self.input_text[:self.cursor - 1] + self.input_text[self.cursor:]
            self.cursor -= 1
        elif key == pg.K_DELETE:
            self.input_text = self.input_text[:self.cursor] + self.input_text[self.cursor + 1:]

    def scroll(self, position, amount):
        point = self.point(position)
        if self.runtime.scene == "memo" and self.memo_view.collidepoint(point):
            self.scroll_memos(-amount)
            return
        for name, rect in self.list_areas.items():
            if rect.collidepoint(point):
                self.list_scroll[name] = self.list_scroll.get(name, 0) - amount
                break

    def click(self, position):
        self.focus_key = None
        point = self.point(position)
        if not self.target.collidepoint(position):
            return
        if self.question and self.input_area.collidepoint(point):
            if self.send_area.collidepoint(point) and not self.composition:
                self.submit()
            elif not self.send_area.collidepoint(point):
                self.set_caret(point[0])
            return
        if self.runtime.scene != self.control_scene:
            self.compose()
        for rect, action in reversed(self.controls):
            if rect.collidepoint(point):
                action()
                self.sync_input()
                self.compose()
                return
        if not any(rect.collidepoint(point) for rect in self.list_areas.values()):
            if actor := self.actor_at(point):
                self.runtime.click_actor(actor)
                self.sync_input()
                self.compose()
