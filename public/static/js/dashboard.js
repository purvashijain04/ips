api('/api/stats').then(s => {
  $('#note').hidden = !s.synthetic;
  $$('#kpis b').forEach(b => countUp(b, s[b.dataset.k], Number.isInteger(s[b.dataset.k]) ? 0 : 1));
  new Chart($('#c1'), {type: 'bar', data: {labels: s.pop_fac.labels, datasets: [{label: 'Avg facilities nearby', data: s.pop_fac.values, backgroundColor: COL.teal, borderRadius: 8}]},
    options: {scales: {x: {title: {display: true, text: 'Village population'}}, y: {title: {display: true, text: 'Facilities nearby'}, beginAtZero: true}}}});
  new Chart($('#c2'), {type: 'scatter', data: {datasets: [{label: 'Village', data: s.dist_time, backgroundColor: 'rgba(18,181,166,.6)'}]},
    options: {scales: {x: {title: {display: true, text: 'Distance to hospital (km)'}}, y: {title: {display: true, text: 'Predicted travel time (min)'}}}, plugins: {legend: {display: false}}}});
  new Chart($('#c3'), {type: 'doughnut', data: {labels: Object.keys(s.categories), datasets: [{data: Object.values(s.categories), backgroundColor: [COL.good, COL.mod, COL.poor]}]},
    options: {cutout: '62%', plugins: {legend: {position: 'bottom'}}}});
  new Chart($('#c4'), {type: 'bar', data: {labels: s.transport.labels.map(l => l + ' transport').concat(s.transport.public_labels),
    datasets: [{label: 'Avg predicted travel time (min)', data: s.transport.values.concat(s.transport.public_values), backgroundColor: [COL.good, COL.mod, COL.poor, COL.mint, COL.navy], borderRadius: 8}]},
    options: {plugins: {legend: {display: false}}, scales: {y: {beginAtZero: true, title: {display: true, text: 'Minutes'}}}}});
});
