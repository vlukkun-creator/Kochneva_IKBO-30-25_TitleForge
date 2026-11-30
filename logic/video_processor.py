"""Получение метаданных, предпросмотр и потоковый экспорт MP4."""
import math
import os
import subprocess
import tempfile
from pathlib import Path
import imageio_ffmpeg
from PySide6.QtGui import QColor, QImage
from logic.models import Source
from logic.project_manager import validate_project
from logic.renderer import render_overlay, opacity
from data.file_access import input_path, output_path


def ffmpeg_exe():
    return imageio_ffmpeg.get_ffmpeg_exe()


def _process_options():
    return {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}


def probe_video(path):
    path = input_path(path, ".mp4")
    reader = imageio_ffmpeg.read_frames(str(path), pix_fmt="rgb24")
    try:
        meta = next(reader)
        next(reader)  # Проверяем, что удалось получить кадр.
    except (StopIteration, RuntimeError, OSError) as e:
        raise ValueError(f"Не удалось прочитать видео: {e}") from e
    finally:
        reader.close()
    width, height = meta["size"]
    fps = float(meta["fps"])
    duration = float(meta["duration"])
    if not math.isfinite(fps) or not math.isfinite(duration) or fps <= 0 or duration <= 0:
        raise ValueError("Невозможно определить длительность или частоту кадров.")
    return Source(kind="video", path=str(path), duration=duration,
                  width=width + width % 2, height=height + height % 2, fps=fps)


def read_frame(source, t):
    if source.kind == "background":
        frame = QImage(source.width, source.height, QImage.Format.Format_RGB32)
        frame.fill(QColor(source.color))
        return frame
    input_path(source.path, ".mp4")
    t = max(0.0, min(t, max(0.0, source.duration - 1 / source.fps)))
    for seek in (t, max(0.0, t - 1 / source.fps)):
        args = [ffmpeg_exe(), "-hide_banner", "-loglevel", "error",
                "-ss", f"{seek:.6f}", "-i", source.path,
                "-frames:v", "1", "-vf", f"scale={source.width}:{source.height}",
                "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"]
        result = subprocess.run(args, capture_output=True, timeout=30, **_process_options())
        expected = source.width * source.height * 3
        if result.returncode == 0 and len(result.stdout) == expected:
            return QImage(result.stdout, source.width, source.height,
                          source.width * 3, QImage.Format.Format_RGB888).copy()
    raise RuntimeError("Не удалось получить кадр: " + result.stderr.decode("utf-8", "replace")[-500:])


def build_export_command(source, target):
    fps = f"{source.fps:.6f}"
    size = f"{source.width}x{source.height}"
    cmd = [ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y",
           "-nostdin", "-filter_complex_threads", "1"]
    if source.kind == "video":
        cmd += ["-i", source.path]
    else:
        color = source.color.replace("#", "0x")
        cmd += ["-f", "lavfi", "-i",
                f"color=c={color}:s={size}:r={fps}:d={source.duration:.6f}"]
    cmd += ["-f", "rawvideo", "-pixel_format", "rgba", "-video_size", size,
            "-framerate", fps, "-i", "pipe:0"]
    filters = (f"[0:v]scale={source.width}:{source.height},fps={fps},setsar=1[base];"
               "[base][1:v]overlay=0:0:shortest=1:format=auto,format=yuv420p[v]")
    cmd += ["-filter_complex", filters, "-map", "[v]"]
    if source.kind == "video":
        cmd += ["-map", "0:a:0?", "-c:a", "aac"]
    cmd += ["-c:v", "libx264", "-preset", "fast", "-crf", "21", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", "-t", f"{source.duration:.6f}", str(target)]
    return cmd


def export_mp4(project, path, progress=lambda value: None):
    validate_project(project)
    source = project.source
    target = output_path(path, ".mp4", source.path if source.kind == "video" else None)
    count = max(1, math.ceil(source.duration * source.fps))
    # Запись во временный файл: исходное видео и старый результат защищены.
    with tempfile.NamedTemporaryFile(suffix=".mp4", dir=target.parent, delete=False) as tmp:
        temporary = Path(tmp.name)
    process = None
    try:
        with tempfile.TemporaryFile() as errors:
            process = subprocess.Popen(build_export_command(source, temporary),
                                       stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                       stderr=errors, **_process_options())
            previous_key, pixels = None, b""
            try:
                for index in range(count):
                    t = index / source.fps
                    key = tuple(opacity(title, t) for title in project.titles)
                    if key != previous_key:
                        overlay = render_overlay(project, t)
                        pixels = bytes(overlay.constBits())
                        previous_key = key
                    process.stdin.write(pixels)
                    progress(int((index + 1) * 95 / count))
            except BrokenPipeError:
                # FFmpeg может закрыть ввод раньше из-за -t; проверка кода обязательна.
                pass
            finally:
                try:
                    process.stdin.close()
                except BrokenPipeError:
                    pass
            code = process.wait(timeout=120)
            if code != 0 or not temporary.exists() or temporary.stat().st_size == 0:
                errors.seek(0)
                details = errors.read().decode("utf-8", "replace")[-1000:]
                raise RuntimeError(f"Ошибка экспорта FFmpeg: {details}")
        os.replace(temporary, target)
        progress(100)
        return target
    finally:
        if process is not None and process.poll() is None:
            process.kill()
            process.wait()
        if temporary.exists():
            temporary.unlink()
