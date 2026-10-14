import argparse
import csv
import math
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from tkinter import BOTH, END, LEFT, RIGHT, TOP, X, filedialog, messagebox, StringVar, Tk
from tkinter import ttk

import numpy as np
from scipy.io import loadmat


START_FRAME = 1
END_FRAME = 25
DENSITY_AREA_MM2 = 11

METRICS = (
    "numcell",
    "numtracks",
    "frontcoor",
    "lateralcoor",
    "backcoor",
    "allcoor",
    "velocity",
    "density",
)

PLATE_ROWS = "ABCDEFGH"
PLATE_COLS = tuple(range(1, 13))
WELL_FILE_RE = re.compile(r"^(?P<row>\d+)_(?P<col>\d+)_.*\.mat$", re.IGNORECASE)


@dataclass
class WellResult:
    source_file: Path
    row: int
    col: int
    well: str
    values: dict[str, float]


def plate_well_name(row: int, col: int) -> str:
    if 1 <= row <= len(PLATE_ROWS):
        row_name = PLATE_ROWS[row - 1]
    else:
        row_name = f"R{row}"
    return f"{row_name}{col}"


def parse_well_from_file(path: Path) -> tuple[int, int] | None:
    match = WELL_FILE_RE.match(path.name)
    if not match:
        return None
    return int(match.group("row")), int(match.group("col"))


def matlab_nanmean(values: np.ndarray) -> float:
    if values.size == 0 or np.all(np.isnan(values)):
        return math.nan
    return float(np.nanmean(values))


def load_tracedata(path: Path) -> np.ndarray:
    try:
        mat = loadmat(path, squeeze_me=False, struct_as_record=False)
    except NotImplementedError as exc:
        raise RuntimeError(
            "Unsupported MATLAB v7.3/HDF5 .mat file. Install h5py support or save as a non-v7.3 .mat file."
        ) from exc

    if "tracedata" not in mat:
        raise RuntimeError("Missing variable 'tracedata'.")

    tracedata = np.asarray(mat["tracedata"], dtype=float)
    if tracedata.ndim != 3:
        raise RuntimeError(f"'tracedata' must be 3D, got shape {tracedata.shape}.")
    if tracedata.shape[1] < END_FRAME:
        raise RuntimeError(f"'tracedata' has {tracedata.shape[1]} frames, needs at least {END_FRAME}.")
    if tracedata.shape[2] < 14:
        raise RuntimeError(f"'tracedata' has {tracedata.shape[2]} channels, needs at least 14.")
    return tracedata


def analyze_tracedata(tracedata: np.ndarray, frame_interval_minutes: float, um_per_pixel: float) -> dict[str, float]:
    if not math.isfinite(frame_interval_minutes) or frame_interval_minutes <= 0:
        raise ValueError("Frame interval must be a finite positive number of minutes.")
    if not math.isfinite(um_per_pixel) or um_per_pixel <= 0:
        raise ValueError("Pixel size must be a finite positive number in um/px.")
    sf = START_FRAME - 1
    ef = END_FRAME - 1
    frame_slice = slice(sf, END_FRAME)

    numcell_mask = ~np.isnan(tracedata[:, sf, 0])
    all_frame_mask = numcell_mask & ~np.isnan(tracedata[:, ef, 0])
    all_frame_tracks = tracedata[all_frame_mask, frame_slice, :]

    velocity = matlab_nanmean(all_frame_tracks[:, :, 9].ravel()) * (60 / frame_interval_minutes) * um_per_pixel
    numcell = int(np.count_nonzero(numcell_mask))

    return {
        "numcell": float(numcell),
        "numtracks": float(np.count_nonzero(all_frame_mask)),
        "frontcoor": matlab_nanmean(all_frame_tracks[:, :, 10].ravel()),
        "lateralcoor": matlab_nanmean(all_frame_tracks[:, :, 11].ravel()),
        "backcoor": matlab_nanmean(all_frame_tracks[:, :, 12].ravel()),
        "allcoor": matlab_nanmean(all_frame_tracks[:, :, 13].ravel()),
        "velocity": velocity,
        "density": numcell / DENSITY_AREA_MM2,
    }


