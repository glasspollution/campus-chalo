"""Render a zoom-15 Protomaps PMTiles extract into local Patna cartography."""
import gzip
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

from mapbox_vector_tile import decode
from pmtiles.reader import MmapSource, all_tiles
from shapely.geometry import box, shape


SOUTH, WEST, NORTH, EAST = 25.564, 85.056, 25.653, 85.193
SIZE = 2 ** 15
SCALE = 36000000
PALETTE = {
    "park": ("#d4ead2", "#c8e0c5", 3),
    "field": ("#e7ecd8", "none", 0),
    "district": ("#edebe5", "none", 0),
    "airport": ("#e8e6eb", "#dedce3", 3),
    "water": ("#acddf2", "#a2d5e9", 3),
    "building": ("#e2ddd5", "#d8d3ca", 1.4),
}
ROADS = [
    ("canal", "#a7daee", 10), ("path", "#fffdf8", 5.5), ("runway", "#c9c5d0", 46),
    ("street", "#dfdcd5", 13), ("collector", "#ded9d0", 20), ("arterial", "#e7dcc7", 29),
    ("street", "#fffefd", 10), ("collector", "#fffefa", 16), ("arterial", "#fff6df", 24),
    ("rail", "#a8a4b0", 6), ("rail", "#fcf9f6", 2),
]
PARKS = {"park", "pitch", "garden", "forest", "wood", "grass", "zoo", "cemetery", "golf_course",
         "playground", "recreation_ground"}
LANDMARKS = {
    "gandhi maidan": ("Gandhi Maidan", "park", "trees", 14),
    "buddha smriti park": ("Buddha Smriti Park", "park", "trees", 15),
    "sanjay gandhi biological park": ("Patna Zoo", "park", "trees", 14),
    "sanjay gandhi jaivik udyan": ("Patna Zoo", "park", "trees", 14),
    "patna museum": ("Patna Museum", "museum", "landmark", 14.5),
    "bihar museum": ("Bihar Museum", "museum", "landmark", 14.5),
    "golghar": ("Golghar", "museum", "landmark", 14.5),
    "rajendra nagar terminal": ("Rajendra Nagar Terminal", "transit", "train-front", 15),
    "patna": ("Patna", "city", "", 0),
    "danapur": ("Danapur", "district", "", 0),
    "digha": ("Digha", "district", "", 0),
    "rajendra nagar": ("Rajendra Nagar", "district", "", 0),
}


def latitude(y):
    return math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y))))


def mercator(latitude):
    return (1 - math.asinh(math.tan(math.radians(latitude))) / math.pi) / 2


LEFT = (WEST + 180) / 360
TOP = mercator(NORTH)
WIDTH = (EAST - WEST) * SCALE / 360
HEIGHT = (mercator(SOUTH) - TOP) * SCALE


def category(layer, properties, geometry_type):
    kind = properties.get("pmap:kind", properties.get("kind"))
    if layer == "water":
        return "water" if "Polygon" in geometry_type else "canal"
    if layer == "buildings" and "Polygon" in geometry_type:
        return "building"
    if layer == "roads":
        return {"minor_road": "street", "major_road": "collector", "highway": "arterial",
                "aeroway": "runway", "path": "path", "rail": "rail"}.get(kind)
    if layer == "landuse":
        if kind in PARKS:
            return "park"
        if kind in {"forest", "farmland", "wetland", "grassland", "scrub"}:
            return "field"
        if kind in {"aerodrome", "railway", "platform", "industrial", "commercial"}:
            return "airport" if kind == "aerodrome" else "district"
    return None


def lines(geometry):
    coordinates = geometry["coordinates"]
    geometry_type = geometry["type"]
    if geometry_type == "LineString":
        return [coordinates]
    if geometry_type in {"MultiLineString", "Polygon"}:
        return coordinates
    if geometry_type == "MultiPolygon":
        return [ring for polygon in coordinates for ring in polygon]
    return []


