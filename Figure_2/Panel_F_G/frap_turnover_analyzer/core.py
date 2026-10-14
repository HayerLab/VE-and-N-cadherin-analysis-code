from __future__ import annotations

from dataclasses import asdict, dataclass, is_dataclass
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy.optimize import curve_fit
from scipy.signal import correlate2d


@dataclass
class RectROI:
    x: int
    y: int
    w: int
    h: int

    def normalized(self, width: int, height: int) -> "RectROI":
        x0 = max(0, min(width - 1, int(self.x)))
        y0 = max(0, min(height - 1, int(self.y)))
        x1 = max(0, min(width, int(self.x + self.w)))
        y1 = max(0, min(height, int(self.y + self.h)))
        if x1 < x0:
            x0, x1 = x1, x0
        if y1 < y0:
            y0, y1 = y1, y0
        return RectROI(x0, y0, max(1, x1 - x0), max(1, y1 - y0))

    def slice(self, width: int, height: int) -> tuple[slice, slice]:
        roi = self.normalized(width, height)
        return slice(roi.y, roi.y + roi.h), slice(roi.x, roi.x + roi.w)

    def center(self) -> tuple[float, float]:
        return self.x + self.w / 2.0, self.y + self.h / 2.0

    @classmethod
    def from_center(cls, cx: float, cy: float, width: int, height: int) -> "RectROI":
        return cls(int(round(cx - width / 2)), int(round(cy - height / 2)), int(width), int(height))

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RectROI":
        return cls(int(data["x"]), int(data["y"]), int(data["w"]), int(data["h"]))


@dataclass
class FitResult:
    amplitude: float
    decay_rate: float
    plateau: float
    half_life: float
    r_squared: float
    frames_used: int

    def to_dict(self) -> dict[str, float | int]:
        return asdict(self)


def exponential_plateau(t: np.ndarray, amplitude: float, decay_rate: float, plateau: float) -> np.ndarray:
    return amplitude * np.exp(-decay_rate * t) + plateau


def load_image_stack(path: str | Path) -> tuple[np.ndarray, dict[str, Any]]:
    """Load microscopy data and return an array with shape T,C,Y,X."""
    path = Path(path)
    suffix = path.suffix.lower()
    meta: dict[str, Any] = {"path": str(path), "source": suffix, "time_unit": "frame"}

    if suffix == ".nd2":
        try:
            import nd2  # type: ignore
        except ImportError as exc:
            raise RuntimeError(
                "ND2 support needs the optional 'nd2' package. Install it with: python -m pip install nd2"
            ) from exc

        with nd2.ND2File(path) as nd_file:
            arr = nd_file.asarray()
            sizes = dict(nd_file.sizes)
            meta["sizes"] = sizes
            meta["channels"] = channel_names(nd_file)
            events = nd_file.events()
            times = extract_time_axis(events, sizes.get("T", 1))
            if times is not None:
                meta["time_axis"] = times
                meta["time_unit"] = "s"
            if events:
                meta["events_preview"] = repr(events[:3])
            try:
                frame_metadata = nd_file.frame_metadata(0)
                loops = getattr(frame_metadata, "channels", None)
                meta["frame_metadata_preview"] = repr(loops)[:500]
            except Exception:
                pass
        stack = normalize_axes(arr, sizes)
        if "time_axis" not in meta:
            meta["time_axis"] = list(range(stack.shape[0]))
        return stack, meta

    if suffix in {".tif", ".tiff"}:
        import tifffile

        arr = tifffile.imread(path)
        meta["sizes"] = {"unknown": list(arr.shape)}
        stack = normalize_fallback(arr)
        meta["time_axis"] = [float(i) for i in range(stack.shape[0])]
        return stack, meta

    raise RuntimeError(f"Unsupported file type: {suffix}. Use ND2 or TIFF.")


def channel_names(nd_file: Any) -> list[str]:
    names = []
    for idx, channel in enumerate(nd_file.metadata.channels or []):
        channel_meta = getattr(channel, "channel", None)
        name = getattr(channel_meta, "name", None)
        names.append(str(name) if name else f"C{idx + 1}")
    return names