def analyze_folder(folder: Path, frame_interval_minutes: float, um_per_pixel: float) -> tuple[dict[tuple[int, int], WellResult], list[str]]:
    results: dict[tuple[int, int], WellResult] = {}
    errors: list[str] = []

    for path in sorted(folder.glob("*.mat")):
        well_position = parse_well_from_file(path)
        if well_position is None:
            continue

        row, col = well_position
        try:
            tracedata = load_tracedata(path)
            values = analyze_tracedata(tracedata, frame_interval_minutes, um_per_pixel)
        except Exception as exc:
            errors.append(f"{path.name}: {exc}")
            continue

        key = (row, col)
        if key in results:
            errors.append(f"{path.name}: duplicate well {plate_well_name(row, col)}; previous file kept.")
            continue

        results[key] = WellResult(
            source_file=path,
            row=row,
            col=col,
            well=plate_well_name(row, col),
            values=values,
        )

    if not results and not errors:
        errors.append("No matching .mat files found. Expected names beginning with row_col_, for example 2_3_...")

    return results, errors


def format_value(value: float, metric: str) -> str:
    if value is None or math.isnan(value):
        return ""
    if metric in {"numcell", "numtracks"}:
        return str(int(value))
    return f"{value:.3g}"


class MotilityApp:
    def __init__(self, root: Tk, frame_interval_minutes: float, um_per_pixel: float) -> None:
        self.root = root
        self.frame_interval_minutes = frame_interval_minutes
        self.um_per_pixel = um_per_pixel
        self.root.title(f"Motility Parameters - {frame_interval_minutes:g} min/frame, {um_per_pixel:g} um/px")
        self.root.geometry("1180x760")

        self.folder = StringVar(value="")
        self.metric = StringVar(value=METRICS[0])
        self.status = StringVar(value="Choose a folder containing coordination_analysis .mat files.")
        self.results: dict[tuple[int, int], WellResult] = {}
        self.errors: list[str] = []
        self.cells: dict[tuple[int, int], ttk.Label] = {}

        self._build_ui()
        self._refresh_plate()

    def _build_ui(self) -> None:
        toolbar = ttk.Frame(self.root, padding=10)
        toolbar.pack(side=TOP, fill=X)

        ttk.Button(toolbar, text="Choose Folder", command=self.choose_folder).pack(side=LEFT)
        ttk.Entry(toolbar, textvariable=self.folder, width=82).pack(side=LEFT, padx=8, fill=X, expand=True)
        ttk.Button(toolbar, text="Analyze", command=self.run_analysis).pack(side=LEFT, padx=(0, 8))
        ttk.Label(toolbar, text="Metric").pack(side=LEFT)
        metric_box = ttk.Combobox(toolbar, textvariable=self.metric, values=METRICS, state="readonly", width=14)
        metric_box.pack(side=LEFT, padx=(6, 0))
        metric_box.bind("<<ComboboxSelected>>", lambda _event: self._refresh_plate())

        main = ttk.PanedWindow(self.root, orient="horizontal")
        main.pack(fill=BOTH, expand=True, padx=10, pady=(0, 10))

        plate_frame = ttk.Frame(main, padding=8)
        main.add(plate_frame, weight=4)

        detail_frame = ttk.Frame(main, padding=8)
        main.add(detail_frame, weight=1)

        self._build_plate(plate_frame)
        self._build_detail_panel(detail_frame)

        bottom = ttk.Frame(self.root, padding=(10, 0, 10, 10))
        bottom.pack(side=TOP, fill=X)
        ttk.Button(bottom, text="Export CSV", command=self.export_csv).pack(side=RIGHT)
        ttk.Label(bottom, textvariable=self.status).pack(side=LEFT, fill=X, expand=True)

    def _build_plate(self, parent: ttk.Frame) -> None:
        ttk.Label(parent, text="").grid(row=0, column=0, sticky="nsew", padx=1, pady=1)
        for col in PLATE_COLS:
            ttk.Label(parent, text=str(col), anchor="center", width=10).grid(
                row=0, column=col, sticky="nsew", padx=1, pady=1
            )

        for row_index, row_name in enumerate(PLATE_ROWS, start=1):
            ttk.Label(parent, text=row_name, anchor="center", width=4).grid(
                row=row_index, column=0, sticky="nsew", padx=1, pady=1
            )
            for col in PLATE_COLS:
                label = ttk.Label(
                    parent,
                    text="",
                    anchor="center",
                    relief="solid",
                    borderwidth=1,
                    width=10,
                    padding=(3, 12),
                )
                label.grid(row=row_index, column=col, sticky="nsew", padx=1, pady=1)
                label.bind("<Button-1>", lambda _event, r=row_index, c=col: self.show_well_detail(r, c))
                self.cells[(row_index, col)] = label

        for col in range(13):
            parent.columnconfigure(col, weight=1)
        for row in range(9):
            parent.rowconfigure(row, weight=1)

    def _build_detail_panel(self, parent: ttk.Frame) -> None:
        ttk.Label(parent, text="Selected Well").pack(anchor="w")
        self.detail_title = ttk.Label(parent, text="None", font=("", 14, "bold"))
        self.detail_title.pack(anchor="w", pady=(2, 10))

        self.detail_table = ttk.Treeview(parent, columns=("metric", "value"), show="headings", height=10)
        self.detail_table.heading("metric", text="Metric")
        self.detail_table.heading("value", text="Value")
        self.detail_table.column("metric", width=110, anchor="w")
        self.detail_table.column("value", width=120, anchor="e")
        self.detail_table.pack(fill=BOTH, expand=False)

        ttk.Label(parent, text="Messages").pack(anchor="w", pady=(18, 4))
        self.message_box = ttk.Treeview(parent, columns=("message",), show="headings", height=12)
        self.message_box.heading("message", text="File / Error")
        self.message_box.column("message", width=320, anchor="w")
        self.message_box.pack(fill=BOTH, expand=True)

    def choose_folder(self) -> None:
        selected = filedialog.askdirectory(title="Choose data folder")
        if selected:
            self.folder.set(selected)
            self.run_analysis()

    def run_analysis(self) -> None:
        folder_text = self.folder.get().strip()
        if not folder_text:
            messagebox.showinfo("Choose Folder", "Please choose a folder first.")
            return

        folder = Path(folder_text)
        if not folder.is_dir():
            messagebox.showerror("Invalid Folder", f"Folder does not exist:\n{folder}")
            return

        self.results, self.errors = analyze_folder(folder, self.frame_interval_minutes, self.um_per_pixel)
        self._refresh_plate()
        self._refresh_messages()

        self.status.set(f"Analyzed {len(self.results)} wells from {folder}. Errors/warnings: {len(self.errors)}")

    def _refresh_plate(self) -> None:
        selected_metric = self.metric.get()
        for key, label in self.cells.items():
            result = self.results.get(key)
            if result is None:
                label.configure(text="", style="Empty.TLabel")
                continue

            value = result.values.get(selected_metric, math.nan)
            label.configure(text=format_value(value, selected_metric))

    def _refresh_messages(self) -> None:
        for item in self.message_box.get_children():
            self.message_box.delete(item)
        for message in self.errors:
            self.message_box.insert("", END, values=(message,))

    def show_well_detail(self, row: int, col: int) -> None:
        for item in self.detail_table.get_children():
            self.detail_table.delete(item)

        result = self.results.get((row, col))
        if result is None:
            self.detail_title.configure(text=f"{plate_well_name(row, col)} - no data")
            return

        self.detail_title.configure(text=f"{result.well}  ({result.source_file.name})")
        for metric in METRICS:
            self.detail_table.insert("", END, values=(metric, format_value(result.values[metric], metric)))

    def export_csv(self) -> None:
        if not self.results:
            messagebox.showinfo("Export CSV", "No analyzed data to export.")
            return

        output_path = filedialog.asksaveasfilename(
            title="Export analyzed data",
            defaultextension=".csv",
            filetypes=(("CSV files", "*.csv"), ("All files", "*.*")),
        )
        if not output_path:
            return

        with Path(output_path).open("w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.writer(handle)
            writer.writerow(("well", "row", "col", "source_file", "frame_interval_minutes", "um_per_pixel", "start_frame", "end_frame", "density_area_mm2", *METRICS))
            for key in sorted(self.results):
                result = self.results[key]
                writer.writerow(
                    (
                        result.well,
                        result.row,
                        result.col,
                        result.source_file.name,
                        self.frame_interval_minutes,
                        self.um_per_pixel,
                        START_FRAME,
                        END_FRAME,
                        DENSITY_AREA_MM2,
                        *(result.values[metric] for metric in METRICS),
                    )
                )

        self.status.set(f"Exported {len(self.results)} wells to {output_path}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Summarize existing coordination-analysis MAT files.")
    parser.add_argument("--frame-interval-minutes", type=float, required=True)
    parser.add_argument("--um-per-pixel", type=float, required=True)
    args = parser.parse_args()
    if not math.isfinite(args.frame_interval_minutes) or args.frame_interval_minutes <= 0:
        parser.error("--frame-interval-minutes must be a finite positive number.")
    if not math.isfinite(args.um_per_pixel) or args.um_per_pixel <= 0:
        parser.error("--um-per-pixel must be a finite positive number.")
    root = Tk()
    MotilityApp(root, args.frame_interval_minutes, args.um_per_pixel)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
