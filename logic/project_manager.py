"""Проверки данных и управление текущим проектом."""
from math import isfinite
import re
from logic.models import Project, Source, Title, FONTS, KINDS, MIN_FONT, MAX_FONT
from data.file_access import input_path

COLOR_RE = re.compile(r"#[0-9a-fA-F]{6}\Z")


def number(value):
    return type(value) in (int, float) and isfinite(value)


def validate_source(source, check_file=True):
    if not isinstance(source, Source) or source.kind not in ("video", "background"):
        raise ValueError("Некорректный источник видеоряда.")
    if not number(source.duration) or source.duration <= 0:
        raise ValueError("Длительность должна быть больше нуля.")
    if not number(source.fps) or source.fps <= 0:
        raise ValueError("Некорректная частота кадров.")
    for value in (source.width, source.height):
        if type(value) is not int or value < 2 or value % 2:
            raise ValueError("Размеры кадра должны быть положительными и чётными.")
    if not isinstance(source.color, str) or not COLOR_RE.fullmatch(source.color):
        raise ValueError("Некорректный цвет фона.")
    if source.kind == "video":
        if not isinstance(source.path, str) or not source.path:
            raise ValueError("Не указан путь к видео.")
        if check_file:
            input_path(source.path, ".mp4")


def validate_title(title, duration):
    if not isinstance(title, Title) or title.kind not in KINDS:
        raise ValueError("Неизвестный тип титров.")
    if not isinstance(title.text, str) or not title.text.strip():
        raise ValueError("Введите текст титров.")
    if not isinstance(title.signature, str):
        raise ValueError("Подпись должна быть строкой.")
    if not isinstance(title.id, str) or not title.id:
        raise ValueError("Некорректный идентификатор титров.")
    if not (number(title.start) and number(title.end)):
        raise ValueError("Временные метки должны быть числами.")
    if not (0 <= title.start < title.end <= duration + 1e-6):
        raise ValueError("Требуется: 0 ≤ начало < конец ≤ длительность видеоряда.")
    if round(title.end * 1000) <= round(title.start * 1000):
        raise ValueError("Интервал должен содержать хотя бы одну миллисекунду.")
    if title.font not in FONTS or type(title.size) is not int or not MIN_FONT <= title.size <= MAX_FONT:
        raise ValueError("Недопустимый шрифт или размер текста.")
    if not isinstance(title.color, str) or not COLOR_RE.fullmatch(title.color):
        raise ValueError("Некорректный цвет текста.")
    if type(title.fade_in) is not bool or not number(title.fade_duration):
        raise ValueError("Некорректные параметры Fade In.")
    if not 0.1 <= title.fade_duration <= 60.0:
        raise ValueError("Длительность Fade In: от 0,1 до 60 секунд.")
    if title.fade_in and title.fade_duration > title.end - title.start + 1e-6:
        raise ValueError("Fade In не может быть длиннее интервала титров.")


def validate_project(project, check_file=True):
    if not isinstance(project, Project) or not isinstance(project.titles, list):
        raise ValueError("Некорректная структура проекта.")
    validate_source(project.source, check_file)
    ids = set()
    for title in project.titles:
        validate_title(title, project.source.duration)
        if title.id in ids:
            raise ValueError("Повторяющийся идентификатор титров.")
        ids.add(title.id)


class ProjectManager:
    def __init__(self):
        self.project = Project()

    def new(self):
        self.project = Project()

    def set_source(self, source):
        validate_source(source)
        self.project = Project(source)

    def load(self, project):
        validate_project(project)
        self.project = project

    def add_many(self, titles):
        candidate = Project(self.project.source, self.project.titles + list(titles))
        validate_project(candidate)
        self.project = candidate

    def add(self, title):
        self.add_many([title])

    def update(self, index, title):
        items = self.project.titles.copy()
        items[index] = title
        candidate = Project(self.project.source, items)
        validate_project(candidate)
        self.project = candidate

    def remove(self, index):
        del self.project.titles[index]
