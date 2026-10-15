# Figure 2 panels a and b: collective migration analysis

Laboratory MATLAB code for nuclear segmentation, cell tracking, migration speed and local coordination analysis. The workflow follows Hayer et al., *Engulfed cadherin fingers are polarized junctional structures between collectively migrating endothelial cells*, Nature Cell Biology 18, 1311–1323 (2016), DOI [10.1038/ncb3438](https://doi.org/10.1038/ncb3438).

## Files and analysis sequence

```text
Panel_A_B/
├── Timelapse4x.m
├── Parallelwell.m
├── Motility_parameters/
│   ├── CoordinationSpeed.m
│   ├── Compute_mean_motility_parameters.m
│   ├── angdiff.m
│   └── vect.m
└── support_functions/           # Functions used by nuclear segmentation/tracking
```

1. `Timelapse4x.m` segments Hoechst-labelled nuclei, tracks cells, corrects image jitter and writes `tracedata`, `genealogy` and `jitters` to a `tracedata_<row>_<column>_<site>.mat` file.
2. `Parallelwell.m` runs `Timelapse4x` over the selected rows, columns and sites using `parfor`.
3. `Motility_parameters/CoordinationSpeed.m` reads the tracking files and calculates displacement, direction, velocity-vector alignment with neighbouring cells, persistence and neighbour count.
4. `Motility_parameters/Compute_mean_motility_parameters.m` summarizes speed, coordination, cell counts and density per well. Results remain as MATLAB workspace arrays for downstream plotting and statistical analysis.

The MATLAB sources and original calculation expressions are retained. The two motility scripts are encoded as UTF-8 so that their micrometre characters are readable consistently. Input images, masks and measurement files are not part of this repository.

## Requirements and MATLAB path

Required products: MATLAB, Image Processing Toolbox, Statistics and Machine Learning Toolbox, and Parallel Computing Toolbox for `Parallelwell.m`. The `angdiff.m` and `vect.m` helpers and the tracking support functions are included locally.

Open MATLAB in the repository root and add these directories:

```matlab
panelDir = fullfile(pwd, 'Figure_2', 'Panel_A_B');
addpath(panelDir, fullfile(panelDir, 'Motility_parameters'), ...
    fullfile(panelDir, 'support_functions'));
```

## Experiment settings

Edit the settings in the supplied scripts before running an experiment. They contain experiment-specific paths and well/frame selections rather than universal defaults.

| Script | Settings to check |
| --- | --- |
| `Timelapse4x.m` | `opts.projectpath`, `opts.imagepath`, `opts.experimentpath`, input/output prefixes, `SF`, `EF`, `name1`, file extension and segmentation settings |
| `Parallelwell.m` | Rows, columns, sites, or the manual well list |
| `CoordinationSpeed.m` | Tracking-input `root`, output `datadir`, row/column selection, site in filenames, `SF`, `EF`, `tstep` and neighbourhood radius `coff` |
| `Compute_mean_motility_parameters.m` | Coordination-input `datadir`, row/column/site selection, `SF`, `EF`, input filename, velocity conversion and field area |

For the ordinary input layout in `Timelapse4x.m`, images are named `<row>_<column>_<site>_HOECHST_<frame>.tiff`, under the configured image/experiment path. Keep trailing path separators where the scripts concatenate paths directly. Existing `tracedata` output files are skipped by the tracking function.

Use frame ranges available in the tracking files. The supplied tracking function specifies `EF=25`, whereas the coordination script specifies `EF=48`; set these for the actual experiment before running. The summary script specifies frames 1–25 and a filename ending in `1-25.mat`. Its input filename must match the output produced by `CoordinationSpeed.m` for the selected frame range.

Run the stages in order after editing their settings:

```matlab
Parallelwell
CoordinationSpeed
Compute_mean_motility_parameters
```

The motility scripts execute `clear`, so inspect or save their results before running another script that clears the workspace.

## Measurements and units

`CoordinationSpeed.m` adds the following channels to `tracedata`: 9, movement angle; 10, displacement magnitude over `tstep` frames; 11–13, front/lateral/back coordination; 14, coordination with all neighbours; 15, persistence components; and 16, neighbour count. Coordination is the mean cosine of the angular difference between a cell's displacement vector and those of its neighbours. The neighbourhood cutoff `coff` is in pixels; the supplied value is 64 pixels (approximately 100 micrometres at 1.62 micrometres/pixel).

The summary selects tracks present at both the first and last selected frames. It averages channels 10–14 over the selected tracks and frames, omitting NaNs. Cell count is measured at the first selected frame.

The supplied summary contains `velocity = velocity * 12 * 1.62`, corresponding to 5 min/frame, `tstep=1` and 1.62 micrometres/pixel. For another acquisition interval or displacement step, set the multiplier to `(60 / (frame_interval_minutes * tstep)) * micrometres_per_pixel`. The density expression uses an 11 mm² field area; verify it for the acquisition. These settings must be established separately for experiments acquired at different intervals.

The workspace arrays include `velocity`, `allcoor`, `frontcoor`, `lateralcoor`, `backcoor`, `numcell`, `numtracks` and `density`. Group normalization, matching cell densities, manuscript plotting and significance tests are subsequent analysis steps.
