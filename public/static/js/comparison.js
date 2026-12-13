let c1, c2;
api('/api/villages').then(v => { $('#vs').innerHTML = v.map(x => `<option>${x.village}</option>`).join(''); });
$('#rnd').onclick = () => { const o = $$('#vs option'); o.forEach(x => x.selected = false); while ($$('#vs option:checked').length < 3) o[Math.floor(Math.random() * o.length)].selected = true; };
$('#go').onclick = async () => {
  const sel = $$('#vs option:checked').map(o => o.value);
  if (sel.length < 2 || sel.length > 5) return toast('Select between 2 and 5 villages.', 'err');
  const b = $('#go'); busy(b, true);
  try {
    const r = (await post('/api/compare', {villages: sel})).rows; $('#out').hidden = false; c1 && c1.destroy(); c2 && c2.destroy();
    c1 = new Chart($('#ct'), {type: 'bar', data: {labels: r.map(x => x.village), datasets: [{data: r.map(x => x.pred), backgroundColor: r.map(x => CATCOL[x.category]), borderRadius: 8}]}, options: {plugins: {legend: {display: false}}, scales: {y: {title: {display: true, text: 'Minutes'}, beginAtZero: true}}}});
    c2 = new Chart($('#cd'), {type: 'bar', data: {labels: r.map(x => x.village), datasets: [{label: 'Distance (km)', data: r.map(x => x.distance_km), backgroundColor: COL.navy, borderRadius: 6}, {label: 'Facilities nearby', data: r.map(x => x.facilities_nearby), backgroundColor: COL.teal, borderRadius: 6}, {label: 'Doctors', data: r.map(x => x.doctors), backgroundColor: COL.mint, borderRadius: 6}]}});
    $('#tb').innerHTML = '<tr><th>Village</th><th>Distance (km)</th><th>Population</th><th>Facilities</th><th>Doctors</th><th>Predicted time</th><th>Category</th></tr>' +
      r.map(x => `<tr><td><b>${x.village}</b></td><td>${x.distance_km}</td><td>${x.population}</td><td>${x.facilities_nearby}</td><td>${x.doctors ?? 'n/a'}</td><td>${x.pred} min</td><td><span class="badge ${x.category}">${x.category}</span></td></tr>`).join('');
  } catch (e) {} finally { busy(b, false); }
};
