/* FinLens 前端交互：调用后端 API 并用 ECharts 呈现报告 */
const $ = (id) => document.getElementById(id);
const charts = [];
let currentMarket = 'A股';

/* ---------- 交互 ---------- */
document.querySelectorAll('.tab').forEach(tab => tab.addEventListener('click', () => {
  document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
  document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
  tab.classList.add('active');
  $(tab.dataset.tab === 'stock' ? 'stock-form' : 'upload-form').classList.add('active');
  hideError();
}));

document.querySelectorAll('.seg').forEach(seg => seg.addEventListener('click', () => {
  document.querySelectorAll('.seg').forEach(s => s.classList.remove('active'));
  seg.classList.add('active');
  currentMarket = seg.dataset.market;
}));

const fileInput = $('excel-file');
const drop = $('file-drop');
drop.addEventListener('click', () => fileInput.click());
drop.addEventListener('dragover', e => { e.preventDefault(); drop.style.borderColor = '#2f6fd0'; });
drop.addEventListener('dragleave', () => { drop.style.borderColor = ''; });
drop.addEventListener('drop', e => {
  e.preventDefault(); drop.style.borderColor = '';
  if (e.dataTransfer.files.length) { fileInput.files = e.dataTransfer.files; updateFileName(); }
});
fileInput.addEventListener('change', updateFileName);
function updateFileName() { $('file-name').textContent = fileInput.files[0]?.name || '点击选择文件，或将 Excel 拖到此处'; }

function showError(msg) { $('error-box').textContent = msg; $('error-box').classList.remove('hidden'); }
function hideError() { $('error-box').classList.add('hidden'); }
function setLoading(on) {
  $('loading').classList.toggle('hidden', !on);
  $('stock-submit').disabled = on; $('upload-submit').disabled = on;
}

/* ---------- 请求 ---------- */
async function callApi(url, options) {
  const res = await fetch(url, options);
  const text = await res.text();
  let data; try { data = JSON.parse(text); } catch { throw new Error('服务器返回了非 JSON 内容'); }
  if (!res.ok) throw new Error(data.detail || `请求失败 (${res.status})`);
  return data;
}

$('stock-form').addEventListener('submit', async e => {
  e.preventDefault(); hideError();
  const code = $('stock-code').value.trim();
  if (!code) return showError('请输入股票代码');
  setLoading(true);
  try {
    const report = await callApi('/api/analyze/stock', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ code, market: currentMarket, periods: Number($('period-count').value) }),
    });
    renderReport(report);
  } catch (err) { showError(err.message); }
  finally { setLoading(false); }
});

$('upload-form').addEventListener('submit', async e => {
  e.preventDefault(); hideError();
  if (!fileInput.files.length) return showError('请先选择 Excel 文件，或点击上方链接下载模板');
  setLoading(true);
  const body = new FormData();
  body.append('file', fileInput.files[0]);
  body.append('company_name', $('company-name').value.trim() || '上传企业');
  body.append('currency', $('currency').value.trim() || 'CNY');
  try {
    const report = await callApi('/api/analyze/upload', { method: 'POST', body });
    renderReport(report);
  } catch (err) { showError(err.message); }
  finally { setLoading(false); }
});

/* ---------- 渲染 ---------- */
const fmtPct = v => v === null || v === undefined ? '—' : (v * 100).toFixed(1) + '%';
const fmtNum = v => v === null || v === undefined ? '—' : Number(v).toFixed(2);
const fmtYi = v => v === null || v === undefined ? '—' : (v / 1e8).toFixed(2);

function renderReport(report) {
  $('report-section').classList.remove('hidden');
  $('nav-report').classList.remove('hidden');
  const m = report.meta;
  $('report-meta').textContent = `${m.name} · ${m.code} · ${m.market} · ${m.period_count} 期 · 截至 ${m.latest_period} · ${m.source}`;
  $('overall-score').textContent = report.overall_score ?? '—';
  $('disclaimer').textContent = report.disclaimer;

  const dims = $('dim-scores'); dims.innerHTML = '';
  for (const [name, score] of Object.entries(report.scores)) {
    const row = document.createElement('div'); row.className = 'dim-row';
    row.innerHTML = `<span>${name}</span><div class="dim-bar"><i style="width:${score ?? 0}%"></i></div><b>${score ?? '—'}</b>`;
    dims.appendChild(row);
  }

  $('summary-list').innerHTML = report.summary.map(s => `<li>${escapeHtml(s)}</li>`).join('');
  renderRatioTable(report);
  renderFlags(report.redflags);
  renderRawTable(report.raw_statements);
  renderCharts(report);
  $('report-section').scrollIntoView({ behavior: 'smooth' });
}

