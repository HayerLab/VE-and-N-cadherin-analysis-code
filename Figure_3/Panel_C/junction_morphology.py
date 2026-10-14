"""Interactive junction morphology analysis with per-group pixel calibration."""

import numpy as np
from skimage import io, measure, morphology, draw
from scipy import ndimage as ndi
from scipy.spatial import ConvexHull
import os
import json
from pathlib import Path
import matplotlib.pyplot as plt
import pandas as pd

# Tkinter for GUI dialogs
import tkinter as tk
from tkinter import filedialog, simpledialog, messagebox  # Added messagebox

# --- Configuration Constants ---
PANEL_DIR = Path(__file__).resolve().parent
CONFIG_FILE = PANEL_DIR / "analysis_config.json"
DEFAULT_OUTPUT_DIR = PANEL_DIR / "junction_analysis_results"


# --- Helper: Initialize and Hide Tkinter Root Window ---
def setup_tkinter_root():
    root = tk.Tk()
    root.withdraw()  # Hide the main tkinter window
    return root


def destroy_tkinter_root(root):
    if root:
        # Check if the window is still valid before destroying
        try:
            if root.winfo_exists():
                root.destroy()
        except tk.TclError:
            # Can happen if root is already destroyed or in a bad state
            pass


# --- Core Analysis Functions ---
def load_and_binarize_image(image_path):
    try:
        img = io.imread(image_path, as_gray=True)
    except FileNotFoundError:
        print(f"Error: Image file {image_path} not found (inside load_and_binarize).")
        return None
    except Exception as e:
        print(f"Error loading image {image_path}: {e}")
        return None

    if img.max() > 1.0:  # Typically 0-255 range
        img = img / 255.0

    threshold = 0.5  # Assuming darker regions are foreground (0 is black, 1 is white after normalization)
    binary_image = img < threshold

    if not np.any(binary_image):
        print(f"Warning: No foreground objects detected in {image_path} with threshold {threshold}.")
    return binary_image


# --- New: Size Filter Function ---
def apply_size_filter(binary_image, min_size_threshold):
    """
    Removes connected components smaller than min_size_threshold from the binary image.
    Uses 8-connectivity.
    """
    if not np.any(binary_image) or min_size_threshold <= 0:
        # If no objects or filtering is disabled, return original
        if min_size_threshold > 0 and np.any(binary_image):
            print(f"    Size filter: Threshold ({min_size_threshold}) invalid or image empty, skipping filter.")
        return binary_image

    # remove_small_objects removes objects smaller than min_size (i.e., area < min_size).
    # connectivity=2 implies 8-connectivity for 2D images.
    filtered_image = morphology.remove_small_objects(binary_image, min_size=min_size_threshold, connectivity=2)

    pixels_before = np.sum(binary_image)
    pixels_after = np.sum(filtered_image)

    if pixels_after < pixels_before:
        print(f"    Size filter: Removed {pixels_before - pixels_after} pixels from small objects.")
    elif pixels_after == pixels_before and min_size_threshold > 0:
        print(f"    Size filter: No objects were smaller than threshold {min_size_threshold}.")

    if not np.any(filtered_image) and np.any(binary_image):  # Only print if original image was not empty
        print(f"    Warning: All objects were removed by the size filter (min_size={min_size_threshold}).")

    return filtered_image


def calculate_cluster_solidity(binary_image):
    results = {
        "total_actual_area": 0,
        "overall_convex_hull_area": 0.0,
        "cluster_solidity": 0.0,
        "convex_hull_image_for_plotting": np.zeros_like(binary_image, dtype=bool)
    }
    if not np.any(binary_image):
        return results

    total_actual_area = np.sum(binary_image)
    foreground_coords = np.argwhere(binary_image)

    chull_image_plot = morphology.convex_hull_image(binary_image)
    overall_convex_hull_area = np.sum(chull_image_plot)

    if len(foreground_coords) >= 3:
        try:
            hull = ConvexHull(foreground_coords)
            # overall_convex_hull_area = hull.volume # Using morphology.convex_hull_image area for consistency
        except Exception as e:
            print(f"    Note: scipy.spatial.ConvexHull failed ({e}), using image-based convex hull area.")
            pass

    if overall_convex_hull_area == 0:
        cluster_solidity = 1.0 if total_actual_area > 0 else 0.0
    else:
        cluster_solidity = total_actual_area / overall_convex_hull_area

    results.update({
        "total_actual_area": int(total_actual_area),
        "overall_convex_hull_area": float(overall_convex_hull_area),
        "cluster_solidity": float(cluster_solidity),
        "convex_hull_image_for_plotting": chull_image_plot
    })
    return results


