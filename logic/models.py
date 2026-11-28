"""Модели проекта и текстовых элементов."""
from dataclasses import dataclass, field
from uuid import uuid4

FONTS = ("Arial", "Times New Roman", "Verdana")
MIN_FONT, MAX_FONT = 16, 96  # Размер текста в пикселях
KINDS = {"intro": "Заставка", "lower_third": "Плашка",
         "credits": "Финальные титры", "subtitle": "Субтитр"}


@dataclass
class Source:
    kind: str = "background"
    path: str = ""
    color: str = "#202020"
    duration: float = 10.0
    width: int = 1280
    height: int = 720
    fps: float = 25.0


@dataclass
class Title:
    kind: str
    text: str
    start: float
    end: float
    signature: str = ""
    font: str = FONTS[0]
    size: int = 32
    color: str = "#ffffff"
    fade_in: bool = False
    fade_duration: float = 1.0
    id: str = field(default_factory=lambda: uuid4().hex)


@dataclass
class Project:
    source: Source | None = None
    titles: list[Title] = field(default_factory=list)
