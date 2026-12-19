"""Exercise the four scenes with a fresh, in-memory notebook."""

from datetime import datetime, timedelta
import random
import tempfile
import unittest

from panda.features import Problem, Store, reminder_time, spelling_hint
from panda.scenes import Scenes
from panda.story import TALES, StoryJob


class FeatureTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 19, 10, 15)
        missing = tempfile.TemporaryDirectory()
        self.addCleanup(missing.cleanup)
        self.scene = Scenes(Store(":memory:"), clock=lambda: self.now, rng=random.Random(42),
                            story_job=lambda story: StoryJob(story, directory=missing.name))
        self.addCleanup(self.scene.close)

    def test_opening_reaches_original_four_actors(self):
        s = self.scene
        for _ in range(1500):
            s.step(1 / 30)
            if s.scene == "home":
                break
        self.assertEqual(s.scene, "home")
        self.assertEqual({a.name for a in s.sprites if a.visible and a is not s.panda},
                         {"单词纠正器", "试试谁最强", "故事制造机", "再也忘不了"})

    def test_opening_word_prefers_notebook_but_keeps_other_choices(self):
        s = self.scene
        s.open("spelling")
        s.submit("ＡＰＰＬＯ")
        self.assertEqual(s.candidates[0], "apple")
        self.assertIn("apply", s.candidates)
        s.finish_word("apple")
        self.assertIn("最后一个字母是 e", s.message)
        self.assertEqual(s.words.count("apple"), 1)
        self.assertNotIn("applo", s.words)
        s.submit("freind")
        self.assertIn("friend", s.candidates)
        s.finish_word("friend")
        self.assertIn("friend", s.store.words())
        self.assertNotIn("freind", s.words)

    def test_original_saved_typo_never_certified_as_correct(self):
        s = self.scene
        s.open("spelling")
        s.submit("applo")
        s.finish_word(s.pending_word)
        self.assertIn("applo", s.store.words())
        s.speller = None
        s.submit("applo")
        self.assertEqual(s.candidates[0], "apple")
        self.assertNotIn("拼写正确", s.message)
        s.finish_word()
        s.submit("apple")
        self.assertIn("拼写正确", s.message)

    def test_one_edit_hints(self):
        self.assertIn("顺序", spelling_hint("freind", "friend"))
        self.assertIn("漏", spelling_hint("aple", "apple"))
        self.assertIn("多写", spelling_hint("appple", "apple"))

    def test_known_word_can_be_kept_without_a_typo(self):
        s = self.scene
        s.open("spelling")
        s.submit("banana")
        self.assertEqual(s.known_word, "banana")
        s.remember_word(s.known_word)
        self.assertIn("banana", s.store.words())
        s.submit("applo")
        s.finish_word()
        self.assertIsNone(s.known_word)

    def test_arithmetic_ranges(self):
        rng = random.Random(18)
        for grade in range(1, 7):
            problems = [Problem.choose(grade, rng) for _ in range(500)]
            self.assertEqual({p.operator for p in problems}, {1, 2} if grade <= 2 else {1, 2, 3, 4})
            for p in problems:
                if grade <= 2:
                    self.assertGreaterEqual(p.answer, 0)
                if p.operator == 4:
                    self.assertEqual(p.answer * p.right, p.left)
                    self.assertIn(str(p.answer), p.explanation())

    def test_mistake_returns_after_two_other_answers_and_resets_on_exit(self):
        s = self.scene
        s.open("math")
        first = s.problem
        s.submit("oops")
        self.assertEqual(s.wrong, 0)
        s.submit(str(first.answer + 1))
        for _ in range(2):
            s.next_problem()
            self.assertNotEqual(s.problem, first)
            s.submit(str(s.problem.answer))
        s.next_problem()
        self.assertEqual(s.problem, first)
        s.submit(str(first.answer))
        self.assertEqual((s.correct, s.wrong), (3, 1))
        self.assertFalse(s.reviews)
        s.next_problem()
        s.submit(str(s.problem.answer + 1))
        s.back()
        s.open("math")
        self.assertFalse(s.reviews)

    def test_original_codes_and_natural_dates(self):
        for text, expected in {
            "12051730": datetime(2027, 12, 5, 17, 30),
            "２月２９日 ８：００": datetime(2028, 2, 29, 8),
            "明天下午五点半": datetime(2026, 12, 20, 17, 30),
            "今晚八点": datetime(2026, 12, 19, 20),
            "下星期一早上七点零五分": datetime(2026, 12, 21, 7, 5),
            "周六09:00": datetime(2026, 12, 26, 9),
            "二十分钟后": self.now + timedelta(minutes=20),
            "两小时后": self.now + timedelta(hours=2),
        }.items():
            with self.subTest(text=text):
                self.assertEqual(reminder_time(text, self.now), expected)
        for text in ("今天九点", "13:61", "00000000", "0分钟后", "下午25点", "改天"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                reminder_time(text, self.now)

    def test_confirmation_and_annual_reminder(self):
        s = self.scene
        s.open("memo")
        s.edit_memo()
        s.submit("打篮球")
        s.submit("明天下午五点半")
        self.assertIn("17:30", s.message)
        self.assertFalse(s.store.memos())
        s.back()
        self.assertEqual(s.entry.initial, "明天下午五点半")
        s.submit(s.entry.initial)
        s.save_memo(True)
        self.assertEqual(s.store.memos()[0].code, "12201730")
        self.now = datetime(2026, 12, 20, 17, 30)
        s.step(1)
        self.assertEqual(s.notice, "打篮球")
        self.assertEqual(s.store.memos()[0].due, self.now.replace(year=2027))

    def test_elapsed_confirmation_does_not_roll_over_to_next_year(self):
        s = self.scene
        s.open("memo")
        s.edit_memo()
        s.submit("喝水")
        s.submit("1分钟后")
        self.now += timedelta(minutes=2)
        s.save_memo(False)
        self.assertFalse(s.store.memos())
        self.assertEqual(s.memo_editor["step"], "date")

    def test_deck_covers_scratch_pairs_without_needing_the_model(self):
        s = self.scene
        s.open("story")
        previous = None
        for _ in range(2):
            seen = set()
            for _ in range(7):
                if previous:
                    s.start_story()
                key = s.story.obstacle, s.story.solution
                self.assertNotEqual(key, previous)
                self.assertNotIn(key, seen)
                previous = key
                seen.add(key)
                self.assertTrue(s.job.done.wait(2))
                s.step(1 / 30)
                self.assertEqual(len(s.story_paragraphs), 3)
                self.assertIn("模板", s.story_status)
            self.assertEqual(seen, set(TALES))

    def test_custom_ingredients_and_manual_template(self):
        s = self.scene
        s.open("story")
        s.add_place()
        s.submit("月亮")
        s.add_challenge()
        s.submit("突然下起糖果雨")
        s.submit("把伞倒过来")
        s.start_story()
        s.use_template()
        for page, phrase in zip(s.story_paragraphs, ["月亮", "糖果雨", "把伞倒过来"], strict=True):
            self.assertIn(phrase, page)
        self.assertIsNone(s.job)
        s.step(1)
        self.assertIn("手动", s.story_status)

    def test_rewrite_preserves_current_materials_and_next_choices(self):
        s = self.scene
        s.open("story")
        s.use_template()
        s.turn_story(2)
        original = s.story
        s.add_place()
        s.submit("糖果岛")
        s.rewrite_story()
        self.assertEqual(s.story, original)
        self.assertEqual(s.story_page, 0)
        self.assertEqual(s.story_paragraphs, ())
        self.assertIsNotNone(s.job)
        s.start_story()
        self.assertEqual(s.story.place, "糖果岛")


if __name__ == "__main__":
    unittest.main()
