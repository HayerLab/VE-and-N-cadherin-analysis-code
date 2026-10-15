# Figure 3 panels d, e, j and k: migration coordination

These panels use the laboratory MATLAB tracking and coordination workflow maintained under [Figure 2 panels a and b](../../Figure_2/Panel_A_B/README.md), following Hayer et al., Nature Cell Biology (2016), DOI [10.1038/ncb3438](https://doi.org/10.1038/ncb3438).

Use `Timelapse4x.m` and `Parallelwell.m` for nuclear segmentation/tracking, followed by `CoordinationSpeed.m` and `Compute_mean_motility_parameters.m` for per-well speed, coordination and density. The implementation is shared with Figure 2; this directory records its panel assignment without duplicating the MATLAB functions.

Follow the linked README to add the MATLAB paths and set input/output paths, well selections, frame ranges, neighbourhood radius, acquisition interval, pixel calibration and field area for each domain-swap experiment.

Matching cell densities, selecting the points shown in the manuscript, group normalization and significance tests are subsequent analysis steps.
