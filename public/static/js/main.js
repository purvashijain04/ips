const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
async function api(url, opts = {}) {
  try {
    const r = await fetch(url, opts); const j = await r.json();
    if (!r.ok || j.ok === false) throw new Error((j.errors || ['Request failed.']).join(' '));
    return j;
  } catch (e) { toast(e.message || 'Network error', 'err'); throw e; }
}
const post = (url, body) => api(url, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
function toast(msg, type = 'ok') {
  const box = $('#toasts'), t = document.createElement('div'); t.className = 'toast ' + type; t.textContent = msg;
  box.appendChild(t); setTimeout(() => t.remove(), 4500);
}
function busy(btn, on) { btn.classList.toggle('loading', on); btn.disabled = on; }
function countUp(el, to, dec = 0) {
  const t0 = performance.now(); const step = n => { const p = Math.min((n - t0) / 1200, 1);
    el.textContent = (to * (1 - Math.pow(1 - p, 3))).toLocaleString(undefined, {minimumFractionDigits: dec, maximumFractionDigits: dec}) + (el.dataset.suffix || '');
    if (p < 1) requestAnimationFrame(step); }; requestAnimationFrame(step);
}
const COL = {navy: '#0b1f3a', teal: '#12b5a6', mint: '#99e6da', good: '#16a34a', mod: '#f59e0b', poor: '#dc2626', grey: '#94a3b8'};
const CATCOL = {Good: COL.good, Moderate: COL.mod, Poor: COL.poor};
if (window.Chart) { Chart.defaults.font.family = 'Inter'; Chart.defaults.color = '#51657a'; Chart.defaults.maintainAspectRatio = false; }
window.addEventListener('load', () => setTimeout(() => $('#loader').classList.add('hide'), 250));
$('#burger').onclick = () => $('#links').classList.toggle('open');
const io = new IntersectionObserver(es => es.forEach(e => e.isIntersecting && e.target.classList.add('show')), {threshold: .12});
$$('.reveal').forEach(e => io.observe(e));