def analyze_skeleton_features(binary_image):
    default_results = {
        "total_skeleton_length": 0, "num_skeleton_components": 0,
        "avg_skeleton_component_length": 0.0, "num_end_points": 0,
        "num_branch_points": 0, "avg_skeleton_thickness": 0.0,
        "skeleton_image_for_plotting": np.zeros_like(binary_image, dtype=bool),
        "end_points_map_for_plotting": np.zeros_like(binary_image, dtype=bool),
        "branch_points_map_for_plotting": np.zeros_like(binary_image, dtype=bool)
    }
    if not np.any(binary_image):
        return default_results

    skeleton = morphology.skeletonize(binary_image)
    skel_medial, distance_on_skel = morphology.medial_axis(binary_image, return_distance=True)
    total_skeleton_length = np.sum(skeleton)

    if total_skeleton_length == 0:
        default_results["skeleton_image_for_plotting"] = skeleton
        return default_results

    labeled_skeleton, num_skeleton_components = measure.label(skeleton, connectivity=2, return_num=True)
    avg_skeleton_component_length = total_skeleton_length / num_skeleton_components if num_skeleton_components > 0 else 0.0

    kernel = np.array([[1, 1, 1], [1, 0, 1], [1, 1, 1]], dtype=np.uint8)
    neighbor_count_map = ndi.convolve(skeleton.astype(np.uint8), kernel, mode='constant', cval=0)

    end_points_map = (skeleton & (neighbor_count_map == 1))
    num_end_points = np.sum(end_points_map)

    branch_points_map = (skeleton & (neighbor_count_map > 2))
    num_branch_points = np.sum(branch_points_map)

    thickness_values_on_medial_axis = distance_on_skel[skel_medial]
    avg_skeleton_thickness = np.mean(thickness_values_on_medial_axis) * 2.0 if len(
        thickness_values_on_medial_axis) > 0 else 0.0

    return {
        "total_skeleton_length": int(total_skeleton_length),
        "num_skeleton_components": int(num_skeleton_components),
        "avg_skeleton_component_length": float(avg_skeleton_component_length),
        "num_end_points": int(num_end_points),
        "num_branch_points": int(num_branch_points),
        "avg_skeleton_thickness": float(avg_skeleton_thickness),
        "skeleton_image_for_plotting": skeleton,
        "end_points_map_for_plotting": end_points_map,
        "branch_points_map_for_plotting": branch_points_map
    }


def get_pixel_size_for_group(group_name, root_tk):
    """Ask for the calibration used for every image in one group."""
    while True:
        um_per_pixel = simpledialog.askfloat(
            "Pixel calibration",
            f"Group: {group_name}\n"
            "Enter micrometres per pixel (um/px), using the same factor as in Prism.\n"
            "All images in this group must have the same pixel size.",
            parent=root_tk,
        )
        if um_per_pixel is None:
            return None
        if np.isfinite(um_per_pixel) and um_per_pixel > 0:
            return um_per_pixel
        messagebox.showerror(
            "Invalid pixel size", "Enter a finite number greater than zero.", parent=root_tk
        )


