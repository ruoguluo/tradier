/**
 * Tradier Dashboard — Client-Side Application
 * Vanilla JS SPA with Chart.js for visualizations
 */

// ───────── Constants & State ─────────
const API = '/api';
let activeTab = 'dashboard';
let engineRunning = false;
let refreshInterval = null;
let equityChart = null;
let compareBarChart = null;
let compareEquityChart = null;
let candlestickChart = null;
let lastMarketData = null;
let settingsSymbols = [];

// Strategy metadata (descriptions and icons)
const STRATEGY_META = {
  rsi: {
    name: 'RSI Mean Reversion',
    icon: '📉',
    color: '#6366f1',
    desc: 'Buy when RSI crosses above oversold, sell when crossing below overbought. Classic mean-reversion indicator.',
    params: ['rsi_period', 'rsi_overbought', 'rsi_oversold']
  },
  sma_crossover: {
    name: 'SMA Crossover',
    icon: '📊',
    color: '#3b82f6',
    desc: 'Buy when fast SMA crosses above slow SMA (golden cross), sell on death cross.',
    params: ['sma_fast', 'sma_slow']
  },
  macd: {
    name: 'MACD Crossover',
    icon: '⚡',
    color: '#f59e0b',
    desc: 'Buy when MACD line crosses above signal line, sell on crossunder. Uses histogram strength.',
    params: ['macd_fast', 'macd_slow', 'macd_signal']
  },
  bollinger: {
    name: 'Bollinger Bands',
    icon: '🎯',
    color: '#10b981',
    desc: 'Buy on lower band bounce, sell on upper band rejection. Mean-reversion with volatility bands.',
    params: []
  },
  combined: {
    name: 'Combined Multi-Factor',
    icon: '🧠',
    color: '#8b5cf6',
    desc: 'Requires 2+ indicators to align for a signal. Combines RSI, MACD, SMA, and Bollinger Bands.',
    params: []
  },
  momentum: {
    name: 'Momentum Breakout',
    icon: '🚀',
    color: '#ef4444',
    desc: 'Breakout above recent high with 1.5× volume confirmation. Sells on breakdown below support.',
    params: []
  },
  nr4: {
    name: 'NR4 Breakout',
    icon: '📐',
    color: '#14b8a6',
    desc: 'Buy on breakout above NR4 bar high, sell on breakdown below NR4 low. Volatility contraction pattern.',
    params: ['nr4_lookback', 'nr4_breakout_buffer', 'nr4_signal_strength']
  }
};

// ───────── Utility Functions ─────────

function $(selector) { return document.querySelector(selector); }
function $$(selector) { return document.querySelectorAll(selector); }

function formatCurrency(val) {
  if (val == null || isNaN(val)) return '—';
  return '$' + Number(val).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function formatPercent(val) {
  if (val == null || isNaN(val)) return '—';
  return (val * 100).toFixed(2) + '%';
}

function formatNumber(val, decimals = 2) {
  if (val == null || isNaN(val)) return '—';
  return Number(val).toFixed(decimals);
}

async function apiGet(path) {
  try {
    const res = await fetch(API + path);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return await res.json();
  } catch (e) {
    console.error(`API GET ${path} failed:`, e);
    return null;
  }
}

async function apiPost(path, body = {}) {
  try {
    const res = await fetch(API + path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body)
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || `HTTP ${res.status}`);
    }
    return await res.json();
  } catch (e) {
    console.error(`API POST ${path} failed:`, e);
    showToast(e.message, 'error');
    return null;
  }
}

async function apiPut(path, body = {}) {
  try {
    const res = await fetch(API + path, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body)
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return await res.json();
  } catch (e) {
    console.error(`API PUT ${path} failed:`, e);
    showToast(e.message, 'error');
    return null;
  }
}

// ───────── Toast Notifications ─────────

function showToast(message, type = 'info') {
  const container = $('#toast-container');
  const toast = document.createElement('div');
  toast.className = `toast ${type}`;
  toast.innerHTML = `
    <span>${type === 'success' ? '✓' : type === 'error' ? '✕' : 'ℹ'}</span>
    <span>${message}</span>
  `;
  container.appendChild(toast);

  setTimeout(() => {
    toast.style.animation = 'slideOut 0.3s ease forwards';
    setTimeout(() => toast.remove(), 300);
  }, 4000);
}

// ───────── Tab Navigation ─────────

function initTabs() {
  $$('.nav-tab').forEach(tab => {
    tab.addEventListener('click', () => {
      switchTab(tab.dataset.tab);
    });
  });
  // Drawer links
  $$('.drawer-link').forEach(link => {
    link.addEventListener('click', () => {
      switchTab(link.dataset.tab);
      closeDrawer();
    });
  });
  // Init indicator position
  requestAnimationFrame(updateTabIndicator);
}

function switchTab(tabName) {
  activeTab = tabName;
  $$('.nav-tab').forEach(t => t.classList.remove('active'));
  $(`.nav-tab[data-tab="${tabName}"]`)?.classList.add('active');
  $$('.drawer-link').forEach(t => t.classList.remove('active'));
  $(`.drawer-link[data-tab="${tabName}"]`)?.classList.add('active');
  $$('.tab-content').forEach(v => v.classList.remove('active'));
  $(`#view-${tabName}`)?.classList.add('active');
  updateTabIndicator();
  loadTabData(tabName);
}

