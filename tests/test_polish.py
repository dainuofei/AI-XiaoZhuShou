import ast
from datetime import datetime
from pathlib import Path
import tempfile
import types
import unittest

from panda.features import Store, next_occurrence


def lightweight_class(file, name, methods, globals_):
    """Run real class methods without loading SDL assets or launching the story engine."""
    source = ast.parse(Path(file).read_text(encoding="utf-8"))
    cls = next(node for node in source.body if isinstance(node, ast.ClassDef) and node.name == name)
    cls.bases = []
    cls.body = [node for node in cls.body if isinstance(node, ast.FunctionDef) and node.name in methods]
    namespace = dict(globals_)
    exec(compile(ast.Module(body=[cls], type_ignores=[]), file, "exec"), namespace)
    return namespace[name]


class StoriesAndReminders(unittest.TestCase):
    def setUp(self):
        self.cls = lightweight_class("panda/scenes.py", "Scenes", {
            "edit_memo", "ask_memo_name", "submit_memo_name", "ask_memo_date",
            "submit_memo_date", "back_memo", "back", "save_memo", "complete_story",
            "manage_story", "story_materials", "move_story_material",
            "confirm_story_material", "remove_story_material", "click_actor",
        }, {"next_occurrence": next_occurrence})
        self.scene = self.cls()
        self.scene.scene = "memo"
        self.scene.panda = None
        self.scene.confirm_delete = None
        self.scene.clock = lambda: datetime(2026, 12, 18)
        self.scene.ask_now = lambda actor, prompt, action, initial="", limit=48: setattr(
            self.scene, "entry", types.SimpleNamespace(action=action, initial=initial))

    def test_reminder_back_preserves_name_and_date_without_saving(self):
        s = self.scene
        s.edit_memo()
        s.entry.action("体检")
        s.back("0203")
        self.assertEqual(s.entry.initial, "体检")
        s.entry.action("新体检")
        self.assertEqual(s.entry.initial, "0203")
        s.entry.action("02031000")
        self.assertEqual(s.memo_editor["step"], "frequency")
        s.back()
        self.assertEqual(s.entry.initial, "02031000")
        self.assertIsNone(s.memo_form)

    def test_add_memo_actor_does_not_replace_active_draft(self):
        s = self.scene
        s.edit_memo()
        s.entry.action("体检")
        previous = s.entry
        s.click_actor(types.SimpleNamespace(name="按钮-添加备忘"))
        self.assertIs(s.entry, previous)
        self.assertEqual(s.memo_editor["name"], "体检")

    def test_deletion_persists_and_clears_pending_priority(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "data.sqlite3"
            s = self.scene
            s.store = Store(path)
            s.store.add_word("panda")
            s.store.save_memo("钢琴", "02031000", False, s.clock())
            s.store.add_place("宁波")
            s.store.add_place("杭州")
            s.store.add_challenge("缺电", "充电")
            s.story_place, s.story_challenge = "宁波", ("缺电", "充电")
            s.manage_story("place")
            s.confirm_story_material("宁波")
            s.remove_story_material()
            self.assertIsNone(s.story_place)
            s.manage_story("challenge")
            s.confirm_story_material(("缺电", "充电"))
            s.remove_story_material()
            self.assertIsNone(s.story_challenge)
            s.store.close()
            db = Store(path)
            try:
                self.assertEqual(db.places(), ["杭州"])
                self.assertEqual(db.challenges(), [])
                self.assertIn("panda", db.words())
                self.assertEqual(db.memos()[0].name, "钢琴")
            finally:
                db.close()

    def test_story_render_keeps_generation_source(self):
        s = self.scene
        s.story = types.SimpleNamespace(paragraphs=lambda detail: ("模板" if detail is None else detail,))
        s.complete_story(None, "已手动使用模板")
        self.assertEqual(s.story_paragraphs, ("模板",))
        self.assertEqual(s.story_status, "已手动使用模板")
        s.complete_story("模型续写", "本地模型生成")
        self.assertEqual(s.story_paragraphs, ("模型续写",))
        self.assertEqual(s.story_status, "本地模型生成")


class InputTests(unittest.TestCase):
    def test_composition_protects_committed_text_and_caret_is_clickable(self):
        pg = types.SimpleNamespace(**{name: i for i, name in enumerate((
            "K_a", "K_BACKSPACE", "K_DELETE", "K_LEFT", "K_RIGHT", "K_HOME", "K_END", "K_RETURN", "K_KP_ENTER",
        ), 1)}, KMOD_CTRL=32, KMOD_META=64)
        cls = lightweight_class("panda/display.py", "Display", {"edit", "set_caret", "clear_input"}, {"pg": pg})
        d = cls()
        d.input_text, d.cursor, d.select_all, d.composition = "你好世界", 4, False, "shi"
        d.submit = lambda: self.fail("IME confirm must not submit")
        for key in (pg.K_BACKSPACE, pg.K_DELETE, pg.K_LEFT, pg.K_RETURN):
            d.edit(key)
        self.assertEqual((d.input_text, d.cursor), ("你好世界", 4))
        d.composition = ""
        d.input_view = lambda: types.SimpleNamespace(x=10, width=120)
        d.font = types.SimpleNamespace(size=lambda text: (len(text) * 10, 12))
        d.set_caret(30)
        d.edit(pg.K_DELETE)
        self.assertEqual(d.input_text, "你好界")
        d.clear_input()
        self.assertEqual((d.input_text, d.cursor), ("", 0))


if __name__ == "__main__":
    unittest.main()
