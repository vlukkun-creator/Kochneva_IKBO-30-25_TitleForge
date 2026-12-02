import os
import subprocess
import tempfile
import unittest
from pathlib import Path
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from logic.models import Source, Title, Project
from logic.renderer import opacity, render_overlay, compose_frame
from logic.video_processor import ffmpeg_exe, probe_video, read_frame, export_mp4


class MediaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_fade_and_preview(self):
        source = Source(width=320, height=180, fps=10, duration=3)
        title = Title("intro", "TitleForge", 1, 3, fade_in=True, fade_duration=1)
        project = Project(source, [title])
        self.assertEqual([opacity(title, t) for t in (0.5, 1, 1.5, 2, 3)],
                         [0, 0, 0.5, 1, 0])
        for t, expected in [(1, 0), (1.5, 127), (2, 255)]:
            overlay = render_overlay(project, t)
            self.assertAlmostEqual(max(bytes(overlay.constBits())[3::4]), expected, delta=1)
        preview = compose_frame(read_frame(source, 2), project, 2)
        self.assertEqual((preview.width(), preview.height()), (320, 180))

    def test_background_mp4_export(self):
        source = Source(width=320, height=180, fps=10, duration=2)
        project = Project(source, [Title("intro", "TitleForge", 0, 2, fade_in=True)])
        progress = []
        with tempfile.TemporaryDirectory() as directory:
            path = export_mp4(project, Path(directory) / "background.mp4", progress.append)
            video = probe_video(path)
            frame = read_frame(video, 1.5)
            self.assertEqual((video.width, video.height), (320, 180))
            self.assertAlmostEqual(video.duration, 2, delta=0.2)
            self.assertGreater(max(bytes(frame.constBits())), 200)
        self.assertEqual(progress[-1], 100)

    def test_mp4_source_and_export(self):
        with tempfile.TemporaryDirectory() as directory:
            original = Path(directory) / "source.mp4"
            subprocess.run(
                [ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y",
                 "-f", "lavfi", "-i", "color=c=blue:s=320x180:r=10",
                 "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100",
                 "-t", "2", "-c:v", "libx264", "-c:a", "aac", str(original)],
                check=True, capture_output=True, timeout=30)
            original_bytes = original.read_bytes()
            source = probe_video(original)
            self.assertEqual(read_frame(source, 0.5).width(), 320)
            project = Project(source, [Title("lower_third", "Иван", 0, 1, signature="Студент")])
            path = export_mp4(project, Path(directory) / "result.mp4")
            self.assertEqual(probe_video(path).width, 320)
            audio = subprocess.run(
                [ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-i", str(path),
                 "-map", "0:a:0", "-f", "null", "-"],
                capture_output=True, timeout=30)
            self.assertEqual(audio.returncode, 0, audio.stderr)
            self.assertEqual(original.read_bytes(), original_bytes)
