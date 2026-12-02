"""Формы редактирования, фон и диалог экспорта MP4."""
from dataclasses import replace
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QWidget, QDialog, QDialogButtonBox, QVBoxLayout, QHBoxLayout, QFormLayout,
    QLabel, QLineEdit, QPlainTextEdit, QComboBox, QSpinBox, QDoubleSpinBox,
    QPushButton, QCheckBox, QColorDialog, QFileDialog, QMessageBox, QProgressBar, QSizePolicy,
)
from logic.models import Source, FONTS, KINDS, MIN_FONT, MAX_FONT
from logic.project_manager import validate_title
from logic.video_processor import export_mp4
from data.file_access import output_path


def show_error(parent, error):
    QMessageBox.warning(parent, "Ошибка", str(error))


class ColorButton(QPushButton):
    def __init__(self, color="#ffffff"):
        super().__init__()
        self.set_color(color)
        self.clicked.connect(self.choose)

    def set_color(self, color):
        self.color = color
        self.setText(color.upper() + " — выбрать")

    def choose(self):
        chosen = QColorDialog.getColor(QColor(self.color), self, "Выбор цвета")
        if chosen.isValid():
            self.set_color(chosen.name())


def seconds_box(maximum, minimum=0.0, decimals=3):
    box = QDoubleSpinBox()
    box.setDecimals(decimals)
    box.setRange(minimum, maximum)
    box.setSingleStep(0.1)
    box.setSuffix(" с")
    return box


