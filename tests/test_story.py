"""No downloads required. Test real scene handoff and all three model calls."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from panda.features import Store
from panda.scenes import Scenes
from panda.story import MAX_PAGE, Story, StoryJob, tiny_lead, tiny_sample


class OfflineStoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        for name in ("stories15M.bin", "tok5000.bin", "story_engine.exe"):
            (self.folder / name).touch()
        self.story = Story("从前", "月亮", "乐乐", "突然下起糖果雨", "把伞倒过来接糖")

    def run_story(self, generate):
        with patch.object(StoryJob, "_run_engine", generate):
            job = StoryJob(self.story, self.folder, seed=42)
            self.assertTrue(job.done.wait(5))
            job.close()
        return job

    def test_all_three_pages_are_generated_in_context(self):
        outputs = ("看看糖果到底是从哪里来的。", "为小兔子收集一篮彩色的糖果。", "把糖果分给了等在树下的朋友。")
        inputs = [[], [], []]

        def generate(job, args, deadline):
            i = int(job.phase[-3]) - 1
            prompt = args[-1]
            inputs[i].append(prompt)
            return prompt + outputs[i]

        job = self.run_story(generate)
        self.assertIsNotNone(job.result)
        self.assertEqual(len(job.result), 3)
        for i, page in enumerate(job.result):
            self.assertIn(outputs[i], page)
            self.assertLessEqual(len(page), MAX_PAGE)
            if i:
                self.assertIn(outputs[i-1], inputs[i][0])
        self.assertIn("月亮", job.result[0])
        self.assertIn("糖果雨", job.result[0])
        self.assertIn("把伞倒过来接糖", job.result[2])
        self.assertNotIn("会说话的小书", "".join(job.result))

    def test_rejects_incomplete_or_repeated_output(self):
        for text in ("没有句号", "太短。", "一个很大的球，一个很大的球。", "作为一个语言模型我不能。"):
            self.assertEqual(tiny_sample("前文" + text, "前文", self.story, 0, 50), "")
        self.assertEqual(tiny_sample("没有回显的完整句子也要过滤掉。", "前文", self.story, 0, 50), "")

    def test_failed_middle_does_not_mix_generated_text_with_fallback(self):
        def generate(job, args, deadline):
            return args[-1] + ("到天上看看云朵里藏着什么。" if "1/3" in job.phase else "写到一半")

        job = self.run_story(generate)
        self.assertIsNone(job.result)
        s = Scenes(Store(":memory:"), story_job=lambda story: job)
        self.addCleanup(s.close)
        s.open("story")
        s.step(1 / 30)
        self.assertIn("模板", s.story_status)
        self.assertEqual(s.story_paragraphs, s.story.template())

    def test_long_custom_inputs_leave_room_for_the_model(self):
        story = Story("几千年前", "湖"*24, "乐乐", "雨"*48, "伞"*48)
        leads = [tiny_lead(story, i, 0) for i in range(3)]
        for value, lead in zip((story.place, story.obstacle, story.solution), leads):
            self.assertIn(value, lead)
            self.assertLess(len(lead), MAX_PAGE-10)

    def test_timeout_and_late_result(self):
        job = StoryJob(self.story, self.folder, seconds=0)
        self.assertTrue(job.done.wait(3))
        self.assertIn("超时", job.failure)
        self.assertIsNone(job.result)
        s = Scenes(Store(":memory:"), story_job=lambda story: job)
        self.addCleanup(s.close)
        s.open("story")
        s.use_template()
        job.result = ("过期的开头", "过期的经过", "过期的结尾")
        s.step(1 / 30)
        self.assertEqual(s.story_paragraphs, s.story.template())
        self.assertIn("手动", s.story_status)


if __name__ == "__main__":
    unittest.main()
