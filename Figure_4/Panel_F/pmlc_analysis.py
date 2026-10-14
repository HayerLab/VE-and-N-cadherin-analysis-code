import sys
import os
import glob
import traceback

import numpy as np
from PIL import Image
import pandas as pd
from scipy.ndimage import (
    convolve, uniform_filter, gaussian_filter,
    binary_opening, label, generate_binary_structure
)

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QLineEdit, QFileDialog, QRadioButton,
    QButtonGroup, QComboBox, QSplitter, QGroupBox, QDoubleSpinBox,
    QMessageBox, QProgressBar, QScrollArea, QSlider, QSpinBox,
    QFrame, QToolButton, QSizePolicy, QShortcut
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QTimer, QSize
from PyQt5.QtGui import QFont, QKeySequence, QColor, QPalette, QIcon
import pyqtgraph as pg


# ═══════════════════════ STYLESHEET ═══════════════════════

STYLE = """
QMainWindow {
    background: #f3f4f6;
}
QWidget {
    color: #1f2937;
    font-family: "Segoe UI", "Microsoft YaHei UI", sans-serif;
    font-size: 13px;
}
QGroupBox {
    background: #ffffff;
    border: 1px solid #d1d5db;
    border-radius: 8px;
    margin-top: 14px;
    padding: 14px 10px 10px 10px;
    font-weight: bold;
    font-size: 13px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 12px;
    padding: 0 6px;
    color: #2563eb;
}
QPushButton {
    background: #ffffff;
    border: 1px solid #d1d5db;
    border-radius: 6px;
    padding: 7px 14px;
    color: #1f2937;
    font-weight: 500;
}
QPushButton:hover {
    background: #f9fafb;
    border-color: #3b82f6;
}
QPushButton:pressed {
    background: #e0e7ff;
    color: #1e3a8a;
}
QPushButton:disabled {
    background: #f3f4f6;
    color: #9ca3af;
    border-color: #e5e7eb;
}
QPushButton#btnRun {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #4ade80, stop:1 #2dd4bf);
    color: #ffffff;
    font-weight: bold;
    font-size: 14px;
    padding: 10px;
    border: none;
    border-radius: 8px;
}
QPushButton#btnRun:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #22c55e, stop:1 #14b8a6);
}
QPushButton#btnRun:disabled {
    background: #e5e7eb;
    color: #9ca3af;
}
QPushButton#btnPreset {
    background: #f3f4f6;
    border: 1px solid #d1d5db;
    border-radius: 12px;
    padding: 4px 12px;
    font-size: 11px;
    color: #4b5563;
}
QPushButton#btnPreset:hover {
    border-color: #3b82f6;
    color: #2563eb;
}
QPushButton#btnPreset:checked, QPushButton#btnPreset[active="true"] {
    background: #3b82f6;
    color: #ffffff;
    border-color: #3b82f6;
    font-weight: bold;
}
QPushButton#btnNav {
    background: #ffffff;
    border: 1px solid #d1d5db;
    border-radius: 6px;
    padding: 5px 16px;
    font-size: 16px;
    font-weight: bold;
    min-width: 40px;
}
QPushButton#btnNav:hover {
    background: #f9fafb;
    border-color: #3b82f6;
}
QComboBox {
    background: #ffffff;
    border: 1px solid #d1d5db;
    border-radius: 6px;
    padding: 5px 8px;
    color: #1f2937;
    min-height: 24px;
}
QComboBox:hover {
    border-color: #3b82f6;
}
QComboBox::drop-down {
    border: none;
    width: 24px;
}
QComboBox QAbstractItemView {
    background: #ffffff;
    border: 1px solid #d1d5db;
    color: #1f2937;
    selection-background-color: #bfdbfe;
    selection-color: #1e3a8a;
}
QLineEdit {
    background: #ffffff;
    border: 1px solid #d1d5db;
    border-radius: 6px;
    padding: 5px 8px;
    color: #1f2937;
}
QLineEdit:focus {
    border-color: #3b82f6;
}
QRadioButton {
    spacing: 6px;
    font-size: 12px;
}
QRadioButton::indicator {
    width: 16px;
    height: 16px;
}
QSlider::groove:horizontal {
    height: 6px;
    background: #e5e7eb;
    border-radius: 3px;
}
QSlider::handle:horizontal {
    background: #3b82f6;
    width: 16px;
    height: 16px;
    margin: -5px 0;
    border-radius: 8px;
}
QSlider::sub-page:horizontal {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #93c5fd, stop:1 #3b82f6);
    border-radius: 3px;
}
QSpinBox, QDoubleSpinBox {
    background: #ffffff;
    border: 1px solid #d1d5db;
    border-radius: 6px;
    padding: 3px 6px;
    color: #1f2937;
    min-width: 65px;
}
QSpinBox:focus, QDoubleSpinBox:focus {
    border-color: #3b82f6;
}
QProgressBar {
    background: #e5e7eb;
    border: none;
    border-radius: 6px;
    height: 8px;
    text-align: center;
    font-size: 0px;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #4ade80, stop:1 #2dd4bf);
    border-radius: 6px;
}
QScrollArea {
    border: none;
    background: #f3f4f6;
}
QScrollBar:vertical {
    background: #f3f4f6;
    width: 8px;
    border-radius: 4px;
}
QScrollBar::handle:vertical {
    background: #d1d5db;
    border-radius: 4px;
    min-height: 30px;
}
QScrollBar::handle:vertical:hover {
    background: #9ca3af;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
QLabel#lblSection {
    color: #2563eb;
    font-size: 11px;
    font-weight: bold;
    text-transform: uppercase;
    padding-top: 2px;
}
QLabel#lblFg {
    color: #166534;
    font-size: 13px;
    font-weight: bold;
    padding: 4px 8px;
    background: #dcfce7;
    border-radius: 6px;
}
QLabel#lblStatus {
    color: #4b5563;
    font-size: 12px;
}
QLabel#lblPairCount {
    color: #b45309;
    font-size: 12px;
    font-weight: bold;
}
QLabel#lblHelp {
    color: #6b7280;
    font-size: 11px;
    font-style: italic;
}
QFrame#separator {
    background: #e5e7eb;
    max-height: 1px;
    margin: 4px 0;
}
"""


