"""Reproducible plotting defaults shared by persistent and managed Python."""
import os


def configure():
    os.environ.setdefault("MPLBACKEND", "Agg")
    # Matplotlib derives its default SVG Date metadata from this variable.
    os.environ.setdefault("SOURCE_DATE_EPOCH", "0")
    try:
        import matplotlib
    except ModuleNotFoundError as error:
        if error.name != "matplotlib":
            raise
    else:
        matplotlib.rcParams["svg.hashsalt"] = "science-workbench"


if __name__ == "__main__":
    import runpy
    import sys
    configure()
    sys.argv = sys.argv[1:]
    runpy.run_path(sys.argv[0], run_name="__main__")