def extract_time_axis(events: list[dict[str, Any]], frame_count: int) -> list[float] | None:
    times = []
    for event in events[:frame_count]:
        value = event.get("Time [s]") if isinstance(event, dict) else None
        if value is None:
            break
        try:
            times.append(float(value))
        except (TypeError, ValueError):
            return None
    if len(times) == frame_count and times and np.all(np.isfinite(times)) and np.all(np.diff(times) > 0):
        start = times[0]
        return [float(t - start) for t in times]
    return None


def normalize_axes(arr: np.ndarray, sizes: dict[str, int]) -> np.ndarray:
    axes = list(sizes.keys())
    axis_map = {axis.upper()[0]: idx for idx, axis in enumerate(axes)}

    if arr.ndim < 2:
        raise ValueError("Image data must have at least Y and X dimensions.")

    y_axis = axis_map.get("Y", arr.ndim - 2)
    x_axis = axis_map.get("X", arr.ndim - 1)
    t_axis = axis_map.get("T")
    c_axis = axis_map.get("C")

    wanted = []
    for axis in (t_axis, c_axis, y_axis, x_axis):
        if axis is not None:
            wanted.append(axis)
    remaining = [i for i in range(arr.ndim) if i not in wanted]
    arr = np.moveaxis(arr, wanted + remaining, range(len(wanted) + len(remaining)))

    if t_axis is None:
        arr = arr[np.newaxis, ...]
    if c_axis is None:
        arr = arr[:, np.newaxis, ...]

    while arr.ndim > 4:
        arr = arr[..., 0]
    if arr.ndim != 4:
        return normalize_fallback(arr)
    return arr.astype(np.float32, copy=False)


def normalize_fallback(arr: np.ndarray) -> np.ndarray:
    arr = np.asarray(arr)
    if arr.ndim == 2:
        arr = arr[np.newaxis, np.newaxis, :, :]
    elif arr.ndim == 3:
        arr = arr[:, np.newaxis, :, :]
    elif arr.ndim == 4:
        arr = arr.astype(np.float32, copy=False)
    else:
        raise ValueError(f"Cannot infer T,C,Y,X axes for shape {arr.shape}.")
    return arr.astype(np.float32, copy=False)


def roi_mean(frame: np.ndarray, roi: RectROI | None) -> float:
    if roi is None:
        return float("nan")
    h, w = frame.shape
    ys, xs = roi.slice(w, h)
    return float(np.nanmean(frame[ys, xs]))


def quantify_decay(
    stack_tcxy: np.ndarray,
    channel: int,
    signal_rois: dict[int, RectROI],
    background_rois: dict[int, RectROI],
    time_axis: list[float] | np.ndarray | None = None,
    excluded_frames: set[int] | None = None,
) -> pd.DataFrame:
    """Background-subtract and normalize ROI signals from externally bleach-corrected images.

    Whole-field bleaching correction is an input preprocessing step; it is not
    applied here. ``raw_signal`` means the ROI mean in the imported image stack.
    """
    excluded_frames = excluded_frames or set()
    if time_axis is None:
        time_values = np.arange(stack_tcxy.shape[0], dtype=float)
    else:
        time_values = np.asarray(time_axis, dtype=float)
        if len(time_values) != stack_tcxy.shape[0]:
            raise ValueError("Time axis must contain one value per image frame.")
    rows = []
    n_t = stack_tcxy.shape[0]
    last_signal: RectROI | None = None
    for t in range(n_t):
        if t in signal_rois:
            last_signal = signal_rois[t]
        signal_roi = signal_rois.get(t, last_signal)
        background_roi = background_rois.get(t)
        frame = stack_tcxy[t, channel]
        signal = roi_mean(frame, signal_roi)
        background = roi_mean(frame, background_roi)
        corrected = signal - background
        valid_for_fit = bool(t not in excluded_frames and np.isfinite(corrected))
        rows.append(
            {
                "frame": t,
                "time": float(time_values[t]),
                "raw_signal": signal,
                "background": background,
                "corrected": corrected,
                "signal_roi_area": signal_roi.w * signal_roi.h if signal_roi else np.nan,
                "background_roi_area": background_roi.w * background_roi.h if background_roi else np.nan,
                "valid_for_fit": valid_for_fit,
                "excluded": t in excluded_frames,
            }
        )
    df = pd.DataFrame(rows)
    valid = df[~df["excluded"] & np.isfinite(df["corrected"])]
    if not valid.empty and valid.iloc[0]["corrected"] != 0:
        df["normalized"] = df["corrected"] / valid.iloc[0]["corrected"]
    else:
        df["normalized"] = np.nan
    return df