class TitleEditor(QWidget):
    """Одинаковые поля используются в диалоге и на панели параметров."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.title = None
        form = QFormLayout(self)
        form.setFormAlignment(Qt.AlignmentFlag.AlignTop)
        self.type_label = QLabel("—")
        self.type_label.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.text_label = QLabel("Текст:")
        self.text = QPlainTextEdit()
        self.text.setMaximumHeight(78)
        self.signature = QLineEdit()
        self.signature_label = QLabel("Подпись:")
        self.font = QComboBox()
        self.font.addItems(FONTS)
        self.size = QSpinBox()
        self.size.setRange(MIN_FONT, MAX_FONT)
        self.size.setSuffix(" px")
        self.color = ColorButton()
        self.start = seconds_box(3600)
        self.end = seconds_box(3600)
        self.fade = QCheckBox("Плавное появление (Fade In)")
        self.fade_duration = seconds_box(60.0, 0.1, 3)
        self.fade.toggled.connect(self.fade_duration.setEnabled)
        form.addRow("Тип:", self.type_label)
        form.addRow(self.text_label, self.text)
        form.addRow(self.signature_label, self.signature)
        form.addRow("Шрифт:", self.font)
        form.addRow("Размер:", self.size)
        form.addRow("Цвет текста:", self.color)
        form.addRow("Начало:", self.start)
        form.addRow("Окончание:", self.end)
        form.addRow(self.fade)
        form.addRow("Длительность эффекта:", self.fade_duration)

    def load(self, title, duration):
        self.title = title
        self.type_label.setText(KINDS[title.kind])
        lower = title.kind == "lower_third"
        self.text_label.setText("Имя:" if lower else "Текст:")
        self.signature_label.setVisible(lower)
        self.signature.setVisible(lower)
        self.text.setPlainText(title.text)
        self.signature.setText(title.signature)
        self.font.setCurrentText(title.font)
        self.size.setValue(title.size)
        self.color.set_color(title.color)
        self.start.setMaximum(duration)
        self.end.setMaximum(duration)
        self.start.setValue(title.start)
        self.end.setValue(title.end)
        self.fade.setChecked(title.fade_in)
        self.fade_duration.setValue(title.fade_duration)
        self.fade_duration.setEnabled(title.fade_in)

    def value(self):
        if self.title is None:
            raise ValueError("Выберите элемент.")
        return replace(self.title, text=self.text.toPlainText().strip(),
                       signature=self.signature.text().strip() if self.title.kind == "lower_third" else "",
                       font=self.font.currentText(), size=self.size.value(), color=self.color.color,
                       start=self.start.value(), end=self.end.value(), fade_in=self.fade.isChecked(),
                       fade_duration=self.fade_duration.value())


class TitleDialog(QDialog):
    def __init__(self, title, duration, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Настройка — " + KINDS[title.kind])
        self.resize(480, 450)
        self.duration = duration
        self.result_title = None
        layout = QVBoxLayout(self)
        self.editor = TitleEditor()
        self.editor.load(title, duration)
        layout.addWidget(self.editor)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok |
                                   QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Применить")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Отмена")
        buttons.accepted.connect(self.apply)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def apply(self):
        try:
            title = self.editor.value()
            validate_title(title, self.duration)
            self.result_title = title
            self.accept()
        except Exception as e:
            show_error(self, e)


class BackgroundDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Создание однотонного фона")
        self.color = ColorButton("#202020")
        self.duration = seconds_box(600, 1, 1)
        self.duration.setValue(10)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.addRow("Цвет фона:", self.color)
        form.addRow("Длительность:", self.duration)
        layout.addLayout(form)
        layout.addWidget(QLabel("Разрешение: 1280 × 720; 25 кадров/с"))
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok |
                                   QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Создать")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Отмена")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def source(self):
        return Source(color=self.color.color, duration=self.duration.value())


class ExportDialog(QDialog):
    def __init__(self, project, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Экспорт видеоматериала MP4")
        self.resize(560, 230)
        self.project = project
        self.busy = False
        self.exported = False
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Путь сохранения MP4:"))
        path_row = QHBoxLayout()
        self.path = QLineEdit(str(Path.home() / "TitleForge.mp4"))
        self.browse = QPushButton("Обзор…")
        self.browse.clicked.connect(self.choose_path)
        path_row.addWidget(self.path, 1)
        path_row.addWidget(self.browse)
        layout.addLayout(path_row)
        self.progress = QProgressBar()
        layout.addWidget(self.progress)
        self.status = QLabel("Готово к экспорту.")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        actions = QHBoxLayout()
        self.start = QPushButton("Начать экспорт")
        self.close_button = QPushButton("Закрыть")
        self.start.clicked.connect(self.start_export)
        self.close_button.clicked.connect(self.reject)
        actions.addWidget(self.start)
        actions.addWidget(self.close_button)
        layout.addLayout(actions)

    def choose_path(self):
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить видео",
                                              self.path.text(), "Видео MP4 (*.mp4)")
        if path:
            self.path.setText(path)

    def start_export(self):
        try:
            source = self.project.source
            path = output_path(self.path.text(), ".mp4",
                               source.path if source.kind == "video" else None)
            if path.exists() and QMessageBox.question(
                    self, "Подтверждение", "Файл существует. Заменить его?") != QMessageBox.StandardButton.Yes:
                return
        except Exception as e:
            show_error(self, e)
            return
        self.busy = True
        self.exported = False
        self.progress.setValue(0)
        self.status.setText("Выполняется экспорт. Дождитесь завершения.")
        for widget in (self.start, self.close_button, self.path, self.browse):
            widget.setEnabled(False)
        self.repaint()
        try:
            result = export_mp4(self.project, str(path), self.update_progress)
            self.exported = True
            self.status.setText("Файл успешно создан: " + str(result))
        except Exception as error:
            self.status.setText("Ошибка: " + str(error))
            self.progress.setValue(0)
            show_error(self, error)
        finally:
            self.busy = False
            for widget in (self.start, self.close_button, self.path, self.browse):
                widget.setEnabled(True)

    def update_progress(self, value):
        self.progress.setValue(value)
        self.progress.repaint()

    def reject(self):
        if not self.busy:
            super().reject()

    def closeEvent(self, event):
        if self.busy:
            event.ignore()
        else:
            super().closeEvent(event)
