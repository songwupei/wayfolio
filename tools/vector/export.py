import json
from pathlib import Path
import geopandas as gpd
from shapely.geometry import box

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).parent / "data"
BASE = Path("/mnt/xinjiajuan/SinoGDB-PackSet_gpkg_20260208")

ir = json.loads((ROOT / "cache/ir_a4_osm.json").read_text())
global_page = next(p for p in ir["pages"] if p["type"] == "global_overview")
w, s, e, n = global_page["image"]["bbox"]
clip = box(w, s, e, n)
print("bbox", (w, s, e, n))

def save(gdf, name, fields):
    gdf = gdf[gdf.geometry.notna()].copy()
    gdf["geometry"] = gdf.geometry.intersection(clip)
    gdf = gdf[~gdf.geometry.is_empty]
    feats = []
    for _, row in gdf.iterrows():
        feats.append({
            "type": "Feature",
            "properties": {k: (None if row.get(k) is None or str(row.get(k)) == "nan" else str(row.get(k))) for k in fields},
            "geometry": row.geometry.__geo_interface__,
        })
    (OUT / f"{name}.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": feats}, ensure_ascii=False))
    print(name, len(feats))

land = gpd.read_file(BASE / "SinoGDB-LandSeries-latest_2026.2.8/SinoGDB-LandSeries-latest.gpkg", layer="landuse_polygon", bbox=(w, s, e, n))
save(land, "land", ["name", "landuse", "LandClass"])

water = gpd.read_file(BASE / "SinoGDB-WaterDam-latest_2026.2.8/SinoGDB-WaterDam-latest.gpkg", layer="water_polygon", bbox=(w, s, e, n))
save(water, "water", ["name", "WaterClass", "water"])

building = gpd.read_file(BASE / "SinoGDB-Building-latest_2026.2.8/SinoGDB-Building-latest.gpkg", layer="SinoGDB-Building-latest", bbox=(w, s, e, n))
save(building, "building", ["BldgClass", "levels", "height"])

roads = gpd.read_file(BASE / "SinoGDB-Roads-latest_2026.2.8/SinoGDB-Roads-latest.gpkg", layer="SinoGDB-Roads-latest-260118", bbox=(w, s, e, n))
save(roads, "road", ["name", "highway", "RoadClass"])
