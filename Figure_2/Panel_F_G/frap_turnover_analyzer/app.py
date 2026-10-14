from __future__ import annotations

from dataclasses import dataclass, field
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QAction, QBrush, QColor, QImage, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGraphicsItem,
    QGraphicsPixmapItem,
    QGraphicsRectItem,
    QGraphicsScene,
    QGraphicsView,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSlider,
    QSpinBox,
    QSplitter,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from .core import (
    RectROI,
    analyze_signal_tracks,
    load_image_stack,
    project_from_json,
    project_to_json,
)


SIGNAL_COLORS = ["#e11d48", "#2563eb", "#7c3aed", "#0891b2", "#db2777", "#4f46e5"]
BACKGROUND_COLOR = "#16a34a"
@dataclass
class BatchJob:
    path: Path
    group_name: str = ""
    stack: np.ndarray | None = None
    meta: dict = field(default_factory=dict)
    channel: int = 1
    analysis_start_frame: int = 0
    analysis_end_frame: int | None = None
    frame_interval_seconds: float | None = None
    display_low: int = 0
    display_high: int = 4095
    signal_rois: dict[str, RectROI] = field(default_factory=dict)
    background_roi: RectROI | None = None
    excluded_frames: set[int] = field(default_factory=set)
    time_series: pd.DataFrame = field(default_factory=pd.DataFrame)
    fit_summary: pd.DataFrame = field(default_factory=pd.DataFrame)
    auc_summary: pd.DataFrame = field(default_factory=pd.DataFrame)
    fit_results: dict = field(default_factory=dict)

    def status(self) -> str:
        if not self.signal_rois or self.background_roi is None:
            return "Needs ROI"
        if self.time_series.empty:
            return "Ready"
        return "Analyzed"

    def time_axis(self) -> tuple[np.ndarray, str]:
        if self.frame_interval_seconds is not None:
            if not np.isfinite(self.frame_interval_seconds) or self.frame_interval_seconds <= 0:
                raise ValueError("Frame interval must be finite and greater than zero.")
            return np.arange(self.stack.shape[0], dtype=float) * self.frame_interval_seconds, "s"
        return np.asarray(self.meta["time_axis"], dtype=float), self.meta["time_unit"]


def sanitize_name(text: str) -> str:
    cleaned = "".join(ch if ch.isalnum() or ch in {"-", "_"} else "_" for ch in text.strip())
    return cleaned.strip("_") or "item"


def unique_name(base: str, existing: set[str]) -> str:
    candidate = sanitize_name(base)
    if candidate not in existing:
        return candidate
    idx = 2
    while f"{candidate}_{idx}" in existing:
        idx += 1
    return f"{candidate}_{idx}"


class ImageView(QGraphicsView):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.scene = QGraphicsScene(self)
        self.setScene(self.scene)
        self.pixmap_item = QGraphicsPixmapItem()
        self.scene.addItem(self.pixmap_item)
        self.mode = "signal"
        self.start: QPointF | None = None
        self.preview: QGraphicsRectItem | None = None
        self.drag_kind: str | None = None
        self.drag_roi_id: str | None = None
        self.drag_offset: QPointF | None = None
        self.drag_size: tuple[int, int] | None = None
        self.on_signal_center = None
        self.on_background_roi = None
        self.on_roi_moved = None
        self.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)

    def wheelEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        self.scale(1.2 if event.angleDelta().y() > 0 else 1 / 1.2, 1.2 if event.angleDelta().y() > 0 else 1 / 1.2)

    def mousePressEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        scene_pos = self.mapToScene(event.pos())
        if event.button() == Qt.MouseButton.LeftButton and not (event.modifiers() & Qt.KeyboardModifier.ShiftModifier):
            item = self.scene.itemAt(scene_pos, self.transform())
            if isinstance(item, QGraphicsRectItem) and item.data(0):
                rect = item.rect()
                self.drag_kind = str(item.data(0))
                self.drag_roi_id = item.data(1)
                self.drag_offset = scene_pos - rect.topLeft()
                self.drag_size = (int(rect.width()), int(rect.height()))
                self.setDragMode(QGraphicsView.DragMode.NoDrag)
                event.accept()
                return
        if event.button() == Qt.MouseButton.LeftButton and event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            if self.mode == "signal":
                if self.on_signal_center:
                    self.on_signal_center(scene_pos.x(), scene_pos.y())
                event.accept()
                return
            self.start = scene_pos
            self.setDragMode(QGraphicsView.DragMode.NoDrag)
            self.preview = QGraphicsRectItem()
            self.preview.setPen(QPen(QColor(BACKGROUND_COLOR), 2))
            self.preview.setBrush(QBrush(QColor(22, 163, 74, 24)))
            self.preview.setZValue(10)
            self.scene.addItem(self.preview)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        scene_pos = self.mapToScene(event.pos())
        if self.drag_kind and self.drag_offset is not None and self.drag_size is not None:
            top_left = scene_pos - self.drag_offset
            if self.on_roi_moved:
                self.on_roi_moved(self.drag_kind, self.drag_roi_id, RectROI(int(top_left.x()), int(top_left.y()), *self.drag_size))
            event.accept()
            return
        if self.start is not None and self.preview is not None:
            self.preview.setRect(QRectF(self.start, scene_pos).normalized())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        if self.drag_kind:
            self.drag_kind = None
            self.drag_roi_id = None
            self.drag_offset = None
            self.drag_size = None
            self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
            event.accept()
            return
        if self.start is not None and self.preview is not None:
            rect = self.preview.rect().toRect()
            self.scene.removeItem(self.preview)
            self.preview = None
            self.start = None
            self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
            if rect.width() > 2 and rect.height() > 2 and self.on_background_roi:
                self.on_background_roi(RectROI(rect.x(), rect.y(), rect.width(), rect.height()))
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def set_image(self, frame: np.ndarray, low: int, high: int) -> None:
        if high <= low:
            high = low + 1
        image = np.clip((frame.astype(np.float32) - low) / (high - low), 0, 1)
        image8 = (image * 255).astype(np.uint8)
        h, w = image8.shape
        qimage = QImage(image8.data, w, h, w, QImage.Format.Format_Grayscale8)
        self.pixmap_item.setPixmap(QPixmap.fromImage(qimage.copy()))
        self.scene.setSceneRect(0, 0, w, h)

