"""
mosaic_polaris.py

Stitches the downloaded POLARIS tiles into one GeoTIFF per property.
Run it in the same folder as the downloaded .tif files (the folder this script
is saved in), after download_polaris_maine.py has finished.

    Input : clay_mean_5_15_lat4344_lon-70-69.tif, clay_mean_5_15_lat4445_lon-69-68.tif, ...
    Output: mosaics/clay_mean_5_15_mosaic.tif   (one per property)

One-time setup in the VS Code terminal:
    pip install rasterio
Then run:
    python mosaic_polaris.py
"""

import re
import sys
from collections import defaultdict
from pathlib import Path

try:
    import rasterio
    from rasterio.merge import merge
except ImportError:
    sys.exit("rasterio is not installed. In the VS Code terminal run:  pip install rasterio")

# ----------------------------------------------------------------------------
# SETTINGS
# ----------------------------------------------------------------------------
try:
    INPUT_DIR = Path(__file__).resolve().parent
except NameError:
    INPUT_DIR = Path.cwd()

OUTPUT_DIR = INPUT_DIR / "mosaics"   # mosaics are written here
COMPRESS = "lzw"                     # keeps the output small (most of it is empty ocean)

# Matches names like  clay_mean_5_15_lat4344_lon-70-69.tif
PATTERN = re.compile(r"^(?P<group>.+_\d+_\d+)_lat\d+_lon-?\d+-?\d+\.tif$")


def find_groups():
    groups = defaultdict(list)
    for f in sorted(INPUT_DIR.glob("*.tif")):
        m = PATTERN.match(f.name)
        if m:
            groups[m.group("group")].append(f)
    return groups


def mosaic(group, files):
    out = OUTPUT_DIR / f"{group}_mosaic.tif"
    if out.exists():
        print(f"  skip (already exists): {out.name}")
        return

    srcs = [rasterio.open(f) for f in files]
    try:
        kwds = {"driver": "GTiff", "compress": COMPRESS, "tiled": True,
                "blockxsize": 256, "blockysize": 256, "BIGTIFF": "IF_SAFER"}
        try:
            # rasterio 1.4+: writes the mosaic in chunks, so memory use stays low
            merge(srcs, dst_path=str(out), dst_kwds=kwds)
        except TypeError:
            # older rasterio: build in memory, then write
            data, transform = merge(srcs)
            profile = srcs[0].profile
            profile.update(height=data.shape[1], width=data.shape[2],
                           transform=transform, **kwds)
            with rasterio.open(out, "w", **profile) as dst:
                dst.write(data)
    finally:
        for s in srcs:
            s.close()
    print(f"  wrote {out.name}  (from {len(files)} tiles)")


def main():
    groups = find_groups()
    if not groups:
        sys.exit(f"No POLARIS tiles found in {INPUT_DIR}")
    OUTPUT_DIR.mkdir(exist_ok=True)
    print(f"Found {len(groups)} property group(s). Output folder: {OUTPUT_DIR}\n")
    for i, (group, files) in enumerate(sorted(groups.items()), 1):
        print(f"[{i}/{len(groups)}] {group}")
        mosaic(group, files)
    print("\nDone.")


if __name__ == "__main__":
    main()