def calibrate_metrics(solidity_metrics, skeleton_metrics, um_per_pixel):
    """Convert pixel measurements to um / um^2; retain ratios and counts."""
    if not np.isfinite(um_per_pixel) or um_per_pixel <= 0:
        raise ValueError("Pixel size must be a finite positive number in um/px.")
    return {
        "um_per_pixel": float(um_per_pixel),
        "total_actual_area_um2": solidity_metrics["total_actual_area"] * um_per_pixel ** 2,
        "overall_convex_hull_area_um2": solidity_metrics["overall_convex_hull_area"] * um_per_pixel ** 2,
        "cluster_solidity": solidity_metrics["cluster_solidity"],
        "total_skeleton_length_um": skeleton_metrics["total_skeleton_length"] * um_per_pixel,
        "avg_skeleton_component_length_um": skeleton_metrics["avg_skeleton_component_length"] * um_per_pixel,
        "avg_skeleton_thickness_um": skeleton_metrics["avg_skeleton_thickness"] * um_per_pixel,
        "num_skeleton_components": skeleton_metrics["num_skeleton_components"],
        "num_end_points": skeleton_metrics["num_end_points"],
        "num_branch_points": skeleton_metrics["num_branch_points"],
    }


# --- Configuration Management Functions ---
def load_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r') as f:
                return json.load(f)
        except json.JSONDecodeError:
            print(f"Warning: Error decoding {CONFIG_FILE}. Starting fresh.")
            return {}
    return {}


def save_config(groups_data):
    try:
        with open(CONFIG_FILE, 'w') as f:
            json.dump(groups_data, f, indent=4)
        print(f"Configuration saved to {CONFIG_FILE}")
    except IOError:
        print(f"Error: Could not save configuration to {CONFIG_FILE}")


def select_files_for_group(group_name, root_tk):
    files = filedialog.askopenfilenames(
        parent=root_tk,
        title=f"Select image files for group: {group_name}",
        filetypes=[("Image files", "*.png *.jpg *.jpeg *.tif *.tiff"), ("All files", "*.*")]
    )
    return list(files)


def verify_paths_and_update(file_paths, group_name, root_tk):
    verified_files = []
    if not file_paths:
        print(f"No files previously listed for group '{group_name}'.")
        return select_files_for_group(group_name, root_tk)

    missing_files_exist = False
    for fp in file_paths:
        if os.path.exists(fp):
            verified_files.append(fp)
        else:
            print(f"Warning: File '{fp}' for group '{group_name}' not found.")
            missing_files_exist = True

    if missing_files_exist:
        action = simpledialog.askstring("File Verification",
                                        f"Some files for group '{group_name}' are missing.\n"
                                        f"Keep {len(verified_files)} found files and add more ('keep_add'),\n"
                                        f"select all new files ('new'),\n"
                                        f"or use only the {len(verified_files)} found files ('use_found')?",
                                        parent=root_tk, initialvalue="keep_add")
        if action == "new":
            return select_files_for_group(group_name, root_tk)
        elif action == "keep_add":
            additional_files = select_files_for_group(f"{group_name} (select additional files)", root_tk)
            verified_files.extend(additional_files)
            return list(set(verified_files))  # Return unique list
        elif action == "use_found":
            return verified_files
        else:  # Cancelled or other input
            print(
                f"File update for '{group_name}' cancelled or invalid input. Using found files: {len(verified_files)}.")
            return verified_files

    return verified_files


