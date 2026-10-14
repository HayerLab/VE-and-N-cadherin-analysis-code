# Figure 2 panels a and b motility summaries

Summarize existing cell-tracking and coordination-analysis MATLAB files in a 96-well plate interface. Install the dependencies from this panel's `requirements.txt` in a Python environment with Tkinter.

From the repository root, the following is an example for an experiment acquired every 5 minutes at 1.62 micrometres per pixel:

```powershell
python -m pip install -r Figure_2\Panel_A_B\requirements.txt
python Figure_2\Panel_A_B\compute_motility.py --frame-interval-minutes 5 --um-per-pixel 1.62
```

Enter the actual acquisition interval and image calibration for the experiment. Both arguments are required. Analyze experiments with different intervals separately. The source script contained a fixed multiplier of `12 * 1.62`; it is now calculated as `(60 / frame_interval_minutes) * um_per_pixel`. A 5-minute interval with a 1.62-micrometre pixel reproduces that original multiplier. No universal acquisition interval is assumed.

## Input

Select a directory containing non-v7.3 `.mat` files named with a numerical row and column prefix, such as `2_3_example.mat`. Each file must contain a numerical `tracedata` array with shape `(tracks, frames, channels)`, at least 25 frames and at least 14 channels.

The script uses frames 1 through 25, inclusive. Channel 1 is used to identify tracks present at the first and last frames. MATLAB channels 10 through 14 contain velocity, front coordination, lateral coordination, back coordination and overall coordination, respectively. Tracks present at both endpoints are used for the mean measurements. NaN values are omitted. Cell density is the first-frame cell count divided by the source script's field area of 11 square millimetres; verify this area for the input acquisition.

This script summarizes precomputed tracks. Nuclear segmentation, tracking, and generation of the coordination channels are not included in this folder.

## Output

Choose **Export CSV** in the application. The selected file records each well's measurements, source filename, frame interval, pixel size, frame range, and field area. Velocity is in micrometres per hour, density is cells per square millimetre, and coordination is dimensionless. The application does not normalize conditions to WT or perform group significance tests.

The Python summary implementation was supplied alongside a MATLAB summary script. Only one summary implementation is maintained here. The dependency versions describe the validation environment rather than proving the historical environment of each experiment.
