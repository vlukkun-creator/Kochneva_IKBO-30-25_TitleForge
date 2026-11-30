"""Единая отрисовка титров для предпросмотра и экспорта."""
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QImage, QPainter


def opacity(title, t):
    if not title.start <= t < title.end:
        return 0.0
    if not title.fade_in:
        return 1.0
    return min(1.0, max(0.0, (t - title.start) / title.fade_duration))


def draw_title(painter, title, t, width, height):
    alpha = opacity(title, t)
    if alpha <= 0:
        return
    painter.save()
    try:
        painter.setOpacity(alpha)
        painter.setPen(QColor(title.color))
        font = QFont(title.font)
        font.setPixelSize(title.size)
        painter.setFont(font)
        margin = max(8, min(width, height) // 20)
        wrap = Qt.TextFlag.TextWordWrap.value
        center = Qt.AlignmentFlag.AlignHCenter.value | Qt.AlignmentFlag.AlignVCenter.value
        left = Qt.AlignmentFlag.AlignLeft.value | Qt.AlignmentFlag.AlignTop.value

        if title.kind == "lower_third":
            # Фиксированная тёмная подложка; цвет не настраивается.
            body = title.text + ("\n" + title.signature if title.signature else "")
            max_width = max(1, width - 2 * margin)
            ideal_width = max(1, int(width * 0.72))
            text_width = min(max_width, ideal_width)
            pad = max(4, min(12, margin))
            inner_width = max(1, text_width - 2 * pad)
            metrics = QFontMetrics(font)
            bounds = metrics.boundingRect(QRect(0, 0, inner_width, height), left | wrap, body)
            box_height = min(height - 2 * margin, max(1, bounds.height() + 2 * pad))
            box = QRect(margin, height - margin - box_height, text_width, box_height)
            painter.fillRect(box, QColor(30, 30, 30, 205))
            painter.drawText(box.adjusted(pad, pad, -pad, -pad), left | wrap, body)
        elif title.kind == "subtitle":
            area = QRect(margin, int(height * 0.65), width - 2 * margin,
                         max(1, int(height * 0.35) - margin))
            flags = Qt.AlignmentFlag.AlignHCenter.value | Qt.AlignmentFlag.AlignBottom.value
            # Небольшая тень для читаемости.
            painter.setPen(QColor(0, 0, 0))
            painter.drawText(area.translated(1, 2), flags | wrap, title.text)
            painter.setPen(QColor(title.color))
            painter.drawText(area, flags | wrap, title.text)
        else:
            area = QRect(margin, margin, width - 2 * margin, height - 2 * margin)
            painter.drawText(area, center | wrap, title.text)
    finally:
        painter.restore()


def render_overlay(project, t):
    source = project.source
    image = QImage(source.width, source.height, QImage.Format.Format_RGBA8888)
    if image.isNull():
        raise RuntimeError("Не удалось создать изображение.")
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    try:
        for title in project.titles:
            draw_title(painter, title, t, source.width, source.height)
    finally:
        painter.end()
    return image


def compose_frame(frame, project, t):
    result = frame.convertToFormat(QImage.Format.Format_RGB32)
    painter = QPainter(result)
    try:
        painter.drawImage(0, 0, render_overlay(project, t))
    finally:
        painter.end()
    return result
