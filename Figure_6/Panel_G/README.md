# Figure 6 panel g pMLC intensity quantification

This launcher makes the shared pMLC/actin quantification application available for the cadherin-perturbation comparison. Its implementation and input conventions are documented under [Figure 4 panel f](../../Figure_4/Panel_F/README.md).

From the repository root:

```powershell
python -m pip install -r Figure_6\Panel_G\requirements.txt
python -m Figure_6.Panel_G.run_pmlc
```

Select the image pairs for the relevant WT, VE-cadherin-knockout and N-cadherin-knockout experiments. Use the original acquisition-specific mask and background settings. Results are saved as `pMLC_quantification_results.csv` in the selected input folder. Group assembly and statistical comparisons are performed separately.
