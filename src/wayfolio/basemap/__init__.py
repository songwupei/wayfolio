"""底图 provider 集合。"""

from .provider import Basemap, Provider, effective_dpi, px_for
from .amap_static import AmapStaticProvider
from .amap_tiles import AmapTileProvider
from .osm_tiles import HOT_URL, OsmProvider
from .osm_full import OsmFullProvider
from .stub import StubProvider

def __getattr__(name: str):
    if name == "VectorProvider":
        from .vector import VectorProvider

        return VectorProvider
    raise AttributeError(name)


__all__ = [
    "Basemap",
    "Provider",
    "StubProvider",
    "OsmProvider",
    "HOT_URL",
    "OsmFullProvider",
    "VectorProvider",
    "AmapStaticProvider",
    "AmapTileProvider",
    "px_for",
    "effective_dpi",
]
