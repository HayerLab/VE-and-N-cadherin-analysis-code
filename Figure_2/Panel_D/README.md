# Figure 2 panel d junctional Jaccard index

Calculate the mean overlap between consecutive junction masks in a time-lapse stack. Install the panel dependencies in a Python environment with Tkinter, then run from the repository root:

```powershell
python -m pip install -r Figure_2\Panel_D\requirements.txt
python Figure_2\Panel_D\jaccard_analysis.py
```

Two file-selection dialogs request N-cadherin and VE-cadherin TIFF stacks. Each input must be a numerical `(time, height, width)` segmentation stack, with junction pixels labelled **1**. Use the original label masks rather than black/white display images. Each stack represents one junction or ROI and contributes one mean value.

For each adjacent pair, the Jaccard index is the junction-mask intersection divided by its union. The script averages these values over time. The supplied implementation assigns 1 to a pair with an empty union and returns NaN for a stack containing at most one frame. These conventions are retained.

The CSV is written to `Figure_2/Panel_D/results/jaccard_results.csv`, with individual stack values and group means and population standard deviations (`ddof=0`). It does not perform the manuscript's between-group significance test. Input paths are retained in the result table to distinguish stacks with identical filenames.

The measurement function is unchanged from the supplied `Batch_process.py`. The interactive workflow now runs only when launched explicitly, and outputs are saved in this panel's directory. Generated files and experimental inputs are excluded from Git.
