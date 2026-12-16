"""Prepare the shared road extract from the two pinned source downloads."""
import csv
import hashlib
import json
from pathlib import Path
import statistics
import sys

from PIL import Image
from pyproj import Transformer

ROOT = Path(__file__).resolve().parent
STAMP = "2026-12-15T16:47:59Z"
ROAD_SHA = "ee63ea2ea619ce14b935ffa4b89a35ebc9ae27f1301e7ecca72bbfe52c629ba9"
DSM_SHA = "cad33779883742fce62afb4f1d50dd239b92c1537d1a9dbe72408e56d94b30d5"


def prepare(osm, dem):
    raw = osm.read_bytes()
    if hashlib.sha256(raw).hexdigest() != ROAD_SHA or hashlib.sha256(dem.read_bytes()).hexdigest() != DSM_SHA:
        raise ValueError("Source changed; review the new terrain and road versions separately")
    data = json.loads(raw)
    if data.get("remark") or data["osm3s"]["timestamp_osm_base"] != STAMP:
        raise ValueError("Unexpected Overpass snapshot")
    to_grid = Transformer.from_crs(4326, 32644, always_xy=True)
    terrain = Image.open(dem)
    if (terrain.size != (3600, 3600) or terrain.tag_v2[33922][3:5] != (81, 44)
            or terrain.tag_v2[33550][:2] != (1 / 3600, 1 / 3600)
            or terrain.tag_v2[34735][8:12] != (1025, 0, 1, 2)):
        raise ValueError("Expected N43 E081, one arc-second, PixelIsPoint")
    rows = []
    for way in sorted(data["elements"], key=lambda w: w["id"]):
        tags = way["tags"]
        if tags["highway"] not in ("primary", "secondary", "tertiary", "unclassified", "residential"):
            continue
        for i, node in enumerate(way["nodes"]):
            point = way["geometry"][i]
            lon, lat = point["lon"], point["lat"]
            x, y = to_grid.transform(lon, lat)
            if not (81.80 <= lon <= 81.87 and 43.19 <= lat <= 43.24):
                continue
            col, row = round((lon - 81) * 3600), round((44 - lat) * 3600)
            z = statistics.median(terrain.getpixel((col + dx, row + dy))
                                  for dx in (-1, 0, 1) for dy in (-1, 0, 1))
            if not 1000 < z < 1600:
                raise ValueError(f"Check elevation of {node}")
            rows.append([way["id"], i, node, tags.get("name", ""), tags["highway"],
                         lon, lat, round(x, 2), round(y, 2), round(z, 2)])
    common = ROOT / "common"
    common.mkdir(exist_ok=True)
    archive = common / "osm-20261215.json"
    if archive.resolve() != osm.resolve():
        archive.write_bytes(raw)
    with (common / "streets.csv").open("w", newline="", encoding="utf8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow("way,seq,node,street,class,lon,lat,easting_m,northing_m,dsm_m".split(","))
        writer.writerows(rows)
    print("vertices (including repeated intersections):", len(rows))


if __name__ == "__main__":
    prepare(*map(Path, sys.argv[1:]))
