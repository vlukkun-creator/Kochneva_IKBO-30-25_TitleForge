import tempfile
import unittest
from pathlib import Path
from logic.models import Source, Title, Project
from logic.project_manager import ProjectManager
from logic.subtitle_parser import parse_srt
from data.project_storage import save_project, load_project, export_srt
from data.file_access import output_path


class CoreTests(unittest.TestCase):
    def test_json_roundtrip(self):
        title = Title("intro", "TitleForge", 0, 4, font="Verdana", size=48,
                      color="#123456", fade_in=True, fade_duration=1.5)
        project = Project(Source(color="#445566"), [title])
        with tempfile.TemporaryDirectory() as directory:
            path = save_project(project, Path(directory) / "project.json")
            self.assertEqual(load_project(path), project)

    def test_srt_import_and_export(self):
        imported = parse_srt("1\n00:00:01,000 --> 00:00:03,500\nПривет!\n")
        manual = Title("lower_third", "Иван Иванов", 0, 1, signature="Студент")
        project = Project(Source(duration=5), imported + [manual])
        with tempfile.TemporaryDirectory() as directory:
            path = export_srt(project, Path(directory) / "test.srt")
            result = parse_srt(path.read_text(encoding="utf-8"))
        self.assertEqual([t.text for t in result], ["Иван Иванов\nСтудент", "Привет!"])
        self.assertEqual([(t.start, t.end) for t in result], [(0, 1), (1, 3.5)])

    def test_invalid_data(self):
        manager = ProjectManager()
        manager.set_source(Source(duration=10))
        for title in (Title("intro", "Текст", 5, 2),
                      Title("intro", "Текст", 0, 11),
                      Title("intro", "Текст", 0, 2, fade_in=True, fade_duration=3),
                      Title("intro", "Текст", 0, 2, font="Unknown")):
            with self.assertRaises(ValueError):
                manager.add(title)
        self.assertEqual(manager.project.titles, [])
        with self.assertRaises(ValueError):
            parse_srt("1\n00:00:04,000 --> 00:00:01,000\nТекст")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.json"
            path.write_text("{broken}", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_project(path)
            video = Path(directory) / "source.mp4"
            with self.assertRaises(ValueError):
                output_path(video, ".mp4", video)
