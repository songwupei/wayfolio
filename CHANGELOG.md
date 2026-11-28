# Changelog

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
