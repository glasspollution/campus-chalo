# Patna basemap

The local map uses OpenStreetMap data © OpenStreetMap contributors under the [Open Database License 1.0](https://www.openstreetmap.org/copyright). The source is the [Protomaps daily basemap](https://docs.protomaps.com/basemaps/downloads) from December 19, 2026. The SVG styling is specific to Campus Chalo. The bundled labels represent a selected set of landmarks from the same extract.

Build the SVG and labels with the [PMTiles command-line tool](https://docs.protomaps.com/pmtiles/cli) and a Python environment with `pmtiles`, `mapbox-vector-tile`, and `shapely`.

```powershell
pmtiles extract https://build.protomaps.com/20261219.pmtiles patna.pmtiles --bbox=85.056,25.564,85.193,25.653 --minzoom=15 --maxzoom=15
python web/vendor/patna-render.py patna.pmtiles web/vendor/patna-map.svg
```

Protomaps rotates daily build URLs. Use a current v4 archive if the dated build has expired. The local map remains usable independently of external tile requests. Browsing beyond the local extract can use [OpenStreetMap's standard tiles](https://operations.osmfoundation.org/policies/tiles/).
