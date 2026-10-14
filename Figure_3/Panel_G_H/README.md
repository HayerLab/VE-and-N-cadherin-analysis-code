# Figure 3 panels g and h FDAP analysis

This directory reuses the author-confirmed FDAP application maintained under [Figure 2 panels f and g](../../Figure_2/Panel_F_G/README.md).

From the repository root:

```powershell
python -m pip install -r Figure_3\Panel_G_H\requirements.txt
python -m Figure_3.Panel_G_H.run_fdap
```

Select the relevant cadherin/domain-swap files after the external whole-field bleaching correction, and use the experimental signal/background ROIs and analysis range. The launcher uses the shared application without duplicating its calculation code. The application performs ROI background subtraction and normalization on these already corrected inputs; it does not repeat the bleaching correction.

The application exports normalized traces, per-ROI trapezoidal AUC from 0 to 810 s, and exponential fits in separate CSV tables. Select the first post-photoconversion analysis frame as time zero and provide a frame interval in seconds if the source lacks valid acquisition times. Incomplete windows produce a missing AUC with an explicit status. See the linked README for preprocessing, normalization, exclusions and time units.
