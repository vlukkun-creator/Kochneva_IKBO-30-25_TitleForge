"""Чтение обычных файлов SubRip (SRT)."""
import re
from data.file_access import input_path
from logic.models import Title

TIME = r"(\d{2,}:\d{2}:\d{2}[,.]\d{3})"
TIMING = re.compile(rf"^\s*{TIME}\s*-->\s*{TIME}\s*$")


def parse_time(value):
    parts = value.replace(",", ".").split(":")
    hours, minutes = int(parts[0]), int(parts[1])
    seconds = float(parts[2])
    if minutes >= 60 or seconds >= 60:
        raise ValueError("Некорректная временная метка.")
    return hours * 3600 + minutes * 60 + seconds


def parse_srt(text):
    normalized = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not normalized:
        raise ValueError("Файл SRT пуст.")
    titles = []
    for i, block in enumerate(re.split(r"\n[ \t]*\n+", normalized), 1):
        lines = block.splitlines()
        if len(lines) < 3 or not lines[0].strip().isdigit():
            raise ValueError(f"SRT: неверная структура блока {i}.")
        match = TIMING.fullmatch(lines[1])
        if not match:
            raise ValueError(f"SRT: неверная временная метка в блоке {i}.")
        start, end = map(parse_time, match.groups())
        body = "\n".join(lines[2:]).strip()
        if not body or end <= start:
            raise ValueError(f"SRT: недопустимый текст или интервал в блоке {i}.")
        titles.append(Title("subtitle", body, start, end))
    return titles


def load_srt(path):
    path = input_path(path, ".srt")
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        text = path.read_text(encoding="cp1251")
    return parse_srt(text)
