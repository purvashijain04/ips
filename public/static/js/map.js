const map = L.map('map').setView([12.8, 77.1], 8);
L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {attribution: '&copy; OpenStreetMap contributors', maxZoom: 18}).addTo(map);
const vLayer = L.layerGroup().addTo(map), fLayer = L.layerGroup().addTo(map); let villages = [];
function draw() {
  vLayer.clearLayers(); const on = $$('[data-c]').filter(c => c.checked).map(c => c.dataset.c); let n = 0;
  villages.filter(v => v.lat != null && v.lon != null && on.includes(v.category)).forEach(v => { n++;
    L.circleMarker([v.lat, v.lon], {radius: 6, color: '#fff', weight: 1.5, fillColor: CATCOL[v.category], fillOpacity: .9}).addTo(vLayer)
      .bindPopup(`<b>${v.village}</b> <i>(sample)</i><br>Category: <b style="color:${CATCOL[v.category]}">${v.category}</b><br>Predicted travel time: <b>${v.pred} min</b><br>Distance: ${v.distance_km} km<br>Population: ${v.population}<br>Facilities nearby: ${v.facilities_nearby}<br>Doctors: ${v.doctors ?? 'n/a'}<br>Road: ${v.road_condition ?? 'n/a'} &middot; Transport: ${v.transport_availability ?? 'n/a'}`); });
  $('#cnt').textContent = n + ' villages shown';
}
Promise.all([api('/api/villages'), api('/api/facilities')]).then(([v, f]) => {
  villages = v; draw();
  const icon = L.divIcon({className: '', html: '<div style="background:#0b1f3a;color:#fff;border-radius:6px;width:24px;height:24px;display:grid;place-items:center;font-weight:700;border:2px solid #fff;box-shadow:0 2px 6px rgba(0,0,0,.3)">+</div>', iconSize: [24, 24]});
  f.forEach(x => L.marker([x.lat, x.lon], {icon}).addTo(fLayer).bindPopup(`<b>${x.facility}</b><br>${x.type}<br><i>Demo facility (synthetic), not a real hospital</i>`));
  const pts = v.filter(x => x.lat != null).map(x => [x.lat, x.lon]); if (pts.length) map.fitBounds(pts, {padding: [20, 20]});
});
$$('[data-c]').forEach(c => c.onchange = draw);
$('#fac').onchange = e => e.target.checked ? fLayer.addTo(map) : map.removeLayer(fLayer);
const lg = L.control({position: 'bottomright'}); lg.onAdd = () => { const d = L.DomUtil.create('div', 'card'); d.style.padding = '10px 14px';
  d.innerHTML = '<b>Accessibility</b><br><span class="dot" style="background:#16a34a"></span> Good &le; 30 min<br><span class="dot" style="background:#f59e0b"></span> Moderate &le; 60 min<br><span class="dot" style="background:#dc2626"></span> Poor &gt; 60 min'; return d; }; lg.addTo(map);
