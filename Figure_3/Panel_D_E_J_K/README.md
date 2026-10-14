# Figure 3 panels d, e, j and k migration coordination

These panels use the same motility-summary implementation maintained under [Figure 2 panels a and b](../../Figure_2/Panel_A_B/README.md). This directory provides a panel-specific launcher and dependency reference, avoiding a duplicate copy of the calculation code.

From the repository root, for example for a 5-minute acquisition with 1.62-micrometre pixels:

```powershell
python -m pip install -r Figure_3\Panel_D_E_J_K\requirements.txt
python -m Figure_3.Panel_D_E_J_K.run_motility --frame-interval-minutes 5 --um-per-pixel 1.62
```

Supply the actual acquisition settings for each experiment. Inputs are precomputed `tracedata` MATLAB arrays; see the linked README for channel definitions, the 25-frame summary range and field-area assumption.

The application exports per-well coordination, speed and density. Matching cell densities, selecting the points shown in the manuscript, group normalization and significance tests are not performed by this summary tool.
