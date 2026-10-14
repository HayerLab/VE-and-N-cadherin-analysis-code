"""Reuse cell-area quantification with experiment-specific group labels."""

from pathlib import Path

from Figure_2.Panel_I import cell_area


if __name__ == "__main__":
    cell_area.RESULTS_DIR = str(Path(__file__).resolve().parent / "results")
    cell_area.main()
