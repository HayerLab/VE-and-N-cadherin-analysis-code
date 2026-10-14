# Figure 3 panel c junction morphology analysis

Python code for skeleton-based quantification of endothelial cell-cell junction morphology associated with Figure 3c of the manuscript **VE-cadherin and N-cadherin Orchestrate Distinct Endothelial Behaviors through Differential Molecular Partnerships**.

The script measures junction morphology from segmented images, converts pixel measurements to micrometres using a calibration entered for each group, and exports plots and numerical summaries. This repository contains analysis code and usage documentation; experimental images and measurement tables are outside its scope.

## Panel directory contents

```text
.
├── junction_morphology.py
├── requirements.txt
└── README.md
```

## Requirements

- Python 3.12. The current script was tested on Windows with Python 3.12.0.
- The Python packages listed in `requirements.txt`.
- Tkinter and a desktop display for the interactive file-selection dialogs. Tkinter is provided with standard Python installations on Windows; some Linux installations require an additional operating-system package such as `python3-tk`.

The versions in `requirements.txt` describe the environment used to check this repository. They do not establish the environment originally used for every manuscript analysis. Other operating systems have not been tested.

## Installation

Download or clone the repository, open a terminal in the repository root directory, and create a virtual environment. The commands below install this panel's dependencies and run its script.

On Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r Figure_3\Panel_C\requirements.txt
.\.venv\Scripts\python.exe Figure_3\Panel_C\junction_morphology.py
```

On macOS or Linux, with Python 3.12 and Tkinter installed:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r Figure_3/Panel_C/requirements.txt
.venv/bin/python Figure_3/Panel_C/junction_morphology.py
```

Configuration and results are saved beside the script in `Figure_3/Panel_C/`, independently of the terminal's current directory.

## Input images

Use two-dimensional segmented junction masks, preferably lossless 8-bit PNG or TIFF files, with **black junctions on a white background**. Each input image is one region of interest (ROI) and contributes one set of measurements. The script reads masks; segmentation is performed separately, for example in ilastik.

Images are read as grayscale and thresholded at `< 0.5` after intensity normalization. Use binary masks rather than unsegmented fluorescence images, 16-bit grayscale images, image stacks, or labelled multichannel segmentations.

## Running the analysis

1. Set the minimum connected-object area, in pixels. The dialog initially shows `10`; enter the value used for the analysis. Enter `0` to disable filtering. Components smaller than the selected area are removed using 8-connectivity.
2. Enter the number of groups, name each group, and select its input masks. On later runs, the script can reuse or edit the saved file lists.
3. Enter the calibration for each group in **micrometres per pixel** (`um/px`). Use the calibration for the actual input masks, including any resizing performed before analysis. For example, enter `0.08` when one pixel corresponds to 0.08 micrometres. This is the multiplier previously applied in Prism, not its reciprocal.
4. All images in a group must share the same pixel size. Separate images with different calibrations into different groups. Calibration is requested on each run and recorded in the exported tables.
5. The script processes the selected images and writes the outputs described below. Cancelling a calibration dialog exits before image analysis.

The file-selection configuration is saved as `Figure_3/Panel_C/analysis_config.json`. It contains local paths and is excluded from Git.

## Measurement definitions

| Quantity | Calculation | Output unit |
| --- | --- | --- |
| Total skeleton length | Number of foreground pixels after `skimage.morphology.skeletonize`, multiplied by the pixel size | micrometres |
| Mean skeleton component length | Total skeleton length divided by the number of 8-connected skeleton components | micrometres |
| Mean junction thickness | Twice the mean distance to background sampled along `skimage.morphology.medial_axis`, multiplied by the pixel size | micrometres |
| Junction area | Foreground pixel count multiplied by the square of the pixel size | square micrometres |
| Convex hull area | Pixel area of the convex hull of all foreground pixels in the ROI, multiplied by the square of the pixel size | square micrometres |
| Cluster solidity | Junction pixel area divided by convex hull pixel area | dimensionless |
| Skeleton component count | Number of 8-connected skeleton components | count |
| End-point count | Number of skeleton pixels with exactly one foreground neighbour in a 3-by-3 neighbourhood | count |
| Branch-point count | Number of skeleton pixels with more than two foreground neighbours in a 3-by-3 neighbourhood | count |

Skeleton length is a pixel-count estimate. Diagonal steps are not weighted, and no geodesic-distance calculation is performed. Mean thickness is sampled on the medial axis, which can differ from the skeleton used for length. Branch-point counts refer to pixels satisfying the neighbour criterion, rather than merged branch junctions.

Each ROI contributes one mean component length and one mean thickness. Group summaries describe the input ROIs; the script does not infer biological replicate assignments or perform significance tests. Standard deviations use NumPy's `ddof=0` convention.

## Outputs

```text
Figure_3/Panel_C/junction_analysis_results/
├── <group>/qualitative_plots/
│   └── <input_filename>_qualitative.png
└── quantitative_summary_plots/
    ├── summary_metrics_comparison.png
    ├── all_images_detailed_metrics.csv
    └── group_summary_metrics.csv
```

Qualitative plots show the filtered mask, convex hull, skeleton, and end/branch pixels. The quantitative plot shows group means and standard deviations.

The detailed CSV includes `group_name`, `file_name`, `um_per_pixel`, physical measurements with `_um` or `_um2` suffixes, solidity, and counts. The summary CSV includes the calibration and the mean, standard deviation, and number of valid ROIs for each plotted metric. Images that fail to load or contain no foreground after filtering are omitted from quantitative summaries.

The exported `_um` columns are already calibrated. Use them directly when importing the measurements into Prism. Re-running with the same group and image names writes to the same output paths.

## Verification

The calibrated script was checked in Python 3.12 with the pinned dependencies. Checks covered linear and area conversions, different calibrations across groups, CSV export, plot generation, and invalid or cancelled calibration input using temporary synthetic masks. Experimental results were not regenerated for these checks. The interactive windows were exercised with mocked inputs rather than a manual desktop session.

## Citation and availability

When using this code in research, cite the associated manuscript once its publication details are available. The manuscript's Code availability statement should link to the published repository or the archived release corresponding to the analysis.
