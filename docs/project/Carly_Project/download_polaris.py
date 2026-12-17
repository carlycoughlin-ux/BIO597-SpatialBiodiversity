
import math
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
 
# ----------------------------------------------------------------------------
# SETTINGS - edit these
# ----------------------------------------------------------------------------
 
# Which soil properties to download. Use "all" or a list such as ["clay", "sand"].
# Available: alpha, bd, clay, hb, ksat, lambda, n, om, ph, sand, silt, theta_r, theta_s
PROPERTIES = "all"
 
# Which statistic(s). Available: mean, mode, p5, p50, p95
# NOTE: each extra statistic multiplies the download size by that many.
STATISTICS = ["mean"]
 
# Depth layer. 5_15 = 5-15 cm below the surface.
DEPTH = "5_15"
 
# Also fetch the tile holding Appledore / Smuttynose Islands (Isles of Shoals).
# Those islands belong to Maine but sit just south of 43 N in their own tile.
INCLUDE_ISLES_OF_SHOALS = True
 
# Set True to just print what would be downloaded without downloading.
DRY_RUN = False
 
# Where to save. Default = the folder this script lives in.
try:
    OUTPUT_DIR = Path(__file__).resolve().parent
except NameError:  # running line-by-line in an interactive window
    OUTPUT_DIR = Path.cwd()
 
# ----------------------------------------------------------------------------
# TILE SELECTION
# ----------------------------------------------------------------------------
 
BASE_URL = "http://hydrology.cee.duke.edu/POLARIS/PROPERTIES/v1.0"
 
ALL_PROPERTIES = ["alpha", "bd", "clay", "hb", "ksat", "lambda", "n", "om",
                  "ph", "sand", "silt", "theta_r", "theta_s"]
ALL_STATISTICS = ["mean", "mode", "p5", "p50", "p95"]
 
# (name, latitude N, longitude E) for points along Maine's coast and offshore
# islands, west to east. Each point is mapped to the 1-degree POLARIS tile it
# falls in. Add your own points here if you need another area.
MAINE_COAST_POINTS = [
    ("Appledore Island (Isles of Shoals)", 42.987, -70.614),   # optional, see above
    ("Kittery",                         43.090, -70.740),
    ("Boon Island",                     43.121, -70.476),
    ("Portland / Cape Elizabeth",       43.660, -70.250),
    ("Casco Bay (Cliff Island)",        43.700, -70.100),
    ("Pemaquid Point",                  43.837, -69.506),
    ("Monhegan Island",                 43.764, -69.317),
    ("Port Clyde",                      43.930, -69.250),
    ("Rockland / Penobscot Bay",        44.100, -69.110),
    ("Matinicus Rock",                  43.783, -68.855),
    ("Matinicus Island",                43.866, -68.888),
    ("Seal Island",                     43.884, -68.735),
    ("Vinalhaven",                      44.050, -68.830),
    ("Isle au Haut",                    44.040, -68.650),
    ("Mount Desert Rock",               43.968, -68.128),
    ("Mount Desert Island",             44.350, -68.300),
    ("Schoodic Point",                  44.340, -68.060),
    ("Petit Manan Island",              44.368, -67.865),
    ("Jonesport / Great Wass Island",   44.490, -67.580),
    ("Roque Island",                    44.580, -67.470),
    ("Libby Island",                    44.568, -67.368),
    ("Cutler",                          44.660, -67.200),
    ("Machias Seal Island",             44.502, -67.100),
    ("West Quoddy Head",                44.815, -66.950),
    ("Eastport",                        44.905, -66.990),
]
 
 
def tile_name(lat, lon):
    """POLARIS tile file name for the 1x1 degree tile containing (lat, lon)."""
    s = math.floor(lat)
    w = math.floor(lon)
    return f"lat{s}{s + 1}_lon{w}{w + 1}.tif"
 
 
def get_tiles():
    tiles = []
    for name, lat, lon in MAINE_COAST_POINTS:
        if not INCLUDE_ISLES_OF_SHOALS and lat < 43:
            continue
        t = tile_name(lat, lon)
        if t not in tiles:
            tiles.append(t)
    return sorted(tiles)
 
 