function escapeHtml(s) { return String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c])); }

const RATIO_ROWS = [
  ['营业收入同比', 'revenue_yoy', 'pct'], ['归母净利润同比', 'profit_yoy', 'pct'],
  ['毛利率', 'gross_margin', 'pct'], ['净利率', 'net_margin', 'pct'], ['ROE', 'roe', 'pct'], ['ROA', 'roa', 'pct'],
  ['总资产周转率(次)', 'asset_turnover', 'num'], ['权益乘数(倍)', 'equity_multiplier', 'num'],
  ['流动比率(倍)', 'current_ratio', 'num'], ['速动比率(倍)', 'quick_ratio', 'num'],
  ['资产负债率', 'debt_ratio', 'pct'], ['利息保障倍数', 'interest_coverage', 'num'],
  ['应收周转率(次)', 'ar_turnover', 'num'], ['存货周转率(次)', 'inventory_turnover', 'num'],
  ['经营现金流/净利润', 'ocf_to_profit', 'num'], ['自由现金流(亿)', 'fcf', 'yi'],
];

function tableHtml(rows, labels, periods, valueFn) {
  const head = `<thead><tr><th>指标</th>${periods.map(p => `<th>${p}</th>`).join('')}</tr></thead>`;
  const body = rows.map(([label, key, type]) =>
    `<tr><td>${label}</td>${labels.map((_, i) => `<td>${valueFn(key, i, type)}</td>`).join('')}</tr>`).join('');
  return head + `<tbody>${body}</tbody>`;
}

function renderRatioTable(report) {
  const periods = report.chart.periods.slice().reverse();
  $('ratio-table').innerHTML = tableHtml(RATIO_ROWS, periods, periods, (key, i, type) => {
    const v = report.ratios[report.ratios.length - 1 - i]?.[key];
    return type === 'pct' ? fmtPct(v) : type === 'yi' ? fmtYi(v) : fmtNum(v);
  });
}

const RAW_ROWS = [
  ['营业收入', 'revenue', 'yi'], ['营业成本', 'operating_cost', 'yi'], ['毛利', 'gross_profit', 'yi'],
  ['营业利润', 'operating_profit', 'yi'], ['归母净利润', 'net_profit', 'yi'],
  ['资产总计', 'total_assets', 'yi'], ['流动资产', 'current_assets', 'yi'], ['货币资金', 'cash', 'yi'],
  ['应收账款', 'accounts_receivable', 'yi'], ['存货', 'inventory', 'yi'],
  ['负债合计', 'total_liabilities', 'yi'], ['流动负债', 'current_liabilities', 'yi'],
  ['短期借款', 'short_term_debt', 'yi'], ['长期借款', 'long_term_debt', 'yi'],
  ['股东权益', 'equity', 'yi'], ['商誉', 'goodwill', 'yi'],
  ['经营现金流净额', 'operating_cashflow', 'yi'], ['资本开支', 'capex', 'yi'],
];

function renderRawTable(rows) {
  const periods = rows.map(p => p.period).reverse();
  $('raw-table').innerHTML = tableHtml(RAW_ROWS, periods, periods, (key, i) => fmtYi(rows[rows.length - 1 - i]?.[key]));
}

function renderFlags(flags) {
  $('flag-count').textContent = `共 ${flags.length} 项`;
  const box = $('flags-list');
  if (!flags.length) { box.innerHTML = '<div class="no-flag">未触发规则库中的异常信号，仍需结合年报附注人工复核。</div>'; return; }
  const names = { high: '高风险', medium: '中风险', low: '提示' };
  box.innerHTML = flags.map(f => `<div class="flag ${f.severity}">
    <div class="flag-top"><span>${escapeHtml(f.title)} · ${f.period}</span><span class="badge ${f.severity}">${names[f.severity]}</span></div>
    <p>${escapeHtml(f.detail)}</p><p class="sugg">核查建议：${escapeHtml(f.suggestion)}</p></div>`).join('');
}

