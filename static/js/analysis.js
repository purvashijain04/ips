let page = 1, pages = 1, charts = [];
async function loadMetrics() {
  const m = await api('/api/metrics'); charts.forEach(c => c.destroy()); charts = [];
  const v = {r2: m.r2, mae: m.mae, rmse: m.rmse, split: m.n_train + ' / ' + m.n_test};
  $$('#mt b').forEach(b => b.textContent = v[b.dataset.k]);
  $('#mnote').textContent = `Computed on ${m.n_test} held-out test rows. Trained ${m.trained_at}. ${m.synthetic ? 'Data source: synthetic demonstration data.' : 'Data source: uploaded dataset.'}`;
  const mx = Math.max(...m.actual_vs_pred.flatMap(p => [p.x, p.y]));
  charts.push(new Chart($('#avp'), {type: 'scatter', data: {datasets: [{label: 'Test villages', data: m.actual_vs_pred, backgroundColor: 'rgba(18,181,166,.65)'},
    {label: 'Perfect prediction', type: 'line', data: [{x: 0, y: 0}, {x: mx, y: mx}], borderColor: COL.navy, borderDash: [6, 6], pointRadius: 0}]},
    options: {scales: {x: {title: {display: true, text: 'Actual travel time (min)'}}, y: {title: {display: true, text: 'Predicted travel time (min)'}}}}}));
  const ent = Object.entries(m.coefficients);
  charts.push(new Chart($('#coef'), {type: 'bar', data: {labels: ent.map(e => e[0]), datasets: [{data: ent.map(e => e[1]), backgroundColor: ent.map(e => e[1] >= 0 ? COL.poor : COL.good), borderRadius: 6}]},
    options: {indexAxis: 'y', plugins: {legend: {display: false}}}}));
}
async function loadData() {
  const d = await api('/api/dataset?page=' + page); pages = d.pages;
  const miss = Object.entries(d.missing).map(([k, v]) => `${k}: ${v}`).join(', ') || 'none';
  $('#dinfo').innerHTML = `<b>${d.total}</b> records from <b>${d.source}</b>${d.synthetic ? ' (<b>synthetic demonstration data</b>)' : ''}.<br>Missing values: ${miss}. They are imputed during training and prediction.`;
  $('#dt').innerHTML = '<tr>' + d.columns.map(c => `<th>${c}</th>`).join('') + '</tr>' + d.rows.map(r => '<tr>' + d.columns.map(c => `<td>${r[c] ?? '<i style="color:#dc2626">missing</i>'}</td>`).join('') + '</tr>').join('');
  $('#pg').textContent = `Page ${d.page} of ${d.pages}`;
}
$('#pv').onclick = () => { if (page > 1) { page--; loadData(); } };
$('#nx').onclick = () => { if (page < pages) { page++; loadData(); } };
$('#upb').onclick = async () => {
  const f = $('#up').files[0]; if (!f) return toast('Choose a CSV file first.', 'err');
  const fd = new FormData(); fd.append('file', f); const b = $('#upb'); busy(b, true);
  try { const r = await api('/api/upload', {method: 'POST', body: fd});
    $('#upmsg').innerHTML = `<b style="color:var(--good)">Valid.</b> ${r.valid_rows} of ${r.rows} rows usable (${r.dropped} dropped). Missing: ${Object.entries(r.missing).map(e => e.join(': ')).join(', ') || 'none'}. ${r.message}`;
    $('#rt').disabled = false; toast('Dataset validated.'); } catch (e) {} finally { busy(b, false); }
};
async function retrain(src) { try { const r = await post('/api/retrain', {source: src}); toast(`Retrained: R2 ${r.r2}, MAE ${r.mae}, RMSE ${r.rmse}`); page = 1; loadMetrics(); loadData(); } catch (e) {} }
$('#rt').onclick = () => retrain('uploaded'); $('#rs').onclick = () => retrain('sample');
loadMetrics(); loadData();
