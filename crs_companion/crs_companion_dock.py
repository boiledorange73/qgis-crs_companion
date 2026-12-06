import os

from qgis.PyQt.QtCore import Qt, QSize
from qgis.PyQt.QtGui import QPixmap
from qgis.PyQt.QtWidgets import (
    QDockWidget,
    QWidget,
    QLabel,
    QTextEdit,
    QVBoxLayout,
    QSizePolicy,
    QFrame,
)
from qgis.core import QgsProject, QgsSettings, QgsMessageLog, Qgis
from qgis.PyQt.QtCore import QCoreApplication


class CompanionImageLabel(QLabel):
    """
      Image width follows the dock width;
      height is controlled only by the handle.
    """
    # 2026-12-06 Added: considering border.
    BORDER_WIDTH = 4

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pixmap_original = None
        self._image_height = 220

        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed
        )
        self.setMinimumHeight(80)
        self.setFixedHeight(self._image_height)
        self.setCursor(Qt.CursorShape.ArrowCursor)
        # 2026-12-06 Added: background RGBA and border added.
        self.setStyleSheet(
          "background-color: rgba(255, 255, 255, 0.6);"
          f"border: solid {self.BORDER_WIDTH} rgba(255,255,255, 0.6);"
        )

    def set_image_height(self, height):
        self._image_height = max(80, min(600, int(height)))
        self.setFixedHeight(self._image_height)
        self._update_scaled_pixmap()

    def image_height(self):
        return self._image_height

    def set_companion_pixmap(self, pixmap):
        self._pixmap_original = pixmap
        self._update_scaled_pixmap()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_scaled_pixmap()

    def _update_scaled_pixmap(self):
        if not self._pixmap_original or self._pixmap_original.isNull():
            self.clear()
            return
        # 2026-12-06 Modified: considering border.
        target_size = QSize(
          max(1, self.width()-2*self.BORDER_WIDTH),
          self._image_height-2*self.BORDER_WIDTH
        )
        scaled = self._pixmap_original.scaled(
            target_size,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.setPixmap(scaled)


class ImageResizeHandle(QFrame):
    """Horizontal handle that vertically resizes the companion image."""

    def __init__(self, image_label, parent=None):
        super().__init__(parent)
        self.image_label = image_label
        self._drag_start_y = None
        self._start_height = image_label.image_height()
        self.on_resize_finished = None  # called when resizing finish

        self.setObjectName("CrsCompanionImageResizeHandle")
        self.setFixedHeight(14)
        self.setCursor(Qt.CursorShape.SizeVerCursor)
        self.setFrameShape(QFrame.Shape.HLine)
        self.setFrameShadow(QFrame.Shadow.Sunken)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed
        )
        self.setStyleSheet(
            "QFrame#CrsCompanionImageResizeHandle {"
            "border-top: 2px solid palette(mid);"
            "margin: 4px 0;"
            "}"
            "QFrame#CrsCompanionImageResizeHandle:hover {"
            "border-top: 3px solid palette(highlight);"
            "}"
        )

    def _get_y(self, event):
        if hasattr(event, "position"):
            return event.position().y()
        return event.pos().y()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_start_y = self._get_y(event)
            self._start_height = self.image_label.image_height()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_start_y is None:
            super().mouseMoveEvent(event)
            return

        delta = self._get_y(event) - self._drag_start_y
        self.image_label.set_image_height(self._start_height + delta)
        event.accept()

    def mouseReleaseEvent(self, event):
        self._drag_start_y = None
        # calls an event handler.
        if self.on_resize_finished is not None:
            self.on_resize_finished(self.image_label.image_height())
        event.accept()