function updateTabIndicator() {
  const active = $('.nav-tab.active');
  const indicator = $('#nav-tab-indicator');
  if (!active || !indicator) return;
  const tabs = $('#nav-tabs');
  const tabsRect = tabs.getBoundingClientRect();
  const rect = active.getBoundingClientRect();
  indicator.style.left = (rect.left - tabsRect.left) + 'px';
  indicator.style.width = rect.width + 'px';
}

function loadTabData(tabName) {
  switch (tabName) {
    case 'dashboard': loadDashboard(); break;
    case 'strategies': loadStrategies(); break;
    case 'backtests': loadBacktests(); break;
    case 'performance': loadPerformance(); break;
    case 'settings': loadSettings(); break;
    case 'market-data': break;
  }
}

// ───────── Dashboard ─────────

async function loadDashboard() {
  // Load account info
  const account = await apiGet('/account');
  if (account) {
    $('#val-balance').textContent = formatCurrency(account.balance);
    $('#val-buying-power').textContent = formatCurrency(account.buying_power);
  }

  // Load positions
  const positions = await apiGet('/positions');
  renderPositions(positions);

  // Load status
  const status = await apiGet('/status');
  updateEngineStatus(status);

  // Load trades
  const trades = await apiGet('/trades');
  renderRecentTrades(trades);

  // Load performance for P&L metric
  const perf = await apiGet('/performance');
  if (perf) {
    $('#val-total-pnl').textContent = perf.total_pnl || '—';
    const pnlEl = $('#val-total-pnl');
    const pnlText = perf.total_pnl || '';
    if (pnlText.includes('-')) {
      pnlEl.classList.add('negative');
      pnlEl.classList.remove('positive');
    } else if (pnlText !== '—' && pnlText !== '$0.00') {
      pnlEl.classList.add('positive');
      pnlEl.classList.remove('negative');
    }
  }
}

function renderPositions(positions) {
  const container = $('#positions-container');
  if (!positions || Object.keys(positions).length === 0) {
    container.innerHTML = `
      <div class="empty-state">
        <div class="empty-icon">📊</div>
        <div class="empty-title">No positions</div>
        <div class="empty-desc">Start trading to see your open positions here.</div>
      </div>`;
    $('#val-positions').textContent = '0';
    return;
  }

  const entries = Object.entries(positions);
  $('#val-positions').textContent = entries.length;

  container.innerHTML = `<div class="positions-grid">
    ${entries.map(([sym, pos]) => {
      const pnl = pos.unrealized_pnl || 0;
      const pnlClass = pnl >= 0 ? 'positive' : 'negative';
      return `
        <div class="position-card">
          <div class="position-symbol">${sym}</div>
          <div class="position-detail"><span>Quantity</span><span>${pos.quantity}</span></div>
          <div class="position-detail"><span>Avg Entry</span><span>${formatCurrency(pos.avg_entry_price)}</span></div>
          <div class="position-detail"><span>Current</span><span>${formatCurrency(pos.current_price)}</span></div>
          <div class="position-detail"><span>Unrealized P&L</span><span class="${pnlClass}">${formatCurrency(pnl)}</span></div>
        </div>`;
    }).join('')}
  </div>`;
}

function renderRecentTrades(trades) {
  const container = $('#trades-container');
  if (!trades || trades.length === 0) {
    container.innerHTML = `
      <div class="empty-state">
        <div class="empty-icon">📋</div>
        <div class="empty-title">No trades yet</div>
        <div class="empty-desc">Trade history will appear here once you start trading.</div>
      </div>`;
    return;
  }

  const recent = trades.slice(-20).reverse();
  container.innerHTML = `
    <div class="table-wrapper">
      <table>
        <thead>
          <tr>
            <th>Time</th>
            <th>Symbol</th>
            <th>Side</th>
            <th>Qty</th>
            <th>Price</th>
            <th>P&L</th>
          </tr>
        </thead>
        <tbody>
          ${recent.map(t => `
            <tr>
              <td class="cell-mono">${t.timestamp ? new Date(t.timestamp).toLocaleString() : '—'}</td>
              <td><strong>${t.symbol}</strong></td>
              <td><span class="badge ${t.side === 'buy' ? 'badge-buy' : 'badge-sell'}">${t.side.toUpperCase()}</span></td>
              <td class="cell-mono">${t.quantity}</td>
              <td class="cell-mono">${formatCurrency(t.price)}</td>
              <td class="cell-mono ${t.pnl > 0 ? 'cell-positive' : t.pnl < 0 ? 'cell-negative' : ''}">${t.pnl != null ? formatCurrency(t.pnl) : '—'}</td>
            </tr>
          `).join('')}
        </tbody>
      </table>
    </div>`;
}

function updateEngineStatus(status) {
  if (!status) return;

  engineRunning = status.running;
  const badge = $('#engine-status-badge');
  const text = $('#engine-status-text');

  if (status.running) {
    badge.className = 'status-badge running';
    text.textContent = `Trading · ${status.strategy || 'combined'}`;
    $('#btn-start-trading').disabled = true;
    $('#btn-stop-trading').disabled = false;
    startAutoRefresh();
  } else {
    badge.className = 'status-badge idle';
    text.textContent = 'Idle';
    $('#btn-start-trading').disabled = false;
    $('#btn-stop-trading').disabled = true;
    stopAutoRefresh();
  }
}

function startAutoRefresh() {
  if (refreshInterval) return;
  refreshInterval = setInterval(() => {
    if (activeTab === 'dashboard') loadDashboard();
  }, 30000);
}

function stopAutoRefresh() {
  if (refreshInterval) {
    clearInterval(refreshInterval);
    refreshInterval = null;
  }
}

// ───────── Strategies ─────────

