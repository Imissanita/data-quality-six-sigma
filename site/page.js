const total = DATA.defects.reduce((a, d) => a + d.defects, 0);
const found = DATA.defects.filter(d => d.defects > 0).sort((a, b) => b.defects - a.defects);
$('intro').textContent = `${DATA.defects.length} rules checked ${fmt(DATA.orders)} orders from a Brazilian online shop and found ${fmt(total)} defects. ` +
  `That is ${fmt(DATA.dpmo)} per million checks, or a sigma level of ${fmt(DATA.sigma, 2)}.`;

let running = 0;
const cumulative = found.map(d => 100 * (running += d.defects) / total);
new Chart($('pareto'), {
  data: { labels: found.map(d => d.rule), datasets: [
    { type: 'line', label: 'Cumulative %', data: cumulative, yAxisID: 'pct', borderColor: css('--second'), backgroundColor: css('--second') },
    { type: 'bar', label: 'Defects', data: found.map(d => d.defects), backgroundColor: css('--main') }] },
  options: { scales: { y: axis('Defects'), pct: axis('Cumulative %', { position: 'right', max: 100, grid: { drawOnChartArea: false } }) } }
});
fill('rules', ['Rule', 'Problem', 'Defects', 'Per million'],
  found.map(d => [d.rule, d.description, fmt(d.defects), fmt(d.dpmo)]), [2, 3]);

// p-chart: average rate +- 3 standard deviations, for each week's own size
found.filter(d => DATA.weekly[d.rule]).forEach(d => $('rule').add(new Option(d.description, d.rule)));
const line = (label, colour, more = {}) => ({ label, data: [], borderColor: colour, backgroundColor: colour, pointRadius: 0, borderWidth: 2, ...more });
const pchart = new Chart($('pchart'), {
  type: 'line',
  data: { labels: [], datasets: [
    line('Out of control', css('--second'), { showLine: false, pointRadius: 6 }),
    line('Weekly rate', css('--main'), { pointRadius: 2 }),
    line('Limits', '#8fa3ad', { borderDash: [5, 4], stepped: 'middle' }),
    line('Lower limit', '#8fa3ad', { borderDash: [5, 4], stepped: 'middle' })] },
  options: { interaction: { mode: 'index', intersect: false }, scales: { x: { ticks: { maxTicksLimit: 9 } }, y: axis('Orders with the problem (%)') },
    plugins: { legend: { labels: { filter: i => i.text !== 'Lower limit' } },
      tooltip: { callbacks: { label: c => `${c.dataset.label}: ${fmt(c.parsed.y, 2)}%` } } } }
});
function showWeeks() {
  const weeks = DATA.weekly[$('rule').value];
  const n = weeks.reduce((a, w) => a + w[1], 0), p = weeks.reduce((a, w) => a + w[2], 0) / n;
  const rows = weeks.map(([week, size, bad]) => {
    const spread = 3 * Math.sqrt(p * (1 - p) / size), rate = bad / size;
    const upper = Math.min(1, p + spread), lower = Math.max(0, p - spread), judged = size * p >= 5;
    return { week, rate, upper, lower, judged, high: judged && rate > upper, low: judged && rate < lower };
  });
  pchart.data.labels = rows.map(r => r.week);
  const set = (i, f) => { pchart.data.datasets[i].data = rows.map(r => { const v = f(r); return v === null ? null : 100 * v; }); };
  set(0, r => r.high || r.low ? r.rate : null); set(1, r => r.rate); set(2, r => r.upper); set(3, r => r.lower);
  pchart.update();
  const judged = rows.filter(r => r.judged).length;
  $('weeks').textContent = judged ? `${rows.filter(r => r.high).length} of ${judged} weeks are too high and ${rows.filter(r => r.low).length} are unusually low.`
    : 'This problem is too rare to judge single weeks.';
}
$('rule').addEventListener('input', showWeeks);
showWeeks();

const LEVEL = { High: 3, Medium: 2, Low: 1 }, SCORES = ['severity', 'occurrence', 'detection'];
const risks = DATA.fmea.map(r => ({ ...r }));
function priority(r) {
  const row = DATA.priority.find(([s, o, d]) => r.severity >= s && r.occurrence >= o && r.detection >= d);
  return row ? row[3] : 'Low';
}
function showRanking(focus) {
  risks.forEach(r => { r.rpn = r.severity * r.occurrence * r.detection; r.level = priority(r); });
  risks.sort((a, b) => b.rpn - a.rpn);
  risks.forEach(r => {
    r.against = risks.filter(x => (x.rpn < r.rpn && LEVEL[x.level] > LEVEL[r.level]) || (x.rpn > r.rpn && LEVEL[x.level] < LEVEL[r.level])).map(x => x.rule);
  });
  fill('fmea', ['Problem', 'Severity', 'Occurrence', 'Detection', 'RPN', 'Priority', 'Ranked differently from'], risks.map(r => [
    `${r.rule} ${r.description}`,
    ...SCORES.map(key => {
      const input = document.createElement('input');
      Object.assign(input, { type: 'number', min: 1, max: 10, step: 1, value: r[key], id: r.rule + key });
      input.style.width = '4rem';
      input.setAttribute('aria-label', `${key} of ${r.description}`);
      input.addEventListener('change', () => {
        r[key] = Math.min(10, Math.max(1, Math.round(+input.value) || 1));
        showRanking(input.id);
      });
      return input;
    }),
    r.rpn, r.level, r.against.join(', ')]), [4]);
  const different = risks.filter(r => r.against.length).length;
  $('disagree').textContent = `${different} of ${risks.length} risks are ranked differently by the two methods.`;
  if (focus) $(focus).focus();
}
showRanking();
