"""Stage 2: derive a projected corridor inventory from the pinned local Overpass extract."""
import csv
import hashlib
import io
import json
from pathlib import Path
from statistics import median
from urllib.request import urlopen

import networkx as nx
from PIL import Image
from pyproj import Transformer

HERE = Path(__file__).resolve().parent
RAW = HERE.parents[2]/"epanet3-macos-ios/scripts/xiaoguwei_overpass_osm.json"
OSM = "f6bc28082797da2f0fc971610175ebd7a580f1df9adc93b4f0aeaa404bdef382"
TILE = "Copernicus_DSM_COG_10_N23_00_E113_00_DEM"
URL = f"https://copernicus-dem-30m.s3.amazonaws.com/{TILE}/{TILE}.tif"
GRID = Transformer.from_crs(4326, 32649, always_xy=True)


def save(name, rows):
    output = io.StringIO()
    csv.writer(output, lineterminator="\n").writerows(rows)
    path = HERE/name
    if path.exists():
        if path.read_bytes() != output.getvalue().encode():
            raise ValueError(f"Archive changed: {name}")
    else:
        with path.open("x") as f:
            f.write(output.getvalue())


def roads():
    raw = RAW.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == OSM
    data = json.loads(raw)
    assert not data.get("remark") and data["osm3s"]["timestamp_osm_base"] == "2026-03-28T10:50:46Z"
    return [w for w in data["elements"] if w["tags"].get("name", "").startswith("大学城")
            and w["tags"]["highway"] in ("primary", "secondary")]


def legacy():
    path = HERE.parents[1]/"inp/可计算 算例管网 inp/guangzhou_xiaoguwei_osm_epanet22.inp"
    graph = nx.Graph()
    group = ""
    elevations = set()
    counts = {}
    for line in path.read_text().splitlines():
        line = line.partition(";")[0].strip()
        if line.startswith("["):
            group = line
        elif line:
            r = line.split()
            counts[group] = counts.get(group, 0)+1
            if group == "[JUNCTIONS]":
                graph.add_node(r[0])
                elevations.add(r[1])
            if group == "[PIPES]":
                graph.add_edge(r[1], r[2])
    components = sorted(map(len, nx.connected_components(graph)), reverse=True)
    save("legacy.csv", [["junctions", "pipes", "reservoirs", "pumps", "pipe_components",
                         "largest_component", "isolated", "unique_z", "sha256"],
                        [*(counts[k] for k in ("[JUNCTIONS]", "[PIPES]", "[RESERVOIRS]", "[PUMPS]")),
                         len(components), components[0], components.count(1), len(elevations),
                         hashlib.sha256(path.read_bytes()).hexdigest()]])


def main():
    legacy()
    with urlopen(URL, timeout=120) as response:
        raw = response.read()
    assert hashlib.md5(raw).hexdigest() == "2158afb03500510e15ec5d2d953a8b26"
    tile = Image.open(io.BytesIO(raw))
    assert tile.size == (3600, 3600) and tile.tag_v2[33922][3:5] == (113, 24)
    assert tile.tag_v2[33550][:2] == (1/3600, 1/3600) and tile.tag_v2[34735][8:12] == (1025, 0, 1, 2)
    points = [["way", "seq", "node", "street", "bridge", "tunnel", "layer", "lon", "lat", "east", "north", "dsm_m"]]
    graph = nx.Graph()
    for w in sorted(roads(), key=lambda w: w["id"]):
        tags = w["tags"]
        assert len(w["nodes"]) == len(w["geometry"])
        nx.add_path(graph, w["nodes"])
        for i, (n, p) in enumerate(zip(w["nodes"], w["geometry"])):
            lon, lat = p["lon"], p["lat"]
            x, y = GRID.transform(lon, lat)
            u, v = round((lon-113)*3600), round((24-lat)*3600)
            z = median(tile.getpixel((u+dx, v+dy)) for dx in (-1, 0, 1) for dy in (-1, 0, 1))
            assert -5 < z < 150
            points.append([w["id"], i, n, tags["name"], tags.get("bridge", ""), tags.get("tunnel", ""),
                           tags.get("layer", "0"), lon, lat, round(x, 3), round(y, 3), round(z, 2)])
    save("streets.csv", points)
    save("sources.csv", [["source", "sha256"], [RAW.name, OSM], [URL, hashlib.sha256(raw).hexdigest()]])
    print(len(roads()), "ways,", len(points)-1, "vertices, components",
          sorted(map(len, nx.connected_components(graph)), reverse=True))


if __name__ == "__main__":
    main()