function renderCharts(report) {
  charts.forEach(c => c.dispose()); charts.length = 0;
  const c = report.chart;
  const periods = c.periods;
  const yi = arr => (arr || []).map(v => v === null ? null : +(v / 1e8).toFixed(2));
  const pct = arr => (arr || []).map(v => v === null ? null : +(v * 100).toFixed(2));
  const base = { backgroundColor: 'transparent', textStyle: { fontFamily: 'PingFang SC, Microsoft YaHei, sans-serif' } };

  const radar = echarts.init($('radar'));
  radar.setOption({ ...base, radar: { radius: '68%', indicator: Object.keys(report.scores).map(k => ({ name: k, max: 100 })), axisName: { color: '#66778c', fontSize: 11 }, splitLine: { lineStyle: { color: '#e2e9f0' } }, splitArea: { areaStyle: { color: ['#fbfcfe', '#f5f8fc'] } } },
    series: [{ type: 'radar', data: [{ value: Object.values(report.scores).map(v => v ?? 0), name: '评分', areaStyle: { color: 'rgba(47,111,208,.22)' }, lineStyle: { color: '#2f6fd0' }, itemStyle: { color: '#2f6fd0' } }] }] });
  charts.push(radar);

  const trend = echarts.init($('chart-trend'));
  trend.setOption({ ...base, tooltip: { trigger: 'axis' }, legend: { bottom: 0, textStyle: { fontSize: 11 } }, grid: { left: 48, right: 16, top: 24, bottom: 38 },
    xAxis: { type: 'category', data: periods, axisLabel: { fontSize: 10 } }, yAxis: { type: 'value', name: '亿元' },
    series: [
      { name: '营业收入', type: 'bar', data: yi(c.revenue), itemStyle: { color: '#2f6fd0' } },
      { name: '归母净利润', type: 'bar', data: yi(c.net_profit), itemStyle: { color: '#0ea5a4' } },
      { name: '经营现金流', type: 'line', data: yi(c.operating_cashflow), itemStyle: { color: '#d9822b' }, smooth: true },
    ] });
  charts.push(trend);

  const margin = echarts.init($('chart-margin'));
  margin.setOption({ ...base, tooltip: { trigger: 'axis', valueFormatter: v => v + '%' }, legend: { bottom: 0, textStyle: { fontSize: 11 } }, grid: { left: 48, right: 16, top: 24, bottom: 38 },
    xAxis: { type: 'category', data: periods }, yAxis: { type: 'value', name: '%' },
    series: [
      { name: '毛利率', type: 'line', data: pct(c.gross_margin), smooth: true, itemStyle: { color: '#17365d' } },
      { name: '净利率', type: 'line', data: pct(c.net_margin), smooth: true, itemStyle: { color: '#2f6fd0' } },
      { name: 'ROE', type: 'line', data: pct(c.roe), smooth: true, itemStyle: { color: '#0ea5a4' } },
    ] });
  charts.push(margin);

  const risk = echarts.init($('chart-risk'));
  risk.setOption({ ...base, tooltip: { trigger: 'axis' }, legend: { bottom: 0, textStyle: { fontSize: 11 } }, grid: { left: 48, right: 48, top: 24, bottom: 38 },
    xAxis: { type: 'category', data: periods },
    yAxis: [{ type: 'value', name: '资产负债率%', max: 100 }, { type: 'value', name: '现金含量(倍)' }],
    series: [
      { name: '资产负债率%', type: 'bar', data: pct(c.debt_ratio), itemStyle: { color: '#c7d8ee' } },
      { name: '经营现金流/净利润', type: 'line', yAxisIndex: 1, data: c.ocf_to_profit.map(v => v === null ? null : +v.toFixed(2)), smooth: true, itemStyle: { color: '#c0394b' } },
    ] });
  charts.push(risk);
}

window.addEventListener('resize', () => charts.forEach(c => c.resize()));