# ═══════════════════════ IMAGE PROCESSING ═══════════════════════

_STRUCT_8 = generate_binary_structure(2, 2)
_KERNEL_3 = None  # lazy init


def _get_kernel_3():
    global _KERNEL_3
    if _KERNEL_3 is None:
        y, x = np.ogrid[-3:4, -3:4]
        mask = x**2 + y**2 <= 9
        k = np.zeros((7, 7))
        k[mask] = 1
        _KERNEL_3 = k / k.sum()
    return _KERNEL_3


def sub_bg_auto(im_in, bg_percentile=0.5):
    """Auto background subtraction for pMLC."""
    im_filt = convolve(im_in.astype(float), _get_kernel_3(), mode='nearest')
    threshold_val = np.percentile(im_filt, bg_percentile)
    bg_mask = im_filt <= threshold_val
    bg_val = np.nanmedian(im_in[bg_mask]) if np.any(bg_mask) else np.min(im_in)
    return im_in.astype(float) - bg_val


def _remove_small_objects(mask, min_size):
    """Remove connected components smaller than min_size."""
    if min_size <= 0:
        return mask
    labeled, n = label(mask)
    if n == 0:
        return mask
    sizes = np.bincount(labeled.ravel())
    small = np.where(sizes < min_size)[0]
    small = small[small > 0]
    if len(small) > 0:
        mask[np.isin(labeled, small)] = False
    return mask


def compute_actin_mask(im_in, gauss_sigma=2.0, local_window=101,
                       local_factor=0.9, min_obj_size=500, opening_iter=2,
                       abs_min_intensity=None):
    """
    Pipeline: Gaussian Smooth → Adaptive Local Threshold → Absolute Floor → Cleanup.

    abs_min_intensity: if set, pixels below this raw intensity are forced
                       to background, regardless of the adaptive threshold.
                       Used with manual ROI background calibration.
    """
    img = im_in.astype(float)

    # 1. Gaussian smoothing (preprocessing)
    if gauss_sigma > 0:
        img_smooth = gaussian_filter(img, sigma=gauss_sigma)
    else:
        img_smooth = img

    # 2. Adaptive local thresholding
    local_mean = uniform_filter(img_smooth, size=local_window)
    mask = img_smooth > local_mean * local_factor

    # 3. Absolute minimum intensity floor (from manual ROI)
    if abs_min_intensity is not None:
        mask = mask & (img > abs_min_intensity)

    # 4. Morphological cleanup
    if opening_iter > 0:
        mask = binary_opening(mask, structure=_STRUCT_8,
                              iterations=opening_iter)
    mask = _remove_small_objects(mask, min_size=min_obj_size)

    fg = mask.sum() / mask.size * 100
    return mask, {'fg_percent': fg}


# ═══════════════════════ PRESETS ═══════════════════════

PRESETS = {
    'Standard': {
        'gauss_sigma': 2.0, 'local_window': 101,
        'local_factor': 0.90, 'min_obj_size': 500, 'opening_iter': 2
    },
    'Permissive': {
        'gauss_sigma': 3.0, 'local_window': 151,
        'local_factor': 0.85, 'min_obj_size': 300, 'opening_iter': 1
    },
    'Strict': {
        'gauss_sigma': 1.0, 'local_window': 81,
        'local_factor': 0.95, 'min_obj_size': 800, 'opening_iter': 3
    },
}


# ═══════════════════════ WORKER THREAD ═══════════════════════

