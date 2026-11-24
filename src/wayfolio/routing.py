"""路线：优先用高德步行路径（公园内的真实园路），失败回落到直线。"""

from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path

import httpx

from .crs import gcj02_to_wgs84, wgs84_to_gcj02

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "cache" / "routes"


class StraightRouter:
    source = "straight"

    def route_sequence(self, ids, coords, crs_name: str = "wgs84"):
        out = []
        for a, b in zip(ids, ids[1:]):
            if a == b:
                continue
            out.append(
                {
                    "from": a,
                    "to": b,
                    "points": [coords[a], coords[b]],
                    "distance": 0.0,
                    "source": self.source,
                }
            )
        return out


class AmapWalkingRouter:
    source = "amap"

    def __init__(self, key: str | None = None, pause: float = 0.25) -> None:
        self.key = key or os.environ.get("AMAP_API_KEY_S") or os.environ.get("AMAP_KEY")
        self.pause = pause
        CACHE.mkdir(parents=True, exist_ok=True)

    @property
    def available(self) -> bool:
        return bool(self.key)

    def _pair(self, origin, dest) -> list[tuple[float, float]] | None:
        key = hashlib.sha1(
            f"{origin[0]:.6f},{origin[1]:.6f}|{dest[0]:.6f},{dest[1]:.6f}".encode()
        ).hexdigest()[:16]
        path = CACHE / f"{key}.json"
        if path.exists():
            try:
                return [tuple(p) for p in json.loads(path.read_text())["gcj"]]
            except (OSError, ValueError, KeyError):
                path.unlink(missing_ok=True)
        if not self.key:
            return None
        try:
            resp = httpx.get(
                "https://restapi.amap.com/v5/direction/walking",
                params={
                    "origin": f"{origin[0]:.6f},{origin[1]:.6f}",
                    "destination": f"{dest[0]:.6f},{dest[1]:.6f}",
                    "show_fields": "polyline",
                    "key": self.key,
                },
                timeout=20,
            )
            data = resp.json()
        except Exception:  # noqa: BLE001
            return None
        if data.get("status") != "1":
            if "CUQPS" in str(data.get("info", "")):
                time.sleep(1.2)
                try:
                    resp = httpx.get(
                        "https://restapi.amap.com/v5/direction/walking",
                        params={
                            "origin": f"{origin[0]:.6f},{origin[1]:.6f}",
                            "destination": f"{dest[0]:.6f},{dest[1]:.6f}",
                            "show_fields": "polyline",
                            "key": self.key,
                        },
                        timeout=20,
                    )
                    data = resp.json()
                except Exception:  # noqa: BLE001
                    return None
            else:
                return None
        if data.get("status") != "1":
            return None
        paths = (data.get("route") or {}).get("paths") or []
        if not paths:
            return None
        points: list[tuple[float, float]] = []
        for step in paths[0].get("steps", []):
            for token in (step.get("polyline") or "").split(";"):
                if not token:
                    continue
                try:
                    lon, lat = (float(x) for x in token.split(","))
                except ValueError:
                    continue
                if not points or abs(lon - points[-1][0]) > 1e-9 or abs(lat - points[-1][1]) > 1e-9:
                    points.append((lon, lat))
        if len(points) < 2:
            return None
        path.write_text(json.dumps({"gcj": points}, ensure_ascii=False))
        time.sleep(self.pause)
        return points

    def route_sequence(self, ids, coords, crs_name: str = "wgs84"):
        out = []
        for a, b in zip(ids, ids[1:]):
            if a == b:
                continue
            origin = wgs84_to_gcj02(*coords[a])
            dest = wgs84_to_gcj02(*coords[b])
            gcj_points = self._pair(origin, dest)
            if not gcj_points:
                out.append(
                    {
                        "from": a,
                        "to": b,
                        "points": [coords[a], coords[b]],
                        "distance": 0.0,
                        "source": "straight",
                    }
                )
                continue
            points = (
                gcj_points
                if crs_name == "gcj02"
                else [gcj02_to_wgs84(lon, lat) for lon, lat in gcj_points]
            )
            out.append(
                {"from": a, "to": b, "points": points, "distance": 0.0, "source": "amap"}
            )
        return out
