# Figure 4 panel k cell-covered area

The supplied Figure 4 and Figure 2 cell-area scripts were identical. A single implementation is maintained under [Figure 2 panel i](../../Figure_2/Panel_I/README.md), with this launcher assigning the default output directory to `Figure_4/Panel_K/results/`.

From the repository root, install this panel's dependencies and run with the actual control/VASP-knockout site assignments and timing. The settings below illustrate the command syntax:

```powershell
python -m pip install -r Figure_4\Panel_K\requirements.txt
python -m Figure_4.Panel_K.run_cell_area --input-dir "C:\analysis_inputs\segmentation" --frame-interval-minutes 0.5 --intervention-frame 9 --group1-name Control --group2-name VASP_KO --group1-sites xy01 xy02 xy03
```

See the shared README for filename rules, background label 2, pre-intervention baseline averaging and last-frame end-point selection. The launcher requires the actual group labels rather than retaining the VEcad/Ncad labels from the source copy. The calculation itself is shared without duplication.
