const asset = path => new URL(path, import.meta.url).href;
const points = {
  PNBE_A: { name: 'Patna Junction', position: [25.6022, 85.1379], icon: 'train-front' },
  PAT_A: { name: 'Patna Airport', position: [25.5924, 85.0913], icon: 'plane' },
  COMMON: { name: 'Demo town pickup', position: [25.601, 85.128], icon: 'map-pin' },
};
const city = [25.608, 85.131];
const bounds = [[25.564, 85.056], [25.653, 85.193]];
const attribution = '© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors';
let library;

function loadMap() {
  if (library) return library;
  for (const path of ['./vendor/leaflet.css', './map.css']) {
    const css = document.createElement('link');
    css.rel = 'stylesheet';
    css.href = asset(path);
    document.head.append(css);
  }
  library = new Promise(resolve => {
    const script = document.createElement('script');
    script.src = asset('./vendor/leaflet.js');
    script.onload = () => resolve(window.L);
    script.onerror = () => resolve(null);
    document.head.append(script);
  });
  return library;
}

export function mountMap(root, ctx, plan) {
  const ready = loadMap();
  const icon = (name, size) => ctx.icon(name, size);
  root.classList.add('campus-map');
  root.innerHTML = `
    <div class="campus-map-static" aria-hidden="true"></div>
    <div class="campus-map-live" aria-label="Pickup map"></div>
    <div class="campus-map-pill">${icon('map-pin', 17)} <span></span></div>
    <div class="campus-map-buttons">
      <button type="button" data-map-action="center" aria-label="Center on pickup" title="Center on pickup">${icon('locate-fixed')}</button>
      <button type="button" data-map-action="in" aria-label="Zoom in" title="Zoom in">${icon('plus')}</button>
      <button type="button" data-map-action="out" aria-label="Zoom out" title="Zoom out">${icon('minus')}</button>
    </div>
    <div class="campus-map-links">
      <a target="_blank" rel="noopener noreferrer" hidden>${icon('navigation', 16)} Directions</a>
      <button type="button" data-map-action="share" hidden></button>
    </div>
    <div class="campus-map-credit">${attribution}</div>`;
  const get = selector => root.querySelector(selector);
  const host = get('.campus-map-live');
  const directions = get('.campus-map-links a');
  const share = get('[data-map-action="share"]');
  let map, L, markers, current, pickup, group, sharing = false, closed = false;
  const target = () => pickup?.position || city;
  const zoom = () => pickup ? 14.5 : 13.5;
  const center = () => {
    if (!map) return;
    map.invalidateSize();
    const pins = (group?.locations || []).map(pin=>[pin.lat,pin.lng]);
    const origin = points[current?.stop]?.position;
    if (origin && origin !== pickup?.position) pins.push(origin);
    if(pins.length){
      map.fitBounds([target(),...pins],{maxZoom:15,paddingTopLeft:[55,138],paddingBottomRight:[68,95],animate:false});
      return;
    }
    const position = map.project(target(), zoom());
    const riverOverview = pickup === points.PNBE_A && root.closest('.expanded');
    position.y += map.getSize().y * (riverOverview ? -0.135 : 0.01);
    map.setView(map.unproject(position, zoom()), zoom(), {animate: false});
  };
  const pin = (name, kind, label) => L.divIcon({
    className: 'campus-pin-wrapper', iconSize: [46, 46], iconAnchor: [23, 23],
    html: `<span class="campus-pin ${kind}">${icon(name, 20)}</span><span class="campus-pin-label">${ctx.escape(label)}</span>`,
  });

  function drawPins() {
    if (!markers) return;
    markers.clearLayers();
    if (!pickup) return;
    const ownLocation = group?.locations?.find(location => location.mine);
    const ownPoint = ownLocation && [ownLocation.lat, ownLocation.lng];
    const from = ownPoint && map.distance(ownPoint, pickup.position) < 10000 ?
      ownPoint : points[current?.stop]?.position;
    if (from && from !== pickup.position) {
      L.polyline([from, pickup.position], {color: '#fff', weight: 8, interactive: false}).addTo(markers);
      L.polyline([from, pickup.position], {color: '#6441e8', weight: 4, dashArray: '6 9'})
        .bindTooltip('Straight-line overview').addTo(markers);
      if (from !== ownPoint) {
        L.marker(from, {icon: pin(points[current.stop].icon, 'origin', 'Arrival area'), interactive: false}).addTo(markers);
      }
    }
    L.marker(pickup.position, {icon: pin(pickup.icon, 'pickup', 'Pickup area'), interactive: false}).addTo(markers);
    for (const location of group?.locations || []) {
      L.marker([location.lat, location.lng], {
        icon: pin('user', 'peer', location.mine ? 'You' : location.alias), interactive: false,
      }).addTo(markers);
    }
  }

  function update(next) {
    const previousPickup = pickup;
    const previousPins = group?.locations?.length;
    current = next;
    group = next?.group?.state === 'agreed' && next.state === 'agreed' ? next.group : null;
    const stop = next?.group?.stop || next?.bus?.stop_id || next?.stop;
    pickup = stop === 'COMMON' && ctx.mode !== 'replay' ? null : points[stop];
    get('.campus-map-pill span').textContent = pickup?.name || 'Patna, Bihar';
    directions.hidden = !pickup || stop === 'COMMON';
    if (!directions.hidden) {
      directions.href = 'https://www.google.com/maps/dir/?api=1&destination=' + encodeURIComponent(pickup.position.join(','));
      directions.title = 'Open directions to the arrival area. Check the meeting card for the exact pickup.';
    }
    share.hidden = !group;
    const active = group?.locations?.some(location => location.mine);
    share.innerHTML = active ? `${icon('locate-off', 16)} Stop sharing` :
      `${icon('locate-fixed', 16)} ${ctx.mode === 'replay' ? 'Share demo location' : 'Share location · 5 min'}`;
    share.title = active ? 'Remove your pin from the group map' : 'Show a location pin to this agreed group for five minutes';
    drawPins();
    if (previousPickup !== pickup || previousPins !== group?.locations?.length) center();
  }

  async function shareLocation() {
    if (!group || sharing) return;
    const {id, version, locations = []} = group;
    sharing = share.disabled = true;
    try {
      const body = {version};
      if (locations.some(location => location.mine)) body.stopSharing = true;
      else if (ctx.mode === 'replay') {
        const [lat, lng] = target();
        Object.assign(body, {lat: lat + 0.0016, lng: lng - 0.0022});
      } else {
        const {coords} = await new Promise((resolve, reject) => {
          if (!navigator.geolocation) return reject(new Error('Location is unavailable on this device.'));
          navigator.geolocation.getCurrentPosition(resolve,
            () => reject(new Error('Could not access your location.')), {timeout: 10000});
        });
        if (closed || group?.id !== id || group?.version !== version) return;
        Object.assign(body, {lat: coords.latitude, lng: coords.longitude});
      }
      const result = await ctx.api('/groups/' + encodeURIComponent(id) + '/location', 'POST', body);
      if (!closed) {
        if (result?.group) update(result);
        ctx.toast(body.stopSharing ? 'Location sharing stopped' : 'Location shared for 5 minutes');
        ctx.refresh();
      }
    } catch (error) {
      if (!closed) ctx.toast(error.message || 'Could not update location sharing');
    } finally {
      sharing = share.disabled = false;
    }
  }

  root.addEventListener('click', onClick);
  function onClick(event) {
    const action = event.target.closest('[data-map-action]')?.dataset.mapAction;
    if (action === 'share') shareLocation();
    if (!map) return;
    if (action === 'center') center();
    if (action === 'in') map.zoomIn();
    if (action === 'out') map.zoomOut();
  }

  update(plan);
  let observer;
  ready.then(leaflet => {
    if (closed || !leaflet) return;
    L = leaflet;
    map = L.map(host, {zoomControl: false, attributionControl: false, scrollWheelZoom: false, zoomSnap: 0.5, minZoom: 9, maxZoom: 19});
    map.createPane('illustration').style.zIndex = 250;
    const basemap = L.imageOverlay(asset('./vendor/patna-map.svg'), bounds, {
      interactive: false, pane: 'illustration',
    }).addTo(map);
    let tiles, needsTiles = false, labelData = [];
    const labels = L.layerGroup().addTo(map);
    function drawLabels() {
      labels.clearLayers();
      if (needsTiles) return;
      for (const [position, name, category, glyph, minZoom] of labelData) {
        if (map.getZoom() < minZoom || (pickup && map.distance(position, pickup.position) < 650)) continue;
        if (category === 'city' && map.getZoom() > 14.5) continue;
        const badge = L.divIcon({
          className: 'campus-map-poi', iconSize: [150, 20], iconAnchor: [75, 10],
          html: `<span class="${category}">${glyph ? icon(glyph, 13) : ''}${ctx.escape(name)}</span>`,
        });
        L.marker(position, {icon: badge, interactive: false, keyboard: false, zIndexOffset: -500}).addTo(labels);
      }
    }
    let failed = false;
    function showOutsideCoverage() {
      const extent = L.latLngBounds(bounds);
      const visible = map.getBounds();
      needsTiles = failed || !extent.intersects(visible) ||
        (!extent.contains(visible) && map.getZoom() < 13);
      if (needsTiles && !tiles) {
        const template = window.CAMPUS_TILE_URL || 'https://tile.openstreetmap.org/{z}/{x}/{y}.png';
        tiles = L.tileLayer(template, {maxNativeZoom: 19, keepBuffer: 1, className: 'campus-map-tiles',
          referrerPolicy: 'strict-origin-when-cross-origin'});
      }
      if (needsTiles) {
        tiles.addTo(map);
        basemap.setOpacity(0);
      } else {
        tiles?.remove();
        basemap.setOpacity(1);
      }
      drawLabels();
    }
    basemap.on('error', () => {
      failed = true;
      showOutsideCoverage();
    });
    map.on('moveend', showOutsideCoverage);
    fetch(asset('./vendor/patna-labels.json'))
      .then(response => response.ok ? response.json() : [])
      .then(data => {
        if (!closed) {
          labelData = data;
          drawLabels();
        }
      })
      .catch(() => {});
    markers = L.layerGroup().addTo(map);
    center();
    drawPins();
    observer = new ResizeObserver(() => map.invalidateSize());
    observer.observe(host);
  });

  function cleanup() {
    closed = true;
    observer?.disconnect();
    map?.remove();
    root.removeEventListener('click', onClick);
  }
  cleanup.update = update;
  return cleanup;
}