class BatchProcessor(QThread):
    progress_signal = pyqtSignal(int, str)
    finished_signal = pyqtSignal(object)
    error_signal = pyqtSignal(str)

    def __init__(self, file_pairs, bg_mode, bg_percentile,
                 fixed_pmlc_bg, fixed_actin_floor, mask_params):
        super().__init__()
        self.file_pairs = file_pairs
        self.bg_mode = bg_mode
        self.bg_percentile = bg_percentile
        self.fixed_pmlc_bg = fixed_pmlc_bg        # float or None
        self.fixed_actin_floor = fixed_actin_floor  # float or None
        self.mask_params = mask_params

    def run(self):
        try:
            results = []
            total = len(self.file_pairs)
            for i, pair in enumerate(self.file_pairs):
                prefix = pair['prefix']
                self.progress_signal.emit(
                    int(i / total * 100),
                    f"Processing {prefix} ({i+1}/{total})")
                actin_img = np.array(
                    Image.open(pair['actin'])).astype(float)
                pmlc_img = np.array(
                    Image.open(pair['pmlc'])).astype(float)

                # ── pMLC background ──
                if self.bg_mode == 'manual' and self.fixed_pmlc_bg is not None:
                    # Use the fixed value from reference image
                    pmlc_bg_mean = self.fixed_pmlc_bg
                else:
                    # Auto: per-image estimation
                    kernel = _get_kernel_3()
                    filt = convolve(pmlc_img, kernel, mode='nearest')
                    thresh = np.percentile(filt, self.bg_percentile)
                    bg_mask = filt <= thresh
                    pmlc_bg_mean = float(
                        np.nanmean(pmlc_img[bg_mask])
                        if np.any(bg_mask) else np.nanmin(pmlc_img))

                # ── Actin mask ──
                actin_mask, info = compute_actin_mask(
                    actin_img,
                    abs_min_intensity=self.fixed_actin_floor,
                    **self.mask_params)

                # ── Quantification ──
                mask_area = int(actin_mask.sum())

                if mask_area > 0:
                    pmlc_in_mask = pmlc_img[actin_mask]
                    actin_in_mask = actin_img[actin_mask]

                    pmlc_raw_mean = float(np.nanmean(pmlc_in_mask))
                    pmlc_raw_median = float(np.nanmedian(pmlc_in_mask))
                    pmlc_corrected_mean = pmlc_raw_mean - pmlc_bg_mean

                    integrated_density = float(np.nansum(pmlc_in_mask))
                    pmlc_ctcf = integrated_density - mask_area * pmlc_bg_mean

                    actin_raw_mean = float(np.nanmean(actin_in_mask))
                    pmlc_actin_ratio = (pmlc_raw_mean / actin_raw_mean
                                        if actin_raw_mean > 0 else np.nan)
                else:
                    pmlc_raw_mean = np.nan
                    pmlc_raw_median = np.nan
                    pmlc_corrected_mean = np.nan
                    pmlc_ctcf = np.nan
                    actin_raw_mean = np.nan
                    pmlc_actin_ratio = np.nan

                row, col, site = "", "", ""
                parts = prefix.split('_')
                if len(parts) >= 3:
                    row, col, site = parts[-3], parts[-2], parts[-1]

                results.append({
                    'Prefix': prefix,
                    'Row': row, 'Column': col, 'Site': site,
                    'mask_area_px': mask_area,
                    'mask_fg_percent': round(info['fg_percent'], 2),
                    'pMLC_bg_mean': round(pmlc_bg_mean, 2),
                    'pMLC_raw_mean': round(pmlc_raw_mean, 2),
                    'pMLC_raw_median': round(pmlc_raw_median, 2),
                    'pMLC_corrected_mean': round(pmlc_corrected_mean, 2),
                    'pMLC_CTCF': round(pmlc_ctcf, 2),
                    'actin_raw_mean': round(actin_raw_mean, 2),
                    'pMLC_actin_ratio': round(pmlc_actin_ratio, 4),
                })

            self.progress_signal.emit(100, "Done!")
            self.finished_signal.emit(pd.DataFrame(results))
        except Exception:
            self.error_signal.emit(traceback.format_exc())


# ═══════════════════════ HELPER WIDGETS ═══════════════════════

def _make_separator():
    sep = QFrame()
    sep.setObjectName("separator")
    sep.setFrameShape(QFrame.HLine)
    return sep


def _make_slider_row(label_text, slider, spin, suffix=""):
    """Create a row: label — slider — spinbox — suffix."""
    row = QHBoxLayout()
    row.setSpacing(8)
    lbl = QLabel(label_text)
    lbl.setMinimumWidth(110)
    row.addWidget(lbl)
    slider.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
    row.addWidget(slider, 1)
    spin.setFixedWidth(70)
    row.addWidget(spin)
    if suffix:
        row.addWidget(QLabel(suffix))
    return row


# ═══════════════════════ MAIN WINDOW ═══════════════════════

