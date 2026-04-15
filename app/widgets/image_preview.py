from __future__ import annotations

from pathlib import Path
from typing import Optional, Tuple

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QWheelEvent
from PySide6.QtWidgets import QWidget


class ImagePreviewWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(480, 360)

        self._image: Optional[QImage] = None
        self._image_path: Optional[Path] = None
        self._zoom_factor: float = 1.0

        self._crop_enabled: bool = False
        self._crop_size = QSize(0, 0)
        self._crop_rect_image: Optional[QRectF] = None

        self._dragging = False
        self._drag_offset = QPointF(0, 0)

    def clear(self) -> None:
        self._image = None
        self._image_path = None
        self._crop_rect_image = None
        self._zoom_factor = 1.0
        self.update()

    def set_image(self, image_path: Path) -> bool:
        image = QImage(str(image_path))
        if image.isNull():
            self.clear()
            return False

        self._image = image
        self._image_path = image_path.resolve()
        self._zoom_factor = 1.0
        self._init_crop_rect_centered()
        self.update()
        return True

    def is_same_image(self, image_path: Path) -> bool:
        if self._image_path is None:
            return False
        return self._image_path == image_path.resolve()

    def set_crop_enabled(self, enabled: bool) -> None:
        self._crop_enabled = enabled
        if enabled:
            self._init_crop_rect_centered()
        self.update()

    def set_crop_size(self, width: int, height: int) -> None:
        self._crop_size = QSize(max(0, width), max(0, height))
        self._init_crop_rect_centered(keep_center=True)
        self.update()

    def get_image_size(self) -> Tuple[int, int]:
        if self._image is None:
            return (0, 0)
        return (self._image.width(), self._image.height())

    def get_crop_rect(self) -> Optional[Tuple[int, int, int, int]]:
        if not self._crop_enabled or self._crop_rect_image is None:
            return None

        rect = self._crop_rect_image
        left = rect.left()
        top = rect.top()
        return (
            int(round(left)),
            int(round(top)),
            int(round(left + rect.width())),
            int(round(top + rect.height())),
        )

    def wheelEvent(self, event: QWheelEvent) -> None:
        if self._image is None:
            return

        delta = event.angleDelta().y()
        if delta > 0:
            self._zoom_factor *= 1.1
        else:
            self._zoom_factor /= 1.1

        self._zoom_factor = max(0.2, min(8.0, self._zoom_factor))
        self.update()

    def mousePressEvent(self, event) -> None:
        if (
            self._image is None
            or not self._crop_enabled
            or self._crop_rect_image is None
            or event.button() != Qt.MouseButton.LeftButton
        ):
            return

        image_pos = self._widget_to_image(event.position())
        if image_pos is None:
            return

        if self._crop_rect_image.contains(image_pos):
            self._dragging = True
            self._drag_offset = image_pos - self._crop_rect_image.topLeft()

    def mouseMoveEvent(self, event) -> None:
        if not self._dragging or self._image is None or self._crop_rect_image is None:
            return

        image_pos = self._widget_to_image(event.position())
        if image_pos is None:
            return

        new_top_left = image_pos - self._drag_offset
        rect_w = self._crop_rect_image.width()
        rect_h = self._crop_rect_image.height()

        max_x = max(0.0, float(self._image.width()) - rect_w)
        max_y = max(0.0, float(self._image.height()) - rect_h)

        clamped_x = min(max(0.0, new_top_left.x()), max_x)
        clamped_y = min(max(0.0, new_top_left.y()), max_y)

        self._crop_rect_image.moveTo(clamped_x, clamped_y)
        self.update()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = False

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        painter.fillRect(self.rect(), QColor("#1f1f1f"))

        if self._image is None:
            painter.setPen(QColor("#bbbbbb"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "画像を選択してください")
            return

        image_rect = self._image_draw_rect()
        painter.drawImage(image_rect, self._image)

        if self._crop_enabled and self._crop_rect_image is not None:
            crop_rect = self._image_to_widget_rect(self._crop_rect_image)

            overlay_path = QPainterPath()
            overlay_path.addRect(QRectF(self.rect()))
            hole_path = QPainterPath()
            hole_path.addRect(crop_rect)
            overlay_path = overlay_path.subtracted(hole_path)

            painter.fillPath(overlay_path, QColor(0, 120, 255, 90))

            pen = QPen(QColor("#ffde59"), 2)
            painter.setPen(pen)
            painter.drawRect(crop_rect)

    def _display_scale(self) -> float:
        if self._image is None:
            return 1.0

        w = self._image.width()
        h = self._image.height()
        if w == 0 or h == 0:
            return 1.0

        fit_scale = min(self.width() / w, self.height() / h)
        return fit_scale * self._zoom_factor

    def _image_draw_rect(self) -> QRectF:
        if self._image is None:
            return QRectF()

        scale = self._display_scale()
        draw_w = self._image.width() * scale
        draw_h = self._image.height() * scale

        x = (self.width() - draw_w) / 2.0
        y = (self.height() - draw_h) / 2.0
        return QRectF(x, y, draw_w, draw_h)

    def _widget_to_image(self, pos: QPointF) -> Optional[QPointF]:
        if self._image is None:
            return None

        draw_rect = self._image_draw_rect()
        if draw_rect.width() <= 0 or draw_rect.height() <= 0:
            return None

        x = (pos.x() - draw_rect.left()) / draw_rect.width() * self._image.width()
        y = (pos.y() - draw_rect.top()) / draw_rect.height() * self._image.height()

        return QPointF(x, y)

    def _image_to_widget_rect(self, image_rect: QRectF) -> QRectF:
        draw_rect = self._image_draw_rect()
        if self._image is None or draw_rect.width() <= 0:
            return QRectF()

        scale_x = draw_rect.width() / self._image.width()
        scale_y = draw_rect.height() / self._image.height()

        return QRectF(
            draw_rect.left() + image_rect.left() * scale_x,
            draw_rect.top() + image_rect.top() * scale_y,
            image_rect.width() * scale_x,
            image_rect.height() * scale_y,
        )

    def _init_crop_rect_centered(self, keep_center: bool = False) -> None:
        if self._image is None or self._crop_size.width() <= 0 or self._crop_size.height() <= 0:
            self._crop_rect_image = None
            return

        image_w = self._image.width()
        image_h = self._image.height()

        crop_w = min(self._crop_size.width(), image_w)
        crop_h = min(self._crop_size.height(), image_h)

        if self._crop_rect_image is not None and keep_center:
            center = self._crop_rect_image.center()
            x = center.x() - crop_w / 2.0
            y = center.y() - crop_h / 2.0
        else:
            x = (image_w - crop_w) / 2.0
            y = (image_h - crop_h) / 2.0

        x = min(max(0.0, x), max(0.0, image_w - crop_w))
        y = min(max(0.0, y), max(0.0, image_h - crop_h))
        self._crop_rect_image = QRectF(x, y, crop_w, crop_h)