def get_groups_and_files_interactive(root_tk):
    previous_config = load_config()
    active_groups_data = {}

    if previous_config:
        print("Previous configuration found.")
        use_prev_overall = simpledialog.askstring("Configuration",
                                                  "Load previous groups/files (yes), modify them (modify), or start fresh (new)?",
                                                  parent=root_tk, initialvalue="yes")
        if use_prev_overall is None:
            print("Setup cancelled. Exiting.")
            return None

        if use_prev_overall.lower() == "yes":
            for group_name, files in previous_config.items():
                print(f"Verifying files for group '{group_name}'...")
                verified = verify_paths_and_update(files, group_name, root_tk)
                if verified:
                    active_groups_data[group_name] = verified
                else:
                    print(f"Group '{group_name}' removed (no valid files or skipped).")

        elif use_prev_overall.lower() == "modify":
            temp_config = previous_config.copy()
            current_group_names = list(temp_config.keys())

            for group_name in current_group_names:
                if group_name not in temp_config: continue  # Group might have been deleted

                files = temp_config[group_name]
                action = simpledialog.askstring("Modify Group", f"Group '{group_name}' ({len(files)} files).\n"
                                                                f"Action: keep_files, new_files, skip_this_group, delete_this_group?",
                                                parent=root_tk, initialvalue="keep_files")
                if action is None:
                    print(f"No action for '{group_name}', keeping as is if files valid.")
                    action = "keep_files"

                if action == "keep_files":
                    verified = verify_paths_and_update(files, group_name, root_tk)
                    if verified:
                        active_groups_data[group_name] = verified
                    else:
                        print(f"Group '{group_name}' removed (no valid files or skipped).")
                elif action == "new_files":
                    selected_files = select_files_for_group(group_name, root_tk)
                    if selected_files:
                        active_groups_data[group_name] = selected_files
                    else:
                        print(f"Group '{group_name}' removed (no files selected).")
                elif action == "delete_this_group":
                    print(f"Group '{group_name}' deleted by user.")
                # "skip_this_group" means it's not added to active_groups_data

            add_new = simpledialog.askstring("New Groups", "Add any new groups? (yes/no)", parent=root_tk,
                                             initialvalue="no")
            if add_new is not None and add_new.lower() == "yes":
                new_groups = setup_new_groups_from_user(root_tk, existing_keys=active_groups_data.keys())
                active_groups_data.update(new_groups)
        else:  # "new" or anything else treated as new setup
            active_groups_data = setup_new_groups_from_user(root_tk)

    else:  # No previous_config
        print("No previous configuration found. Setting up new groups.")
        active_groups_data = setup_new_groups_from_user(root_tk)

    if not active_groups_data:
        print("No groups/files configured for analysis. Exiting.")
        return None

    save_config(active_groups_data)
    return active_groups_data


def setup_new_groups_from_user(root_tk, existing_keys=None):
    if existing_keys is None: existing_keys = []
    groups_data = {}
    num_groups_str = simpledialog.askstring("Number of Groups", "Enter the number of new groups:", parent=root_tk)
    if num_groups_str is None:
        print("Cancelled adding new groups.")
        return groups_data
    if not num_groups_str.isdigit() or int(num_groups_str) <= 0:
        print("Invalid number of groups or 0 entered.")
        return groups_data
    num_groups = int(num_groups_str)

    for i in range(num_groups):
        group_name = ""
        while True:
            group_name_candidate = simpledialog.askstring(f"Group Name {i + 1}/{num_groups}",
                                                          f"Enter name for new group {i + 1}:", parent=root_tk)
            if group_name_candidate is None:
                print(f"Cancelled naming group {i + 1}.")
                group_name = None;
                break
            group_name_candidate = group_name_candidate.strip()
            if not group_name_candidate:
                messagebox.showerror("Error", "Group name cannot be empty.", parent=root_tk)
                continue
            if group_name_candidate in groups_data or group_name_candidate in existing_keys:
                messagebox.showerror("Error",
                                     f"Group name '{group_name_candidate}' already exists. Please choose a unique name.",
                                     parent=root_tk)
                continue
            group_name = group_name_candidate
            break

        if group_name:
            selected_files = select_files_for_group(group_name, root_tk)
            if selected_files:
                groups_data[group_name] = selected_files
            else:
                print(f"No files selected for new group '{group_name}'. This group will be empty.")
                groups_data[group_name] = []
    return groups_data