class CurveWidget(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.df = pd.DataFrame()
        self.setMinimumHeight(230)

    def set_data(self, df: pd.DataFrame | None) -> None:
        self.df = df if df is not None else pd.DataFrame()
        self.update()

    def paintEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#ffffff"))
        pad = 42
        w = max(1, self.width() - pad * 2)
        h = max(1, self.height() - pad * 2)
        painter.setPen(QPen(QColor("#d1d5db"), 1))
        painter.drawRect(pad, pad, w, h)
        if self.df.empty or "normalized" not in self.df:
            painter.setPen(QColor("#6b7280"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Analyze current file or batch to plot all ROI curves")
            return
        if self.df["time_unit"].nunique() > 1:
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Mixed time units: enter frame intervals in seconds for all files")
            return
        valid = self.df[np.isfinite(self.df["normalized"]) & ~self.df["excluded"]].copy()
        if valid.empty:
            return
        time_unit = valid["time_unit"].iloc[0]
        valid["time"] = valid["time_from_analysis_start_s"] if time_unit == "s" else valid["frame"] - (valid["analysis_start_frame"] - 1)
        xmin, xmax = float(valid["time"].min()), float(valid["time"].max())
        ymin, ymax = min(0.0, float(valid["normalized"].min())), max(1.05, float(valid["normalized"].max()))
        if xmax == xmin:
            xmax += 1
        if ymax == ymin:
            ymax += 1

        def pt(xv: float, yv: float) -> QPointF:
            return QPointF(pad + (xv - xmin) / (xmax - xmin) * w, pad + h - (yv - ymin) / (ymax - ymin) * h)

        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        for idx, (_, roi_df) in enumerate(valid.groupby("trace_id", sort=False)):
            x = roi_df["time"].to_numpy(float)
            y = roi_df["normalized"].to_numpy(float)
            color = QColor(SIGNAL_COLORS[idx % len(SIGNAL_COLORS)])
            color.setAlpha(75)
            painter.setPen(QPen(color, 1))
            for i in range(len(x) - 1):
                painter.drawLine(pt(float(x[i]), float(y[i])), pt(float(x[i + 1]), float(y[i + 1])))
        summary = valid.groupby("time")["normalized"].agg(["mean", "sem", "count"]).reset_index()
        x = summary["time"].to_numpy(float)
        mean = summary["mean"].to_numpy(float)
        sem = summary["sem"].fillna(0).to_numpy(float)
        if np.any(summary["count"].to_numpy() > 1):
            band = [pt(float(xv), float(yv)) for xv, yv in zip(x, mean + sem)]
            band += [pt(float(xv), float(yv)) for xv, yv in zip(x[::-1], (mean - sem)[::-1])]
            painter.setBrush(QBrush(QColor(37, 99, 235, 35)))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawPolygon(*band)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor("#2563eb"), 3))
        for i in range(len(x) - 1):
            painter.drawLine(pt(float(x[i]), float(mean[i])), pt(float(x[i + 1]), float(mean[i + 1])))
        painter.setPen(QColor("#111827"))
        painter.drawText(10, 22, f"Normalized decay: time from selected start ({time_unit}); traces + mean +/- SEM")


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("mMaple Reverse FRAP Analyzer")
        self.resize(1540, 920)
        self.jobs: list[BatchJob] = []
        self.current_job_index = -1
        self.roi_items: list[QGraphicsItem] = []
        self.next_roi_number = 1
        self._build_ui()

    @property
    def job(self) -> BatchJob | None:
        if 0 <= self.current_job_index < len(self.jobs):
            return self.jobs[self.current_job_index]
        return None

    def _build_ui(self) -> None:
        toolbar = QToolBar("File")
        toolbar.setMovable(False)
        self.addToolBar(toolbar)
        for text, slot in (("Open Files", self.open_files), ("Save Project", self.save_project), ("Load Project", self.load_project), ("Export CSV", self.export_csv)):
            action = QAction(text, self)
            action.triggered.connect(slot)
            toolbar.addAction(action)

        self.setCentralWidget(self._build_frap_analysis_tab())

    def _build_frap_analysis_tab(self) -> QWidget:
        self.view = ImageView()
        self.view.on_signal_center = self.add_signal_roi_at
        self.view.on_background_roi = self.set_background_roi
        self.view.on_roi_moved = self.on_roi_moved

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.addWidget(self._batch_group())
        left_layout.addWidget(self._file_group())
        left_layout.addWidget(self._display_group())
        left_layout.addStretch()

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.addWidget(self._roi_group())
        right_layout.addWidget(self._analysis_group())
        right_layout.addWidget(self._results_group())
        right_layout.addStretch()

        self.curve = CurveWidget()
        center = QWidget()
        center_layout = QVBoxLayout(center)
        center_layout.addWidget(self.view, 1)
        center_layout.addWidget(self.curve)
        splitter = QSplitter()
        splitter.addWidget(left)
        splitter.addWidget(center)
        splitter.addWidget(right)
        splitter.setSizes([310, 880, 330])
        return splitter

    def _batch_group(self) -> QGroupBox:
        group = QGroupBox("Batch Files")
        layout = QVBoxLayout(group)
        self.file_list = QListWidget()
        self.file_list.currentRowChanged.connect(self.select_job)
        layout.addWidget(self.file_list)
        return group

    def _file_group(self) -> QGroupBox:
        group = QGroupBox("1. Current File")
        layout = QVBoxLayout(group)
        self.file_label = QLabel("No file loaded")
        self.file_label.setWordWrap(True)
        layout.addWidget(self.file_label)
        self.channel_box = QComboBox()
        self.channel_box.currentIndexChanged.connect(self.channel_changed)
        layout.addWidget(QLabel("Analysis channel"))
        layout.addWidget(self.channel_box)
        self.frame_slider = QSlider(Qt.Orientation.Horizontal)
        self.frame_slider.valueChanged.connect(self.refresh)
        layout.addWidget(QLabel("Frame"))
        layout.addWidget(self.frame_slider)
        self.frame_label = QLabel("0 / 0")
        layout.addWidget(self.frame_label)
        range_form = QFormLayout()
        self.analysis_start_spin = QSpinBox()
        self.analysis_start_spin.setRange(1, 1)
        self.analysis_end_spin = QSpinBox()
        self.analysis_end_spin.setRange(1, 1)
        self.analysis_start_spin.valueChanged.connect(self.analysis_range_changed)
        self.analysis_end_spin.valueChanged.connect(self.analysis_range_changed)
        range_form.addRow("Analyze from frame", self.analysis_start_spin)
        range_form.addRow("Analyze to frame", self.analysis_end_spin)
        self.interval_spin = QDoubleSpinBox()
        self.interval_spin.setRange(0, 1000000)
        self.interval_spin.setDecimals(6)
        self.interval_spin.setSpecialValueText("Use file timing")
        self.interval_spin.setToolTip("Enter seconds per frame for TIFF or to override file timing. Zero uses file timing; frame indices cannot produce an AUC in seconds.")
        self.interval_spin.valueChanged.connect(self.frame_interval_changed)
        range_form.addRow("Frame interval (s)", self.interval_spin)
        layout.addLayout(range_form)
        return group

    def _display_group(self) -> QGroupBox:
        group = QGroupBox("Display Contrast")
        layout = QVBoxLayout(group)
        self.low_spin = QSpinBox()
        self.low_spin.setRange(0, 65535)
        self.high_spin = QSpinBox()
        self.high_spin.setRange(1, 65535)
        self.low_slider = QSlider(Qt.Orientation.Horizontal)
        self.low_slider.setRange(0, 65535)
        self.high_slider = QSlider(Qt.Orientation.Horizontal)
        self.high_slider.setRange(1, 65535)
        for widget in (self.low_spin, self.high_spin, self.low_slider, self.high_slider):
            widget.valueChanged.connect(self.contrast_changed)
        form = QFormLayout()
        form.addRow("Low", self.low_spin)
        form.addRow("", self.low_slider)
        form.addRow("High", self.high_spin)
        form.addRow("", self.high_slider)
        layout.addLayout(form)
        auto_button = QPushButton("Auto contrast")
        auto_button.clicked.connect(self.auto_contrast)
        layout.addWidget(auto_button)
        return group

    def _roi_group(self) -> QGroupBox:
        group = QGroupBox("2. Set Fixed ROIs")
        layout = QVBoxLayout(group)
        form = QFormLayout()
        self.roi_width_spin = QSpinBox()
        self.roi_width_spin.setRange(3, 512)
        self.roi_width_spin.setValue(40)
        self.roi_height_spin = QSpinBox()
        self.roi_height_spin.setRange(3, 512)
        self.roi_height_spin.setValue(40)
        form.addRow("ROI width", self.roi_width_spin)
        form.addRow("ROI height", self.roi_height_spin)
        layout.addLayout(form)
        self.signal_button = QPushButton("Add Signal ROI: Shift+Click")
        self.signal_button.clicked.connect(lambda: self.set_mode("signal"))
        self.background_button = QPushButton("Set Background ROI: Shift+Drag")
        self.background_button.clicked.connect(lambda: self.set_mode("background"))
        layout.addWidget(self.signal_button)
        layout.addWidget(self.background_button)
        self.roi_list = QListWidget()
        self.roi_list.currentItemChanged.connect(lambda *_: self.refresh())
        layout.addWidget(self.roi_list)
        buttons = QHBoxLayout()
        rename_button = QPushButton("Rename")
        rename_button.clicked.connect(self.rename_selected_roi)
        delete_button = QPushButton("Delete")
        delete_button.clicked.connect(self.delete_selected_roi)
        buttons.addWidget(rename_button)
        buttons.addWidget(delete_button)
        layout.addLayout(buttons)
        return group

    def _analysis_group(self) -> QGroupBox:
        group = QGroupBox("3. Analyze")
        layout = QVBoxLayout(group)
        current_button = QPushButton("Analyze Current")
        current_button.clicked.connect(self.analyze_current)
        batch_button = QPushButton("Analyze Batch")
        batch_button.clicked.connect(self.analyze_batch)
        layout.addWidget(current_button)
        layout.addWidget(batch_button)
        self.status_label = QLabel("Fixed ROI mode: ROIs do not move across frames.")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        return group

    def _results_group(self) -> QGroupBox:
        group = QGroupBox("4. Review Plot")
        layout = QVBoxLayout(group)
        self.plot_label = QLabel("Plot contains every file/ROI trace and overall mean +/- SEM. Export CSV for values.")
        self.plot_label.setWordWrap(True)
        layout.addWidget(self.plot_label)
        return group

    def current_frame(self) -> int:
        return int(self.frame_slider.value())

    def set_mode(self, mode: str) -> None:
        self.view.mode = mode
        self.statusBar().showMessage("Shift+click signal ROI centers; drag ROI boxes to adjust fixed positions." if mode == "signal" else "Shift+drag background ROI; drag it to adjust.")

    def open_files(self) -> None:
        filenames, _ = QFileDialog.getOpenFileNames(self, "Open microscopy files", str(Path.cwd()), "Microscopy files (*.nd2 *.tif *.tiff)")
        if not filenames:
            return
        jobs: list[BatchJob] = []
        for name in filenames:
            path = Path(name)
            default_name = sanitize_name(path.stem)
            group_name, ok = QInputDialog.getText(self, "Group name", f"Group label for {path.name}:", text=default_name)
            group_name = sanitize_name(group_name if ok and group_name.strip() else default_name)
            jobs.append(BatchJob(path=path, group_name=group_name))
        self.jobs = jobs
        self.current_job_index = -1
        self.refresh_file_list()
        self.file_list.setCurrentRow(0)

    def ensure_loaded(self, job: BatchJob) -> bool:
        if job.stack is not None:
            return True
        try:
            job.stack, job.meta = load_image_stack(job.path)
        except Exception as exc:
            QMessageBox.critical(self, "Open failed", f"{job.path}\n{exc}")
            return False
        job.channel = max(0, min(job.channel, job.stack.shape[1] - 1))
        job.analysis_start_frame = max(0, min(job.analysis_start_frame, job.stack.shape[0] - 1))
        if job.analysis_end_frame is None:
            job.analysis_end_frame = job.stack.shape[0] - 1
        job.analysis_end_frame = max(job.analysis_start_frame, min(job.analysis_end_frame, job.stack.shape[0] - 1))
        job.display_low = 0
        job.display_high = int(max(1, min(65535, np.nanpercentile(job.stack[:, job.channel], 99.5))))
        return True

    def select_job(self, row: int) -> None:
        if row < 0 or row >= len(self.jobs):
            return
        self.current_job_index = row
        job = self.jobs[row]
        if not self.ensure_loaded(job):
            return
        self.load_job_into_controls(job)
        self.refresh()

    def load_job_into_controls(self, job: BatchJob) -> None:
        self.file_label.setText(f"{job.group_name or job.path.stem}  ({job.path.name})")
        self.channel_box.blockSignals(True)
        self.channel_box.clear()
        names = job.meta.get("channels") or []
        for idx in range(job.stack.shape[1]):
            label = names[idx] if idx < len(names) else f"C{idx + 1}"
            self.channel_box.addItem(f"C{idx + 1} - {label}")
        self.channel_box.setCurrentIndex(job.channel)
        self.channel_box.blockSignals(False)
        self.frame_slider.setRange(0, job.stack.shape[0] - 1)
        self.frame_slider.setValue(0)
        self.analysis_start_spin.blockSignals(True); self.analysis_end_spin.blockSignals(True)
        self.analysis_start_spin.setRange(1, job.stack.shape[0])
        self.analysis_end_spin.setRange(1, job.stack.shape[0])
        end_frame = job.analysis_end_frame if job.analysis_end_frame is not None else job.stack.shape[0] - 1
        self.analysis_start_spin.setValue(job.analysis_start_frame + 1)
        self.analysis_end_spin.setValue(end_frame + 1)
        self.analysis_start_spin.blockSignals(False); self.analysis_end_spin.blockSignals(False)
        self.interval_spin.blockSignals(True)
        self.interval_spin.setValue(job.frame_interval_seconds or 0)
        self.interval_spin.blockSignals(False)
        self.low_spin.blockSignals(True); self.high_spin.blockSignals(True); self.low_slider.blockSignals(True); self.high_slider.blockSignals(True)
        self.low_spin.setValue(job.display_low); self.low_slider.setValue(job.display_low)
        self.high_spin.setValue(job.display_high); self.high_slider.setValue(job.display_high)
        self.low_spin.blockSignals(False); self.high_spin.blockSignals(False); self.low_slider.blockSignals(False); self.high_slider.blockSignals(False)
        self.roi_list.clear()
        for roi_id in job.signal_rois:
            self.roi_list.addItem(QListWidgetItem(roi_id))
        self.next_roi_number = self.next_available_roi_number(job)
        self.curve.set_data(self.combined_time_series())

    def refresh_file_list(self) -> None:
        current = self.current_job_index
        self.file_list.blockSignals(True)
        self.file_list.clear()
        for job in self.jobs:
            label = job.group_name or job.path.stem
            self.file_list.addItem(f"{label} ({job.path.name}) [{job.status()}]")
        if 0 <= current < self.file_list.count():
            self.file_list.setCurrentRow(current)
        self.file_list.blockSignals(False)

    def selected_roi_id(self) -> str | None:
        item = self.roi_list.currentItem()
        return item.text() if item else None

    def channel_changed(self) -> None:
        job = self.job
        if not job:
            return
        job.channel = max(0, self.channel_box.currentIndex())
        self.auto_contrast()
        self.recalculate_job(job)

    def frame_interval_changed(self) -> None:
        job = self.job
        if job is None:
            return
        value = self.interval_spin.value()
        job.frame_interval_seconds = value if value > 0 else None
        self.recalculate_job(job)
        self.refresh()

    def contrast_changed(self) -> None:
        job = self.job
        if not job:
            return
        sender = self.sender()
        if sender in (self.low_spin, self.low_slider):
            value = int(sender.value())
            self.low_spin.blockSignals(True); self.low_slider.blockSignals(True)
            self.low_spin.setValue(value); self.low_slider.setValue(value)
            self.low_spin.blockSignals(False); self.low_slider.blockSignals(False)
            job.display_low = value
        else:
            value = int(sender.value())
            self.high_spin.blockSignals(True); self.high_slider.blockSignals(True)
            self.high_spin.setValue(value); self.high_slider.setValue(value)
            self.high_spin.blockSignals(False); self.high_slider.blockSignals(False)
            job.display_high = value
        self.refresh()

    def auto_contrast(self) -> None:
        job = self.job
        if not job or job.stack is None:
            return
        job.display_low = int(max(0, np.nanpercentile(job.stack[:, job.channel], 0.5)))
        job.display_high = int(max(1, min(65535, np.nanpercentile(job.stack[:, job.channel], 99.5))))
        self.load_job_into_controls(job)
        self.refresh()

    def analysis_range(self, job: BatchJob) -> tuple[int, int]:
        if job.stack is None:
            return 0, 0
        last = job.stack.shape[0] - 1
        start = max(0, min(int(job.analysis_start_frame), last))
        end_value = last if job.analysis_end_frame is None else int(job.analysis_end_frame)
        end = max(start, min(end_value, last))
        return start, end

    def analysis_range_changed(self) -> None:
        job = self.job
        if not job or job.stack is None:
            return
        start = self.analysis_start_spin.value() - 1
        end = self.analysis_end_spin.value() - 1
        sender = self.sender()
        if start > end:
            if sender is self.analysis_start_spin:
                end = start
                self.analysis_end_spin.blockSignals(True)
                self.analysis_end_spin.setValue(end + 1)
                self.analysis_end_spin.blockSignals(False)
            else:
                start = end
                self.analysis_start_spin.blockSignals(True)
                self.analysis_start_spin.setValue(start + 1)
                self.analysis_start_spin.blockSignals(False)
        job.analysis_start_frame = start
        job.analysis_end_frame = end
        self.recalculate_job(job)
        self.refresh_file_list()
        self.refresh()

    def add_signal_roi_at(self, cx: float, cy: float) -> None:
        job = self.job
        if not job or job.stack is None:
            return
        height, width = job.stack.shape[2], job.stack.shape[3]
        roi = RectROI.from_center(cx, cy, self.roi_width_spin.value(), self.roi_height_spin.value()).normalized(width, height)
        roi_id = f"ROI {self.next_roi_number}"
        self.next_roi_number += 1
        job.signal_rois[roi_id] = roi
        self.roi_list.addItem(QListWidgetItem(roi_id))
        self.roi_list.setCurrentRow(self.roi_list.count() - 1)
        self.recalculate_job(job)
        self.refresh_file_list()
        self.refresh()

    def set_background_roi(self, roi: RectROI) -> None:
        job = self.job
        if not job or job.stack is None:
            return
        height, width = job.stack.shape[2], job.stack.shape[3]
        job.background_roi = roi.normalized(width, height)
        self.recalculate_job(job)
        self.refresh_file_list()
        self.refresh()

    def on_roi_moved(self, kind: str, roi_id: str | None, roi: RectROI) -> None:
        job = self.job
        if not job or job.stack is None:
            return
        height, width = job.stack.shape[2], job.stack.shape[3]
        roi = roi.normalized(width, height)
        if kind == "signal" and roi_id in job.signal_rois:
            job.signal_rois[roi_id] = roi
        elif kind == "background":
            job.background_roi = roi
        self.recalculate_job(job)
        self.refresh()

    def rename_selected_roi(self) -> None:
        job = self.job
        roi_id = self.selected_roi_id()
        if not job or not roi_id:
            return
        new_name, ok = QInputDialog.getText(self, "Rename ROI", "ROI name:", text=roi_id)
        new_name = new_name.strip()
        if not ok or not new_name or new_name in job.signal_rois:
            return
        job.signal_rois[new_name] = job.signal_rois.pop(roi_id)
        self.load_job_into_controls(job)
        self.recalculate_job(job)

    def delete_selected_roi(self) -> None:
        job = self.job
        roi_id = self.selected_roi_id()
        if not job or not roi_id:
            return
        job.signal_rois.pop(roi_id, None)
        self.load_job_into_controls(job)
        self.recalculate_job(job)
        self.refresh_file_list()
        self.refresh()

    def analyze_current(self) -> None:
        job = self.job
        if not job:
            return
        self.recalculate_job(job, show_errors=True)
        self.refresh_file_list()
        self.curve.set_data(self.combined_time_series())

    def analyze_batch(self) -> None:
        for idx, job in enumerate(self.jobs):
            if self.ensure_loaded(job):
                self.recalculate_job(job, show_errors=False)
        self.refresh_file_list()
        self.curve.set_data(self.combined_time_series())
        self.status_label.setText(f"Batch analyzed: {len(self.jobs)} files; fixed ROI mode.")

    def recalculate_job(self, job: BatchJob, show_errors: bool = False) -> None:
        if job.stack is None or not job.signal_rois or job.background_roi is None:
            job.time_series = pd.DataFrame()
            job.fit_summary = pd.DataFrame()
            job.auc_summary = pd.DataFrame()
            job.fit_results = {}
            return
        signal_tracks = {roi_id: {0: roi} for roi_id, roi in job.signal_rois.items()}
        start_frame, end_frame = self.analysis_range(job)
        outside_range = set(range(0, start_frame)) | set(range(end_frame + 1, job.stack.shape[0]))
        excluded_frames = set(job.excluded_frames) | outside_range
        time_axis, time_unit = job.time_axis()
        time_series, fit_summary, fits, auc_summary = analyze_signal_tracks(
            job.stack,
            job.channel,
            signal_tracks,
            job.background_roi,
            time_axis,
            excluded_frames,
            tracking_scores=None,
            analysis_start_frame=start_frame,
            time_unit=time_unit,
        )
        if not time_series.empty:
            time_series = time_series[(time_series["frame"] >= start_frame) & (time_series["frame"] <= end_frame)].copy()
        for table in (time_series, fit_summary, auc_summary):
            if table.empty:
                continue
            table.insert(0, "original_file", job.path.name)
            table.insert(0, "source_path", str(job.path.resolve()))
            table.insert(0, "file", job.group_name or job.path.stem)
            table["trace_id"] = table["source_path"] + "::" + table["roi_id"]
            table["analysis_start_frame"] = start_frame + 1
            table["analysis_end_frame"] = end_frame + 1
            table["time_unit"] = time_unit
            table["frame_interval_override_s"] = job.frame_interval_seconds
        job.time_series, job.fit_summary, job.fit_results = time_series, fit_summary, fits
        job.auc_summary = auc_summary
        self.curve.set_data(self.combined_time_series())
        n = len(job.signal_rois)
        n_auc = int((auc_summary["auc_status"] == "ok").sum())
        self.status_label.setText(f"{job.path.name}: {n} ROI; frames {start_frame + 1}-{end_frame + 1}; {n_auc}/{n} AUC available; {len(fits)} fits. See AUC CSV for status.")

    def combined_time_series(self) -> pd.DataFrame:
        frames = [job.time_series for job in self.jobs if not job.time_series.empty]
        return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()

    def combined_fit_summary(self) -> pd.DataFrame:
        frames = [job.fit_summary for job in self.jobs if not job.fit_summary.empty]
        return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()

    def combined_auc_summary(self) -> pd.DataFrame:
        frames = [job.auc_summary for job in self.jobs if not job.auc_summary.empty]
        return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()

    def refresh(self) -> None:
        job = self.job
        if not job or job.stack is None:
            return
        t = self.current_frame()
        self.view.set_image(job.stack[t, job.channel], job.display_low, job.display_high)
        time_axis, time_unit = job.time_axis()
        self.frame_label.setText(f"{t + 1} / {job.stack.shape[0]}, {time_axis[t]:.2f} {time_unit}")
        self.draw_roi_overlays()

    def draw_roi_overlays(self) -> None:
        for item in self.roi_items:
            self.view.scene.removeItem(item)
        self.roi_items.clear()
        job = self.job
        if not job:
            return
        selected = self.selected_roi_id()
        for idx, (roi_id, roi) in enumerate(job.signal_rois.items()):
            item = QGraphicsRectItem(roi.x, roi.y, roi.w, roi.h)
            item.setData(0, "signal")
            item.setData(1, roi_id)
            item.setPen(QPen(QColor(SIGNAL_COLORS[idx % len(SIGNAL_COLORS)]), 4 if roi_id == selected else 2))
            item.setBrush(QBrush(QColor(225, 29, 72, 18 if roi_id == selected else 0)))
            item.setZValue(20)
            self.view.scene.addItem(item)
            self.roi_items.append(item)
        if job.background_roi:
            roi = job.background_roi
            item = QGraphicsRectItem(roi.x, roi.y, roi.w, roi.h)
            item.setData(0, "background")
            item.setData(1, "")
            item.setPen(QPen(QColor(BACKGROUND_COLOR), 2, Qt.PenStyle.DashLine))
            item.setBrush(QBrush(QColor(22, 163, 74, 20)))
            item.setZValue(19)
            self.view.scene.addItem(item)
            self.roi_items.append(item)

    def save_project(self) -> None:
        filename, _ = QFileDialog.getSaveFileName(self, "Save batch project", str(Path.cwd() / "frap_batch.json"), "FRAP project (*.json)")
        if not filename:
            return
        payload = {"batch_jobs": []}
        for job in self.jobs:
            payload["batch_jobs"].append(
                {
                    "image_path": str(job.path),
                    "group_name": job.group_name,
                    "channel": job.channel,
                    "analysis_start_frame": job.analysis_start_frame,
                    "analysis_end_frame": job.analysis_end_frame,
                    "frame_interval_seconds": job.frame_interval_seconds,
                    "roi_template": {"width": self.roi_width_spin.value(), "height": self.roi_height_spin.value()},
                    "signal_tracks": {roi_id: {0: roi} for roi_id, roi in job.signal_rois.items()},
                    "background_roi": job.background_roi,
                    "excluded_frames": job.excluded_frames,
                    "display_low": job.display_low,
                    "display_high": job.display_high,
                }
            )
        project_to_json(filename, payload)

    def load_project(self) -> None:
        filename, _ = QFileDialog.getOpenFileName(self, "Load project", str(Path.cwd()), "FRAP project (*.json)")
        if not filename:
            return
        data = project_from_json(filename)
        raw_jobs = data["batch_jobs"]
        self.jobs = []
        for item in raw_jobs:
            path = Path(item.get("image_path", ""))
            job = BatchJob(path, group_name=str(item.get("group_name", "")))
            if not job.group_name:
                job.group_name = sanitize_name(path.stem)
            tracks = item.get("signal_tracks", {})
            job.signal_rois = {}
            for roi_id, track in tracks.items():
                if not track:
                    continue
                first_key = min(track, key=lambda key: int(key))
                roi = track[first_key]
                job.signal_rois[roi_id] = roi if isinstance(roi, RectROI) else RectROI.from_dict(roi)
            background_roi = item.get("background_roi")
            job.background_roi = background_roi if isinstance(background_roi, RectROI) or background_roi is None else RectROI.from_dict(background_roi)
            job.channel = int(item.get("channel", 1))
            job.analysis_start_frame = int(item.get("analysis_start_frame", 0))
            end_frame = item.get("analysis_end_frame")
            job.analysis_end_frame = None if end_frame is None else int(end_frame)
            interval = item["frame_interval_seconds"]
            if interval is not None and (not np.isfinite(float(interval)) or float(interval) <= 0):
                raise ValueError("Saved frame interval must be finite and greater than zero.")
            job.frame_interval_seconds = None if interval is None else float(interval)
            job.excluded_frames = set(item["excluded_frames"])
            job.display_low = int(item.get("display_low", 0))
            job.display_high = int(item.get("display_high", 4095))
            self.jobs.append(job)
        self.current_job_index = -1
        self.refresh_file_list()
        if self.jobs:
            self.file_list.setCurrentRow(0)

    def next_available_roi_number(self, job: BatchJob) -> int:
        numbers = []
        for roi_id in job.signal_rois:
            if roi_id.startswith("ROI "):
                try:
                    numbers.append(int(roi_id.split(" ", 1)[1]))
                except ValueError:
                    pass
        return max(numbers, default=0) + 1

    def export_csv(self) -> None:
        ts = self.combined_time_series()
        if ts.empty:
            self.analyze_batch()
            ts = self.combined_time_series()
        if ts.empty:
            return
        filename, _ = QFileDialog.getSaveFileName(self, "Export batch time series", str(Path.cwd() / "frap_batch_time_series.csv"), "CSV (*.csv)")
        if not filename:
            return
        out = Path(filename)
        ts.to_csv(out, index=False)
        fit_out = out.with_name(out.stem + "_fit_summary.csv")
        self.combined_fit_summary().to_csv(fit_out, index=False)
        auc_out = out.with_name(out.stem + "_auc_summary.csv")
        self.combined_auc_summary().to_csv(auc_out, index=False)
        asset_root = out.with_name(out.stem + "_assets")
        asset_rows = self.export_analysis_assets(asset_root)
        manifest_out = asset_root / "asset_manifest.csv"
        msg = [f"Saved:\n{out}", f"{fit_out}", f"{auc_out}"]
        if asset_rows:
            msg.append(f"{manifest_out}")
        QMessageBox.information(self, "Export complete", "\n".join(msg))

    def export_analysis_assets(self, asset_root: Path) -> list[dict]:
        try:
            import tifffile
        except Exception as exc:
            QMessageBox.warning(self, "Asset export unavailable", f"Could not import tifffile:\n{exc}")
            return []
        rows: list[dict] = []
        asset_root.mkdir(parents=True, exist_ok=True)
        used_source_names: dict[str, set[str]] = {}
        for job in self.jobs:
            if not self.ensure_loaded(job):
                continue
            if job.stack is None or not job.signal_rois or job.background_roi is None:
                continue
            sample_name = sanitize_name(job.group_name or job.path.stem)
            source_name = unique_name(job.path.stem, used_source_names.setdefault(sample_name, set()))
            used_source_names[sample_name].add(source_name)
            sample_dir = asset_root / sample_name / source_name
            signal_dir = sample_dir / "signal_rois"
            background_dir = sample_dir / "background_roi"
            signal_dir.mkdir(parents=True, exist_ok=True)
            background_dir.mkdir(parents=True, exist_ok=True)
            height, width = job.stack.shape[2], job.stack.shape[3]
            channel_name = f"C{job.channel + 1}"
            start_frame, end_frame = self.analysis_range(job)
            frame_slice = slice(start_frame, end_frame + 1)

            for roi_index, (roi_id, roi) in enumerate(job.signal_rois.items(), start=1):
                roi_n = roi.normalized(width, height)
                ys, xs = roi_n.slice(width, height)
                stack = np.asarray(job.stack[frame_slice, job.channel, ys, xs])
                out_path = signal_dir / f"{sample_name}-{roi_index}_bg1.tif"
                tifffile.imwrite(out_path, stack, metadata={"axes": "TYX"})
                rows.append(
                    {
                        "group_name": sample_name,
                        "source_name": source_name,
                        "original_file": job.path.name,
                        "kind": "signal_roi",
                        "roi_id": roi_id,
                        "roi_index": roi_index,
                        "background_index": 1,
                        "analysis_channel": channel_name,
                        "source_path": str(out_path),
                        "x": roi_n.x,
                        "y": roi_n.y,
                        "w": roi_n.w,
                        "h": roi_n.h,
                        "analysis_start_frame": start_frame + 1,
                        "analysis_end_frame": end_frame + 1,
                        "frames": stack.shape[0],
                        "height": stack.shape[1],
                        "width": stack.shape[2],
                    }
                )

            bg = job.background_roi.normalized(width, height)
            ys, xs = bg.slice(width, height)
            stack = np.asarray(job.stack[frame_slice, job.channel, ys, xs])
            out_path = background_dir / "bg1.tif"
            tifffile.imwrite(out_path, stack, metadata={"axes": "TYX"})
            rows.append(
                {
                    "group_name": sample_name,
                    "source_name": source_name,
                    "original_file": job.path.name,
                    "kind": "background_roi",
                    "roi_id": "background",
                    "roi_index": "",
                    "background_index": 1,
                    "analysis_channel": channel_name,
                    "source_path": str(out_path),
                    "x": bg.x,
                    "y": bg.y,
                    "w": bg.w,
                    "h": bg.h,
                    "analysis_start_frame": start_frame + 1,
                    "analysis_end_frame": end_frame + 1,
                    "frames": stack.shape[0],
                    "height": stack.shape[1],
                    "width": stack.shape[2],
                }
            )
        if rows:
            pd.DataFrame(rows).to_csv(asset_root / "asset_manifest.csv", index=False)
        return rows


def main() -> None:
    app = QApplication(sys.argv)
    app.setStyleSheet(
        """
        QWidget { background: #f8fafc; color: #111827; font-size: 12px; }
        QMainWindow, QGroupBox { background: #f8fafc; }
        QGroupBox { border: 1px solid #d1d5db; border-radius: 6px; margin-top: 10px; padding: 8px; font-weight: 600; }
        QGroupBox::title { subcontrol-origin: margin; left: 8px; padding: 0 4px; }
        QGraphicsView { background: #111827; border: 1px solid #cbd5e1; }
        QPushButton, QComboBox, QSpinBox { background: #ffffff; border: 1px solid #cbd5e1; padding: 6px; border-radius: 4px; }
        QPushButton:hover { background: #eff6ff; border-color: #93c5fd; }
        QPushButton:pressed { background: #dbeafe; }
        QListWidget { background: #ffffff; border: 1px solid #d1d5db; }
        QToolBar { background: #ffffff; border-bottom: 1px solid #d1d5db; spacing: 6px; padding: 4px; }
        QStatusBar { background: #ffffff; border-top: 1px solid #d1d5db; }
        """
    )
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