class CrsCompanionDock(QDockWidget):
    TEXT_STYLE = """
        background-color: palette(base);
        color: palette(text);
        border: none;
        padding: 8px;
    """
    #
    def __init__(self, iface, plugin_dir, config):
        super().__init__()
        self.iface = iface
        self.plugin_dir = plugin_dir
        self.config = config
        self.data = config.data

        self.setObjectName("CrsCompanionDock")

        self.image_label = CompanionImageLabel()
        self._restore_image_height()

        self.resize_handle = ImageResizeHandle(self.image_label)
        self.resize_handle.on_resize_finished = self._store_image_height
        self.code_label = QLabel()
        self.name_label = QLabel()
        self.description_text = QTextEdit()
        self.description_text.setReadOnly(True)
        self.description_text.setAcceptRichText(False)
        self.description_text.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )
        # code_label style
        self.code_label.setStyleSheet(self.TEXT_STYLE)
        self.code_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self.code_label.setWordWrap(True)
        # name_label style
        self.name_label.setStyleSheet(self.TEXT_STYLE)
        self.name_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self.name_label.setWordWrap(True)
        #
        self.description_text.setStyleSheet(self.TEXT_STYLE)
        #
        self._setup_texts()
        self._setup_layout()

    def default_area(self):
        return Qt.DockWidgetArea.RightDockWidgetArea

    def _setup_layout(self):
        container = QWidget()
        # layout
        layout = QVBoxLayout(container)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)
        layout.addWidget(self.image_label)
        layout.addWidget(self.resize_handle)
        # layout/text_layout
        text_layout = QVBoxLayout()
        text_layout.setContentsMargins(0, 0, 0, 0)
        text_layout.setSpacing(0)
        text_layout.addWidget(self.code_label)
        text_layout.addWidget(self.name_label)
        text_layout.addWidget(self.description_text, 1)
        # layout/text_layout added
        layout.addLayout(text_layout, 1)
        # layout added
        container.setLayout(layout)
        self.setWidget(container)

    def _log_warning(self, message):
        QgsMessageLog.logMessage(
            message,
            "CRS Companion",
            Qgis.MessageLevel.Warning,
        )

    def refresh(self):
        # Reload JSON on refresh so UI/CRS text edits are picked up
        #   without restarting QGIS.
        # self.config.load(logger=self._log_warning)
        self.data = self.config.data
        self._setup_texts()
        #
        crs = QgsProject.instance().crs()
        authid = crs.authid() if crs and crs.isValid() else ""
        #
        items = self.data.get("items", {})
        if not isinstance(items, dict):
            items = {}
        #
        item = items.get(authid, None)
        if isinstance(item, dict):
            if "alias" in item and isinstance(item["alias"], str):
                # alias
                item = items.get(item["alias"])
                if not isinstance(item, dict):
                    item = None
        # overwrites "unknown item" when json has specified item.
        if not isinstance(item, dict):
            item = self._unknown_item(authid)
        # applies the item
        self._apply_item(authid, item)

    def _store_image_height(self, height):
        settings = QgsSettings()
        settings.setValue("CRSCompanion/imageHeight", int(height))

    def _restore_image_height(self):
        settings = QgsSettings()
        image_height = settings.value(
            "CRSCompanion/imageHeight",
            220,
            type=int
        )
        self.image_label.set_image_height(image_height)

    def _unknown_item(self, authid):
        code = authid or self.tr("Unknown CRS")
        return {
            "image": self.data.get("fallback_image", "unknown.png"),
            "name": {
                self.config.locale: self.tr("Unsupported CRS"),
            },
            "description": {
                self.config.locale: self.tr(
                    "No companion data has been prepared for {code} yet."
                ).format(code=code),
            },
        }

    def _localized_value(self, obj, key):
        return self.config.localized(obj, key)

    def _check_file_in_dir(self, dir_path, relfile_path):
        if relfile_path is None:
            return None
        dir_path = os.path.realpath(dir_path)
        file_path = os.path.realpath(os.path.join(dir_path, relfile_path))
        try:
            if os.path.commonpath([dir_path, file_path]) != dir_path:
                return None
        except ValueError:
            return None
        if not os.path.isfile(file_path):
            return None
        return file_path

    def _apply_item(self, authid, item):
        pixmap = None
        # gets image_path
        if isinstance(item, dict) and "image" in item:
            image_name = item["image"]
            image_path = self._check_file_in_dir(
                os.path.join(self.plugin_dir, "images"),
                image_name
            )
            if image_path is not None:
                pixmap = QPixmap(image_path)
                if pixmap.isNull():
                    pixmap = None
        # if gets no image, gets fallback image
        if pixmap is None:
            image_name = self.data.get("fallback_image", "unknown.png")
            image_path = self._check_file_in_dir(
                os.path.join(self.plugin_dir, "images"),
                image_name
            )
            if image_path is not None:
                pixmap = QPixmap(image_path)
                if pixmap.isNull():
                    pixmap = None
        # sets pixmap
        self.image_label.set_companion_pixmap(pixmap)
        self.code_label.setText(authid or self.tr("Unknown CRS"))
        self.name_label.setText(self._localized_value(item, "name"))
        self.description_text.setPlainText(
            self._localized_value(item, "description")
        )

    def tr(self, message):
        return QCoreApplication.translate("CrsCompanion", message)

    def _setup_texts(self):
        self.setWindowTitle(self.tr("CRS Companion"))
        self.resize_handle.setToolTip(
            self.tr(
                "Drag this horizontal line "
                "to resize the CRS image vertically."
            )
        )