# --- Plotting Functions ---
def plot_qualitative_comparison(image_name_short, group_name, binary_img_to_plot, convex_hull_img, skeleton_img,
                                end_points_map, branch_points_map, output_dir_base):
    output_dir_group = os.path.join(output_dir_base, group_name, "qualitative_plots")
    if not os.path.exists(output_dir_group):
        os.makedirs(output_dir_group)

    fig, axes = plt.subplots(1, 4, figsize=(20, 5))
    fig.suptitle(f"Qualitative Analysis: {group_name} - {image_name_short}", fontsize=14)

    axes[0].imshow(binary_img_to_plot, cmap='gray');
    axes[0].set_title("Binary Image (Filtered)");
    axes[0].axis('off')

    overlay_hull_img = np.stack([binary_img_to_plot.astype(float)] * 3, axis=-1)
    contours = measure.find_contours(convex_hull_img, 0.5)
    for contour in contours:
        rr, cc = contour[:, 0].astype(int), contour[:, 1].astype(int)
        rr = np.clip(rr, 0, overlay_hull_img.shape[0] - 1);
        cc = np.clip(cc, 0, overlay_hull_img.shape[1] - 1)
        overlay_hull_img[rr, cc] = [1.0, 0.0, 0.0]  # Red hull
    axes[1].imshow(overlay_hull_img);
    axes[1].set_title("Binary + Convex Hull (Red)");
    axes[1].axis('off')

    axes[2].imshow(skeleton_img, cmap='gray');
    axes[2].set_title("Skeleton");
    axes[2].axis('off')

    overlay_points_img = np.stack([skeleton_img.astype(float)] * 3, axis=-1)
    if np.any(end_points_map):
        overlay_points_img[end_points_map, 0] = 1.0  # Red
        overlay_points_img[end_points_map, 1] = 0.0
        overlay_points_img[end_points_map, 2] = 0.0
    if np.any(branch_points_map):
        overlay_points_img[branch_points_map, 0] = 0.0  # Green
        overlay_points_img[branch_points_map, 1] = 1.0
        overlay_points_img[branch_points_map, 2] = 0.0
    axes[3].imshow(overlay_points_img);
    axes[3].set_title("Skeleton Points (End:R, Branch:G)");
    axes[3].axis('off')

    plt.tight_layout(rect=[0, 0, 1, 0.95])
    save_path = os.path.join(output_dir_group, f"{image_name_short}_qualitative.png")
    plt.savefig(save_path, dpi=300);
    plt.close(fig)


