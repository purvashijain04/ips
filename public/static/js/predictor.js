const form = $('#pf'); let scChart;
const val = () => Object.fromEntries(new FormData(form).entries());
function clientErrors(d) {
  const e = [];
  [['population', 1, 'Population'], ['distance_km', 0, 'Distance'], ['facilities_nearby', 0, 'Facilities nearby'], ['doctors', 0, 'Doctors']]
    .forEach(([k, min, l]) => { if (d[k] === '' || isNaN(d[k]) || +d[k] < min) e.push(l + ' is required and must be at least ' + min + '.'); });
  return e;
}
$('#ex').onclick = () => { Object.entries({village: 'Sample Village', population: 1800, distance_km: 22, facilities_nearby: 0, doctors: 1, road_condition: 'Poor', transport_availability: 'Low', public_transport: 'No', income: 9000}).forEach(([k, v]) => form.elements[k].value = v); };
form.onsubmit = async ev => {
  ev.preventDefault(); const d = val(), er = clientErrors(d);
  if (er.length) return toast(er[0], 'err');
  const btn = form.querySelector('button[type=submit]'); busy(btn, true);
  try { render(await post('/api/predict', d)); } catch (e) {} finally { busy(btn, false); }
};
function render(r) {
  const pos = Math.min(r.minutes / 90, 1) * 100, mx = Math.max(...r.factors.map(f => Math.abs(f.minutes)), 1);
  $('#res').innerHTML = `<div class="card"><span class="badge ${r.category}">${r.category} accessibility</span>
  <p style="margin:14px 0 0;color:var(--muted)">Estimated travel time to nearest facility</p><div class="big">${r.minutes}<small style="font-size:1.2rem"> min</small></div>
  <div class="meter"><i style="left:calc(${pos}% - 3px)"></i></div><small style="color:var(--muted)">0 &mdash; 30 good &mdash; 60 moderate &mdash; 90+ min</small>
  <h4 style="margin-top:22px">Major contributing factors</h4><small style="color:var(--muted)">Minutes added (+) or saved (&minus;) versus an average village</small>
  ${r.factors.map(f => `<div class="bar-row"><span>${f.factor}</span><div><i style="${f.minutes >= 0 ? 'left:50%;background:var(--poor)' : 'right:50%;background:var(--good)'};width:${Math.abs(f.minutes) / mx * 50}%"></i></div><b>${f.minutes > 0 ? '+' : ''}${f.minutes}</b></div>`).join('')}
  <h4 style="margin-top:22px">Recommendations</h4>${r.recommendations.map(x => `<div class="rec"><i class="bi ${x.icon}"></i><div><b>${x.title}</b><p>${x.text}</p></div></div>`).join('')}
  ${r.synthetic ? '<p style="font-size:.78rem;color:var(--muted)">Model trained on synthetic demonstration data; not medically validated.</p>' : ''}</div>`;
  $('#res').scrollIntoView({behavior: 'smooth', block: 'nearest'});
}
$('#sim').onclick = async () => {
  const d = val(), er = clientErrors(d); if (er.length) return toast('Fill in the baseline village details above first. ' + er[0], 'err');
  const btn = $('#sim'); busy(btn, true);
  try {
    const r = await post('/api/simulate', {base: d, custom: {add_fac: $('#s_fac').value, add_doc: $('#s_doc').value, distance_km: $('#s_dist').value,
      road_condition: $('#s_road').value, transport_availability: $('#s_tr').value, public_transport: $('#s_pub').value}});
    scChart && scChart.destroy();
    scChart = new Chart($('#sc'), {type: 'bar', data: {labels: r.scenarios.map(s => s.label), datasets: [{data: r.scenarios.map(s => s.minutes), backgroundColor: r.scenarios.map(s => CATCOL[s.category]), borderRadius: 8}]},
      options: {indexAxis: 'y', plugins: {legend: {display: false}, tooltip: {callbacks: {label: c => c.raw + ' min (' + r.scenarios[c.dataIndex].category + ')'}}}, scales: {x: {title: {display: true, text: 'Predicted travel time (min)'}}}}});
    $('#simnote').textContent = r.note;
  } catch (e) {} finally { busy(btn, false); }
};
