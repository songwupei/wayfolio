# Changelog

## 0.2.0a1 — public alpha (2026-12-08)

Second public alpha. The headline changes are A3-first wall maps, English
portfolio editions, a survey layer for field data, and a v2 multi-place
output manifest.

### English editions

- Add `wayfolio.localize` for card, legend, metro, and index copy; let
  `VectorProvider` render `name_en` for POIs and stations.
- Ship `portfolio-en-a3` (paper_ink, full title card, 300dpi) and
  `portfolio-en-a4` (paper_ink, 150dpi) editions. Basemap road names stay
  Chinese by design; this is a screen/portfolio edition, not a full English
  print edition.

### Editions and wall maps

- Wall maps now default to A3 in `./run.sh` and `scripts/build_one.sh`; A0
  remains available via an explicit `a0` argument. The A4 booklet path is
  unchanged.
- Add `wayfolio build-set` and `config/editions.yaml`; `./run.sh` builds the
  A3 set (vector/osm/amap 150dpi + vector 300dpi) and writes
  `out/<place>/<paper>/build-report.yaml`.
- Add an `a3` set to `config/outputs.yaml` so `out/manifest.yaml` indexes A3
  artifacts.
- Poster brand line is paper-neutral (`途册 WAYFOLIO · 挂图` /
  `WAYFOLIO · WALL MAP`) so A3 and A0 outputs share the same wording.
- A4 booklets include key bus stops within 500 m; A3/A0 keep bus stops off
  (see `tools/import_bus_stops.py`).

### Survey layer

- Field surveys now live one-file-per-survey under
  `data/<place>/surveys/*.yaml`; `load_park()` merges them with `place.yaml`
  (place wins on the same id, candidates ship with frozen P ids, same-name
  points within 25 m are deduped).
- `board_import.py` and `legend_map.py` read the survey directly, and
  `board_import.py --apply` writes ids back without dropping YAML comments.
  See `docs/surveys.md`.

### Output manifests

- `out/manifest.yaml` is now a v2 index of every place; each
  `out/<Place>/manifest.yaml` lists artifacts with basemap/theme/dpi/pages/
  size and `verify` taken from edition build reports. Legacy PDFs fall back
  to filename inference.

### Data and rendering

- Refresh SinoGDB to the 2026.11.02 release on the reorganized data disk
  (`/mnt/xinjiajuan/Data/SinoGDB/current`); update dataset paths and layer
  names, rebuild both FlatGeobuf source packs, and rebuild all five parks'
  A3/A0/A4 editions.
- Fix the A4 P28/P27 label collision with `label_side: right` and drop bus
  stops from Zizhuyuan A3/A0 per the display decision.
- Add `beijing-central` source region and private place packs for Yuyuantan
  and Qingnianhu (data not shipped in the public repo); add M2/M8/M10 metro
  line legend strips.
- High-DPI A3/A4 vector builds keep the A3/A4 design width, so 300dpi output
  no longer shrinks POI labels and icons to half size.
- Explicit `--theme` now takes precedence over `theme_override.yaml`'s
  `active` theme; palette/display profiles follow the selected theme. Editor
  exports are unchanged because they pass the active theme explicitly.
- `run.sh` skips the transit refresh with a warning when the external
  SinoGDB GPKG is unavailable, reusing the existing `transit.yaml`.

### Tests

- 173 unit tests.

## 0.1.0a4 — public alpha (2026-11-28)

- Public demo is now Zizhuyuan Park (OSM basemap, synthetic boundary, curated
  manual POIs); add README screenshot.
- Public repo/history contains no real Beijing data; private data lives in the
  separate `wayfolio-data` repository and merges via `data/places.private.yaml`.
- Tests use independent fixtures and no longer require private data.
- CLI/editor defaults point at `demo/park`.

## 0.1.0a3 — public alpha (2026-11-28)

- Pin `httpx<0.29`: `pip install --pre` was selecting `httpx 1.0.dev6`,
  whose `Client` no longer accepts the `timeout=` keyword and broke OSM tiles.
- Verified OSM demo from a clean core-only venv.

## 0.1.0a2 — public alpha (2026-11-28)

- Core install no longer pulls geopandas/pyogrio; `VectorProvider` is lazy.
- `shapely` moved to core so OSM/stub boundary rendering works without `[vector]`.
- README install section and GitHub project URLs updated.

## 0.1.0a1 — public alpha (2026-11-28)

- Add installable workspace: `wayfolio init`, `wayfolio demo`, `--root`.
- Bundle default Typst templates, themes, POI icons, config and a synthetic demo.
- OSM basemap is supported without external data; `stub` works offline.
- Editor is an optional extra and accepts `--basemap vector|osm|stub`.
- Split optional dependencies: `editor`, `vector`; `all`.
- Package resources ship under `wayfolio/resources/workspace`.
- Codeberg primary repository, GitHub mirror for CI/PyPI publishing.
- Published to PyPI as a pre-release; alpha installs need `pip install --pre wayfolio`.
- Public Git repositories are temporarily private while real `data/Beijing` is split into a private `wayfolio-data` repository.