def plot_quantitative_summary(all_results_list, output_dir_base):
    output_dir_quant = os.path.join(output_dir_base, "quantitative_summary_plots")
    if not os.path.exists(output_dir_quant): os.makedirs(output_dir_quant)
    if not all_results_list: print("No results to plot for quantitative summary."); return

    metrics_to_plot = [
        "cluster_solidity", "total_skeleton_length_um", "num_skeleton_components",
        "avg_skeleton_component_length_um", "num_end_points", "num_branch_points",
        "avg_skeleton_thickness_um"
    ]
    metric_labels = {
        "cluster_solidity": "Cluster Solidity", "total_skeleton_length_um": "Total Skeleton Length (µm)",
        "num_skeleton_components": "# Skeleton Components",
        "avg_skeleton_component_length_um": "Avg. Skeleton Length (µm)",
        "num_end_points": "# End Points", "num_branch_points": "# Branch Points",
        "avg_skeleton_thickness_um": "Avg. Skeleton Thickness (µm)"
    }

    aggregated_data = {}
    group_pixel_sizes = {}
    for res in all_results_list:
        if "error" in res and res["error"]: continue
        group = res['group_name']
        group_pixel_sizes[group] = res["metrics"]["um_per_pixel"]
        if group not in aggregated_data: aggregated_data[group] = {m: [] for m in metrics_to_plot}
        for m_key in metrics_to_plot:
            aggregated_data[group][m_key].append(res["metrics"][m_key])

    group_names = sorted([g for g in aggregated_data.keys() if any(
        aggregated_data[g].get(m, []) for m in metrics_to_plot)])  # Only groups with actual data for metrics
    if not group_names:
        print("No groups with valid data for plotting quantitative summary.")
        return

    num_metrics = len(metrics_to_plot)
    cols = 2 if num_metrics > 2 else 1
    rows = (num_metrics + cols - 1) // cols

    fig, axes = plt.subplots(rows, cols, figsize=(cols * 7, rows * 5), squeeze=False)
    axes_flat = axes.flatten()

    colormap_object = plt.colormaps.get_cmap('viridis')

    num_groups_to_plot = len(group_names)
    if num_groups_to_plot == 1:
        bar_colors = [colormap_object(0.5)]
    elif num_groups_to_plot > 1:
        bar_colors = [colormap_object(i / (num_groups_to_plot - 1)) for i in range(num_groups_to_plot)]
    else:
        bar_colors = ['skyblue']

    for i, metric_key in enumerate(metrics_to_plot):
        ax = axes_flat[i]
        means = [np.mean(aggregated_data[g].get(metric_key, [])) if aggregated_data[g].get(metric_key, []) else 0 for g
                 in group_names]
        stds = [np.std(aggregated_data[g].get(metric_key, [])) if aggregated_data[g].get(metric_key, []) else 0 for g in
                group_names]

        current_bar_colors = bar_colors if len(
            bar_colors) == num_groups_to_plot else 'skyblue'  # Fallback if color list is mismatched

        bars = ax.bar(group_names, means, yerr=stds, capsize=4, color=current_bar_colors,
                      error_kw={'elinewidth': 1, 'capthick': 1})
        ax.set_title(metric_labels.get(metric_key, metric_key), fontsize='medium')
        ax.set_ylabel("Mean Value", fontsize='small')
        plt.setp(ax.get_xticklabels(), rotation=30, ha="right", rotation_mode="anchor", fontsize='small')
        ax.grid(axis='y', linestyle='--', alpha=0.7)

        max_y_val_for_text = 0
        if means:
            max_y_val_for_text = max(m + s for m, s in zip(means, stds)) if means else 1

        for bar_idx, bar in enumerate(bars):
            yval = bar.get_height()
            text_offset = 0.02 * max_y_val_for_text
            # Check if stds has element for bar_idx
            if bar_idx < len(stds) and stds[bar_idx] > 0:
                text_offset = stds[bar_idx] + 0.03 * max_y_val_for_text

            ax.text(bar.get_x() + bar.get_width() / 2.0, yval + text_offset, f'{yval:.2f}',
                    ha='center', va='bottom', fontsize='x-small', color='black')

    for j in range(i + 1, len(axes_flat)): fig.delaxes(axes_flat[j])
    fig.suptitle("Quantitative Metrics Summary (Mean ± SD per Group)", fontsize=16)
    plt.tight_layout(rect=[0, 0.03, 1, 0.95])
    save_path = os.path.join(output_dir_quant, "summary_metrics_comparison.png")
    plt.savefig(save_path, dpi=300);
    plt.close(fig)
    print(f"Quantitative summary plot saved to: {save_path}")

    detailed_rows = []
    for row in all_results_list:
        if row.get("error"):
            continue
        detailed_rows.append({
            "group_name": row["group_name"], "file_name": row["file_name"], **row["metrics"]
        })
    if detailed_rows:
        pd.DataFrame(detailed_rows).to_csv(
            os.path.join(output_dir_quant, "all_images_detailed_metrics.csv"), index=False
        )
        print(f"Detailed metrics saved to: {os.path.join(output_dir_quant, 'all_images_detailed_metrics.csv')}")

    summary_rows = []
    for group in group_names:
        row_data = {"group_name": group, "um_per_pixel": group_pixel_sizes[group]}
        for metric_key in metrics_to_plot:
            values = aggregated_data[group][metric_key]
            row_data[f"{metric_key}_mean"] = np.mean(values) if values else np.nan
            row_data[f"{metric_key}_std"] = np.std(values) if values else np.nan
            row_data[f"{metric_key}_n"] = len(values)
        summary_rows.append(row_data)
    if summary_rows:
        pd.DataFrame(summary_rows).to_csv(
            os.path.join(output_dir_quant, "group_summary_metrics.csv"), index=False
        )
        print(f"Group summary metrics saved to: {os.path.join(output_dir_quant, 'group_summary_metrics.csv')}")


