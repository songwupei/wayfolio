# Changelog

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
