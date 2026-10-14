# Figure 2 panels f and g FDAP analysis

The `frap_turnover_analyzer` application provides a PyQt6 interface for FDAP analysis with fixed signal/background ROIs, normalized fluorescence traces, per-ROI 0–810 s area under the curve (AUC), time calibration and exponential-decay fitting.

From the repository root:

```powershell
python -m pip install -r Figure_2\Panel_F_G\requirements.txt
python -m Figure_2.Panel_F_G.run_fdap
```

The package contains `app.py` for the interface and `core.py` for image loading, ROI measurements, normalization and fitting. The dependency versions describe the validation environment; they do not establish the original experiment's environment.

## Workflow

**Input preprocessing:** the author confirmed that whole-field bleaching correction was performed before importing the images into this tool. Use the resulting corrected image stacks for manuscript FDAP analysis. The application does not perform or repeat this correction; it subsequently applies the ROI background subtraction and normalization described below. The external bleaching-correction software and settings are not specified in this code package.

1. Choose **Open Files**, select the already bleaching-corrected ND2 or TIFF files, and assign group labels.
2. Choose the analysis channel and the inclusive frame range. Set the first post-photoconversion analysis frame as the start: this frame defines **time zero** for AUC. Include at least the following 810 s.
3. Check the displayed time unit. ND2 files use valid acquisition times in seconds when available. For TIFF or missing ND2 timing, enter the actual **Frame interval (s)** for this file. A positive entry overrides file timing; **Use file timing** retains metadata or frame indices. Do not assume the same interval for different experiments.
4. Set the ROI size in pixels. Use **Shift+Click** to place signal ROIs and **Shift+Drag** to place a background ROI. ROIs remain fixed in this interface.
5. Run **Analyze Current** or **Analyze Batch** and inspect the traces.
6. Use **Export CSV** to select the output location. Project files save ROI assignments, excluded frames, analysis range and frame-interval overrides in the current batch-project format.

TIFF stacks are interpreted as `(T,Y,X)` or `(T,C,Y,X)`. Their time axis remains in frames until a frame interval is entered. AUC is not calculated from frame indices. Extra ND2 dimensions are reduced to their first position by the supplied loader.

## Calculations and outputs

From the imported, already bleaching-corrected images, the signal-ROI mean is background-subtracted using the background-ROI mean, then divided by the first nonexcluded, finite background-subtracted value within the selected analysis range. A zero normalization denominator produces missing normalized values. The exported `raw_signal` is the mean measured from the imported images; it is not a recovery of the original signal before external bleaching correction.

For each ROI separately, AUC is calculated from the **measured normalized trace**, using the trapezoidal rule from 0 to 810 s relative to the selected analysis-start frame. It is a signed area relative to zero, in seconds (normalized fluorescence × s), with no division by 810. Negative measurements are retained. Excluded and nonfinite measurements are omitted, and the remaining points are connected linearly across internal gaps. The 810 s boundary is interpolated when bracketed by valid samples. The trace must cover the full window; no extrapolation or shortened-window AUC is performed. Excluding the start point leaves the 0 s boundary uncovered and prevents calculation. AUC does not require a successful exponential fit.

**Export CSV** writes three tables, where `<name>` is the chosen file stem:

- `<name>.csv`: measured/normalized traces, acquisition time, `time_from_analysis_start_s`, time units, source/group/ROI identifiers and analysis settings. The `frame` column is zero-based; `analysis_start_frame` and `analysis_end_frame` are one-based GUI values.
- `<name>_auc_summary.csv`: one row per ROI, including `auc_0_810_s`, window boundaries, time origin, integration-point count and `auc_status`. `ok` means a complete AUC; `time_unit_not_seconds`, `invalid_time_axis` and `incomplete_0_810_s_coverage` identify missing results. Do not treat a missing AUC as zero.
- `<name>_fit_summary.csv`: successful exponential fits, using `amplitude * exp(-decay_rate * time) + plateau`, with amplitude, decay rate, plateau, half-life, R-squared and frames used. Rate and half-life units follow the exported `time_unit`; fitted metrics are distinct from AUC.

Image assets and their manifest are also exported from the imported, already bleaching-corrected image stacks.

The GUI preview shows pooled trace means and SEM. Manuscript-level replicate handling, group statistics and final plot formatting are separate from this application. Save project files, image assets and measurement exports outside the tracked code; they are excluded from Git.

## Numerical verification

```powershell
python -m unittest Figure_2.Panel_F_G.test_auc -v
```

Checks cover constant/linear traces with known areas, irregular sampling and boundary interpolation, signed areas, excluded/nonfinite samples, incomplete coverage, time-unit validation, and AUC calculation when an exponential fit cannot be performed. No experimental data are included in these tests.