# --- Main Application Logic ---
def main():
    tk_root = setup_tkinter_root()

    min_size_str = simpledialog.askstring("Filter Small Objects",
                                          "Enter minimum object size (pixels) to keep (e.g., 10).\n"
                                          "Enter 0 or leave empty to disable filtering:",
                                          parent=tk_root, initialvalue="10")
    min_object_size_threshold = 0
    if min_size_str and min_size_str.isdigit():
        min_object_size_threshold = int(min_size_str)
        if min_object_size_threshold > 0:
            print(f"Objects smaller than {min_object_size_threshold} pixels will be filtered out.")
        else:
            min_object_size_threshold = 0
            print("Small object filtering is disabled (threshold is 0).")
    else:
        print("Small object filtering is disabled (invalid input or cancelled).")

    groups_with_files = get_groups_and_files_interactive(tk_root)

    if not groups_with_files:
        print("No groups or files selected for analysis. Exiting.")
        destroy_tkinter_root(tk_root)
        return

    group_pixel_sizes = {}
    for group_name, file_paths in groups_with_files.items():
        if not file_paths:
            continue
        um_per_pixel = get_pixel_size_for_group(group_name, tk_root)
        if um_per_pixel is None:
            print("Pixel calibration cancelled. Exiting before analysis.")
            destroy_tkinter_root(tk_root)
            return
        group_pixel_sizes[group_name] = um_per_pixel

    all_image_results = []
    output_base_dir_session = DEFAULT_OUTPUT_DIR
    if not os.path.exists(output_base_dir_session):
        os.makedirs(output_base_dir_session)

    print(f"\n--- Starting Analysis (Results will be in '{output_base_dir_session}') ---")

    for group_name, file_paths in groups_with_files.items():
        if not file_paths:
            print(f"Skipping Group: {group_name} (no files selected or verified).")
            continue
        um_per_pixel = group_pixel_sizes[group_name]
        print(f"\nProcessing Group: {group_name} ({len(file_paths)} images, {um_per_pixel:g} µm/px)")

        for image_path in file_paths:
            image_filename_short = os.path.basename(image_path)
            print(f"  Analyzing: {image_filename_short}")

            binary_img_original = load_and_binarize_image(image_path)

            if binary_img_original is None:
                print(f"    Skipping {image_filename_short} due to loading error.")
                all_image_results.append({
                    "group_name": group_name, "file_name": image_filename_short,
                    "error": "Load Fail", "metrics": {}
                })
                continue

            binary_img_for_analysis = apply_size_filter(binary_img_original, min_object_size_threshold)

            if not np.any(binary_img_for_analysis):
                print(f"    Skipping {image_filename_short} as no foreground objects remain after filtering.")
                all_image_results.append({
                    "group_name": group_name, "file_name": image_filename_short,
                    "error": "Empty after filter", "metrics": {}
                })
                continue

            sol_data = calculate_cluster_solidity(binary_img_for_analysis)
            skel_data = analyze_skeleton_features(binary_img_for_analysis)

            current_image_result = {
                "group_name": group_name, "file_name": image_filename_short, "error": None,
                "metrics": calibrate_metrics(sol_data, skel_data, um_per_pixel),
            }
            all_image_results.append(current_image_result)

            plot_qualitative_comparison(
                image_filename_short, group_name, binary_img_for_analysis,
                sol_data["convex_hull_image_for_plotting"],
                skel_data["skeleton_image_for_plotting"],
                skel_data["end_points_map_for_plotting"],
                skel_data["branch_points_map_for_plotting"],
                output_base_dir_session
            )

    if all_image_results:
        valid_results_for_summary = [r for r in all_image_results if not r.get("error")]
        if valid_results_for_summary:
            print("\n--- Generating Quantitative Summary Plots & Data ---")
            plot_quantitative_summary(valid_results_for_summary, output_base_dir_session)
        else:
            print("\nNo valid image results to generate quantitative summary.")
    else:
        print("\nNo results from any image to generate quantitative summary.")

    destroy_tkinter_root(tk_root)
    print("\n--- Analysis Complete ---")


if __name__ == "__main__":
    main()