VIEW_ACTIN   = 0
VIEW_PMLC    = 1
VIEW_MASK    = 2
VIEW_OVERLAY = 3


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("pMLC / Actin Quantification")
        self.resize(1400, 900)

        self.file_pairs = []
        self.current_pair_idx = -1
        self.current_view = VIEW_ACTIN

        self._cached_actin = None
        self._cached_pmlc = None
        self._cached_pair_idx = -1
        self._lut_levels = {}

        self._param_timer = QTimer()
        self._param_timer.setSingleShot(True)
        self._param_timer.setInterval(350)
        self._param_timer.timeout.connect(self._on_param_debounced)

        self._building = True
        self._build_ui()
        self._setup_shortcuts()
        self._building = False

    # ── Build UI ──

    def _build_ui(self):
        main = QWidget()
        self.setCentralWidget(main)
        root = QHBoxLayout(main)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        splitter = QSplitter(Qt.Horizontal)
        root.addWidget(splitter)

        # ── LEFT PANEL ──
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setMinimumWidth(340)
        scroll.setMaximumWidth(420)

        panel = QWidget()
        panel.setStyleSheet("background: #f3f4f6;")
        left = QVBoxLayout(panel)
        left.setContentsMargins(12, 12, 12, 12)
        left.setSpacing(10)

        # ─── FILE SELECTION ───
        grp_file = QGroupBox("File Selection")
        fl = QVBoxLayout(grp_file)
        fl.setSpacing(8)

        self.btn_dir = QPushButton("  Select Input Folder")
        self.btn_dir.clicked.connect(self._select_dir)
        self.lbl_dir = QLabel("No directory selected")
        self.lbl_dir.setWordWrap(True)
        self.lbl_dir.setObjectName("lblHelp")
        fl.addWidget(self.btn_dir)
        fl.addWidget(self.lbl_dir)

        row_ids = QHBoxLayout()
        row_ids.setSpacing(6)
        row_ids.addWidget(QLabel("Actin:"))
        self.edit_actin = QLineEdit("470 nm")
        self.edit_actin.setFixedWidth(80)
        row_ids.addWidget(self.edit_actin)
        row_ids.addSpacing(8)
        row_ids.addWidget(QLabel("pMLC:"))
        self.edit_pmlc = QLineEdit("555 nm")
        self.edit_pmlc.setFixedWidth(80)
        row_ids.addWidget(self.edit_pmlc)
        row_ids.addStretch()
        fl.addLayout(row_ids)

        self.btn_scan = QPushButton("  Scan for Pairs")
        self.btn_scan.clicked.connect(self._scan_files)
        fl.addWidget(self.btn_scan)

        left.addWidget(grp_file)

        # ─── IMAGE NAVIGATION ───
        grp_nav = QGroupBox("Image Navigation")
        nl = QVBoxLayout(grp_nav)
        nl.setSpacing(8)

        self.lbl_pairs = QLabel("0 pairs found")
        self.lbl_pairs.setObjectName("lblPairCount")
        nl.addWidget(self.lbl_pairs)

        self.combo_pairs = QComboBox()
        self.combo_pairs.currentIndexChanged.connect(self._on_pair_changed)
        nl.addWidget(self.combo_pairs)

        nav_row = QHBoxLayout()
        nav_row.setSpacing(8)
        self.btn_prev = QPushButton("\u25C0  Prev")
        self.btn_prev.setObjectName("btnNav")
        self.btn_prev.clicked.connect(self._go_prev)
        self.btn_next = QPushButton("Next  \u25B6")
        self.btn_next.setObjectName("btnNav")
        self.btn_next.clicked.connect(self._go_next)
        nav_row.addWidget(self.btn_prev)
        nav_row.addWidget(self.btn_next)
        nl.addLayout(nav_row)

        # View mode as compact row of buttons
        lbl_view = QLabel("VIEW")
        lbl_view.setObjectName("lblSection")
        nl.addWidget(lbl_view)

        self._view_group = QButtonGroup(self)
        self._view_group.setExclusive(True)
        view_row = QHBoxLayout()
        view_row.setSpacing(4)
        view_labels = ["Actin", "pMLC", "Mask", "Overlay"]
        self._view_btns = []
        for i, txt in enumerate(view_labels):
            btn = QPushButton(txt)
            btn.setCheckable(True)
            btn.setObjectName("btnPreset")
            btn.setFixedHeight(28)
            self._view_group.addButton(btn, i)
            view_row.addWidget(btn)
            self._view_btns.append(btn)
        self._view_btns[0].setChecked(True)
        self._view_group.buttonClicked.connect(self._on_view_changed)
        nl.addLayout(view_row)

        # Overlay opacity
        self._opacity_row = QHBoxLayout()
        self._opacity_row.setSpacing(6)
        self._opacity_row.addWidget(QLabel("Opacity:"))
        self.slider_opacity = QSlider(Qt.Horizontal)
        self.slider_opacity.setRange(10, 90)
        self.slider_opacity.setValue(40)
        self.slider_opacity.valueChanged.connect(self._schedule_update)
        self._opacity_row.addWidget(self.slider_opacity, 1)
        self.lbl_opacity = QLabel("40%")
        self.lbl_opacity.setFixedWidth(35)
        self._opacity_row.addWidget(self.lbl_opacity)
        nl.addLayout(self._opacity_row)

        left.addWidget(grp_nav)

        # ─── MASK PARAMETERS ───
        grp_mask = QGroupBox("Actin Mask Parameters")
        ml = QVBoxLayout(grp_mask)
        ml.setSpacing(8)

        # Pipeline label
        pipe_lbl = QLabel("Gaussian Smooth \u2192 Adaptive Local \u2192 Cleanup")
        pipe_lbl.setObjectName("lblHelp")
        pipe_lbl.setWordWrap(True)
        ml.addWidget(pipe_lbl)

        # Presets
        lbl_pre = QLabel("PRESETS")
        lbl_pre.setObjectName("lblSection")
        ml.addWidget(lbl_pre)

        preset_row = QHBoxLayout()
        preset_row.setSpacing(6)
        self._preset_btns = {}
        for name in PRESETS:
            btn = QPushButton(name)
            btn.setObjectName("btnPreset")
            btn.setCheckable(True)
            btn.clicked.connect(lambda checked, n=name: self._apply_preset(n))
            preset_row.addWidget(btn)
            self._preset_btns[name] = btn
        self._preset_btns['Standard'].setChecked(True)
        ml.addLayout(preset_row)

        ml.addWidget(_make_separator())

        # --- Gaussian Sigma ---
        self.slider_sigma = QSlider(Qt.Horizontal)
        self.slider_sigma.setRange(0, 50)  # 0.0 to 5.0 (x10)
        self.slider_sigma.setValue(20)
        self.spin_sigma = QDoubleSpinBox()
        self.spin_sigma.setRange(0.0, 5.0)
        self.spin_sigma.setDecimals(1)
        self.spin_sigma.setSingleStep(0.5)
        self.spin_sigma.setValue(2.0)
        self.slider_sigma.valueChanged.connect(
            lambda v: self.spin_sigma.setValue(v / 10.0))
        self.spin_sigma.valueChanged.connect(
            lambda v: self.slider_sigma.setValue(int(v * 10)))
        self.spin_sigma.valueChanged.connect(self._schedule_update)
        ml.addLayout(_make_slider_row(
            "Smooth (sigma)", self.slider_sigma, self.spin_sigma))

        # --- Local Window ---
        self.slider_window = QSlider(Qt.Horizontal)
        self.slider_window.setRange(21, 301)
        self.slider_window.setSingleStep(10)
        self.slider_window.setValue(101)
        self.spin_window = QSpinBox()
        self.spin_window.setRange(21, 301)
        self.spin_window.setSingleStep(10)
        self.spin_window.setValue(101)
        self.slider_window.valueChanged.connect(self.spin_window.setValue)
        self.spin_window.valueChanged.connect(self.slider_window.setValue)
        self.spin_window.valueChanged.connect(self._schedule_update)
        ml.addLayout(_make_slider_row(
            "Local Window", self.slider_window, self.spin_window, "px"))

        # --- Local Factor ---
        self.slider_factor = QSlider(Qt.Horizontal)
        self.slider_factor.setRange(50, 150)  # 0.50 to 1.50 (x100)
        self.slider_factor.setValue(90)
        self.spin_factor = QDoubleSpinBox()
        self.spin_factor.setRange(0.50, 1.50)
        self.spin_factor.setDecimals(2)
        self.spin_factor.setSingleStep(0.05)
        self.spin_factor.setValue(0.90)
        self.slider_factor.valueChanged.connect(
            lambda v: self.spin_factor.setValue(v / 100.0))
        self.spin_factor.valueChanged.connect(
            lambda v: self.slider_factor.setValue(int(v * 100)))
        self.spin_factor.valueChanged.connect(self._schedule_update)
        ml.addLayout(_make_slider_row(
            "Threshold Factor", self.slider_factor, self.spin_factor))

        ml.addWidget(_make_separator())

        # --- Cleanup params ---
        lbl_clean = QLabel("CLEANUP")
        lbl_clean.setObjectName("lblSection")
        ml.addWidget(lbl_clean)

        # Min object size
        self.slider_minobj = QSlider(Qt.Horizontal)
        self.slider_minobj.setRange(0, 5000)
        self.slider_minobj.setSingleStep(100)
        self.slider_minobj.setValue(500)
        self.spin_minobj = QSpinBox()
        self.spin_minobj.setRange(0, 10000)
        self.spin_minobj.setSingleStep(100)
        self.spin_minobj.setValue(500)
        self.slider_minobj.valueChanged.connect(self.spin_minobj.setValue)
        self.spin_minobj.valueChanged.connect(self.slider_minobj.setValue)
        self.spin_minobj.valueChanged.connect(self._schedule_update)
        ml.addLayout(_make_slider_row(
            "Min Object Size", self.slider_minobj, self.spin_minobj, "px"))

        # Opening iterations
        self.slider_open = QSlider(Qt.Horizontal)
        self.slider_open.setRange(0, 5)
        self.slider_open.setValue(2)
        self.spin_open = QSpinBox()
        self.spin_open.setRange(0, 10)
        self.spin_open.setValue(2)
        self.slider_open.valueChanged.connect(self.spin_open.setValue)
        self.spin_open.valueChanged.connect(self.slider_open.setValue)
        self.spin_open.valueChanged.connect(self._schedule_update)
        ml.addLayout(_make_slider_row(
            "Opening Iter", self.slider_open, self.spin_open))

        ml.addWidget(_make_separator())

        # Foreground info
        self.lbl_fg = QLabel("Foreground: —")
        self.lbl_fg.setObjectName("lblFg")
        self.lbl_fg.setAlignment(Qt.AlignCenter)
        ml.addWidget(self.lbl_fg)

        left.addWidget(grp_mask)

        # ─── BACKGROUND CORRECTION ───
        grp_bg = QGroupBox("pMLC Background")
        bl = QVBoxLayout(grp_bg)
        bl.setSpacing(6)
        self._bg_group = QButtonGroup(self)
        self.radio_bg_auto = QRadioButton("Auto (lowest percentile)")
        self.radio_bg_manual = QRadioButton("Manual (ROI on image)")
        self.radio_bg_auto.setChecked(True)
        self._bg_group.addButton(self.radio_bg_auto)
        self._bg_group.addButton(self.radio_bg_manual)
        self.radio_bg_manual.toggled.connect(self._toggle_roi)
        bl.addWidget(self.radio_bg_auto)
        bl.addWidget(self.radio_bg_manual)

        bg_row = QHBoxLayout()
        bg_row.addWidget(QLabel("Percentile:"))
        self.spin_bg_perc = QDoubleSpinBox()
        self.spin_bg_perc.setRange(0.01, 50.0)
        self.spin_bg_perc.setDecimals(2)
        self.spin_bg_perc.setValue(0.5)
        self.spin_bg_perc.setSingleStep(0.1)
        bg_row.addWidget(self.spin_bg_perc)
        bg_row.addWidget(QLabel("%"))
        bg_row.addStretch()
        bl.addLayout(bg_row)
        left.addWidget(grp_bg)

        # ─── BATCH PROCESSING ───
        grp_run = QGroupBox("Batch Processing")
        rl = QVBoxLayout(grp_run)
        rl.setSpacing(8)

        self.btn_run = QPushButton("  Run Batch Processing")
        self.btn_run.setObjectName("btnRun")
        self.btn_run.clicked.connect(self._run_batch)
        rl.addWidget(self.btn_run)

        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        rl.addWidget(self.progress_bar)

        self.lbl_status = QLabel("Ready")
        self.lbl_status.setObjectName("lblStatus")
        rl.addWidget(self.lbl_status)
        left.addWidget(grp_run)

        # Shortcuts hint
        hint = QLabel("Shortcuts: A/S/D/F = views  |  \u2190/\u2192 = prev/next")
        hint.setObjectName("lblHelp")
        hint.setAlignment(Qt.AlignCenter)
        left.addWidget(hint)

        left.addStretch()
        scroll.setWidget(panel)

        # ── RIGHT PANEL (Image Viewer) ──
        right = QWidget()
        right.setStyleSheet("background: #e5e7eb;")
        rl2 = QVBoxLayout(right)
        rl2.setContentsMargins(0, 0, 0, 0)

        pg.setConfigOptions(imageAxisOrder='row-major')
        self.imv = pg.ImageView()
        self.imv.ui.roiBtn.hide()
        self.imv.ui.menuBtn.hide()

        # Manual BG ROI
        self.roi = pg.RectROI([50, 50], [200, 200],
                              pen=pg.mkPen('c', width=2))
        self.roi.setVisible(False)
        self.roi.addScaleHandle([1, 1], [0, 0])
        self.roi.addScaleHandle([0, 0], [1, 1])
        self.imv.getView().addItem(self.roi)

        rl2.addWidget(self.imv)

        splitter.addWidget(scroll)
        splitter.addWidget(right)
        splitter.setSizes([380, 1020])

    def _setup_shortcuts(self):
        """Keyboard shortcuts for quick navigation."""
        QShortcut(QKeySequence("A"), self, lambda: self._set_view(VIEW_ACTIN))
        QShortcut(QKeySequence("S"), self, lambda: self._set_view(VIEW_PMLC))
        QShortcut(QKeySequence("D"), self, lambda: self._set_view(VIEW_MASK))
        QShortcut(QKeySequence("F"), self, lambda: self._set_view(VIEW_OVERLAY))
        QShortcut(QKeySequence("Left"), self, self._go_prev)
        QShortcut(QKeySequence("Right"), self, self._go_next)

    # ── Helpers ──

    def _get_mask_params(self):
        return {
            'gauss_sigma': self.spin_sigma.value(),
            'local_window': self.spin_window.value(),
            'local_factor': self.spin_factor.value(),
            'min_obj_size': self.spin_minobj.value(),
            'opening_iter': self.spin_open.value(),
        }

    def _save_lut(self):
        try:
            self._lut_levels[self.current_view] = \
                self.imv.getHistogramWidget().getLevels()
        except Exception:
            pass

    def _restore_lut(self):
        levels = self._lut_levels.get(self.current_view)
        if levels is not None:
            self.imv.setLevels(*levels)

    def _load_pair(self, idx):
        if idx == self._cached_pair_idx:
            return
        pair = self.file_pairs[idx]
        self._cached_actin = np.array(
            Image.open(pair['actin'])).astype(float)
        self._cached_pmlc = np.array(
            Image.open(pair['pmlc'])).astype(float)
        self._cached_pair_idx = idx

    def _update_nav_buttons(self):
        n = len(self.file_pairs)
        self.btn_prev.setEnabled(self.current_pair_idx > 0)
        self.btn_next.setEnabled(self.current_pair_idx < n - 1)

    # ── Slots ──

    def _toggle_roi(self):
        self.roi.setVisible(self.radio_bg_manual.isChecked())

    def _select_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Select Input Directory")
        if d:
            self.lbl_dir.setText(d)
            self._scan_files()

    def _scan_files(self):
        directory = self.lbl_dir.text()
        if not os.path.isdir(directory):
            return

        actin_id = self.edit_actin.text().strip()
        pmlc_id = self.edit_pmlc.text().strip()

        all_files = glob.glob(os.path.join(directory, "*.tif*"))
        actin_files = [f for f in all_files
                       if actin_id in os.path.basename(f)]
        pmlc_files = [f for f in all_files
                      if pmlc_id in os.path.basename(f)]

        pmlc_by_prefix = {}
        for p_file in pmlc_files:
            pfx = os.path.basename(p_file).split(pmlc_id)[0].strip('_ ')
            pmlc_by_prefix[pfx] = p_file

        self.file_pairs = []
        for a_file in sorted(actin_files):
            pfx = os.path.basename(a_file).split(actin_id)[0].strip('_ ')
            if pfx in pmlc_by_prefix:
                self.file_pairs.append({
                    'prefix': pfx,
                    'actin': a_file,
                    'pmlc': pmlc_by_prefix[pfx]
                })

        n = len(self.file_pairs)
        self.lbl_pairs.setText(f"{n} pair{'s' if n != 1 else ''} found")
        self.combo_pairs.blockSignals(True)
        self.combo_pairs.clear()
        for pair in self.file_pairs:
            self.combo_pairs.addItem(pair['prefix'])
        self.combo_pairs.blockSignals(False)

        self._cached_pair_idx = -1
        self._lut_levels.clear()

        if self.file_pairs:
            self.combo_pairs.setCurrentIndex(0)
            self._on_pair_changed(0)
        self._update_nav_buttons()

    def _on_pair_changed(self, idx):
        if self._building or idx < 0 or idx >= len(self.file_pairs):
            return
        self._save_lut()
        self.current_pair_idx = idx
        self._load_pair(idx)
        self._refresh(auto_range=True)
        self._update_nav_buttons()

    def _go_prev(self):
        if self.current_pair_idx > 0:
            self.combo_pairs.setCurrentIndex(self.current_pair_idx - 1)

    def _go_next(self):
        if self.current_pair_idx < len(self.file_pairs) - 1:
            self.combo_pairs.setCurrentIndex(self.current_pair_idx + 1)

    def _set_view(self, view_id):
        """Programmatically switch view (used by keyboard shortcuts)."""
        if view_id == self.current_view:
            return
        self._view_btns[view_id].setChecked(True)
        self._on_view_changed(self._view_btns[view_id])

    def _on_view_changed(self, btn):
        new_view = self._view_group.id(btn)
        if new_view == self.current_view:
            return
        self._save_lut()
        self.current_view = new_view
        # Update button visual state
        for b in self._view_btns:
            b.setProperty("active", b.isChecked())
            b.style().unpolish(b)
            b.style().polish(b)
        self._refresh(auto_range=True)

    def _schedule_update(self):
        self.lbl_opacity.setText(f"{self.slider_opacity.value()}%")
        self._uncheck_presets()
        self._param_timer.start()

    def _uncheck_presets(self):
        """Uncheck all preset buttons when user manually changes params."""
        for btn in self._preset_btns.values():
            btn.setChecked(False)
            btn.setProperty("active", False)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _apply_preset(self, name):
        p = PRESETS[name]
        # Block signals to avoid multiple refreshes
        for w in [self.spin_sigma, self.spin_window, self.spin_factor,
                  self.spin_minobj, self.spin_open]:
            w.blockSignals(True)

        self.spin_sigma.setValue(p['gauss_sigma'])
        self.spin_window.setValue(p['local_window'])
        self.spin_factor.setValue(p['local_factor'])
        self.spin_minobj.setValue(p['min_obj_size'])
        self.spin_open.setValue(p['opening_iter'])

        for w in [self.spin_sigma, self.spin_window, self.spin_factor,
                  self.spin_minobj, self.spin_open]:
            w.blockSignals(False)

        # Update preset button visuals
        for n, btn in self._preset_btns.items():
            is_active = (n == name)
            btn.setChecked(is_active)
            btn.setProperty("active", is_active)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        # Refresh if viewing mask/overlay
        if self.current_view in (VIEW_MASK, VIEW_OVERLAY):
            self._save_lut()
            self._refresh(auto_range=False)

    def _on_param_debounced(self):
        if self.current_view in (VIEW_MASK, VIEW_OVERLAY):
            self._save_lut()
            self._refresh(auto_range=False)

    def _get_abs_floor(self):
        """Compute absolute noise floor from manual ROI, or None."""
        if not self.radio_bg_manual.isChecked():
            return None
        actin = self._cached_actin
        pos = self.roi.pos()
        size = self.roi.size()
        x = max(0, min(int(pos.x()), actin.shape[1] - 1))
        y = max(0, min(int(pos.y()), actin.shape[0] - 1))
        w = max(1, min(int(size.x()), actin.shape[1] - x))
        h = max(1, min(int(size.y()), actin.shape[0] - y))
        roi_pixels = actin[y:y+h, x:x+w]
        return float(np.nanmedian(roi_pixels) + 3 * np.nanstd(roi_pixels))

    def _refresh(self, auto_range=False):
        if self.current_pair_idx < 0:
            return
        self._load_pair(self.current_pair_idx)

        try:
            p = self._get_mask_params()

            if self.current_view == VIEW_ACTIN:
                self.imv.setImage(
                    self._cached_actin, autoRange=auto_range,
                    autoLevels=auto_range, autoHistogramRange=auto_range)
                self.lbl_fg.setText("Foreground: \u2014")

            elif self.current_view == VIEW_PMLC:
                self.imv.setImage(
                    self._cached_pmlc, autoRange=auto_range,
                    autoLevels=auto_range, autoHistogramRange=auto_range)
                self.lbl_fg.setText("Foreground: \u2014")

            elif self.current_view == VIEW_MASK:
                abs_floor = self._get_abs_floor()
                mask, info = compute_actin_mask(
                    self._cached_actin,
                    abs_min_intensity=abs_floor, **p)
                self.imv.setImage(
                    mask.astype(float), autoRange=auto_range,
                    autoLevels=auto_range, autoHistogramRange=auto_range)
                self.lbl_fg.setText(
                    f"Foreground: {info['fg_percent']:.1f}%")

            elif self.current_view == VIEW_OVERLAY:
                abs_floor = self._get_abs_floor()
                mask, info = compute_actin_mask(
                    self._cached_actin,
                    abs_min_intensity=abs_floor, **p)
                a = self._cached_actin
                lo, hi = np.percentile(a, 1), np.percentile(a, 99.5)
                norm = np.clip((a - lo) / (hi - lo + 1e-10), 0, 1)
                alpha = self.slider_opacity.value() / 100.0
                rgb = np.stack([norm, norm, norm], axis=-1)
                green = np.array([0.0, 1.0, 0.3])
                rgb[mask] = rgb[mask] * (1 - alpha) + green * alpha
                rgb = (np.clip(rgb, 0, 1) * 255).astype(np.uint8)
                self.imv.setImage(
                    rgb, autoRange=auto_range,
                    autoLevels=auto_range, autoHistogramRange=auto_range)
                self.lbl_fg.setText(
                    f"Foreground: {info['fg_percent']:.1f}%")

            if not auto_range:
                self._restore_lut()

        except Exception as e:
            self.lbl_status.setText(f"Error: {e}")

    # ── Batch ──

    def _run_batch(self):
        if not self.file_pairs:
            QMessageBox.warning(self, "No files",
                                "Please scan for files first.")
            return

        bg_mode = 'auto' if self.radio_bg_auto.isChecked() else 'manual'
        p = self._get_mask_params()

        # Pre-compute fixed BG values from current reference image
        fixed_pmlc_bg = None
        fixed_actin_floor = None

        if bg_mode == 'manual':
            if self.current_pair_idx < 0 or self._cached_pmlc is None:
                QMessageBox.warning(
                    self, "No reference image",
                    "Please select an image and draw the ROI first.")
                return

            pos = self.roi.pos()
            size = self.roi.size()
            x = max(0, min(int(pos.x()), self._cached_pmlc.shape[1] - 1))
            y = max(0, min(int(pos.y()), self._cached_pmlc.shape[0] - 1))
            w = max(1, min(int(size.x()), self._cached_pmlc.shape[1] - x))
            h = max(1, min(int(size.y()), self._cached_pmlc.shape[0] - y))

            # pMLC BG from reference image ROI
            fixed_pmlc_bg = float(
                np.nanmean(self._cached_pmlc[y:y+h, x:x+w]))

            # Actin noise floor from reference image ROI
            actin_roi = self._cached_actin[y:y+h, x:x+w]
            fixed_actin_floor = float(
                np.nanmedian(actin_roi) + 3 * np.nanstd(actin_roi))

            ref_name = self.file_pairs[self.current_pair_idx]['prefix']
            self.lbl_status.setText(
                f"Using BG from '{ref_name}': "
                f"pMLC={fixed_pmlc_bg:.1f}, "
                f"Actin floor={fixed_actin_floor:.1f}")

        self.btn_run.setEnabled(False)
        self.progress_bar.setValue(0)

        self._thread = BatchProcessor(
            self.file_pairs, bg_mode, self.spin_bg_perc.value(),
            fixed_pmlc_bg, fixed_actin_floor, p
        )
        self._thread.progress_signal.connect(self._on_progress)
        self._thread.finished_signal.connect(self._on_batch_done)
        self._thread.error_signal.connect(self._on_batch_err)
        self._thread.start()

    def _on_progress(self, val, msg):
        self.progress_bar.setValue(val)
        self.lbl_status.setText(msg)

    def _on_batch_done(self, df):
        self.btn_run.setEnabled(True)
        out = os.path.join(self.lbl_dir.text(),
                           "pMLC_quantification_results.csv")
        try:
            df.to_csv(out, index=False)
            QMessageBox.information(
                self, "Success",
                f"Results saved to:\n{out}")
            self.lbl_status.setText(f"Saved: {out}")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Save failed: {e}")

    def _on_batch_err(self, msg):
        self.btn_run.setEnabled(True)
        self.lbl_status.setText("Error")
        QMessageBox.critical(self, "Error", msg)


# ═══════════════════════ ENTRY POINT ═══════════════════════

def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLE)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
