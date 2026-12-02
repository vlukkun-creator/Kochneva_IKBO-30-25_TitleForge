import os
import unittest
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from logic.models import Source
from ui.main_window import MainWindow


class UITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_preview_play_pause(self):
        window = MainWindow()
        self.addCleanup(window.close)
        self.assertFalse(window.play_button.isEnabled())
        window.manager.set_source(Source(width=320, height=180, fps=25, duration=2))
        window.refresh_project()
        window.play_button.click()
        self.assertTrue(window.play_timer.isActive())
        QTest.qWait(250)
        self.assertGreater(window.slider.value(), 0)
        window.pause_button.click()
        position = window.slider.value()
        self.assertFalse(window.play_timer.isActive())
        QTest.qWait(150)
        self.assertEqual(window.slider.value(), position)
        window.play_button.click()
        self.assertEqual(window.slider.value(), position)
        QTest.qWait(250)
        self.assertGreater(window.slider.value(), position)
        self.assertIsNotNone(window.preview.frame)
