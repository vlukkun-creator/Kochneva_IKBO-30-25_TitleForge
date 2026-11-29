"""Сохранение и восстановление JSON; экспорт текстовых записей в SRT."""
import json
from dataclasses import asdict
from logic.models import Project, Source, Title
from logic.project_manager import validate_project
from data.file_access import input_path, output_path, write_text_atomic


def save_project(project, path):
    validate_project(project)
    p = output_path(path, ".json")
    data = {"version": 1, "source": asdict(project.source),
            "titles": [asdict(t) for t in project.titles]}
    write_text_atomic(p, json.dumps(data, ensure_ascii=False, indent=2))
    return p


def load_project(path):
    p = input_path(path, ".json")
    try:
        data = json.loads(p.read_text(encoding="utf-8-sig"))
        if data["version"] != 1:
            raise ValueError("Неподдерживаемая версия JSON.")
        project = Project(Source(**data["source"]), [Title(**t) for t in data["titles"]])
        validate_project(project, check_file=False)
        return project
    except (KeyError, TypeError, ValueError) as e:
        raise ValueError(f"Некорректный файл проекта: {e}") from e


def srt_time(seconds):
    milliseconds = round(seconds * 1000)
    hours, rem = divmod(milliseconds, 3600000)
    minutes, rem = divmod(rem, 60000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02}:{minutes:02}:{secs:02},{ms:03}"


def export_srt(project, path):
    validate_project(project)
    if not project.titles:
        raise ValueError("Нет текстовых элементов для экспорта.")
    p = output_path(path, ".srt")
    blocks = []
    for i, title in enumerate(sorted(project.titles, key=lambda t: t.start), 1):
        text = title.text
        if title.kind == "lower_third" and title.signature.strip():
            text += "\n" + title.signature
        text = "\n".join(line.strip() for line in text.splitlines() if line.strip())
        timing = f"{srt_time(title.start)} --> {srt_time(title.end)}"
        blocks.append(f"{i}\n{timing}\n{text}")
    write_text_atomic(p, "\n\n".join(blocks) + "\n")
    return p