async function loadStrategies() {
  const strategies = await apiGet('/strategies');
  const config = await apiGet('/config');
  if (!strategies) return;

  const grid = $('#strategies-grid');
  grid.innerHTML = strategies.map(s => {
    const meta = STRATEGY_META[s.name] || { name: s.name, icon: '📈', color: '#3b82f6', desc: '', params: [] };
    const indicators = config?.indicators || {};

    return `
      <div class="strategy-card" data-strategy="${s.name}">
        <div class="strategy-icon" style="background: ${meta.color}20; color: ${meta.color}">${meta.icon}</div>
        <div class="strategy-name">${meta.name}</div>
        <div class="strategy-desc">${meta.desc}</div>
        ${meta.params.length > 0 ? `
          <div class="strategy-params">
            ${meta.params.map(p => `
              <div class="param-row">
                <span class="param-label">${p.replace(/_/g, ' ')}</span>
                <input class="param-input" data-param="${p}" type="number" step="any" value="${indicators[p] ?? ''}">
              </div>
            `).join('')}
          </div>
        ` : '<div class="strategy-params" style="color: var(--text-muted); font-size: 0.82rem; margin-bottom: 20px;">No configurable parameters</div>'}
        <div class="strategy-actions">
          ${meta.params.length > 0 ? `<button class="btn btn-secondary btn-sm" onclick="saveStrategyParams('${s.name}')">💾 Save</button>` : ''}
          <button class="btn btn-primary btn-sm" onclick="quickBacktest('${s.name}')">🧪 Backtest</button>
        </div>
      </div>
    `;
  }).join('');
}

async function saveStrategyParams(strategyName) {
  const card = $(`.strategy-card[data-strategy="${strategyName}"]`);
  const inputs = card.querySelectorAll('.param-input');
  const updates = {};

  inputs.forEach(inp => {
    const key = inp.dataset.param;
    const val = parseFloat(inp.value);
    if (!isNaN(val)) updates[key] = val;
  });

  const result = await apiPut('/config', { indicators: updates });
  if (result) {
    showToast(`${STRATEGY_META[strategyName]?.name || strategyName} parameters saved`, 'success');
  }
}

function quickBacktest(strategyName) {
  switchTab('backtests');
  $('#bt-strategy').value = strategyName;
}

// ───────── Backtests ─────────

async function loadBacktests() {
  populateStrategySelectors();
  loadBacktestHistory();
}

async function loadBacktestHistory() {
  const backtests = await apiGet('/backtests');
  const grid = $('#backtest-history-grid');

  if (!backtests || backtests.length === 0) {
    grid.innerHTML = `
      <div class="empty-state">
        <div class="empty-icon">🧪</div>
        <div class="empty-title">No backtests saved</div>
        <div class="empty-desc">Run a backtest above to generate results.</div>
      </div>`;
    return;
  }

  grid.innerHTML = backtests.map((bt, i) => {
    const retClass = bt.total_return >= 0 ? 'cell-positive' : 'cell-negative';
    return `
      <div class="backtest-history-card" onclick="viewBacktestDetail('${bt.filename}')">
        <div class="bh-header">
          <span class="bh-symbol">${bt.symbol}</span>
          <span class="bh-strategy">${bt.strategy_name}</span>
        </div>
        <div class="bh-metrics">
          <div class="bh-metric">Return: <span class="${retClass}">${formatPercent(bt.total_return)}</span></div>
          <div class="bh-metric">Trades: <span>${bt.total_trades}</span></div>
          <div class="bh-metric">Win Rate: <span>${formatPercent(bt.win_rate)}</span></div>
          <div class="bh-metric">Sharpe: <span>${formatNumber(bt.sharpe_ratio)}</span></div>
        </div>
      </div>
    `;
  }).join('');
}

async function runBacktest() {
  const strategy = $('#bt-strategy').value;
  const symbol = $('#bt-symbol').value;
  const days = parseInt($('#bt-days').value);
  const capital = parseFloat($('#bt-capital').value);

  if (!strategy || !symbol) {
    showToast('Please fill in all fields', 'error');
    return;
  }

  const btn = $('#btn-run-backtest');
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span> Running...';

  const result = await apiPost('/backtest', { strategy, symbol, days, capital });

  btn.disabled = false;
  btn.innerHTML = '🚀 Run Backtest';

  if (result) {
    showToast('Backtest completed successfully', 'success');
    renderBacktestResult(result);
    loadBacktestHistory();
  }
}

