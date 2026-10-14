# Figure 2 panel i cell-covered area

Measure cell-covered area from labelled segmentation frames and export baseline/end-point measurements. The same implementation is reused for Figure 4 panel k, with experiment-specific group labels and site assignments.

Install the panel dependencies, then run from the repository root. The paths and acquisition settings below are an example; enter the actual input directory, groups, site assignments, frame interval and intervention frame for the experiment:

```powershell
python -m pip install -r Figure_2\Panel_I\requirements.txt
python -m Figure_2.Panel_I.cell_area --input-dir "C:\analysis_inputs\segmentation" --frame-interval-minutes 0.5 --intervention-frame 9 --group1-name VEcad --group2-name Ncad --group1-sites xy01 xy02 xy03
```

`--group1-sites` assigns the listed sites to the first group. Other discovered sites form the second group. `--exclude-sites` accepts sites to omit. `--output-dir` can override the default `Figure_2/Panel_I/results/` folder.

## Input and calculations

The script recursively reads TIFF files matching `...tNNxyNN_Simple Segmentation.tif`. Site identifiers are `xyNN`. Label **2** is treated as cell-free background; all other labels are counted as cell-covered area. Use segmentation labels with that convention rather than display masks. Avoid combining independent acquisitions with repeated site identifiers in one run.

Each frame's cell-covered percentage is `100 * count(mask != 2) / mask.size`. The baseline is the mean across frames before the intervention frame. The end point is the final available frame for each site. The script also exports changes from the baseline in percentage points. Thus its start measurement is a pre-intervention average, rather than a single immediately preceding image.

## Output

The results directory contains a full time-course CSV, a Prism-ready start/end table, and a comparison plot. The script does not perform significance tests. Input images and generated tables/plots are excluded from Git.

The per-image measurement function is unchanged from the supplied `cell_area_start_end_point.py`. Input locations, grouping and timing are now explicit command-line arguments, so the shared code does not assume that different experiments used the same group labels.
