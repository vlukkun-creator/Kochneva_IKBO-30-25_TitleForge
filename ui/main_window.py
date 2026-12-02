"""Главное окно TitleForge: команды, список титров, редактор и предпросмотр."""
from dataclasses import replace
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QGroupBox, QSlider, QFileDialog, QMessageBox, QDialog, QScrollArea,
)
from logic.models import Title, KINDS
from logic.project_manager import ProjectManager
from logic.subtitle_parser import load_srt
from logic.renderer import compose_frame
from logic.video_processor import probe_video, read_frame
from data.project_storage import save_project, load_project, export_srt
from data.file_access import input_path
from ui.preview_widget import PreviewWidget
from ui.dialogs import TitleEditor, TitleDialog, BackgroundDialog, ExportDialog, show_error


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("TitleForge")
        self.resize(1240, 730)
        self.manager = ProjectManager()
        self.cache_key, self.cache_frame = None, None
        self.set_up_ui()
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(160)
        self.timer.timeout.connect(self.refresh_preview)
        self.play_timer = QTimer(self)
        self.play_timer.timeout.connect(self.advance_preview)
        self.refresh_project()

    @property
    def project(self):
        return self.manager.project

    def button(self, row, text, callback):
        button = QPushButton(text)
        button.clicked.connect(callback)
        row.addWidget(button)
        return button

    def set_up_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        tools = QHBoxLayout()
        self.button(tools, "Новый проект", self.new_project)
        self.button(tools, "Открыть проект (JSON)", self.open_project)
        self.save_button = self.button(tools, "Сохранить проект (JSON)", self.save_current)
        tools.addStretch()
        layout.addLayout(tools)

        source_row = QHBoxLayout()
        self.button(source_row, "Загрузить видео (MP4)", self.choose_video)
        self.button(source_row, "Создать фон", self.choose_background)
        self.source_label = QLabel("Источник не выбран")
        source_row.addWidget(self.source_label, 1)
        layout.addLayout(source_row)

        workspace = QHBoxLayout()
        left = QGroupBox("Титры")
        left.setMinimumWidth(210)
        left.setMaximumWidth(270)
        left_layout = QVBoxLayout(left)
        self.add_buttons = []
        for kind in ("intro", "lower_third", "credits"):
            self.add_buttons.append(self.button(left_layout, KINDS[kind],
                                                 lambda checked=False, kind=kind: self.add_title(kind)))
        self.add_buttons.append(self.button(left_layout, "Импорт SRT", self.import_subtitles))
        left_layout.addWidget(QLabel("Список элементов"))
        self.list = QListWidget()
        self.list.currentRowChanged.connect(self.on_selection)
        left_layout.addWidget(self.list, 1)
        self.delete_button = self.button(left_layout, "Удалить выбранный", self.remove_title)
        workspace.addWidget(left)

        middle = QGroupBox("Предварительный просмотр")
        middle_layout = QVBoxLayout(middle)
        self.preview = PreviewWidget()
        middle_layout.addWidget(self.preview, 1)
        workspace.addWidget(middle, 1)

        right = QGroupBox("Параметры")
        right.setMinimumWidth(350)
        right.setMaximumWidth(400)
        right_layout = QVBoxLayout(right)
        self.editor = TitleEditor()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.editor)
        right_layout.addWidget(scroll, 1)
        self.apply_button = self.button(right_layout, "Применить изменения", self.apply_title)
        workspace.addWidget(right)
        layout.addLayout(workspace, 1)

        timeline = QHBoxLayout()
        self.play_button = self.button(timeline, "Воспроизвести", self.play_preview)
        self.pause_button = self.button(timeline, "Пауза", self.pause_preview)
        self.current_time = QLabel("00:00.000")
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 0)
        self.slider.valueChanged.connect(self.on_time)
        self.slider.sliderPressed.connect(self.pause_preview)
        self.total_time = QLabel("00:00.000")
        timeline.addWidget(self.current_time)
        timeline.addWidget(self.slider, 1)
        timeline.addWidget(self.total_time)
        layout.addLayout(timeline)

        bottom = QHBoxLayout()
        self.status = QLabel("Состояние: готово")
        self.status.setWordWrap(True)
        bottom.addWidget(self.status, 1)
        self.mp4_button = self.button(bottom, "Экспорт MP4", self.export_video)
        self.srt_button = self.button(bottom, "Экспорт SRT", self.export_subtitles)
        layout.addLayout(bottom)

    @staticmethod
    def time_label(seconds):
        ms = round(seconds * 1000)
        minutes, rest = divmod(ms, 60000)
        secs, millis = divmod(rest, 1000)
        return f"{minutes:02}:{secs:02}.{millis:03}"

    def has_source(self):
        if self.project.source is None:
            show_error(self, "Сначала выберите видео или создайте фон.")
            return False
        return True

    def confirm_reset(self):
        if not self.project.titles:
            return True
        return QMessageBox.question(
            self, "Подтверждение", "Текущие титры будут закрыты. Продолжить?"
        ) == QMessageBox.StandardButton.Yes

    def new_project(self):
        self.pause_preview()
        if self.confirm_reset():
            self.manager.new()
            self.refresh_project()
            self.status.setText("Создан новый проект.")

    def choose_video(self):
        self.pause_preview()
        path, _ = QFileDialog.getOpenFileName(self, "Загрузить видео", "", "Видео MP4 (*.mp4)")
        if not path or not self.confirm_reset():
            return
        try:
            self.manager.set_source(probe_video(path))
            self.refresh_project()
            self.status.setText("Видео загружено.")
        except Exception as e:
            show_error(self, e)

    def choose_background(self):
        self.pause_preview()
        dialog = BackgroundDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted and self.confirm_reset():
            self.manager.set_source(dialog.source())
            self.refresh_project()
            self.status.setText("Фон создан.")

    def open_project(self):
        self.pause_preview()
        path, _ = QFileDialog.getOpenFileName(self, "Открыть проект", "", "Проекты JSON (*.json)")
        if not path or not self.confirm_reset():
            return
        try:
            project = load_project(path)
            if project.source.kind == "video":
                try:
                    input_path(project.source.path, ".mp4")
                except FileNotFoundError:
                    QMessageBox.warning(self, "Видео не найдено", "Выберите исходное видео повторно.")
                    replacement, _ = QFileDialog.getOpenFileName(
                        self, "Найти исходное видео", "", "Видео MP4 (*.mp4)")
                    if not replacement:
                        return
                    project.source = probe_video(replacement)
                else:
                    # Повторно проверяем, что видео действительно читается.
                    project.source = probe_video(project.source.path)
            self.manager.load(project)
            self.refresh_project()
            self.status.setText("Проект открыт.")
        except Exception as e:
            show_error(self, e)

    def save_current(self):
        self.pause_preview()
        if not self.has_source():
            return
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить проект", "project.json",
                                              "Проект JSON (*.json)")
        if path:
            try:
                save_project(self.project, path)
                self.status.setText("Проект сохранён.")
            except Exception as e:
                show_error(self, e)

    def refresh_project(self):
        self.timer.stop()
        self.play_timer.stop()
        self.cache_key, self.cache_frame = None, None
        source = self.project.source
        enabled = source is not None
        for widget in self.add_buttons + [self.save_button, self.slider, self.mp4_button]:
            widget.setEnabled(enabled)
        self.slider.blockSignals(True)
        if source:
            name = source.path if source.kind == "video" else f"Фон {source.color}"
            # Длинное имя файла не расширяет всё окно.
            if source.kind == "video":
                from pathlib import Path
                name = Path(name).name
            self.source_label.setText(
                f"{name} | {source.width} × {source.height} | {source.duration:.3f} с")
            last = max(0, int((source.duration - 1 / source.fps) * 1000))
            self.slider.setMaximum(min(last, 2147483647))
            self.total_time.setText(self.time_label(source.duration))
        else:
            self.source_label.setText("Источник не выбран")
            self.slider.setMaximum(0)
            self.total_time.setText("00:00.000")
        self.slider.setValue(0)
        self.slider.blockSignals(False)
        self.current_time.setText("00:00.000")
        self.pause_preview()
        self.refresh_list(0 if self.project.titles else -1)
        self.refresh_preview()

    def refresh_list(self, selected=-1):
        self.list.blockSignals(True)
        self.list.clear()
        for title in self.project.titles:
            headline = " ".join(title.text.split())[:32]
            self.list.addItem(f"{KINDS[title.kind]}: {headline}")
        self.list.setCurrentRow(selected)
        self.list.blockSignals(False)
        self.on_selection(self.list.currentRow())
        self.srt_button.setEnabled(bool(self.project.titles))

    def on_selection(self, index):
        available = 0 <= index < len(self.project.titles)
        self.editor.setEnabled(available)
        self.apply_button.setEnabled(available)
        self.delete_button.setEnabled(available)
        if available:
            self.editor.load(self.project.titles[index], self.project.source.duration)
        else:
            self.editor.title = None
            self.editor.text.clear()
            self.editor.signature.clear()
            self.editor.type_label.setText("—")

    def add_title(self, kind):
        self.pause_preview()
        if not self.has_source():
            return
        duration = self.project.source.duration
        start = max(0, duration - 4) if kind == "credits" else 0.0
        end = min(duration, start + 4)
        dialog = TitleDialog(Title(kind, "", start, end), duration, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            try:
                self.manager.add(dialog.result_title)
                self.refresh_list(len(self.project.titles) - 1)
                self.refresh_preview()
                self.status.setText("Титры добавлены.")
            except Exception as e:
                show_error(self, e)

    def import_subtitles(self):
        self.pause_preview()
        if not self.has_source():
            return
        path, _ = QFileDialog.getOpenFileName(self, "Импорт субтитров", "", "Субтитры SRT (*.srt)")
        if path:
            try:
                titles = load_srt(path)
                self.manager.add_many(titles)
                self.refresh_list(len(self.project.titles) - len(titles))
                self.refresh_preview()
                self.status.setText(f"Импортировано записей: {len(titles)}.")
            except Exception as e:
                show_error(self, e)

    def apply_title(self):
        self.pause_preview()
        index = self.list.currentRow()
        if index < 0:
            return
        try:
            self.manager.update(index, self.editor.value())
            self.refresh_list(index)
            self.refresh_preview()
            self.status.setText("Изменения применены.")
        except Exception as e:
            show_error(self, e)

    def remove_title(self):
        self.pause_preview()
        index = self.list.currentRow()
        if index >= 0:
            self.manager.remove(index)
            self.refresh_list(min(index, len(self.project.titles) - 1))
            self.refresh_preview()

    def play_preview(self):
        source = self.project.source
        if source is None or self.slider.maximum() == 0:
            return
        if self.slider.value() >= self.slider.maximum():
            self.slider.setValue(0)
        self.timer.stop()
        # Фон обновляется чаще, чем кадры MP4, извлекаемые через FFmpeg.
        self.play_timer.start(40 if source.kind == "background" else 200)
        self.play_button.setEnabled(False)
        self.pause_button.setEnabled(True)
        self.refresh_preview()

    def pause_preview(self):
        self.play_timer.stop()
        self.play_button.setEnabled(self.project.source is not None and self.slider.maximum() > 0)
        self.pause_button.setEnabled(False)

    def advance_preview(self):
        position = min(self.slider.value() + self.play_timer.interval(), self.slider.maximum())
        self.slider.setValue(position)
        if position == self.slider.maximum():
            self.pause_preview()

    def on_time(self, value):
        self.current_time.setText(self.time_label(value / 1000))
        if self.play_timer.isActive():
            self.refresh_preview()
        else:
            self.timer.start()

    def closeEvent(self, event):
        self.pause_preview()
        self.timer.stop()
        super().closeEvent(event)

    def refresh_preview(self):
        source = self.project.source
        if source is None:
            self.preview.set_frame(None)
            return
        try:
            t = self.slider.value() / 1000
            # Предпросмотр и экспорт используют одну дискретную временную сетку.
            t = int(t * source.fps + 1e-7) / source.fps
            key = (id(source), t)
            if self.cache_key != key:
                self.cache_frame = read_frame(source, t)
                self.cache_key = key
            self.preview.set_frame(compose_frame(self.cache_frame, self.project, t))
        except Exception as e:
            self.pause_preview()
            self.preview.set_frame(None)
            self.status.setText("Ошибка предпросмотра: " + str(e))

    def export_video(self):
        self.pause_preview()
        if self.has_source():
            dialog = ExportDialog(self.project, self)
            dialog.exec()
            if dialog.exported:
                self.status.setText("MP4 успешно экспортирован.")

    def export_subtitles(self):
        self.pause_preview()
        if not self.has_source():
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Экспортировать субтитры", "subtitles.srt", "Субтитры SRT (*.srt)")
        if path:
            try:
                export_srt(self.project, path)
                self.status.setText("SRT успешно экспортирован.")
            except Exception as e:
                show_error(self, e)