def quantify_track_decay(
    stack_tcxy: np.ndarray,
    channel: int,
    roi_id: str,
    signal_track: dict[int, RectROI],
    background_roi: RectROI | None,
    time_axis: list[float] | np.ndarray | None = None,
    excluded_frames: set[int] | None = None,
) -> pd.DataFrame:
    background_rois = {}
    if background_roi is not None:
        background_rois = {frame: background_roi for frame in range(stack_tcxy.shape[0])}
    df = quantify_decay(
        stack_tcxy,
        channel,
        signal_track,
        background_rois,
        time_axis,
        excluded_frames,
    )
    df.insert(0, "roi_id", roi_id)
    return df


def calculate_auc(df: pd.DataFrame, time_origin: float, time_unit: str) -> dict[str, Any]:
    """Integrate each measured normalized trace over 0–810 s, relative to the selected start.

    Excluded/nonfinite samples are omitted. Trapezoids bridge internal gaps;
    window boundaries are linearly interpolated only when bracketed by samples.
    No extrapolation, clipping of negative values, or exponential fit is used.
    """
    result = {
        "auc_0_810_s": float("nan"),
        "auc_start_s": 0.0,
        "auc_end_s": 810.0,
        "auc_time_origin_s": float(time_origin) if time_unit == "s" else float("nan"),
        "auc_points_used": 0,
        "auc_status": "time_unit_not_seconds",
    }
    if time_unit != "s":
        return result
    all_times = df["time"].to_numpy(dtype=float)
    if not np.isfinite(time_origin) or not np.all(np.isfinite(all_times)) or np.any(np.diff(all_times) <= 0):
        result["auc_status"] = "invalid_time_axis"
        return result
    valid = df[~df["excluded"] & np.isfinite(df["normalized"])]
    t = valid["time"].to_numpy(dtype=float) - time_origin
    y = valid["normalized"].to_numpy(dtype=float)
    if len(t) < 2 or t[0] > 0.0 or t[-1] < 810.0:
        result["auc_status"] = "incomplete_0_810_s_coverage"
        return result
    inside = (t > 0.0) & (t < 810.0)
    x = np.concatenate(([0.0], t[inside], [810.0]))
    values = np.concatenate(([np.interp(0.0, t, y)], y[inside], [np.interp(810.0, t, y)]))
    result.update(
        auc_0_810_s=float(np.trapezoid(values, x=x)),
        auc_points_used=len(x),
        auc_status="ok",
    )
    return result


def analyze_signal_tracks(
    stack_tcxy: np.ndarray,
    channel: int,
    signal_tracks: dict[str, dict[int, RectROI]],
    background_roi: RectROI | None,
    time_axis: list[float] | np.ndarray | None = None,
    excluded_frames: set[int] | None = None,
    tracking_scores: dict[str, dict[int, float]] | None = None,
    *,
    analysis_start_frame: int,
    time_unit: str,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, FitResult], pd.DataFrame]:
    if time_unit == "s" and time_axis is None:
        raise ValueError("A time axis in seconds is required; frame indices are not seconds.")
    if not 0 <= analysis_start_frame < stack_tcxy.shape[0]:
        raise ValueError("Analysis start frame is outside the image stack.")
    frame_tables = []
    fit_rows = []
    auc_rows = []
    fit_results = {}
    tracking_scores = tracking_scores or {}
    for roi_id, track in signal_tracks.items():
        df = quantify_track_decay(
            stack_tcxy,
            channel,
            roi_id,
            track,
            background_roi,
            time_axis,
            excluded_frames,
        )
        df["tracking_score"] = df["frame"].map(tracking_scores.get(roi_id, {}))
        time_origin = float(df.iloc[analysis_start_frame]["time"])
        df["time_unit"] = time_unit
        df["time_from_analysis_start_s"] = df["time"] - time_origin if time_unit == "s" else np.nan
        auc_rows.append({"roi_id": roi_id, **calculate_auc(df, time_origin, time_unit)})
        frame_tables.append(df)
        try:
            fit = fit_decay(df)
        except Exception:
            continue
        fit_results[roi_id] = fit
        row = {"roi_id": roi_id}
        row.update(fit.to_dict())
        fit_rows.append(row)
    time_series = pd.concat(frame_tables, ignore_index=True) if frame_tables else pd.DataFrame()
    fit_summary = pd.DataFrame(fit_rows)
    return time_series, fit_summary, fit_results, pd.DataFrame(auc_rows)


