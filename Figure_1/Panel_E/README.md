# Figure 1 panel e cumulative intensity probability

Convert fluorescence-intensity histogram counts to cumulative probabilities. The script uses the Python standard library and accepts input and output paths explicitly.

From the repository root:

```powershell
python Figure_1\Panel_E\cumulative_probability.py --input "C:\analysis_inputs\histogram.csv" --output "Figure_1\Panel_E\cumulative_probability.csv"
```

The input CSV must have an `Intensity` header and one count column per condition or profile. Rows must already be ordered by increasing intensity. Each count column is accumulated independently and divided by its column total. Empty entries are retained as empty output entries; a zero-total column produces empty probabilities.

The output preserves the input row order and column names. The script does not extract intensities from microscopy images, subtract background, segment junctions, or combine biological replicates; those steps precede this histogram conversion. Input tables and generated CSVs are supplied separately and excluded from Git.

The numerical conversion is unchanged from the supplied `Fig1E_calculate_cumulative_probability.py`. Only the default file locations were moved beside the panel script.
