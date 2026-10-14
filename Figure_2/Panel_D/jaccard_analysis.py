from pathlib import Path
import numpy as np
import tifffile
import pandas as pd
import tkinter as tk
from tkinter import filedialog


def compute_average_jaccard(stack, junction_label=1):
    """
    Compute the average Jaccard index between consecutive frames in the stack.

    Parameters:
    stack (ndarray): 3D array of shape (T, M, N) where T is the number of frames.
    junction_label (int): The label value for junction pixels.

    Returns:
    float: The average Jaccard index, or NaN if stack has one frame.
    """
    T = stack.shape[0]
    if T <= 1:
        print("Warning: Stack has only one frame, cannot compute dynamics.")
        return np.nan
    jaccards = []
    for t in range(T - 1):
        mask_t = (stack[t] == junction_label)
        mask_tp1 = (stack[t + 1] == junction_label)
        intersection = np.sum(mask_t & mask_tp1)
        union = np.sum(mask_t | mask_tp1)
        if union == 0:
            jaccard = 1
        else:
            jaccard = intersection / union
        jaccards.append(jaccard)
    return np.mean(jaccards)


OUTPUT_DIR = Path(__file__).resolve().parent / "results"


def main():
    # Create a root window for file dialog and hide it
    root = tk.Tk()
    root.withdraw()

    # Select N-cadherin files
    print("Select the TIFF stacks for N-cadherin (hold Ctrl to select multiple):")
    n_cad_files = filedialog.askopenfilenames(title="Select N-cadherin TIFF stacks")

    # Select VE-cadherin files
    print("Select the TIFF stacks for VE-cadherin (hold Ctrl to select multiple):")
    ve_cad_files = filedialog.askopenfilenames(title="Select VE-cadherin TIFF stacks")

    # Check if files were selected
    if not n_cad_files or not ve_cad_files:
        print("Error: Please select at least one TIFF file for each condition.")
    else:
        # Process N-cadherin files
        n_cad_results = {}
        print("\nN-cadherin Results:")
        for file in n_cad_files:
            stack = tifffile.imread(file)
            jaccard = compute_average_jaccard(stack, junction_label=1)
            filename = str(Path(file))
            n_cad_results[filename] = jaccard
            print(f"File {filename}: Average Jaccard index = {jaccard:.4f}")

        # Process VE-cadherin files
        ve_cad_results = {}
        print("\nVE-cadherin Results:")
        for file in ve_cad_files:
            stack = tifffile.imread(file)
            jaccard = compute_average_jaccard(stack, junction_label=1)
            filename = str(Path(file))
            ve_cad_results[filename] = jaccard
            print(f"File {filename}: Average Jaccard index = {jaccard:.4f}")

        # Compute summary statistics
        n_cad_jaccards = list(n_cad_results.values())
        ve_cad_jaccards = list(ve_cad_results.values())
        n_cad_mean = np.nanmean(n_cad_jaccards)
        n_cad_std = np.nanstd(n_cad_jaccards)
        ve_cad_mean = np.nanmean(ve_cad_jaccards)
        ve_cad_std = np.nanstd(ve_cad_jaccards)

        # Prepare data for CSV
        max_files = max(len(n_cad_files), len(ve_cad_files))
        data = {
            'N-cadherin File': [None] * (max_files + 2),
            'N-cadherin Jaccard': [None] * (max_files + 2),
            'VE-cadherin File': [None] * (max_files + 2),
            'VE-cadherin Jaccard': [None] * (max_files + 2)
        }

        # Populate individual file results
        for i, (n_file, n_jaccard) in enumerate(n_cad_results.items()):
            data['N-cadherin File'][i] = n_file
            data['N-cadherin Jaccard'][i] = n_jaccard
        for i, (v_file, v_jaccard) in enumerate(ve_cad_results.items()):
            data['VE-cadherin File'][i] = v_file
            data['VE-cadherin Jaccard'][i] = v_jaccard

        # Add summary statistics
        data['N-cadherin File'][max_files] = 'Mean'
        data['N-cadherin Jaccard'][max_files] = n_cad_mean
        data['VE-cadherin File'][max_files] = 'Mean'
        data['VE-cadherin Jaccard'][max_files] = ve_cad_mean
        data['N-cadherin File'][max_files + 1] = 'Std'
        data['N-cadherin Jaccard'][max_files + 1] = n_cad_std
        data['VE-cadherin File'][max_files + 1] = 'Std'
        data['VE-cadherin Jaccard'][max_files + 1] = ve_cad_std

        # Export to CSV
        df = pd.DataFrame(data)
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        output_path = OUTPUT_DIR / "jaccard_results.csv"
        df.to_csv(output_path, index=False)
        print(f"\nResults exported to {output_path}")

        # Display summary statistics
        print("\nSummary Statistics:")
        print(f"N-cadherin (n={len(n_cad_files)}): Mean Jaccard = {n_cad_mean:.4f}, Std = {n_cad_std:.4f}")
        print(f"VE-cadherin (n={len(ve_cad_files)}): Mean Jaccard = {ve_cad_mean:.4f}, Std = {ve_cad_std:.4f}")
        print("\nInterpretation: A lower Jaccard index indicates higher dynamics.")
        if n_cad_mean < ve_cad_mean:
            print("Result: N-cadherin shows higher dynamics than VE-cadherin.")
        elif n_cad_mean > ve_cad_mean:
            print("Result: VE-cadherin shows higher dynamics than N-cadherin.")
        else:
            print("Result: N-cadherin and VE-cadherin show similar dynamics.")
    root.destroy()


if __name__ == "__main__":
    main()
