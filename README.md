# Manuscript analysis code

Analysis code accompanying **VE-cadherin and N-cadherin Orchestrate Distinct Endothelial Behaviors through Differential Molecular Partnerships**.

Code is organized by manuscript figure and panel. Python analyses include an entry point, requirements and usage instructions. The laboratory MATLAB migration workflow includes its tracking and coordination functions with panel-level instructions; other externally published code has a panel-level source reference. When panels use the same implementation, a launcher or panel-level instructions reuse that implementation instead of maintaining duplicate calculations. Experimental inputs, measurement tables and generated figures are outside the scope of this code repository.

## Directory structure

```text
.
├── README.md
├── .gitignore
├── Figure_1/
│   └── Panel_E/                    # Cumulative intensity probability
├── Figure_2/
│   ├── Panel_A_B/                  # MATLAB nuclear tracking, speed and coordination
│   ├── Panel_D/                    # Jaccard index
│   ├── Panel_F_G/                  # FDAP application and calculation package
│   └── Panel_I/                    # Cell-covered area
├── Figure_3/
│   ├── Panel_C/                    # Junction morphology
│   ├── Panel_D_E_J_K/              # Shared MATLAB migration workflow
│   └── Panel_G_H/                  # Shared FDAP launcher
├── Figure_4/
│   ├── Panel_F/                    # pMLC/actin quantification
│   └── Panel_K/                    # Shared cell-area launcher
├── Figure_5/
│   └── Panel_B_C_D/                # Previously published cell-edge code reference
└── Figure_6/
    ├── Panel_E/                    # Junctional line-scan profiles
    └── Panel_G/                    # Shared pMLC launcher
```

## Analyses

| Figure | Panel | Analysis | Instructions |
| --- | --- | --- | --- |
| 1 | e | Histogram counts to cumulative probabilities | [Instructions](Figure_1/Panel_E/README.md) |
| 2 | a, b | MATLAB nuclear segmentation/tracking, speed, density and coordination | [Instructions](Figure_2/Panel_A_B/README.md) |
| 2 | d | Mean consecutive-frame Jaccard index per junction stack | [Instructions](Figure_2/Panel_D/README.md) |
| 2 | f, g | FDAP ROI measurements, normalized traces, 0–810 s AUC and exponential fitting | [Instructions](Figure_2/Panel_F_G/README.md) |
| 2 | i | Cell-covered area, baseline and end-point export | [Instructions](Figure_2/Panel_I/README.md) |
| 3 | c | Skeleton-based junction morphology, calibrated in micrometres | [Instructions](Figure_3/Panel_C/README.md) |
| 3 | d, e, j, k | Shared laboratory MATLAB tracking and coordination workflow | [Instructions](Figure_3/Panel_D_E_J_K/README.md) |
| 3 | g, h | Shared FDAP application with per-ROI 0–810 s AUC | [Instructions](Figure_3/Panel_G_H/README.md) |
| 4 | f | Background-corrected pMLC mean within an actin-derived mask | [Instructions](Figure_4/Panel_F/README.md) |
| 4 | k | Shared cell-area analysis with experiment-specific labels | [Instructions](Figure_4/Panel_K/README.md) |
| 5 | b–d; also S3 | Previously published MATLAB cell-edge dynamics code (external source) | [Source and instructions](Figure_5/Panel_B_C_D/README.md) |
| 6 | e | Paired, junction-centred fluorescence line scans | [Instructions](Figure_6/Panel_E/README.md) |
| 6 | g | Shared pMLC quantification application | [Instructions](Figure_6/Panel_G/README.md) |

## Installation and running

For Python analyses, use a virtual environment and install the `requirements.txt` for the panel of interest. The migration analyses in Figure 2a,b and Figure 3d,e,j,k use MATLAB and the toolboxes listed in their panel instructions. Requirements for shared launchers reference the original implementation's dependency list. The panel READMEs provide the exact launch commands. For example, Figure 3 panel c can be run as follows.

From the repository root in Windows PowerShell, using Python 3.12:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r Figure_3\Panel_C\requirements.txt
.\.venv\Scripts\python.exe Figure_3\Panel_C\junction_morphology.py
```

Use separate environments for the PyQt6 FDAP application and the PyQt5 pMLC application. The scripts were checked with Python 3.12 or 3.13 on Windows, as described by their dependency versions. Tkinter-based tools require a desktop display and a Python installation with Tkinter.

Launch commands using `python -m Figure_...` must run from the repository root. Each panel README describes its expected input formats, units, acquisition settings and output locations. Group labels, source paths and experimental calibration values must be provided for the actual experiment.