def svg_path(geometry, project):
    close = "Z" if "Polygon" in geometry["type"] else ""
    return "".join("M" + " ".join(f"{x},{y}" for x, y in map(project, line)) + close
                   for line in lines(geometry) if line)


def render_tile(tile, layers, labels):
    _, tx, ty = tile
    parts = defaultdict(list)
    for layer, data in layers.items():
        extent = data["extent"]

        def project(point):
            tx_norm, ty_norm = (tx + point[0] / extent) / SIZE, (ty + point[1] / extent) / SIZE
            return round((tx_norm - LEFT) * SCALE), round((ty_norm - TOP) * SCALE)

        for feature in data["features"]:
            props, geom = feature["properties"], feature["geometry"]
            kind = category(layer, props, geom["type"])
            if kind:
                feature_path = svg_path(geom, project)
                if feature_path:
                    parts[kind].append(feature_path)
            if (layer == "water" and props.get("name") == "Ganga"
                    and abs(tx / SIZE * 360 - 180 - 85.133) < 0.012):
                polygon = shape(geom).intersection(box(0, 0, extent, extent))
                if not polygon.is_empty:
                    point = polygon.representative_point()
                    coord = [latitude((ty + point.y / extent) / SIZE),
                             (tx + point.x / extent) / SIZE * 360 - 180]
                    old = labels.get("ganga")
                    if old is None or abs(coord[0] - 25.63) < abs(old[0][0] - 25.63):
                        labels["ganga"] = [coord, "Ganges", "river", "", 0]
            if layer in {"places", "pois"} and geom["type"] == "Point":
                name = (props.get("name:en") or props.get("name") or "").casefold()
                if name in LANDMARKS:
                    x, y = geom["coordinates"]
                    coord = [round(latitude((ty + y / extent) / SIZE), 6),
                             round((tx + x / extent) / SIZE * 360 - 180, 6)]
                    labels.setdefault(name, [coord, *LANDMARKS[name]])

    inset = SCALE / SIZE
    left, top = (tx / SIZE - LEFT) * SCALE, (ty / SIZE - TOP) * SCALE
    yield f'<svg x="{left:.3f}" y="{top:.3f}" width="{inset:.3f}" height="{inset:.3f}" viewBox="{left:.3f} {top:.3f} {inset:.3f} {inset:.3f}" overflow="hidden">'
    for kind, (fill, edge, width) in PALETTE.items():
        if not parts[kind]:
            continue
        yield f'<g fill="{fill}" stroke="{edge}" stroke-width="{width}" fill-rule="evenodd">'
        if kind == "water":
            yield from (f'<path d="{shape}"/>' for shape in parts[kind])
        else:
            yield f'<path fill-rule="nonzero" d="{"".join(parts[kind])}"/>'
        yield "</g>"
    yield '<g fill="none" stroke-linecap="round" stroke-linejoin="round">'
    for index, (kind, color, width) in enumerate(ROADS):
        if parts[kind]:
            dash = ' stroke-dasharray="4 8"' if index == len(ROADS) - 1 else ""
            yield f'<path stroke="{color}" stroke-width="{width}"{dash} d="{"".join(parts[kind])}"/>'
    yield "</g></svg>"


def render(source, destination):
    labels = {}
    with source.open("rb") as archive, destination.open("w", encoding="utf-8") as svg:
        svg.write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH:.3f} {HEIGHT:.3f}" preserveAspectRatio="none">\n')
        svg.write('<!-- © OpenStreetMap contributors, ODbL. https://www.openstreetmap.org/copyright -->\n')
        svg.write('<rect width="100%" height="100%" fill="#f3f1eb"/>\n')
        for tile, tile_data in all_tiles(MmapSource(archive)):
            layers = decode(gzip.decompress(tile_data), default_options={"y_coord_down": True})
            svg.write("\n".join(render_tile(tile, layers, labels)) + "\n")
        svg.write("</svg>\n")
    destination.with_name("patna-labels.json").write_text(
        json.dumps(list(labels.values()), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    render(*map(Path, sys.argv[1:]))
