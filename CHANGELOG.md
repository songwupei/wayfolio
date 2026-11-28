# Changelog

## 0.1.0a1 — public alpha (unreleased)

- Add installable workspace: `wayfolio init`, `wayfolio demo`, `--root`.
- Bundle default Typst templates, themes, POI icons, config and a synthetic demo.
- OSM basemap is supported without external data; `stub` works offline.
- Editor is an optional extra and accepts `--basemap vector|osm|stub`.
- Split optional dependencies: `editor`, `vector`; `all`.
- Package resources ship under `wayfolio/resources/workspace`.
- Codeberg primary repository, GitHub mirror for CI/PyPI publishing.