def fit_decay(df: pd.DataFrame) -> FitResult:
    valid = df[(~df["excluded"]) & np.isfinite(df["normalized"])]
    valid = valid[valid["normalized"] > 0]
    if len(valid) < 4:
        raise ValueError("At least 4 valid frames are required for fitting.")
    t = valid["time"].to_numpy(dtype=float)
    y = valid["normalized"].to_numpy(dtype=float)
    t = t - t[0]
    p0 = [max(0.01, float(y[0] - y[-1])), 0.02, max(0.0, float(y[-1]))]
    bounds = ([0.0, 0.0, -np.inf], [np.inf, np.inf, np.inf])
    params, _ = curve_fit(exponential_plateau, t, y, p0=p0, bounds=bounds, maxfev=10000)
    pred = exponential_plateau(t, *params)
    ss_res = float(np.sum((y - pred) ** 2))
    ss_tot = float(np.sum((y - np.mean(y)) ** 2))
    r_squared = 1.0 - ss_res / ss_tot if ss_tot else float("nan")
    k = float(params[1])
    half_life = float(np.log(2.0) / k) if k > 0 else float("inf")
    return FitResult(float(params[0]), k, float(params[2]), half_life, r_squared, len(valid))


def track_rois(
    stack_tcxy: np.ndarray,
    channel: int,
    start_frame: int,
    start_roi: RectROI,
    search_radius: int = 20,
) -> tuple[dict[int, RectROI], dict[int, float]]:
    n_t, _, height, width = stack_tcxy.shape
    rois: dict[int, RectROI] = {start_frame: start_roi.normalized(width, height)}
    scores: dict[int, float] = {start_frame: 1.0}
    prev_roi = rois[start_frame]
    prev_frame = stack_tcxy[start_frame, channel]
    ys, xs = prev_roi.slice(width, height)
    template = prev_frame[ys, xs]
    template = template - np.mean(template)
    template_norm = np.linalg.norm(template)

    for t in range(start_frame + 1, n_t):
        frame = stack_tcxy[t, channel]
        if template_norm == 0:
            rois[t] = prev_roi
            scores[t] = 0.0
            continue
        cx, cy = prev_roi.center()
        x0 = int(max(0, cx - prev_roi.w / 2 - search_radius))
        y0 = int(max(0, cy - prev_roi.h / 2 - search_radius))
        x1 = int(min(width, cx + prev_roi.w / 2 + search_radius))
        y1 = int(min(height, cy + prev_roi.h / 2 + search_radius))
        search = frame[y0:y1, x0:x1]
        if search.shape[0] < prev_roi.h or search.shape[1] < prev_roi.w:
            rois[t] = prev_roi
            scores[t] = 0.0
            continue
        search_z = search - np.mean(search)
        corr = correlate2d(search_z, template, mode="valid")
        best_y, best_x = np.unravel_index(np.argmax(corr), corr.shape)
        denom = template_norm * np.linalg.norm(search_z[best_y : best_y + prev_roi.h, best_x : best_x + prev_roi.w])
        if denom == 0:
            rois[t] = prev_roi
            scores[t] = 0.0
            continue
        score = float(corr[best_y, best_x] / denom)
        prev_roi = RectROI(x0 + int(best_x), y0 + int(best_y), prev_roi.w, prev_roi.h).normalized(width, height)
        rois[t] = prev_roi
        scores[t] = score
        prev_frame = frame
        ys, xs = prev_roi.slice(width, height)
        template = prev_frame[ys, xs] - np.mean(prev_frame[ys, xs])
        template_norm = np.linalg.norm(template)
    return rois, scores


def project_to_json(path: str | Path, payload: dict[str, Any]) -> None:
    Path(path).write_text(json.dumps(json_safe(payload), indent=2), encoding="utf-8")


def project_from_json(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def json_safe(value: Any) -> Any:
    if is_dataclass(value):
        return json_safe(asdict(value))
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(v) for v in value]
    if isinstance(value, set):
        return sorted(json_safe(v) for v in value)
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, np.ndarray):
        return value.tolist()
    return value
