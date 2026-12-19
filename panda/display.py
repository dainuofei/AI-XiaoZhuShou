"""Render the original 480 × 360 project stage and Scratch-style input."""

import io
import os
import re
from functools import lru_cache
from pathlib import Path

import pygame as pg

from .runtime import ASSETS


WIDTH, HEIGHT = 480, 360
INK = "#513f37"
EDGE = "#ac8c64"
ORANGE = "#fc662c"
PAPER = "#fffdf1"
# Highlight, body, lower edge and lettering, picked to match the four sprites.
COLORS = {
    "spelling": ("#ffaf66", "#ff803d", "#da4a1d", "#682405"),
    "memo": ("#ffe693", "#ffc546", "#d5911f", "#614011"),
    "math": ("#89e2ff", "#58c6ff", "#2386ce", "#103d64"),
    "story": ("#bbeb71", "#96d849", "#599e1f", "#234e12"),
}
CREAM = ("#ffffff", "#fff6d8", "#ebce96", INK)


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
        self.number = pg.font.Font(family, 18)
        self.number.set_bold(True)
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

    @property
    def palette(self):
        return COLORS.get(self.runtime.scene, COLORS["story"])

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
                    # Keep Chinese closing punctuation with the preceding character.
                    split = len(line)
                    if self.runtime.scene != "intro" and len(line) > 1:
                        if unit in "。！？；，、：”’）…」" or line[-1] in "“‘（「":
                            split -= 1
                    lines.append(line[:split].rstrip())
                    line = line[split:]
                line += unit if line else unit.lstrip()
        lines.append(line.rstrip())
        return lines

    def bubble(self, lines, pose, thinking, face=None):
        picture, rect = pose
        opaque = picture.get_bounding_rect()
        if not opaque.height:
            return
        cap = picture.subsurface((0, opaque.top, picture.get_width(), min(8, opaque.height))).get_bounding_rect()
        left, right = rect.x + cap.left, rect.x + cap.right
        face = face or self.font
        padding, line_height = 10, 22 if face is self.number else 16
        content_width = max(face.size(line)[0] for line in lines)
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
            self.text(self.stage, line, x + 2 + padding, y + padding + index * line_height,
                      face=face, color="#575e75" if self.runtime.scene == "intro" else INK)

    def list_monitor(self, name, watcher):
        rect = pg.Rect(watcher["x"], watcher["y"], watcher["width"], watcher["height"])
        items = self.runtime.list_items(self.runtime.stage, name)
        self.list_areas[name] = rect
        # Scratch shows the original list size and each item in an orange row.
        pg.draw.rect(self.stage, "#ffebc6", rect, border_radius=7)
        pg.draw.rect(self.stage, EDGE, rect, 1, border_radius=7)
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

    def box(self, rect, color=PAPER):
        pg.draw.rect(self.stage, color, rect, border_radius=8)
        pg.draw.rect(self.stage, EDGE, rect, 1, border_radius=8)

    def candy(self, rect, palette, raised=False):
        """A small glossy rim like the painted buttons on the original stage."""
        top, body, base, ink = palette
        radius = min(11, rect.height // 2)
        if raised:
            rect = rect.move(0, -1)
        pg.draw.rect(self.stage, "#8b754d", rect.move(0, 2), border_radius=radius)
        pg.draw.rect(self.stage, base, rect, border_radius=radius)
        pg.draw.rect(self.stage, body, rect.inflate(-2, -4).move(0, -1), border_radius=radius - 1)
        sheen = pg.Rect(rect.x + 4, rect.y + 2, rect.width - 8, 8)
        pg.draw.rect(self.stage, top, sheen, border_radius=5)
        pg.draw.line(self.stage, "#fffef2", (rect.x + 8, rect.y + 3), (rect.x + 13, rect.y + 3))
        pg.draw.rect(self.stage, INK, rect, 1, border_radius=radius)

    def version_digit(self):
        # The original backdrop paints the version into the artwork.
        # Cover only the two numerals, keeping the artwork and palette intact.
        ink = self.stage.get_at((230, 41))
        for y in range(33, 47):
            color = self.stage.get_at((234, y))
            pg.draw.line(self.stage, color, (226, y), (233, y))
            color = self.stage.get_at((250, y))
            pg.draw.line(self.stage, color, (239, y), (248, y))
        # Match the hand-drawn title with a pair of little twos for V2.2.
        for x in (227, 241):
            pg.draw.lines(self.stage, ink, False,
                          [(x, 36), (x + 2, 34), (x + 4, 34), (x + 5, 37), (x, 44), (x + 5, 44)], 2)

    def button(self, label, x, y, width, action, accent=False):
        rect = pg.Rect(x, y, width, 25)
        palette = self.palette if accent else CREAM
        hover = pg.mouse.get_focused() and rect.collidepoint(self.point(pg.mouse.get_pos()))
        self.candy(rect, palette, hover)
        self.text(self.stage, self.ellipsis(label, width - 6, self.bold), rect.centerx, y + 4 - int(hover),
                  palette[3], self.bold, center=True)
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
        self.box(outer, "#ffedaf")
        self.text(self.stage, "备忘列表", outer.centerx, 90, face=self.bold, center=True)
        max_first = max(0, len(rt.memos) - 5)
        self.memo_scroll = min(max_first, max(0, self.memo_scroll))
        if not rt.memos and not rt.memo_editor:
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
            end = self.panel(rt.message, 318, 110, 156)
            if rt.memo_form:
                self.button("仅一次", 318, end + 7, 77, lambda: rt.save_memo(False), True)
                self.button("每年", 401, end + 7, 73, lambda: rt.save_memo(True))
            elif rt.confirm_delete:
                self.button("删除", 318, end + 7, 77, lambda: rt.finish_delete(True))
                self.button("取消", 401, end + 7, 73, rt.back, True)

    def draw_story(self):
        rt = self.runtime
        if rt.story_manager:
            self.draw_story_manager()
            return
        if rt.entry:
            return
        self.button("管理地点", 13, 277, 78, lambda: rt.manage_story("place"))
        self.button("管理困难", 196, 277, 78, lambda: rt.manage_story("challenge"))
        if rt.job or rt.story_paragraphs:
            self.button("清空故事", 375, 277, 78, rt.clear_story)
        if rt.job:
            end = self.panel(f"咕噜咕噜造故事啦…\n{rt.job.phase}", 235, 110, 219)
            self.button("用模板", 235, end + 7, 67, rt.use_template)
            self.button("取消", 311, end + 7, 57, rt.stop_story)
        elif rt.story_paragraphs:
            self.story_sheet()
        else:
            self.panel("点「再讲一个」造新故事。", 235, 110, 219)
        if rt.message and not rt.story_paragraphs:
            self.panel(rt.message, 210, 58, 260)

    def story_sheet(self):
        rt = self.runtime
        paper = pg.Rect(202, 64, 268, 200)
        self.box(paper.move(-3, 3), "#e2cb94")
        self.box(paper)
        # A bookmark and a ruled page next to the original furnace.
        pg.draw.polygon(self.stage, "#73aa38", [(217, 64), (231, 64), (231, 88),
                                                 (224, 83), (217, 88)])
        label = rt.message or rt.story_status
        self.text(self.stage, self.ellipsis(label, 175, self.small), 239, 71, "#516729", self.small)
        self.text(self.stage, f"{rt.story_page + 1} / {len(rt.story_paragraphs)}",
                  439, 70, face=self.bold, center=True)
        lines = self.lines(rt.story_paragraphs[rt.story_page], paper.width - 26)
        spacing = min(21, max(1, 136 // len(lines)))
        for y in range(110, 229, spacing):
            pg.draw.line(self.stage, "#efe2bd", (215, y), (456, y))
        for i, line in enumerate(lines):
            self.text(self.stage, line, 215, 92 + i * spacing)
        if rt.story_page:
            self.button("上一页", 215, 230, 70, lambda: rt.turn_story(-1))
        if rt.story_page < len(rt.story_paragraphs) - 1:
            self.button("下一页", 386, 230, 70, lambda: rt.turn_story(1), True)
        else:
            self.button("换个讲法", 377, 230, 79, rt.rewrite_story, True)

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
        if rt.scene == "spelling" and rt.pending_word:
            end = self.panel(rt.message, 305, 80, 165)
            for index, word in enumerate(rt.candidates):
                self.button(word, 305, end + 6, 165,
                            lambda choice=word: rt.finish_word(choice), index == 0)
                end += 31
            if rt.pending_word not in rt.words:
                self.button("保留原词", 305, end + 6, 79, lambda: rt.finish_word(rt.pending_word))
            self.button("再试一个", 391, end + 6, 79, rt.finish_word)
        elif rt.scene == "spelling" and rt.known_word and rt.known_word not in rt.words:
            self.button("记到单词库", 17, 293, 110, lambda word=rt.known_word: rt.remember_word(word), True)
        elif rt.scene == "math":
            self.box(pg.Rect(71, 60, 137, 25), "#e6f7ff")
            self.text(self.stage, f"答对 {rt.correct}", 105, 64, "#28712e", self.bold, True)
            self.text(self.stage, f"答错 {rt.wrong}", 174, 64, "#9d451b", self.bold, True)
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
                if actor.name == "按钮-添加备忘" and rt.memo_editor:
                    continue
                if actor.name.startswith("按钮-") and rt.scene == "story" and (rt.entry or rt.story_manager):
                    continue
                pose = self.pose(actor)
                self.stage.blit(*pose)
                self.composited[actor] = pose
        for name, watcher in rt.list_monitors.items():
            if watcher.get("visible"):
                self.list_monitor(name, watcher)
        for actor, pose in self.composited.items():
            prompt = self.question
            if prompt and prompt.actor is actor:
                text = rt.message if rt.scene == "spelling" and rt.message else prompt.text
                self.bubble(self.lines(text), pose, False)
            elif actor.bubble:
                text, thinking = actor.bubble
                face = self.number if actor.name in ("数字左侧", "数字右侧") else None
                self.bubble(self.lines(text), pose, thinking, face)

        self.page_controls()
        if self.question:
            self.draw_input()
            if rt.scene == 'story':
                self.button('清空输入', 8, 287, 75, self.clear_input)
        return self.stage

    def draw_input(self):
        area = self.input_area
        if self.question.actor not in self.composited:
            prompt = pg.Rect(area.x, area.y - 23, area.width, 27)
            pg.draw.rect(self.stage, "#ffffff", prompt, border_radius=6)
            self.text(self.stage, self.question.text, prompt.x + 9, prompt.y + 4)
        pg.draw.rect(self.stage, "#ffffff", area, border_radius=7)
        pg.draw.rect(self.stage, self.palette[2], area, 2, border_radius=7)
        self.candy(self.send_area, self.palette)
        x, y = self.send_area.center
        pg.draw.lines(self.stage, self.palette[3], False, [(x - 6, y), (x - 2, y + 4), (x + 6, y - 5)], 2)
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