function renderBacktestResult(result) {
  const panel = $('#backtest-result-panel');
  panel.classList.add('visible');

  // Metrics
  const retClass = result.total_return >= 0 ? 'positive' : 'negative';
  const metrics = $('#bt-result-metrics');
  metrics.innerHTML = `
    <div class="metric-card ${result.total_return >= 0 ? 'profit' : 'loss'}">
      <div class="metric-label">Total Return</div>
      <div class="metric-value ${retClass}">${formatPercent(result.total_return)}</div>
    </div>
    <div class="metric-card">
      <div class="metric-label">Final Capital</div>
      <div class="metric-value">${formatCurrency(result.final_capital)}</div>
    </div>
    <div class="metric-card">
      <div class="metric-label">Win Rate</div>
      <div class="metric-value">${formatPercent(result.win_rate)}</div>
    </div>
    <div class="metric-card">
      <div class="metric-label">Total Trades</div>
      <div class="metric-value">${result.total_trades}</div>
    </div>
    <div class="metric-card">
      <div class="metric-label">Max Drawdown</div>
      <div class="metric-value negative">${formatPercent(result.max_drawdown)}</div>
    </div>
    <div class="metric-card">
      <div class="metric-label">Sharpe Ratio</div>
      <div class="metric-value">${formatNumber(result.sharpe_ratio)}</div>
    </div>
    <div class="metric-card">
      <div class="metric-label">Profit Factor</div>
      <div class="metric-value">${formatNumber(result.profit_factor)}</div>
    </div>
    <div class="metric-card">
      <div class="metric-label">Avg Win / Loss</div>
      <div class="metric-value" style="font-size: 1rem;">${formatCurrency(result.avg_win)} / ${formatCurrency(result.avg_loss)}</div>
    </div>
  `;

  // Equity chart
  renderEquityChart(result.equity_curve);

  // Trade log
  const tbody = $('#bt-trades-table');
  if (result.trades && result.trades.length > 0) {
    tbody.innerHTML = result.trades.map(t => `
      <tr>
        <td class="cell-mono">${t.timestamp ? new Date(t.timestamp).toLocaleString() : '—'}</td>
        <td><span class="badge ${t.side === 'BUY' ? 'badge-buy' : 'badge-sell'}">${t.side}</span></td>
        <td class="cell-mono">${t.quantity}</td>
        <td class="cell-mono">${formatCurrency(t.price)}</td>
        <td class="cell-mono ${t.pnl > 0 ? 'cell-positive' : t.pnl < 0 ? 'cell-negative' : ''}">${t.pnl != null ? formatCurrency(t.pnl) : '—'}</td>
      </tr>
    `).join('');
  } else {
    tbody.innerHTML = '<tr><td colspan="5" style="text-align:center;color:var(--text-muted);">No trades</td></tr>';
  }

  // Scroll to result
  panel.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function renderEquityChart(equityCurve) {
  if (!equityCurve || equityCurve.length === 0) return;

  const ctx = $('#bt-equity-chart').getContext('2d');

  if (equityChart) equityChart.destroy();

  const labels = equityCurve.map((e, i) => i);
  const data = equityCurve.map(e => e.equity);
  const initialEquity = data[0];

  // Create gradient
  const gradient = ctx.createLinearGradient(0, 0, 0, 350);
  const finalEquity = data[data.length - 1];
  if (finalEquity >= initialEquity) {
    gradient.addColorStop(0, 'rgba(16, 185, 129, 0.3)');
    gradient.addColorStop(1, 'rgba(16, 185, 129, 0.0)');
  } else {
    gradient.addColorStop(0, 'rgba(239, 68, 68, 0.3)');
    gradient.addColorStop(1, 'rgba(239, 68, 68, 0.0)');
  }

  equityChart = new Chart(ctx, {
    type: 'line',
    data: {
      labels,
      datasets: [{
        label: 'Equity',
        data,
        borderColor: finalEquity >= initialEquity ? '#10b981' : '#ef4444',
        borderWidth: 2,
        backgroundColor: gradient,
        fill: true,
        tension: 0.3,
        pointRadius: 0,
        pointHoverRadius: 4,
        pointHoverBackgroundColor: '#fff',
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: {
        mode: 'index',
        intersect: false
      },
      plugins: {
        legend: { display: false },
        tooltip: {
          backgroundColor: '#1a1f2e',
          borderColor: 'rgba(255,255,255,0.1)',
          borderWidth: 1,
          titleColor: '#e8eaed',
          bodyColor: '#8b8fa3',
          callbacks: {
            label: ctx => formatCurrency(ctx.raw)
          }
        }
      },
      scales: {
        x: {
          display: false
        },
        y: {
          grid: {
            color: 'rgba(255,255,255,0.04)',
            drawBorder: false
          },
          ticks: {
            color: '#585c6e',
            font: { family: 'JetBrains Mono', size: 11 },
            callback: val => '$' + (val / 1000).toFixed(0) + 'k'
          }
        }
      }
    }
  });
}

async function viewBacktestDetail(filename) {
  const data = await apiGet(`/backtests/${encodeURIComponent(filename)}`);
  if (data) {
    renderBacktestResult(data);
    // Scroll to top of panel
    $('#backtest-result-panel').scrollIntoView({ behavior: 'smooth', block: 'start' });
  }
}

// ───────── Compare Strategies ─────────

async function compareAllStrategies() {
  const symbol = $('#cmp-symbol').value.toUpperCase().trim();
  const days = parseInt($('#cmp-days').value);
  const capital = parseFloat($('#cmp-capital').value);

  if (!symbol) {
    showToast('Please enter a symbol', 'error');
    return;
  }

  const btn = $('#btn-compare-all');
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span> Running all strategies...';

  const result = await apiPost('/backtest/compare', { symbol, days, capital });

  btn.disabled = false;
  btn.innerHTML = '⚡ Compare All';

  if (result && result.strategies) {
    showToast(`Compared ${result.strategies.length} strategies on ${symbol} (${result.bars} bars)`, 'success');
    renderCompareResults(result);
    loadBacktestHistory();
  }
}

function renderCompareResults(result) {
  const panel = $('#compare-result-panel');
  panel.classList.add('visible');

  $('#compare-title').textContent = `${result.symbol} — ${result.days}d Comparison · ${result.bars} bars · $${result.capital.toLocaleString()}`;

  const sorted = result.strategies
    .filter(s => !s.error)
    .sort((a, b) => (b.total_return || 0) - (a.total_return || 0));
  const errored = result.strategies.filter(s => s.error);

  // Best strategy callout
  if (sorted.length > 0) {
    const best = sorted[0];
    const meta = STRATEGY_META[best.strategy] || { name: best.strategy, icon: '📈', color: '#3b82f6' };
    const retClass = best.total_return >= 0 ? 'positive' : 'negative';
    $('#best-strategy-callout').innerHTML = `
      <div class="callout-trophy">🏆</div>
      <div class="callout-info">
        <div class="callout-title">${meta.icon} ${meta.name}</div>
        <div class="callout-subtitle">Best performing strategy for ${result.symbol}</div>
        <div class="callout-metrics">
          <div class="callout-stat"><div class="callout-stat-value ${retClass}">${formatPercent(best.total_return)}</div><div class="callout-stat-label">Return</div></div>
          <div class="callout-stat"><div class="callout-stat-value">${formatNumber(best.sharpe_ratio)}</div><div class="callout-stat-label">Sharpe</div></div>
          <div class="callout-stat"><div class="callout-stat-value">${formatPercent(best.win_rate)}</div><div class="callout-stat-label">Win Rate</div></div>
          <div class="callout-stat"><div class="callout-stat-value">${formatCurrency(best.final_capital)}</div><div class="callout-stat-label">Final Capital</div></div>
        </div>
      </div>`;
  }

  // Table with row animation
  const tbody = $('#compare-table-body');
  tbody.innerHTML = sorted.map((s, i) => {
    const meta = STRATEGY_META[s.strategy] || { name: s.strategy, icon: '📈', color: '#3b82f6' };
    const retClass = s.total_return >= 0 ? 'cell-positive' : 'cell-negative';
    const isFirst = i === 0;
    return `
      <tr class="${isFirst ? 'compare-row-best' : ''} compare-row-anim" style="animation-delay: ${i * 0.06}s">
        <td class="cell-mono" style="font-weight: 700; ${isFirst ? 'color: #f59e0b;' : ''}">${isFirst ? '🏆' : ''} #${i + 1}</td>
        <td><span style="color: ${meta.color}; margin-right: 6px;">${meta.icon}</span><strong>${meta.name}</strong></td>
        <td class="cell-mono ${retClass}" style="font-weight: 700;">${formatPercent(s.total_return)}</td>
        <td class="cell-mono">${formatCurrency(s.final_capital)}</td>
        <td class="cell-mono">${s.total_trades}</td>
        <td class="cell-mono">${formatPercent(s.win_rate)}</td>
        <td class="cell-mono">${formatNumber(s.profit_factor)}</td>
        <td class="cell-mono">${formatNumber(s.sharpe_ratio)}</td>
        <td class="cell-mono negative">${formatPercent(s.max_drawdown)}</td>
        <td class="cell-mono cell-positive">${formatCurrency(s.avg_win)}</td>
        <td class="cell-mono cell-negative">${formatCurrency(s.avg_loss)}</td>
      </tr>`;
  }).join('') + errored.map(s => {
    const meta = STRATEGY_META[s.strategy] || { name: s.strategy, icon: '📈' };
    return `<tr style="opacity: 0.5;"><td class="cell-mono">—</td><td>${meta.icon} ${meta.name}</td><td colspan="9" style="color: var(--loss); font-size: 0.82rem;">Error: ${s.error}</td></tr>`;
  }).join('');

  // Bar chart
  renderCompareBarChart(sorted);
  // Equity overlay
  renderCompareEquityCurves(sorted);

  panel.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

// ───────── Performance ─────────

async function loadPerformance() {
  const perf = await apiGet('/performance');
  if (perf) {
    $('#perf-total-trades').textContent = perf.total_trades ?? 0;
    $('#perf-win-rate').textContent = perf.win_rate || '—';
    $('#perf-total-pnl').textContent = perf.total_pnl || '—';
    $('#perf-winning').textContent = perf.winning_trades ?? 0;
    $('#perf-losing').textContent = perf.losing_trades ?? 0;
  }

  // Load trades
  const trades = await apiGet('/trades');
  renderPerformanceTrades(trades);
}

function renderPerformanceTrades(trades) {
  const container = $('#perf-trades-container');
  if (!trades || trades.length === 0) {
    container.innerHTML = `
      <div class="empty-state">
        <div class="empty-icon">📈</div>
        <div class="empty-title">No trades recorded</div>
        <div class="empty-desc">Trade history will appear here after executing trades.</div>
      </div>`;
    return;
  }

  container.innerHTML = `
    <div class="table-wrapper">
      <table>
        <thead>
          <tr>
            <th>Time</th>
            <th>Symbol</th>
            <th>Side</th>
            <th>Qty</th>
            <th>Price</th>
            <th>P&L</th>
            <th>Order ID</th>
          </tr>
        </thead>
        <tbody>
          ${trades.slice().reverse().map(t => `
            <tr>
              <td class="cell-mono">${t.timestamp ? new Date(t.timestamp).toLocaleString() : '—'}</td>
              <td><strong>${t.symbol}</strong></td>
              <td><span class="badge ${t.side === 'buy' ? 'badge-buy' : 'badge-sell'}">${t.side.toUpperCase()}</span></td>
              <td class="cell-mono">${t.quantity}</td>
              <td class="cell-mono">${formatCurrency(t.price)}</td>
              <td class="cell-mono ${t.pnl > 0 ? 'cell-positive' : t.pnl < 0 ? 'cell-negative' : ''}">${t.pnl != null ? formatCurrency(t.pnl) : '—'}</td>
              <td class="cell-mono" style="color: var(--text-muted);">${t.order_id || '—'}</td>
            </tr>
          `).join('')}
        </tbody>
      </table>
    </div>`;
}

// ───────── Strategy Selectors ─────────

function populateStrategySelectors() {
  const strategies = Object.keys(STRATEGY_META);
  const selectors = ['#ctrl-strategy', '#bt-strategy'];

  selectors.forEach(sel => {
    const el = $(sel);
    if (!el || el.options.length > 1) return;
    el.innerHTML = strategies.map(s =>
      `<option value="${s}" ${s === 'combined' ? 'selected' : ''}>${STRATEGY_META[s].name}</option>`
    ).join('');
  });
}

// ───────── Trading Controls ─────────

async function startTrading() {
  const mode = $('#ctrl-mode').value;
  const strategy = $('#ctrl-strategy').value;
  const symbol = $('#ctrl-symbol').value.toUpperCase();
  const interval = parseInt($('#ctrl-interval').value);

  if (!symbol) {
    showToast('Please enter a symbol', 'error');
    return;
  }

  if (mode === 'live') {
    if (!confirm('⚠️ LIVE TRADING MODE\nThis will execute real trades with real money!\nAre you sure?')) return;
  }

  const btn = $('#btn-start-trading');
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span> Starting...';

  const result = await apiPost('/trading/start', {
    mode,
    strategy,
    symbol,
    interval_seconds: interval
  });

  if (result) {
    showToast(`Trading started: ${STRATEGY_META[strategy]?.name || strategy} on ${symbol}`, 'success');
    updateEngineStatus({ running: true, strategy });
  }

  btn.innerHTML = '▶ Start Trading';
}

async function stopTrading() {
  const btn = $('#btn-stop-trading');
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span> Stopping...';

  const result = await apiPost('/trading/stop');

  if (result) {
    showToast('Trading stopped', 'info');
    updateEngineStatus({ running: false });
  }

  btn.innerHTML = '■ Stop';
}

// ───────── Market Data ─────────

async function fetchMarketData() {
  const symbol = $('#md-symbol').value.toUpperCase().trim();
  const interval = $('#md-interval').value;
  const days = parseInt($('#md-days').value);

  if (!symbol) {
    showToast('Please enter a symbol', 'error');
    return;
  }

  const btn = $('#btn-fetch-data');
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span> Fetching...';

  const result = await apiPost('/market-data', { symbol, interval, days });

  btn.disabled = false;
  btn.innerHTML = '📡 Fetch Data';

  if (result && result.data && result.data.length > 0) {
    lastMarketData = result;
    showToast(`Loaded ${result.bars} bars for ${symbol}`, 'success');
    renderMarketDataSummary(result);
    renderCandlestickChart(result);
    renderMarketDataTable(result);
    $('#btn-download-csv').disabled = false;
  } else {
    showToast('No data returned. Check symbol and try again.', 'error');
  }
}

function renderMarketDataSummary(result) {
  const data = result.data;
  const summary = $('#md-summary');
  summary.style.display = '';

  $('#md-val-symbol').textContent = result.symbol;
  $('#md-val-bars').textContent = result.bars;

  const lastBar = data[data.length - 1];
  $('#md-val-close').textContent = formatCurrency(lastBar.close);

  const allHighs = data.map(d => d.high).filter(v => v != null);
  const allLows = data.map(d => d.low).filter(v => v != null);
  const maxH = Math.max(...allHighs);
  const minL = Math.min(...allLows);
  $('#md-val-range').textContent = `${formatCurrency(maxH)} / ${formatCurrency(minL)}`;
}

function renderCandlestickChart(result) {
  const container = $('#md-chart-container');
  const chartCard = $('#md-chart-card');
  chartCard.style.display = '';
  container.innerHTML = '';

  $('#md-chart-title').textContent = `${result.symbol} — ${result.interval} Candlestick Chart`;

  const chart = LightweightCharts.createChart(container, {
    width: container.clientWidth,
    height: 420,
    layout: {
      background: { type: 'solid', color: '#131720' },
      textColor: '#8b8fa3',
      fontFamily: 'Inter, sans-serif',
    },
    grid: {
      vertLines: { color: 'rgba(255,255,255,0.04)' },
      horzLines: { color: 'rgba(255,255,255,0.04)' },
    },
    crosshair: {
      mode: LightweightCharts.CrosshairMode.Normal,
      vertLine: { color: 'rgba(59,130,246,0.4)', width: 1, style: 2 },
      horzLine: { color: 'rgba(59,130,246,0.4)', width: 1, style: 2 },
    },
    rightPriceScale: {
      borderColor: 'rgba(255,255,255,0.1)',
    },
    timeScale: {
      borderColor: 'rgba(255,255,255,0.1)',
      timeVisible: true,
      secondsVisible: false,
    },
  });

  const candleSeries = chart.addCandlestickSeries({
    upColor: '#10b981',
    downColor: '#ef4444',
    borderUpColor: '#10b981',
    borderDownColor: '#ef4444',
    wickUpColor: '#10b981',
    wickDownColor: '#ef4444',
  });

  // Also add volume as a histogram
  const volumeSeries = chart.addHistogramSeries({
    color: 'rgba(59, 130, 246, 0.3)',
    priceFormat: { type: 'volume' },
    priceScaleId: '',
  });
  chart.priceScale('').applyOptions({
    scaleMargins: { top: 0.85, bottom: 0 },
  });

  // Parse candle data — convert time strings to Unix timestamps
  const candleData = [];
  const volumeData = [];

  result.data.forEach(d => {
    const t = parseTimeToUnix(d.time);
    if (t && d.open != null && d.high != null && d.low != null && d.close != null) {
      candleData.push({ time: t, open: d.open, high: d.high, low: d.low, close: d.close });
      volumeData.push({
        time: t,
        value: d.volume || 0,
        color: d.close >= d.open ? 'rgba(16,185,129,0.35)' : 'rgba(239,68,68,0.35)',
      });
    }
  });

  // Sort by time (required by lightweight-charts)
  candleData.sort((a, b) => a.time - b.time);
  volumeData.sort((a, b) => a.time - b.time);

  // Deduplicate by time
  const dedup = (arr) => {
    const seen = new Set();
    return arr.filter(item => {
      if (seen.has(item.time)) return false;
      seen.add(item.time);
      return true;
    });
  };

  candleSeries.setData(dedup(candleData));
  volumeSeries.setData(dedup(volumeData));

  chart.timeScale().fitContent();

  // Responsive resize
  const resizeObserver = new ResizeObserver(() => {
    chart.applyOptions({ width: container.clientWidth });
  });
  resizeObserver.observe(container);

  // Store for cleanup
  if (candlestickChart) {
    candlestickChart.remove();
  }
  candlestickChart = chart;
}

function parseTimeToUnix(timeStr) {
  if (!timeStr) return null;
  // Try parsing as a date/datetime string
  const d = new Date(timeStr);
  if (!isNaN(d.getTime())) {
    return Math.floor(d.getTime() / 1000);
  }
  return null;
}

function renderMarketDataTable(result) {
  const tableCard = $('#md-table-card');
  tableCard.style.display = '';

  $('#md-table-subtitle').textContent = `${result.bars} bars · ${result.interval} · ${result.days} day lookback`;

  const tbody = $('#md-data-table');
  // Show most recent first
  const rows = result.data.slice().reverse();
  tbody.innerHTML = rows.map(d => {
    const change = d.close - d.open;
    const changeClass = change >= 0 ? 'cell-positive' : 'cell-negative';
    return `
      <tr>
        <td class="cell-mono">${d.time || '—'}</td>
        <td class="cell-mono">${formatCurrency(d.open)}</td>
        <td class="cell-mono">${formatCurrency(d.high)}</td>
        <td class="cell-mono">${formatCurrency(d.low)}</td>
        <td class="cell-mono ${changeClass}">${formatCurrency(d.close)}</td>
        <td class="cell-mono">${d.volume != null ? Number(d.volume).toLocaleString() : '—'}</td>
      </tr>
    `;
  }).join('');
}

async function downloadMarketDataCSV() {
  if (!lastMarketData) {
    showToast('Fetch data first', 'error');
    return;
  }

  const btn = $('#btn-download-csv');
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span> Downloading...';

  try {
    const res = await fetch(API + '/market-data/csv', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        symbol: lastMarketData.symbol,
        interval: lastMarketData.interval,
        days: lastMarketData.days,
      }),
    });

    if (!res.ok) throw new Error(`HTTP ${res.status}`);

    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${lastMarketData.symbol}_${lastMarketData.interval}_${lastMarketData.days}d.csv`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);

    showToast('CSV downloaded', 'success');
  } catch (e) {
    showToast('Download failed: ' + e.message, 'error');
  }

  btn.disabled = false;
  btn.innerHTML = '⬇ Download CSV';
}

// ───────── Compare Charts ─────────

function renderCompareBarChart(sorted) {
  const ctx = $('#compare-bar-chart');
  if (!ctx) return;
  if (compareBarChart) compareBarChart.destroy();

  const labels = sorted.map(s => (STRATEGY_META[s.strategy]?.name || s.strategy));
  const colors = sorted.map(s => STRATEGY_META[s.strategy]?.color || '#3b82f6');

  compareBarChart = new Chart(ctx, {
    type: 'bar',
    data: {
      labels,
      datasets: [
        { label: 'Return %', data: sorted.map(s => (s.total_return * 100)), backgroundColor: colors.map(c => c + '99'), borderColor: colors, borderWidth: 1 },
        { label: 'Sharpe', data: sorted.map(s => s.sharpe_ratio), backgroundColor: colors.map(c => c + '55'), borderColor: colors, borderWidth: 1 },
      ]
    },
    options: {
      responsive: true, maintainAspectRatio: false,
      indexAxis: 'y',
      plugins: { legend: { labels: { color: '#8b8fa3', font: { family: 'Inter' } } } },
      scales: {
        x: { grid: { color: 'rgba(255,255,255,0.04)' }, ticks: { color: '#585c6e', font: { family: 'JetBrains Mono', size: 11 } } },
        y: { grid: { display: false }, ticks: { color: '#8b8fa3', font: { family: 'Inter', size: 12 } } }
      }
    }
  });
}

function renderCompareEquityCurves(sorted) {
  const ctx = $('#compare-equity-chart');
  if (!ctx) return;
  if (compareEquityChart) compareEquityChart.destroy();

  const datasets = [];
  sorted.forEach(s => {
    const ec = s.equity_curve;
    if (!ec || ec.length === 0) return;
    const meta = STRATEGY_META[s.strategy] || { name: s.strategy, color: '#3b82f6' };
    datasets.push({
      label: meta.name,
      data: ec.map(e => e.equity),
      borderColor: meta.color,
      borderWidth: 2,
      fill: false,
      tension: 0.3,
      pointRadius: 0,
      pointHoverRadius: 3,
    });
  });

  if (datasets.length === 0) return;
  const maxLen = Math.max(...datasets.map(d => d.data.length));

  compareEquityChart = new Chart(ctx, {
    type: 'line',
    data: { labels: Array.from({ length: maxLen }, (_, i) => i), datasets },
    options: {
      responsive: true, maintainAspectRatio: false,
      interaction: { mode: 'index', intersect: false },
      plugins: {
        legend: { labels: { color: '#8b8fa3', font: { family: 'Inter', size: 12 }, usePointStyle: true, pointStyle: 'line' } },
        tooltip: { backgroundColor: '#1a1f2e', borderColor: 'rgba(255,255,255,0.1)', borderWidth: 1, titleColor: '#e8eaed', bodyColor: '#8b8fa3', callbacks: { label: c => c.dataset.label + ': ' + formatCurrency(c.raw) } }
      },
      scales: {
        x: { display: false },
        y: { grid: { color: 'rgba(255,255,255,0.04)' }, ticks: { color: '#585c6e', font: { family: 'JetBrains Mono', size: 11 }, callback: v => '$' + (v / 1000).toFixed(0) + 'k' } }
      }
    }
  });
}

// ───────── Mobile Drawer ─────────

function openDrawer() {
  $('#drawer').classList.add('open');
  $('#drawer-overlay').classList.add('open');
  $('#hamburger-btn').classList.add('open');
}

function closeDrawer() {
  $('#drawer').classList.remove('open');
  $('#drawer-overlay').classList.remove('open');
  $('#hamburger-btn').classList.remove('open');
}

// ───────── Settings ─────────

async function loadSettings() {
  const config = await apiGet('/config');
  if (!config) return;

  // Risk
  $('#set-risk-per-trade').value = ((config.risk_per_trade || 0.02) * 100).toFixed(1);
  $('#set-stop-loss').value = ((config.stop_loss_pct || 0.02) * 100).toFixed(1);
  $('#set-take-profit').value = ((config.take_profit_pct || 0.04) * 100).toFixed(1);

  // Position limits
  $('#set-max-position-size').value = config.max_position_size || 100;
  $('#set-max-positions').value = config.max_positions || 5;

  // Symbols
  settingsSymbols = config.symbols || ['SPY'];
  renderSymbolChips();

  // Indicators
  const indicators = config.indicators || {};
  const grid = $('#indicator-grid');
  grid.innerHTML = Object.entries(indicators).map(([key, val]) => `
    <div class="indicator-item">
      <label for="ind-${key}">${key.replace(/_/g, ' ')}</label>
      <input id="ind-${key}" data-ind="${key}" type="number" step="any" value="${val}">
    </div>
  `).join('');
}

function renderSymbolChips() {
  const container = $('#symbol-chips');
  container.innerHTML = settingsSymbols.map(s => `
    <span class="symbol-chip">${s}<button class="symbol-chip-remove" onclick="removeSymbol('${s}')">&times;</button></span>
  `).join('');
}

function addSymbol() {
  const input = $('#set-add-symbol');
  const sym = input.value.toUpperCase().trim();
  if (!sym || settingsSymbols.includes(sym)) return;
  settingsSymbols.push(sym);
  renderSymbolChips();
  input.value = '';
}

function removeSymbol(sym) {
  settingsSymbols = settingsSymbols.filter(s => s !== sym);
  renderSymbolChips();
}

async function saveSettings() {
  const indicators = {};
  $$('#indicator-grid input').forEach(inp => {
    const val = parseFloat(inp.value);
    if (!isNaN(val)) indicators[inp.dataset.ind] = val;
  });

  const update = {
    risk_per_trade: parseFloat($('#set-risk-per-trade').value) / 100,
    stop_loss_pct: parseFloat($('#set-stop-loss').value) / 100,
    take_profit_pct: parseFloat($('#set-take-profit').value) / 100,
    max_position_size: parseInt($('#set-max-position-size').value),
    max_positions: parseInt($('#set-max-positions').value),
    symbols: settingsSymbols,
    indicators,
  };

  const result = await apiPut('/config', update);
  if (result) showToast('Settings saved', 'success');
}

async function resetSettings() {
  if (!confirm('Reset all settings to defaults?')) return;
  // Reload from server
  await loadSettings();
  showToast('Settings reloaded from server', 'info');
}

// ───────── Initialization ─────────

function init() {
  initTabs();
  populateStrategySelectors();
  loadDashboard();

  // Button handlers
  $('#btn-start-trading').addEventListener('click', startTrading);
  $('#btn-stop-trading').addEventListener('click', stopTrading);
  $('#btn-run-backtest').addEventListener('click', runBacktest);
  $('#btn-refresh-positions').addEventListener('click', loadDashboard);
  $('#btn-refresh-backtests').addEventListener('click', loadBacktestHistory);
  $('#btn-compare-all').addEventListener('click', compareAllStrategies);
  $('#btn-fetch-data').addEventListener('click', fetchMarketData);
  $('#btn-download-csv').addEventListener('click', downloadMarketDataCSV);

  // Settings
  $('#btn-save-settings').addEventListener('click', saveSettings);
  $('#btn-reset-settings').addEventListener('click', resetSettings);
  $('#btn-add-symbol').addEventListener('click', addSymbol);
  $('#set-add-symbol').addEventListener('keydown', e => { if (e.key === 'Enter') addSymbol(); });

  // Mobile drawer
  $('#hamburger-btn').addEventListener('click', () => {
    $('#drawer').classList.contains('open') ? closeDrawer() : openDrawer();
  });
  $('#drawer-overlay').addEventListener('click', closeDrawer);
  $('#drawer-close').addEventListener('click', closeDrawer);

  // Resize: update tab indicator
  window.addEventListener('resize', updateTabIndicator);
}

document.addEventListener('DOMContentLoaded', init);
