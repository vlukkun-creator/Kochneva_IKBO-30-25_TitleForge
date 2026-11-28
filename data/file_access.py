"""Проверка путей; безопасное сохранение без повреждения входного файла."""
import os
from pathlib import Path
from tempfile import NamedTemporaryFile


def input_path(path, suffix):
    p = Path(path).expanduser().resolve()
    if p.suffix.lower() != suffix:
        raise ValueError(f"Ожидается файл формата {suffix}.")
    if not p.is_file():
        raise FileNotFoundError(f"Файл не найден: {p}")
    return p


def output_path(path, suffix, source=None):
    if not str(path).strip():
        raise ValueError("Укажите путь сохранения.")
    p = Path(path).expanduser()
    if not p.suffix:
        p = p.with_suffix(suffix)
    p = p.resolve()
    if p.suffix.lower() != suffix:
        raise ValueError(f"Выходной файл должен иметь расширение {suffix}.")
    if not p.parent.is_dir():
        raise FileNotFoundError("Папка сохранения не существует.")
    if source and p == Path(source).resolve():
        raise ValueError("Нельзя перезаписывать исходное видео.")
    if p.exists() and not p.is_file():
        raise ValueError("Укажите имя файла, а не папку.")
    return p


def write_text_atomic(path, text):
    path = Path(path)
    temporary = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                                dir=path.parent, delete=False) as f:
            temporary = Path(f.name)
            f.write(text)
        os.replace(temporary, path)
    finally:
        if temporary and temporary.exists():
            temporary.unlink()
