# BaguaTown L · Service areas and metered demand, v1

Internal candidate, 18 December 2026. All assets, customers and measurements are synthetic. The polygons are illustrative service areas. They do not describe a real utility. Background streets © OpenStreetMap contributors (ODbL). Modified Copernicus DEM GLO-30 © DLR and Airbus, provided through EU Copernicus and ESA. Redistribution review is pending.

## Rebuild the data

Use Python 3.12 with the GDAL Python bindings and Shapely 2.1. Tested with GDAL 3.12.0 and GEOS 3.14.1. Keep the two original L ZIP files and summary.csv in the parent directory. Run `python -B build.py new-output` from this directory, then compare the eight CSV files with [data](data/). The output directory must be new. This step works without the Noria application or a hydraulic solver.

Load pressure.csv and dma.csv as separate layers. Read geom as WKT in WGS 84 / UTM zone 44N (EPSG:32644, metres). Each DMA belongs to one pressure zone through parent_id. Pressure polygons are unions of their children. Count demand at one level only. The service areas use shared, hand-drawn boundaries constrained by node membership and two pressure-reducing valves. Four upstream or storage nodes are outside the distribution areas. Use the directed link table for hydraulic boundaries. A route can cross a polygon without a change in hydraulic membership.

## Reconciliation exercise

Reconstruct billed demand for 14 December 2026 (UTC+08:00). Group DIRECT and SUB readings by assigned node. Exclude MASTER from billed demand and check each master against its children. Keep other demands and pressure-dependent losses separate. Divide net litres per day by 86,400 for L/s. Both snapshots have 24,159 meter positions and 91 billed nodes. The expected daily totals are 13,200 and 5,580 m³.

In the allocation and summary files, net_L is billed volume in litres. In exceptions, dma and zone follow the assigned node, while spatial_dma and spatial_zone follow the meter coordinates. The 311 exceptions include one master. Replacing service connections with point-in-polygon attribution would move 86.476 m³ at high load and 47.895 m³ at low load into the wrong pressure zone. The summary field misplaced_net_L excludes masters.

Use the CSV polygons as the reference. The internal desktop fixtures contain a known precision error affecting six additional spatial comparisons. Those fixtures are retained only for regression testing. See the [Chinese validation record](README.md) for details.