# ----------------------------------------------------------------------------
# DOWNLOADING
# ----------------------------------------------------------------------------
 
HEADERS = {"User-Agent": "Mozilla/5.0 (polaris-maine-downloader)"}
RETRIES = 3
TIMEOUT = 60  # seconds
 
 
def human(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.1f} {unit}"
        n /= 1024
 
 
def download(url, dest):
    """Download url -> dest. Returns 'ok', 'skipped', 'missing' or 'failed'."""
    if dest.exists() and dest.stat().st_size > 0:
        print(f"  skip (already exists): {dest.name}")
        return "skipped"
 
    part = dest.with_suffix(dest.suffix + ".part")
    for attempt in range(1, RETRIES + 1):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                total = int(resp.headers.get("Content-Length") or 0)
                got = 0
                last_print = 0.0
                with open(part, "wb") as f:
                    while True:
                        chunk = resp.read(1024 * 256)
                        if not chunk:
                            break
                        f.write(chunk)
                        got += len(chunk)
                        now = time.time()
                        if now - last_print > 0.5:
                            last_print = now
                            if total:
                                msg = f"{got / total * 100:5.1f}%  {human(got)} / {human(total)}"
                            else:
                                msg = human(got)
                            sys.stdout.write(f"\r  {dest.name}  {msg}   ")
                            sys.stdout.flush()
            if total and got != total:
                raise IOError(f"incomplete download ({got} of {total} bytes)")
            os.replace(part, dest)
            sys.stdout.write(f"\r  done: {dest.name}  ({human(got)})" + " " * 30 + "\n")
            return "ok"
        except urllib.error.HTTPError as e:
            if e.code == 404:
                print(f"\n  not on server (404): {url}")
                if part.exists():
                    part.unlink()
                return "missing"
            print(f"\n  HTTP {e.code} on attempt {attempt}/{RETRIES}")
        except Exception as e:  # network hiccup, timeout, incomplete file...
            print(f"\n  error on attempt {attempt}/{RETRIES}: {e}")
        time.sleep(2 * attempt)
 
    if part.exists():
        part.unlink()
    return "failed"
 
 
def main():
    props = ALL_PROPERTIES if PROPERTIES == "all" else list(PROPERTIES)
    for p in props:
        if p not in ALL_PROPERTIES:
            sys.exit(f"Unknown property '{p}'. Choose from: {ALL_PROPERTIES}")
    for s in STATISTICS:
        if s not in ALL_STATISTICS:
            sys.exit(f"Unknown statistic '{s}'. Choose from: {ALL_STATISTICS}")
 
    tiles = get_tiles()
    jobs = []
    for prop in props:
        for stat in STATISTICS:
            for t in tiles:
                url = f"{BASE_URL}/{prop}/{stat}/{DEPTH}/{t}"
                # Saved flat in the output folder, with a descriptive prefix so
                # files from different properties never overwrite each other.
                dest = OUTPUT_DIR / f"{prop}_{stat}_{DEPTH}_{t}"
                jobs.append((url, dest))
 
    print(f"Tiles covering the Maine coast and islands ({len(tiles)}):")
    for t in tiles:
        print(f"   {t}")
    print(f"\nProperties: {len(props)}   Statistics: {STATISTICS}   Depth: {DEPTH} cm")
    print(f"Total files: {len(jobs)}")
    print(f"Saving to:   {OUTPUT_DIR}\n")
 
    if DRY_RUN:
        for url, _ in jobs:
            print(url)
        return
 
    counts = {"ok": 0, "skipped": 0, "missing": 0, "failed": 0}
    for i, (url, dest) in enumerate(jobs, 1):
        print(f"[{i}/{len(jobs)}] {url}")
        counts[download(url, dest)] += 1
 
    print("\nFinished.")
    print(f"  downloaded: {counts['ok']}   already had: {counts['skipped']}   "
          f"missing on server: {counts['missing']}   failed: {counts['failed']}")
    if counts["failed"]:
        print("Some files failed - just run the script again; finished files are skipped.")
 
 
if __name__ == "__main__":
    main()