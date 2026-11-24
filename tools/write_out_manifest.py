"""按 config/outputs.yaml 扫描 out/，生成 out/manifest.yaml。"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pymupdf
import yaml

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "outputs.yaml"


def main() -> None:
    cfg = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    place = cfg["place"]
    defaults = cfg.get("defaults", {})
    place_dir = ROOT / "data" / Path(*[p.capitalize() for p in place.split("/")])
    outputs = []
    for set_name, spec in cfg["sets"].items():
        for item in spec["items"]:
            rel = Path(spec["out_dir"].removeprefix("out/")) / f"{item['name']}.pdf"
            path = ROOT / "out" / rel
            if not path.exists():
                continue
            with pymupdf.open(path) as doc:
                pages = doc.page_count
            basemap = item["basemap"]
            is_vector = basemap == "vector"
            entry = {
                "path": str(rel),
                "paper": set_name,
                "basemap": basemap,
                "lang": item.get("lang", defaults.get("lang", "zh")),
                "labels": item.get("labels", defaults.get("labels", "default")),
                "dpi": item.get("dpi", defaults.get("dpi", 150)),
                "theme": item.get("theme"),
                "basemap_only": bool(item.get("basemap_only")),
                "overlay": item.get("overlay"),
                "pages": pages,
                "size_mb": round(path.stat().st_size / 1024 / 1024, 1),
                "modified": datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="seconds"),
                "config": {
                    "place": f"data/{'/'.join(p.capitalize() for p in place.split('/'))}/place.yaml",
                    "trip": f"data/{'/'.join(p.capitalize() for p in place.split('/'))}/trip.yaml",
                    "paper": spec["paper_config"],
                    "layers": spec["layers"],
                    "template": item.get("template", spec["template"]),
                },
            }
            if is_vector:
                entry["config"]["vector"] = "config/vector.yaml"
                entry["config"]["poi_layers"] = "config/poi_layers.yaml"
                if item.get("theme"):
                    entry["config"]["theme"] = f"themes/vector/{item['theme']}.json"
            outputs.append(entry)

    manifest = {
        "version": 1,
        "place": place,
        "place_dir": str(place_dir.relative_to(ROOT)),
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "defaults": defaults,
        "outputs": outputs,
    }
    out = ROOT / "out" / "manifest.yaml"
    out.write_text(yaml.safe_dump(manifest, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print(f"wrote {out} ({len(outputs)} artifacts)")


if __name__ == "__main__":
    main()
