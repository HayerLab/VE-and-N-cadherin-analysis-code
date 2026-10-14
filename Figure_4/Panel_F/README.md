# Figure 4 panel f pMLC intensity quantification

Graphical application for quantifying pMLC fluorescence within an actin-derived mask. The source file was stored with the representative Figure 4e images; the quantitative output corresponds to panel f.

From the repository root:

```powershell
python -m pip install -r Figure_4\Panel_F\requirements.txt
python Figure_4\Panel_F\pmlc_analysis.py
```

The application uses PyQt5 and pyqtgraph. Use a separate virtual environment from the PyQt6 FDAP application when installing the two GUI tools.

## Inputs and workflow

Select a directory containing matched, two-dimensional actin and pMLC TIFF images. The interface identifies the channels using filename substrings, initially `470 nm` for actin and `555 nm` for pMLC. Edit these identifiers to match the input filenames. Images are paired by the prefix before each identifier.

Review the actin mask and its settings. The mask uses Gaussian smoothing, a local-mean intensity threshold, an optional absolute intensity floor, binary opening and a minimum connected-component area. Presets are starting settings; use the settings applied to the actual analysis. Background can be estimated per image or fixed from a manually selected reference region.

Run batch processing after checking the masks and background. Each matched image pair contributes one result row. In automatic mode the batch processor estimates the pMLC background using the mean of raw pixels whose smoothed intensities are below the selected percentile.

## Outputs

`pMLC_quantification_results.csv` is saved in the selected input directory. It includes image identifiers, mask area, pMLC background, raw and background-corrected pMLC intensity, corrected total cellular fluorescence, actin intensity and the pMLC/actin ratio. The corrected mean is `mean(pMLC in actin mask) - background`; no significance test or WT normalization is applied.

The measured quantity is an image-level mean within the actin mask. Inputs, settings and biological replicate assignments must be matched to the experiment. The calculation functions are retained from the supplied `pMLC_analyze.py`; a callable entry point was added for reuse by Figure 6 panel g.
