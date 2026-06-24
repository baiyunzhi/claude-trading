"""
构建 GitHub Pages 交互式仪表盘
运行: python -m dashboard.build_dashboard
输出: docs/index.html（GitHub Pages 直接托管）
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd


def _load_json_safe(s):
    if isinstance(s, str):
        try:
            return json.loads(s.replace("'", '"').replace("True", "true").replace("False", "false").replace("None", "null"))
        except Exception:
            return {}
    return {}


def build():
    trades_path = ROOT / "data" / "reports" / "trades.csv"
    equity_path = ROOT / "data" / "reports" / "equity_curve.csv"

    if not trades_path.exists() or not equity_path.exists():
        print("[dashboard] 请先运行回测: python -m backtest.run_backtest")
        return

    tdf = pd.read_csv(trades_path, encoding="utf-8-sig")
    edf = pd.read_csv(equity_path, encoding="utf-8-sig")
    edf_daily = edf.drop_duplicates("datetime", keep="last").sort_values("datetime")

    # 基础统计
    pnl = tdf["pnl"]
    wins = pnl[pnl > 0]
    losses = pnl[pnl < 0]
    gross_win = wins.sum()
    gross_loss = abs(losses.sum())
    eq = edf_daily["equity"].astype(float)
    peak = eq.cummax()
    dd = (eq - peak) / peak
    max_dd_pct = float(dd.min()) if len(dd) else 0

    stats = {
        "total_trades": int(len(tdf)),
        "net_profit": round(float(pnl.sum()), 2),
        "win_rate": round(float((pnl > 0).mean()) * 100, 1),
        "profit_factor": round(float(gross_win / gross_loss), 2) if gross_loss else 999,
        "max_drawdown_pct": round(max_dd_pct * 100, 2),
        "expectancy": round(float(pnl.mean()), 2),
        "avg_win": round(float(wins.mean()), 2) if len(wins) else 0,
        "avg_loss": round(float(losses.mean()), 2) if len(losses) else 0,
        "initial_equity": 500000,
        "final_equity": round(float(edf_daily["equity"].iloc[-1]), 2) if len(edf_daily) else 500000,
    }

    # 品种列表
    symbols = sorted(tdf["symbol"].unique().tolist())

    # 读取K线数据（用于图表）
    bars_path = ROOT / "data" / "raw" / "china_futures_bars.csv"
    bars_by_symbol = {}
    if bars_path.exists():
        bdf = pd.read_csv(bars_path, usecols=["datetime", "symbol", "open", "high", "low", "close", "volume"])
        for sym in symbols:
            sub = bdf[bdf["symbol"] == sym][["datetime", "open", "high", "low", "close", "volume"]].copy()
            sub = sub.sort_values("datetime")
            bars_by_symbol[sym] = sub.to_dict("records")

    # 交易记录（清理reason_entry为简单dict）
    trades_list = []
    for _, row in tdf.iterrows():
        entry_reason = _load_json_safe(row.get("reason_entry", "{}"))
        trades_list.append({
            "symbol": row["symbol"],
            "direction": row["direction"],
            "entry_time": str(row["entry_time"])[:10],
            "exit_time": str(row["exit_time"])[:10],
            "entry_price": round(float(row["entry_price"]), 4),
            "exit_price": round(float(row["exit_price"]), 4),
            "size": int(row["size"]),
            "pnl": round(float(row["pnl"]), 2),
            "bars_held": int(row.get("bars_held", 0)),
            "reason_exit": str(row.get("reason_exit", "")),
            "signal_type": entry_reason.get("signal_type", ""),
            "adx": entry_reason.get("adx"),
            "partial_exit": bool(row.get("partial_exit", False)),
        })

    equity_list = edf_daily[["datetime", "equity", "realized_pnl", "unrealized_pnl", "occupied_margin"]].to_dict("records")

    # 各品种交易统计
    symbol_stats = {}
    for sym in symbols:
        sub = tdf[tdf["symbol"] == sym]["pnl"]
        symbol_stats[sym] = {
            "count": int(len(sub)),
            "pnl": round(float(sub.sum()), 2),
            "win_rate": round(float((sub > 0).mean()) * 100, 1) if len(sub) else 0,
        }

    # 合约名称映射
    pool_path = ROOT / "config" / "china_commodity_pool.json"
    name_map = {}
    sector_map = {}
    if pool_path.exists():
        pool = json.loads(pool_path.read_text(encoding="utf-8"))
        for item in pool.get("symbols", []):
            name_map[item["symbol"]] = item.get("name", item["symbol"])
            sector_map[item["symbol"]] = item.get("sector", "其他")

    html = _render_html(stats, symbols, bars_by_symbol, trades_list, equity_list, symbol_stats, name_map, sector_map)

    docs_dir = ROOT / "docs"
    docs_dir.mkdir(exist_ok=True)
    out = docs_dir / "index.html"
    out.write_text(html, encoding="utf-8")
    print(f"[dashboard] 已生成: {out}")
    print(f"[dashboard] GitHub Pages 地址: https://baiyunzhi.github.io/claude-trading/")
    return out


def _render_html(stats, symbols, bars_by_symbol, trades_list, equity_list, symbol_stats, name_map, sector_map):
    stats_json = json.dumps(stats, ensure_ascii=False)
    symbols_json = json.dumps(symbols, ensure_ascii=False)
    bars_json = json.dumps(bars_by_symbol, ensure_ascii=False)
    trades_json = json.dumps(trades_list, ensure_ascii=False)
    equity_json = json.dumps(equity_list, ensure_ascii=False)
    sym_stats_json = json.dumps(symbol_stats, ensure_ascii=False)
    name_map_json = json.dumps(name_map, ensure_ascii=False)
    sector_map_json = json.dumps(sector_map, ensure_ascii=False)

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Claude 系统交易 — 回测仪表盘</title>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{background:#0d1117;color:#e6edf3;font-family:'SF Pro Text','Segoe UI',system-ui,sans-serif;font-size:13px;overflow-x:hidden}}
::-webkit-scrollbar{{width:6px;height:6px}}
::-webkit-scrollbar-track{{background:#161b22}}
::-webkit-scrollbar-thumb{{background:#30363d;border-radius:3px}}

/* ── 顶栏 ── */
#topbar{{display:flex;align-items:center;gap:16px;padding:0 20px;height:52px;background:#161b22;border-bottom:1px solid #30363d;position:sticky;top:0;z-index:100}}
#topbar h1{{font-size:15px;font-weight:600;color:#58a6ff;white-space:nowrap}}
#topbar .sep{{flex:1}}
.sym-btn{{padding:4px 10px;border-radius:6px;border:1px solid #30363d;background:transparent;color:#8b949e;cursor:pointer;font-size:12px;transition:all .15s}}
.sym-btn:hover,.sym-btn.active{{background:#1f6feb;border-color:#1f6feb;color:#fff}}
#tf-group{{display:flex;gap:4px}}
.tf-btn{{padding:3px 9px;border-radius:4px;border:1px solid #30363d;background:transparent;color:#8b949e;cursor:pointer;font-size:11px}}
.tf-btn.active{{background:#238636;border-color:#238636;color:#fff}}
#date-range{{display:flex;align-items:center;gap:6px;font-size:11px;color:#8b949e}}
#date-range input{{background:#0d1117;border:1px solid #30363d;border-radius:4px;color:#e6edf3;padding:3px 6px;font-size:11px;width:100px}}

/* ── 布局 ── */
#main{{display:flex;height:calc(100vh - 52px)}}
#sidebar{{width:200px;min-width:200px;background:#161b22;border-right:1px solid #30363d;display:flex;flex-direction:column;overflow:hidden}}
#centre{{flex:1;display:flex;flex-direction:column;overflow:hidden}}
#right{{width:260px;min-width:260px;background:#161b22;border-left:1px solid #30363d;overflow-y:auto}}

/* ── 侧边栏 ── */
#sidebar h2{{padding:12px 14px 8px;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:.5px;border-bottom:1px solid #30363d}}
#sym-list{{overflow-y:auto;flex:1}}
.sym-item{{display:flex;justify-content:space-between;align-items:center;padding:7px 14px;cursor:pointer;border-bottom:1px solid #21262d;transition:background .1s}}
.sym-item:hover{{background:#1c2128}}
.sym-item.active{{background:#1f3a5f}}
.sym-name{{color:#e6edf3;font-weight:500}}
.sym-sub{{color:#8b949e;font-size:11px}}
.sym-pnl{{font-size:11px;font-weight:600}}
.pos{{color:#3fb950}}.neg{{color:#f85149}}

/* ── 图表区 ── */
#chart-area{{flex:1;display:flex;flex-direction:column;overflow:hidden}}
.chart-wrap{{position:relative;overflow:hidden;background:#0d1117}}
#price-wrap{{flex:5}}
#vol-wrap{{flex:1;border-top:1px solid #30363d}}
#equity-wrap{{flex:2;border-top:1px solid #30363d}}
canvas{{display:block}}
#crosshair{{position:absolute;top:0;left:0;pointer-events:none}}

/* ── 图表标签 ── */
.chart-label{{position:absolute;top:6px;left:10px;font-size:11px;color:#8b949e;pointer-events:none;z-index:10}}

/* ── 右侧面板 ── */
#right h2{{padding:12px 14px 8px;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:.5px;border-bottom:1px solid #30363d;position:sticky;top:0;background:#161b22;z-index:5}}
.stat-grid{{display:grid;grid-template-columns:1fr 1fr;gap:1px;background:#30363d;margin:0}}
.stat-cell{{background:#0d1117;padding:10px 12px}}
.stat-label{{font-size:10px;color:#8b949e;margin-bottom:3px}}
.stat-value{{font-size:16px;font-weight:700;color:#e6edf3}}
.stat-value.pos{{color:#3fb950}}.stat-value.neg{{color:#f85149}}

#trade-list{{padding:8px 0}}
.trade-item{{padding:8px 14px;border-bottom:1px solid #21262d;cursor:pointer}}
.trade-item:hover{{background:#1c2128}}
.trade-header{{display:flex;justify-content:space-between;margin-bottom:2px}}
.trade-sym{{font-weight:600;font-size:12px}}
.trade-dir{{font-size:10px;padding:1px 5px;border-radius:3px}}
.dir-long{{background:#0d3321;color:#3fb950}}.dir-short{{background:#3d1a1a;color:#f85149}}
.trade-meta{{font-size:10px;color:#8b949e}}
.trade-pnl{{font-size:13px;font-weight:700}}

/* ── tooltip ── */
#tooltip{{position:fixed;background:#161b22;border:1px solid #30363d;border-radius:6px;padding:8px 12px;font-size:11px;pointer-events:none;z-index:200;display:none;min-width:180px;box-shadow:0 4px 16px rgba(0,0,0,.5)}}
#tooltip .tt-row{{display:flex;justify-content:space-between;gap:16px;padding:1px 0}}
#tooltip .tt-label{{color:#8b949e}}
#tooltip .tt-val{{color:#e6edf3;font-weight:500}}
</style>
</head>
<body>
<!-- 顶栏 -->
<div id="topbar">
  <h1>⚡ Claude 系统交易</h1>
  <div id="tf-group">
    <button class="tf-btn active" data-tf="D">日</button>
    <button class="tf-btn" data-tf="W">周</button>
    <button class="tf-btn" data-tf="M">月</button>
  </div>
  <div id="date-range">
    <span>从</span><input type="date" id="date-from">
    <span>到</span><input type="date" id="date-to">
    <button class="sym-btn" onclick="applyDateRange()">应用</button>
    <button class="sym-btn" onclick="resetDateRange()">重置</button>
  </div>
  <div class="sep"></div>
  <span style="color:#8b949e;font-size:11px">净利润:
    <span id="hdr-pnl" style="color:#3fb950;font-weight:700"></span>
    &nbsp;|&nbsp;盈亏比:
    <span id="hdr-pf" style="color:#e6edf3;font-weight:600"></span>
  </span>
</div>

<div id="main">
  <!-- 侧边栏品种列表 -->
  <div id="sidebar">
    <h2>品种 ({len(symbols)})</h2>
    <div id="sym-list"></div>
  </div>

  <!-- 中央图表 -->
  <div id="centre">
    <div id="chart-area">
      <div class="chart-wrap" id="price-wrap">
        <span class="chart-label" id="price-label">K线 &amp; MA</span>
        <canvas id="price-canvas"></canvas>
        <canvas id="crosshair" style="position:absolute;top:0;left:0;pointer-events:none"></canvas>
      </div>
      <div class="chart-wrap" id="vol-wrap">
        <span class="chart-label">成交量</span>
        <canvas id="vol-canvas"></canvas>
      </div>
      <div class="chart-wrap" id="equity-wrap">
        <span class="chart-label">权益曲线</span>
        <canvas id="equity-canvas"></canvas>
      </div>
    </div>
  </div>

  <!-- 右侧面板 -->
  <div id="right">
    <h2>整体统计</h2>
    <div class="stat-grid" id="stat-grid"></div>
    <div style="padding:12px 14px 6px;font-size:11px;color:#8b949e;border-top:1px solid #30363d;margin-top:0">交易记录</div>
    <div id="trade-list"></div>
  </div>
</div>

<div id="tooltip"></div>

<script>
// ── 数据 ─────────────────────────────────────────────────────────────────────
const STATS = {stats_json};
const SYMBOLS = {symbols_json};
const BARS = {bars_json};
const TRADES = {trades_json};
const EQUITY = {equity_json};
const SYM_STATS = {sym_stats_json};
const NAME_MAP = {name_map_json};
const SECTOR_MAP = {sector_map_json};

// ── 状态 ─────────────────────────────────────────────────────────────────────
let activeSym = SYMBOLS[0] || '';
let activeTF = 'D';
let viewBars = null;   // 当前视图bars（聚合后）
let viewStart = 0;
let viewEnd = 0;
let dateFrom = null;
let dateTo = null;
let isDragging = false;
let dragStartX = 0;
let dragStartView = {{s:0,e:0}};

// ── 初始化 ───────────────────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {{
  buildSidebar();
  buildStatGrid();
  buildTradeList();
  document.getElementById('hdr-pnl').textContent = fmtMoney(STATS.net_profit);
  document.getElementById('hdr-pf').textContent = STATS.profit_factor;

  // 周期按钮
  document.querySelectorAll('.tf-btn').forEach(b => b.addEventListener('click', () => {{
    document.querySelectorAll('.tf-btn').forEach(x => x.classList.remove('active'));
    b.classList.add('active');
    activeTF = b.dataset.tf;
    rebuild();
  }}));

  // 初始化日期范围
  const dates = EQUITY.map(e => e.datetime).sort();
  if (dates.length) {{
    document.getElementById('date-from').value = dates[0];
    document.getElementById('date-to').value = dates[dates.length-1];
  }}

  selectSymbol(activeSym);
  setupResize();
}});

function applyDateRange() {{
  dateFrom = document.getElementById('date-from').value || null;
  dateTo = document.getElementById('date-to').value || null;
  rebuild();
}}
function resetDateRange() {{
  dateFrom = null; dateTo = null;
  const dates = EQUITY.map(e => e.datetime).sort();
  if (dates.length) {{
    document.getElementById('date-from').value = dates[0];
    document.getElementById('date-to').value = dates[dates.length-1];
  }}
  rebuild();
}}

// ── 侧边栏 ───────────────────────────────────────────────────────────────────
function buildSidebar() {{
  const el = document.getElementById('sym-list');
  el.innerHTML = '';
  SYMBOLS.forEach(sym => {{
    const ss = SYM_STATS[sym] || {{count:0, pnl:0, win_rate:0}};
    const div = document.createElement('div');
    div.className = 'sym-item' + (sym === activeSym ? ' active' : '');
    div.dataset.sym = sym;
    div.innerHTML = `
      <div>
        <div class="sym-name">${{sym}} <span style="color:#8b949e;font-size:10px">${{NAME_MAP[sym]||''}}</span></div>
        <div class="sym-sub">${{ss.count}}笔 | ${{ss.win_rate}}%胜率</div>
      </div>
      <div class="sym-pnl ${{ss.pnl>=0?'pos':'neg'}}">${{ss.pnl>=0?'+':''}}${{fmtMoney(ss.pnl)}}</div>
    `;
    div.addEventListener('click', () => selectSymbol(sym));
    el.appendChild(div);
  }});
}}

function selectSymbol(sym) {{
  activeSym = sym;
  document.querySelectorAll('.sym-item').forEach(el => {{
    el.classList.toggle('active', el.dataset.sym === sym);
  }});
  rebuild();
  buildTradeList(sym);
}}

// ── 数据聚合 ─────────────────────────────────────────────────────────────────
function aggregateBars(bars, tf) {{
  if (tf === 'D') return bars;
  const map = new Map();
  bars.forEach(b => {{
    const d = new Date(b.datetime);
    let key;
    if (tf === 'W') {{
      // ISO周：找周一
      const day = d.getDay() || 7;
      const mon = new Date(d); mon.setDate(d.getDate() - day + 1);
      key = mon.toISOString().slice(0,10);
    }} else {{
      key = b.datetime.slice(0,7);
    }}
    if (!map.has(key)) {{
      map.set(key, {{datetime:key, open:b.open, high:b.high, low:b.low, close:b.close, volume:b.volume}});
    }} else {{
      const agg = map.get(key);
      agg.high = Math.max(agg.high, b.high);
      agg.low = Math.min(agg.low, b.low);
      agg.close = b.close;
      agg.volume += b.volume;
    }}
  }});
  return Array.from(map.values()).sort((a,b) => a.datetime < b.datetime ? -1:1);
}}

function filterByDate(bars) {{
  if (!dateFrom && !dateTo) return bars;
  return bars.filter(b => (!dateFrom || b.datetime >= dateFrom) && (!dateTo || b.datetime <= dateTo));
}}

function addMA(bars, period) {{
  for (let i=0;i<bars.length;i++) {{
    if (i < period-1) {{ bars[i]['ma'+period] = null; continue; }}
    let sum=0; for(let j=i-period+1;j<=i;j++) sum+=bars[j].close;
    bars[i]['ma'+period] = sum/period;
  }}
}}

function rebuild() {{
  const rawBars = BARS[activeSym] || [];
  let bars = aggregateBars(rawBars, activeTF);
  bars = filterByDate(bars);
  addMA(bars, 20); addMA(bars, 60);
  viewBars = bars;
  viewStart = 0;
  viewEnd = bars.length;
  renderAll();
}}

// ── 画布尺寸自适应 ────────────────────────────────────────────────────────────
function setupResize() {{
  const ro = new ResizeObserver(() => renderAll());
  ['price-wrap','vol-wrap','equity-wrap'].forEach(id => ro.observe(document.getElementById(id)));
}}

function fitCanvas(canvasId, wrapId) {{
  const wrap = document.getElementById(wrapId);
  const c = document.getElementById(canvasId);
  const w = wrap.clientWidth; const h = wrap.clientHeight;
  if (c.width !== w || c.height !== h) {{ c.width=w; c.height=h; }}
  return {{c, ctx:c.getContext('2d'), w, h}};
}}

// ── 渲染入口 ─────────────────────────────────────────────────────────────────
function renderAll() {{
  if (!viewBars || viewBars.length === 0) return;
  const bars = viewBars.slice(viewStart, viewEnd);
  if (bars.length === 0) return;
  renderPrice(bars);
  renderVol(bars);
  renderEquity();
}}

// ── K线图 ────────────────────────────────────────────────────────────────────
function renderPrice(bars) {{
  const {{c, ctx, w, h}} = fitCanvas('price-canvas','price-wrap');
  ctx.clearRect(0,0,w,h);
  if (!bars.length) return;

  const PAD_L=50, PAD_R=10, PAD_T=16, PAD_B=24;
  const chartW = w - PAD_L - PAD_R;
  const chartH = h - PAD_T - PAD_B;
  const n = bars.length;

  const hi = Math.max(...bars.map(b=>b.high));
  const lo = Math.min(...bars.map(b=>b.low));
  const range = hi - lo || 1;
  const yScale = chartH / range;
  const toY = v => PAD_T + (hi - v) * yScale;
  const barW = Math.max(1, chartW / n);
  const toX = i => PAD_L + (i + 0.5) * (chartW / n);

  // 网格
  ctx.strokeStyle = '#21262d'; ctx.lineWidth = 1;
  for (let i=1;i<5;i++) {{
    const y = PAD_T + chartH * i/5;
    ctx.beginPath(); ctx.moveTo(PAD_L,y); ctx.lineTo(w-PAD_R,y); ctx.stroke();
    const price = hi - range * i/5;
    ctx.fillStyle='#8b949e'; ctx.font='10px system-ui'; ctx.textAlign='right';
    ctx.fillText(price.toFixed(2), PAD_L-3, y+3);
  }}

  // 获取当前品种的交易记录
  const symTrades = TRADES.filter(t => t.symbol === activeSym);

  // 蜡烛
  const cw = Math.max(1, barW * 0.7);
  bars.forEach((b, i) => {{
    const x = toX(i);
    const open=toY(b.open), close=toY(b.close), high=toY(b.high), low=toY(b.low);
    const isUp = b.close >= b.open;
    ctx.strokeStyle = isUp ? '#3fb950' : '#f85149';
    ctx.fillStyle = isUp ? '#3fb950' : '#f85149';
    // 影线
    ctx.beginPath(); ctx.moveTo(x,high); ctx.lineTo(x,low); ctx.lineWidth=1; ctx.stroke();
    // 实体
    const bodyTop = Math.min(open,close);
    const bodyH = Math.max(1, Math.abs(close-open));
    if (cw > 2) {{
      ctx.fillRect(x - cw/2, bodyTop, cw, bodyH);
    }} else {{
      ctx.fillRect(x-0.5, bodyTop, 1, bodyH);
    }}
  }});

  // MA线
  [[20,'#f59e0b'],[60,'#a78bfa']].forEach(([p,color]) => {{
    ctx.strokeStyle=color; ctx.lineWidth=1.5; ctx.beginPath();
    let started=false;
    bars.forEach((b,i) => {{
      if (b['ma'+p] == null) return;
      const x=toX(i), y=toY(b['ma'+p]);
      if (!started) {{ ctx.moveTo(x,y); started=true; }} else ctx.lineTo(x,y);
    }});
    ctx.stroke();
  }});

  // 交易标记
  symTrades.forEach(t => {{
    // 入场
    const ei = bars.findIndex(b => b.datetime >= t.entry_time);
    if (ei >= 0) {{
      const x = toX(ei), y = toY(bars[ei].low) + 12;
      ctx.beginPath();
      ctx.arc(x, y, 6, 0, Math.PI*2);
      ctx.fillStyle = t.direction === 'long' ? '#1f6feb' : '#8957e5';
      ctx.fill();
      ctx.fillStyle='#fff'; ctx.font='bold 8px system-ui'; ctx.textAlign='center';
      ctx.fillText(t.direction==='long'?'B':'S', x, y+3);
    }}
    // 出场
    const xi = bars.findIndex(b => b.datetime >= t.exit_time);
    if (xi >= 0) {{
      const x = toX(xi), y = toY(bars[xi].high) - 12;
      ctx.beginPath();
      ctx.arc(x, y, 6, 0, Math.PI*2);
      ctx.fillStyle = t.pnl >= 0 ? '#3fb950' : '#f85149';
      ctx.fill();
      ctx.fillStyle='#fff'; ctx.font='bold 9px system-ui'; ctx.textAlign='center';
      ctx.fillText('✕', x, y+3);
    }}
    // 连线
    if (ei >= 0 && xi >= 0) {{
      ctx.beginPath();
      ctx.moveTo(toX(ei), toY(bars[ei].close));
      ctx.lineTo(toX(xi), toY(bars[xi].close));
      ctx.strokeStyle = t.pnl >= 0 ? 'rgba(63,185,80,.3)' : 'rgba(248,81,73,.3)';
      ctx.setLineDash([3,3]); ctx.lineWidth=1; ctx.stroke();
      ctx.setLineDash([]);
    }}
  }});

  // X轴日期
  ctx.fillStyle='#8b949e'; ctx.font='10px system-ui'; ctx.textAlign='center';
  const step = Math.max(1, Math.floor(n/8));
  for (let i=0;i<n;i+=step) {{
    ctx.fillText(bars[i].datetime.slice(0,10), toX(i), h-6);
  }}

  // 图例
  ctx.fillStyle='#f59e0b'; ctx.fillRect(PAD_L+4,PAD_T+2,20,2);
  ctx.fillStyle='#f59e0b'; ctx.font='10px system-ui'; ctx.textAlign='left';
  ctx.fillText('MA20', PAD_L+28, PAD_T+6);
  ctx.fillStyle='#a78bfa'; ctx.fillRect(PAD_L+70,PAD_T+2,20,2);
  ctx.fillStyle='#a78bfa'; ctx.fillText('MA60', PAD_L+94, PAD_T+6);
}}

// ── 成交量图 ──────────────────────────────────────────────────────────────────
function renderVol(bars) {{
  const {{c, ctx, w, h}} = fitCanvas('vol-canvas','vol-wrap');
  ctx.clearRect(0,0,w,h);
  if (!bars.length) return;

  const PAD_L=50, PAD_R=10, PAD_T=4, PAD_B=16;
  const chartW = w - PAD_L - PAD_R;
  const chartH = h - PAD_T - PAD_B;
  const n = bars.length;
  const maxVol = Math.max(...bars.map(b=>b.volume)) || 1;
  const barW = Math.max(1, chartW / n);
  const toX = i => PAD_L + (i+0.5)*(chartW/n);

  bars.forEach((b,i) => {{
    const x=toX(i);
    const bh = (b.volume/maxVol)*chartH;
    ctx.fillStyle = b.close>=b.open ? 'rgba(63,185,80,.7)':'rgba(248,81,73,.7)';
    ctx.fillRect(x - barW*0.35, PAD_T+chartH-bh, barW*0.7, bh);
  }});

  // Y轴标签
  ctx.fillStyle='#8b949e'; ctx.font='9px system-ui'; ctx.textAlign='right';
  ctx.fillText(fmtVol(maxVol), PAD_L-3, PAD_T+8);
}}

// ── 权益曲线 ──────────────────────────────────────────────────────────────────
function renderEquity() {{
  const {{c, ctx, w, h}} = fitCanvas('equity-canvas','equity-wrap');
  ctx.clearRect(0,0,w,h);

  let eq = EQUITY;
  if (dateFrom) eq = eq.filter(e => e.datetime >= dateFrom);
  if (dateTo)   eq = eq.filter(e => e.datetime <= dateTo);
  if (!eq.length) return;

  const PAD_L=70, PAD_R=10, PAD_T=8, PAD_B=24;
  const chartW = w - PAD_L - PAD_R;
  const chartH = h - PAD_T - PAD_B;
  const n = eq.length;
  const equities = eq.map(e=>+e.equity);
  const hi = Math.max(...equities);
  const lo = Math.min(...equities);
  const range = hi - lo || 1;
  const toY = v => PAD_T + (hi-v)/range*chartH;
  const toX = i => PAD_L + i/(n-1)*chartW;

  // 回撤填充
  ctx.beginPath();
  let peak = equities[0];
  const ddPoints = [];
  equities.forEach((e,i) => {{
    if (e > peak) peak=e;
    ddPoints.push({{x:toX(i), yPeak:toY(peak), yEq:toY(e)}});
  }});
  ctx.fillStyle='rgba(248,81,73,.12)';
  ddPoints.forEach((p,i) => {{
    if (i===0) ctx.beginPath();
    if (i===0) ctx.moveTo(p.x,p.yPeak); else ctx.lineTo(p.x,p.yPeak);
  }});
  for (let i=ddPoints.length-1;i>=0;i--) ctx.lineTo(ddPoints[i].x,ddPoints[i].yEq);
  ctx.closePath(); ctx.fill();

  // 权益线
  ctx.beginPath(); ctx.strokeStyle='#58a6ff'; ctx.lineWidth=1.5;
  equities.forEach((e,i) => i===0?ctx.moveTo(toX(i),toY(e)):ctx.lineTo(toX(i),toY(e)));
  ctx.stroke();

  // 初始权益线
  ctx.beginPath(); ctx.strokeStyle='#30363d'; ctx.lineWidth=1; ctx.setLineDash([4,4]);
  ctx.moveTo(PAD_L,toY(equities[0])); ctx.lineTo(w-PAD_R,toY(equities[0]));
  ctx.stroke(); ctx.setLineDash([]);

  // Y轴
  [lo,hi,(lo+hi)/2].forEach(v => {{
    const y=toY(v);
    ctx.fillStyle='#8b949e'; ctx.font='9px system-ui'; ctx.textAlign='right';
    ctx.fillText(fmtMoney(v), PAD_L-3, y+3);
  }});

  // X轴
  ctx.fillStyle='#8b949e'; ctx.font='10px system-ui'; ctx.textAlign='center';
  const step = Math.max(1,Math.floor(n/6));
  for (let i=0;i<n;i+=step) ctx.fillText(eq[i].datetime.slice(0,7), toX(i), h-6);
}}

// ── 右侧统计面板 ──────────────────────────────────────────────────────────────
function buildStatGrid() {{
  const grid = document.getElementById('stat-grid');
  const items = [
    ['净利润', fmtMoney(STATS.net_profit), STATS.net_profit>=0],
    ['总交易', STATS.total_trades+'笔', null],
    ['胜率', STATS.win_rate+'%', null],
    ['盈亏比', STATS.profit_factor, STATS.profit_factor>=1],
    ['最大回撤', STATS.max_drawdown_pct+'%', null],
    ['单笔期望', fmtMoney(STATS.expectancy), STATS.expectancy>=0],
    ['平均盈利', fmtMoney(STATS.avg_win), true],
    ['平均亏损', fmtMoney(STATS.avg_loss), false],
  ];
  grid.innerHTML = items.map(([label,val,isPos]) => `
    <div class="stat-cell">
      <div class="stat-label">${{label}}</div>
      <div class="stat-value ${{isPos===true?'pos':isPos===false?'neg':''}}">
        ${{val}}
      </div>
    </div>
  `).join('');
}}

function buildTradeList(filterSym) {{
  const list = document.getElementById('trade-list');
  let trades = TRADES;
  if (filterSym) trades = trades.filter(t => t.symbol === filterSym);
  trades = trades.slice().sort((a,b)=>b.exit_time.localeCompare(a.exit_time));
  list.innerHTML = trades.map(t => `
    <div class="trade-item">
      <div class="trade-header">
        <span class="trade-sym">${{t.symbol}} <span style="color:#8b949e;font-size:10px">${{t.signal_type}}</span></span>
        <span class="dir-${{t.direction}} trade-dir">${{t.direction==='long'?'多':'空'}}</span>
      </div>
      <div style="display:flex;justify-content:space-between;align-items:center">
        <div class="trade-meta">${{t.entry_time}} → ${{t.exit_time}}<br>
          ${{t.entry_price}} → ${{t.exit_price}} | ${{t.bars_held}}根K线<br>
          ${{t.reason_exit}}${{t.partial_exit?' [部分]':''}}
        </div>
        <div class="trade-pnl ${{t.pnl>=0?'pos':'neg'}}">${{t.pnl>=0?'+':''}}${{fmtMoney(t.pnl)}}</div>
      </div>
    </div>
  `).join('') || '<div style="padding:16px;color:#8b949e;text-align:center">暂无交易</div>';
}}

// ── 鼠标交互（缩放 + 拖拽） ───────────────────────────────────────────────────
const priceWrap = document.getElementById('price-wrap');

priceWrap.addEventListener('wheel', e => {{
  e.preventDefault();
  if (!viewBars || viewBars.length===0) return;
  const n = viewBars.length;
  const visible = viewEnd - viewStart;
  const zoom = e.deltaY < 0 ? 0.85 : 1.15;
  const newVisible = Math.round(Math.min(n, Math.max(10, visible*zoom)));
  const rect = priceWrap.getBoundingClientRect();
  const frac = (e.clientX - rect.left) / rect.width;
  const center = viewStart + Math.round(visible * frac);
  let ns = center - Math.round(newVisible * frac);
  let ne = ns + newVisible;
  if (ns < 0) {{ ns=0; ne=newVisible; }}
  if (ne > n) {{ ne=n; ns=Math.max(0, ne-newVisible); }}
  viewStart=ns; viewEnd=ne;
  renderAll();
}}, {{passive:false}});

priceWrap.addEventListener('mousedown', e => {{
  isDragging=true; dragStartX=e.clientX;
  dragStartView={{s:viewStart, e:viewEnd}};
  priceWrap.style.cursor='grabbing';
}});
document.addEventListener('mousemove', e => {{
  if (!isDragging || !viewBars) return;
  const dx = e.clientX - dragStartX;
  const visible = dragStartView.e - dragStartView.s;
  const barPx = priceWrap.clientWidth / visible;
  const shift = -Math.round(dx / barPx);
  let ns = dragStartView.s + shift;
  let ne = dragStartView.e + shift;
  const n = viewBars.length;
  if (ns < 0) {{ns=0; ne=visible;}}
  if (ne > n) {{ne=n; ns=Math.max(0,ne-visible);}}
  viewStart=ns; viewEnd=ne;
  renderAll();
}});
document.addEventListener('mouseup', () => {{
  isDragging=false;
  priceWrap.style.cursor='crosshair';
}});

// ── 十字线 tooltip ────────────────────────────────────────────────────────────
const crosshairCanvas = document.getElementById('crosshair');
priceWrap.addEventListener('mousemove', e => {{
  if (isDragging) return;
  if (!viewBars) return;
  const bars = viewBars.slice(viewStart, viewEnd);
  const rect = priceWrap.getBoundingClientRect();
  const mx = e.clientX - rect.left;
  const my = e.clientY - rect.top;
  const w=crosshairCanvas.width=priceWrap.clientWidth;
  const h=crosshairCanvas.height=priceWrap.clientHeight;
  const ctx=crosshairCanvas.getContext('2d');
  ctx.clearRect(0,0,w,h);

  const PAD_L=50,PAD_R=10,PAD_T=16,PAD_B=24;
  const chartW=w-PAD_L-PAD_R;
  const n=bars.length;
  if (!n) return;
  const barW=chartW/n;
  const idx=Math.floor((mx-PAD_L)/barW);
  if (idx<0||idx>=n) return;
  const bar=bars[idx];
  const x=PAD_L+(idx+0.5)*barW;

  ctx.strokeStyle='rgba(139,148,158,.4)'; ctx.lineWidth=1; ctx.setLineDash([3,3]);
  ctx.beginPath(); ctx.moveTo(x,0); ctx.lineTo(x,h); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(0,my); ctx.lineTo(w,my); ctx.stroke();
  ctx.setLineDash([]);

  const tt=document.getElementById('tooltip');
  tt.style.display='block';
  tt.style.left=(e.clientX+12)+'px';
  tt.style.top=(e.clientY-10)+'px';
  tt.innerHTML=`
    <div class="tt-row"><span class="tt-label">日期</span><span class="tt-val">${{bar.datetime}}</span></div>
    <div class="tt-row"><span class="tt-label">开</span><span class="tt-val">${{bar.open}}</span></div>
    <div class="tt-row"><span class="tt-label">高</span><span class="tt-val">${{bar.high}}</span></div>
    <div class="tt-row"><span class="tt-label">低</span><span class="tt-val">${{bar.low}}</span></div>
    <div class="tt-row"><span class="tt-label">收</span><span class="tt-val">${{bar.close}}</span></div>
    <div class="tt-row"><span class="tt-label">量</span><span class="tt-val">${{fmtVol(bar.volume)}}</span></div>
  `;
}});
priceWrap.addEventListener('mouseleave', () => {{
  document.getElementById('tooltip').style.display='none';
  const ctx=crosshairCanvas.getContext('2d');
  ctx.clearRect(0,0,crosshairCanvas.width,crosshairCanvas.height);
}});

// ── 工具函数 ──────────────────────────────────────────────────────────────────
function fmtMoney(v) {{
  const abs=Math.abs(v);
  const s=abs>=10000?Math.round(abs/100)/10+'万':Math.round(abs).toLocaleString();
  return (v<0?'-':'')+s;
}}
function fmtVol(v) {{
  if (v>=1e8) return (v/1e8).toFixed(1)+'亿';
  if (v>=1e4) return (v/1e4).toFixed(0)+'万';
  return v;
}}
</script>
</body>
</html>"""


if __name__ == "__main__":
    build()
