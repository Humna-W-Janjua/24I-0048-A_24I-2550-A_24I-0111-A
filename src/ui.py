import argparse
import json
import math
import threading
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from src.loader import MasterDataset
from src.sampler import sample_tier_cases
from src.campaign import DAY_SPECS, _get_blocked_roads_for_day, _apply_daily_world_changes
from src.modules.mod_a_inventory import knapsack_dp, knapsack_greedy_ratio
from src.modules.mod_b_routing import dijkstra_heap_and_bfs, bellman_ford_route
from src.modules.mod_c_scheduling import (
    schedule_max_count_greedy,
    schedule_max_value_dp_bsearch,
    schedule_value_greedy_baseline,
)
from src.modules.mod_d_queue import release_alarms_max_heap
from src.modules.mod_e_radio import (
    kmp_search_overlapping,
    edit_distance_dp,
    huffman_encode,
    fixed_6bit_encode,
)
from src.modules.mod_f_network import kruskal_mst_reachable


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>LIFELINE // Tactical Relief Command (Group 37)</title>
<style>
  :root {
    --bg: #08090c;
    --panel: #11131a;
    --panel-2: #171a24;
    --border: #262b38;
    --crimson: #dc2626;
    --crimson-deep: #990000;
    --crimson-glow: rgba(220, 38, 38, 0.25);
    --gold: #facc15;
    --emerald: #10b981;
    --cyan: #38bdf8;
    --text: #f3f4f6;
    --muted: #9ca3af;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: radial-gradient(circle at top right, #1c0b0e 0%, var(--bg) 45%);
    color: var(--text);
    font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
    min-height: 100vh;
    padding: 18px 22px;
  }
  .topbar {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 14px;
    background: linear-gradient(90deg, #16090c 0%, var(--panel) 60%);
    border: 1px solid var(--crimson-deep);
    box-shadow: 0 0 24px var(--crimson-glow);
    border-radius: 10px;
    padding: 14px 20px;
    margin-bottom: 16px;
  }
  .brand { display: flex; align-items: center; gap: 14px; }
  .pulse-dot {
    width: 12px; height: 12px; border-radius: 50%;
    background: var(--crimson);
    box-shadow: 0 0 12px var(--crimson);
    animation: pulse 1.6s infinite;
  }
  @keyframes pulse {
    0%, 100% { transform: scale(1); opacity: 1; }
    50% { transform: scale(1.35); opacity: 0.55; }
  }
  .brand h1 {
    font-size: 1.25rem; letter-spacing: 1.8px; font-weight: 800; color: #fff;
  }
  .brand span {
    font-size: 0.78rem; color: var(--gold); letter-spacing: 1px; font-weight: 600;
  }
  .controls { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }
  select, input, button {
    background: var(--panel-2);
    color: var(--text);
    border: 1px solid var(--border);
    border-radius: 6px;
    padding: 8px 12px;
    font-size: 0.86rem;
    outline: none;
  }
  select:focus, input:focus { border-color: var(--crimson); }
  button.primary-btn {
    background: linear-gradient(135deg, var(--crimson) 0%, var(--crimson-deep) 100%);
    border: 1px solid #ef4444;
    color: #fff;
    font-weight: 700;
    cursor: pointer;
    letter-spacing: 0.5px;
  }
  button.primary-btn:hover { filter: brightness(1.12); }

  /* 7-Day Timeline Bar */
  .day-strip {
    display: grid;
    grid-template-columns: repeat(7, 1fr);
    gap: 8px;
    margin-bottom: 16px;
  }
  .day-card {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 10px 10px;
    cursor: pointer;
    transition: all 0.15s ease;
    text-align: left;
  }
  .day-card:hover { border-color: var(--gold); transform: translateY(-1px); }
  .day-card.active {
    background: linear-gradient(180deg, #270d11 0%, var(--panel) 100%);
    border: 1px solid var(--crimson);
    box-shadow: 0 0 14px var(--crimson-glow);
  }
  .day-card .d-num { font-size: 0.72rem; color: var(--gold); font-weight: 700; letter-spacing: 1px; }
  .day-card .d-evt { font-size: 0.88rem; font-weight: 700; margin: 3px 0; color: #fff; }
  .day-card .d-st { font-size: 0.72rem; font-weight: 600; }
  .ok-txt { color: var(--emerald); }
  .bad-txt { color: #f87171; }
  .evac-txt { color: var(--cyan); }

  /* KPI Strip */
  .kpi-grid {
    display: grid;
    grid-template-columns: repeat(5, 1fr);
    gap: 12px;
    margin-bottom: 16px;
  }
  .kpi {
    background: var(--panel);
    border: 1px solid var(--border);
    border-left: 3px solid var(--crimson);
    border-radius: 8px;
    padding: 12px 14px;
  }
  .kpi .k-lbl { font-size: 0.72rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.8px; }
  .kpi .k-val { font-size: 1.35rem; font-weight: 800; margin-top: 4px; color: #fff; }
  .kpi .k-sub { font-size: 0.76rem; margin-top: 3px; color: var(--emerald); }

  /* Main Dashboard Grid */
  .main-grid {
    display: grid;
    grid-template-columns: 1.25fr 1fr;
    gap: 16px;
    margin-bottom: 16px;
  }
  .card {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 15px 16px;
  }
  .card-hdr {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 12px;
    padding-bottom: 8px;
    border-bottom: 1px solid var(--border);
  }
  .card-hdr h2 { font-size: 0.94rem; letter-spacing: 0.8px; text-transform: uppercase; color: var(--gold); }
  .legend { display: flex; gap: 12px; font-size: 0.75rem; color: var(--muted); }
  .leg-item { display: flex; align-items: center; gap: 5px; }
  .dot { width: 10px; height: 10px; border-radius: 2px; display: inline-block; }

  #netSvg {
    width: 100%;
    height: 340px;
    background: #0b0d13;
    border: 1px solid var(--border);
    border-radius: 8px;
  }
  .bar-wrap {
    background: #0b0d13;
    border: 1px solid var(--border);
    border-radius: 6px;
    height: 18px;
    overflow: hidden;
    margin: 8px 0 12px 0;
  }
  .bar-fill {
    height: 100%;
    background: linear-gradient(90deg, var(--crimson) 0%, var(--gold) 65%, var(--emerald) 100%);
    transition: width 0.3s ease;
  }
  table { width: 100%; border-collapse: collapse; font-size: 0.8rem; }
  th { text-align: left; color: var(--muted); font-weight: 600; padding: 6px 8px; border-bottom: 1px solid var(--border); }
  td { padding: 6px 8px; border-bottom: 1px solid #1c202c; }
  .badge {
    display: inline-block; padding: 2px 7px; border-radius: 4px;
    font-size: 0.72rem; font-weight: 700;
  }
  .b-food { background: rgba(16,185,129,0.18); color: #34d399; }
  .b-water { background: rgba(56,189,248,0.18); color: #38bdf8; }
  .b-med { background: rgba(220,38,38,0.22); color: #f87171; }
  .b-tool { background: rgba(250,204,21,0.2); color: #facc15; }

  .gantt-row {
    display: flex; align-items: center; gap: 8px; margin-bottom: 6px; font-size: 0.76rem;
  }
  .gantt-lbl { width: 78px; color: var(--muted); flex-shrink: 0; }
  .gantt-track {
    flex: 1; height: 16px; background: #0b0d13; border-radius: 4px; position: relative; border: 1px solid #1e2330;
  }
  .gantt-bar {
    position: absolute; top: 1px; bottom: 1px; border-radius: 3px;
    background: var(--emerald); opacity: 0.9;
  }
  .gantt-bar.base { background: var(--gold); opacity: 0.75; }

  .bottom-grid {
    display: grid;
    grid-template-columns: 1fr 1.2fr;
    gap: 16px;
  }
  .mono-box {
    background: #0b0d13;
    border: 1px solid var(--border);
    border-radius: 6px;
    padding: 10px;
    font-family: 'Consolas', 'Courier New', monospace;
    font-size: 0.78rem;
    line-height: 1.45;
    max-height: 175px;
    overflow-y: auto;
    color: #d1d5db;
  }
  .hl { background: rgba(220, 38, 38, 0.45); color: #fff; padding: 0 2px; border-radius: 2px; font-weight: bold; }
  @media (max-width: 1024px) {
    .main-grid, .bottom-grid { grid-template-columns: 1fr; }
    .kpi-grid { grid-template-columns: repeat(2, 1fr); }
    .day-strip { grid-template-columns: repeat(4, 1fr); }
  }
</style>
</head>
<body>

<div class="topbar">
  <div class="brand">
    <div class="pulse-dot"></div>
    <div>
      <h1>OPERATION LIFELINE // TACTICAL COMMAND HUD</h1>
      <span>GROUP 37 (SEED = 37) &bull; ALGORITHMIC DISASTER RELIEF ENGINE</span>
    </div>
  </div>
  <div class="controls">
    <select id="presetSelect" title="Seed 37 Campaign Suite">
      <option value="1-02">1-02 (Tier S — Baseline Reference)</option>
      <option value="1-22">1-22 (Tier M — Storm & Flood Waves)</option>
      <option value="1-42">1-42 (Tier L — Large Network Stress)</option>
      <option value="1-48">1-48 (Tier X — Hostile Trap Case)</option>
      <option value="3-47">3-47 (Tier X — Ratio Trap 47)</option>
    </select>
    <input id="customCaseInput" type="text" placeholder="Or enter case_id (e.g. 2-15)" style="width: 185px;" />
    <button class="primary-btn" onclick="loadCaseFromInput()">DEPLOY CASE</button>
  </div>
</div>

<div class="day-strip" id="dayStrip"></div>

<div class="kpi-grid" id="kpiGrid"></div>

<div class="main-grid">
  <div class="card">
    <div class="card-hdr">
      <h2>Modules B &amp; F // Tactical Road Network &amp; MST Backbone</h2>
      <div class="legend">
        <span class="leg-item"><i class="dot" style="background:#10b981"></i>Dijkstra Cheapest</span>
        <span class="leg-item"><i class="dot" style="background:#38bdf8"></i>Kruskal MST</span>
        <span class="leg-item"><i class="dot" style="background:#dc2626"></i>Blocked Wave</span>
      </div>
    </div>
    <svg id="netSvg" viewBox="0 0 680 340"></svg>
    <div id="routeMeta" style="margin-top:10px; font-size:0.8rem; color:var(--muted);"></div>
  </div>

  <div class="card">
    <div class="card-hdr">
      <h2>Module A // Truck Loadout (0/1 Knapsack DP vs Greedy)</h2>
      <span id="capBadge" style="font-size:0.78rem; color:var(--emerald); font-weight:700;"></span>
    </div>
    <div class="bar-wrap"><div class="bar-fill" id="capBar" style="width:0%"></div></div>
    <div style="max-height: 295px; overflow-y: auto;">
      <table>
        <thead>
          <tr><th>Crate</th><th>Category</th><th>Weight</th><th>Value</th><th>Ratio</th></tr>
        </thead>
        <tbody id="crateTableBody"></tbody>
      </table>
    </div>
  </div>
</div>

<div class="bottom-grid">
  <div class="card">
    <div class="card-hdr">
      <h2>Module C // Rescue Windows (DP vs Greedy)</h2>
      <span id="winSummary" style="font-size:0.78rem; color:var(--cyan); font-weight:700;"></span>
    </div>
    <div id="ganttContainer" style="max-height: 215px; overflow-y: auto;"></div>
  </div>

  <div class="card">
    <div class="card-hdr">
      <h2>Modules D &amp; E // Priority Alarm Heap &amp; Radio Intel</h2>
      <span id="radioStats" style="font-size:0.76rem; color:var(--gold); font-weight:700;"></span>
    </div>
    <div style="display:grid; grid-template-columns: 1fr 1fr; gap:10px;">
      <div>
        <div style="font-size:0.74rem; color:var(--muted); margin-bottom:4px;">TOP PRIORITY ALARM RELEASES (MAX-HEAP)</div>
        <div class="mono-box" id="alarmBox"></div>
      </div>
      <div>
        <div style="font-size:0.74rem; color:var(--muted); margin-bottom:4px;">KMP PATTERN MATCHES &amp; REPORT EDIT DIFF</div>
        <div class="mono-box" id="radioBox"></div>
      </div>
    </div>
  </div>
</div>

<script>
let campaignData = null;
let selectedDay = 1;

const CAT_NAMES = {
  0: ['FOOD', 'b-food'],
  1: ['WATER', 'b-water'],
  2: ['MEDICINE', 'b-med'],
  3: ['TOOLS', 'b-tool']
};

async function fetchCase(caseId) {
  const res = await fetch(`/api/case?case_id=${encodeURIComponent(caseId)}`);
  if (!res.ok) {
    alert(`Case '${caseId}' not found in Master Dataset.`);
    return;
  }
  campaignData = await res.json();
  selectedDay = 1;
  renderAll();
}

function loadCaseFromInput() {
  const txt = document.getElementById('customCaseInput').value.trim();
  const sel = document.getElementById('presetSelect').value;
  fetchCase(txt || sel);
}

document.getElementById('presetSelect').addEventListener('change', (e) => {
  document.getElementById('customCaseInput').value = '';
  fetchCase(e.target.value);
});

function renderAll() {
  if (!campaignData) return;
  renderDayStrip();
  const dayObj = campaignData.days[selectedDay - 1];
  renderKpis(dayObj);
  renderNetwork(dayObj);
  renderCrates(dayObj);
  renderWindows(dayObj);
  renderAlarmsAndRadio(dayObj);
}

function renderDayStrip() {
  const strip = document.getElementById('dayStrip');
  strip.innerHTML = '';
  campaignData.days.forEach(d => {
    const cls = d.day === selectedDay ? 'day-card active' : 'day-card';
    let stCls = 'ok-txt';
    if (d.trip_status === 'SKIPPED_UNREACHABLE') stCls = 'bad-txt';
    else if (d.trip_status === 'EVACUATION_ONE_WAY') stCls = 'evac-txt';
    strip.innerHTML += `
      <div class="${cls}" onclick="selectedDay=${d.day}; renderAll();">
        <div class="d-num">DAY ${d.day} &bull; TARGET ${d.dest}</div>
        <div class="d-evt">${d.event}</div>
        <div class="d-st ${stCls}">${d.trip_status}</div>
      </div>
    `;
  });
}

function renderKpis(d) {
  const kpi = document.getElementById('kpiGrid');
  const routeVal = d.reachable ? `${d.primary_route_cost}` : 'BLOCKED';
  const routeSub = d.reachable
    ? `Dijkstra == Bellman-Ford (${d.cheapest_path.length - 1} hops)`
    : `${d.blocked_count} wave roads closed`;
  const cargoGain = d.primary_cargo_val - d.baseline_cargo_val;
  const winGain = d.primary_win_val - d.baseline_win_val;

  kpi.innerHTML = `
    <div class="kpi">
      <div class="k-lbl">Active Case / Tier</div>
      <div class="k-val">${campaignData.case_id} <span style="font-size:0.9rem;color:var(--gold)">[${campaignData.tier}]</span></div>
      <div class="k-sub">Scenario ${campaignData.scenario} &bull; ${campaignData.num_nodes} nodes</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Cheapest Route Cost</div>
      <div class="k-val">${routeVal}</div>
      <div class="k-sub">${routeSub}</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Cargo Value (DP vs Greedy)</div>
      <div class="k-val">${d.primary_cargo_val} <span style="font-size:0.9rem;color:var(--muted)">/ ${d.baseline_cargo_val}</span></div>
      <div class="k-sub">+${cargoGain} DP advantage (Wt ${d.primary_cargo_wt}/${d.capacity})</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Rescue Window Value</div>
      <div class="k-val">${d.primary_win_val} <span style="font-size:0.9rem;color:var(--muted)">/ ${d.baseline_win_val}</span></div>
      <div class="k-sub">+${winGain} DP gain (${d.primary_win_cnt} max count)</div>
    </div>
    <div class="kpi">
      <div class="k-lbl">Kruskal MST Cable Cost</div>
      <div class="k-val">${d.mst_cable_cost}</div>
      <div class="k-sub">${d.reachable_nodes_count} reachable nodes spanned</div>
    </div>
  `;
}

function renderNetwork(d) {
  const svg = document.getElementById('netSvg');
  const nodes = d.vis_nodes;
  const edges = d.vis_edges;
  if (!nodes || nodes.length === 0) {
    svg.innerHTML = '<text x="20" y="40" fill="#9ca3af">Graph too large for live SVG (>250 nodes); summary telemetry active.</text>';
    document.getElementById('routeMeta').innerText =
      `Cheapest Path: ${d.cheapest_path.join(' -> ') || 'NONE'} | Fewest-Roads Path: ${d.fewest_roads_path.join(' -> ') || 'NONE'}`;
    return;
  }

  const pos = {};
  const n = nodes.length;
  const cx = 340, cy = 170;
  nodes.forEach((nd, idx) => {
    if (nd.loc_id === 0) {
      pos[nd.loc_id] = { x: 75, y: cy };
    } else if (nd.loc_id === d.dest) {
      pos[nd.loc_id] = { x: 605, y: cy };
    } else {
      const ring = (idx % 3) + 1;
      const angle = (idx * 2.39996); // golden angle spiral layout
      const rx = 95 + ring * 58;
      const ry = 48 + ring * 34;
      pos[nd.loc_id] = {
        x: Math.max(40, Math.min(640, cx + Math.cos(angle) * rx)),
        y: Math.max(28, Math.min(312, cy + Math.sin(angle) * ry))
      };
    }
  });

  const pathEdges = new Set();
  for (let i = 0; i < d.cheapest_path.length - 1; i++) {
    const a = d.cheapest_path[i], b = d.cheapest_path[i + 1];
    pathEdges.add(`${Math.min(a,b)}-${Math.max(a,b)}`);
  }
  const mstSet = new Set(d.mst_edge_pairs || []);

  let html = '';
  edges.forEach(e => {
    const p1 = pos[e.u], p2 = pos[e.v];
    if (!p1 || !p2) return;
    const key = `${Math.min(e.u,e.v)}-${Math.max(e.u,e.v)}`;
    let stroke = '#252a37', width = 1.2, dash = '';
    if (e.blocked) {
      stroke = '#dc2626'; width = 1.6; dash = 'stroke-dasharray="4,4"';
    } else if (pathEdges.has(key)) {
      stroke = '#10b981'; width = 3.5;
    } else if (mstSet.has(key)) {
      stroke = '#38bdf8'; width = 2.0;
    }
    html += `<line x1="${p1.x}" y1="${p1.y}" x2="${p2.x}" y2="${p2.y}" stroke="${stroke}" stroke-width="${width}" ${dash} opacity="0.88" />`;
  });

  nodes.forEach(nd => {
    const p = pos[nd.loc_id];
    let fill = '#4b5563', r = n > 60 ? 3.5 : 6.5;
    if (nd.loc_id === 0) { fill = '#facc15'; r = 10; }
    else if (nd.loc_id === d.dest) { fill = '#10b981'; r = 10; }
    html += `<circle cx="${p.x}" cy="${p.y}" r="${r}" fill="${fill}" stroke="#08090c" stroke-width="1.5" />`;
    if (n <= 45 || nd.loc_id === 0 || nd.loc_id === d.dest) {
      const lbl = nd.loc_id === 0 ? 'HQ(0)' : (nd.loc_id === d.dest ? `DEST(${nd.loc_id})` : nd.loc_id);
      html += `<text x="${p.x}" y="${p.y - r - 3}" fill="#e5e7eb" font-size="10" text-anchor="middle" font-weight="bold">${lbl}</text>`;
    }
  });

  svg.innerHTML = html;
  document.getElementById('routeMeta').innerHTML =
    `<strong style="color:#10b981">Dijkstra Cheapest:</strong> ${d.cheapest_path.join(' &rarr; ') || 'UNREACHABLE'} &nbsp;|&nbsp; ` +
    `<strong style="color:#facc15">BFS Fewest-Roads:</strong> ${d.fewest_roads_path.join(' &rarr; ') || 'UNREACHABLE'}`;
}

function renderCrates(d) {
  const pct = d.capacity > 0 ? Math.min(100, Math.round((d.primary_cargo_wt / d.capacity) * 100)) : 0;
  document.getElementById('capBadge').innerText = `Weight: ${d.primary_cargo_wt} / ${d.capacity} (${pct}%)`;
  document.getElementById('capBar').style.width = `${pct}%`;

  const tbody = document.getElementById('crateTableBody');
  if (!d.chosen_crates || d.chosen_crates.length === 0) {
    tbody.innerHTML = `<tr><td colspan="5" style="color:var(--muted);text-align:center;padding:18px;">No cargo dispatched (${d.trip_status})</td></tr>`;
    return;
  }
  tbody.innerHTML = d.chosen_crates.slice(0, 40).map(c => {
    const [cname, bcls] = CAT_NAMES[c.cat] || ['OTHER', 'b-tool'];
    const ratio = (c.value / Math.max(1, c.weight)).toFixed(2);
    return `<tr>
      <td>#${c.crate_id}</td>
      <td><span class="badge ${bcls}">${cname}</span></td>
      <td>${c.weight}</td>
      <td style="color:#fff;font-weight:700">${c.value}</td>
      <td style="color:var(--gold)">${ratio}</td>
    </tr>`;
  }).join('');
}

function renderWindows(d) {
  document.getElementById('winSummary').innerText =
    `DP Value: ${d.primary_win_val} vs Greedy: ${d.baseline_win_val} (${d.avail_windows}/${d.total_windows} open)`;
  const box = document.getElementById('ganttContainer');
  const wins = d.chosen_windows || [];
  if (wins.length === 0) {
    box.innerHTML = '<div style="color:var(--muted);padding:12px;">No rescue windows scheduled.</div>';
    return;
  }
  const minT = Math.min(...wins.map(w => w.start));
  const maxT = Math.max(...wins.map(w => w.finish), minT + 1);
  const span = maxT - minT;

  box.innerHTML = wins.slice(0, 14).map(w => {
    const left = ((w.start - minT) / span) * 100;
    const width = Math.max(2, ((w.finish - w.start) / span) * 100);
    return `
      <div class="gantt-row">
        <div class="gantt-lbl">W#${w.window_id} ($${w.value})</div>
        <div class="gantt-track">
          <div class="gantt-bar" style="left:${left}%;width:${width}%" title="[${w.start}, ${w.finish}]"></div>
        </div>
      </div>
    `;
  }).join('');
}

function renderAlarmsAndRadio(d) {
  const rad = campaignData.radio_summary;
  document.getElementById('radioStats').innerText =
    `Huffman: ${rad.huffman_bits}b vs 6-bit: ${rad.fixed_6bit_bits}b (${(rad.compression_ratio*100).toFixed(1)}%)`;

  const alarmBox = document.getElementById('alarmBox');
  alarmBox.innerHTML = (d.top_alarms || []).map(a =>
    `<div>[Tick ${String(a.release_tick).padStart(3,'0')}] <span style="color:#f87171;font-weight:700">PRIO ${a.priority}</span> &rarr; Alarm #${a.alarm_id} (arrived t=${a.arrival_tick})</div>`
  ).join('') || 'No alarms.';

  const radioBox = document.getElementById('radioBox');
  radioBox.innerHTML =
    `<div><strong style="color:var(--cyan)">Pattern:</strong> "${rad.sample_pattern}" &rarr; <strong>${rad.sample_hits}</strong> KMP hits</div>` +
    `<div style="margin:4px 0;"><strong style="color:var(--gold)">Report Edit Distance:</strong> ${rad.edit_distance} edits</div>` +
    `<div style="color:#9ca3af;word-break:break-all;">Log Preview: ${rad.log_preview}</div>`;
}

fetchCase('1-02');
</script>
</body>
</html>
"""


def build_ui_payload(case_data: dict) -> dict:
    """Builds rich JSON telemetry for all 7 days of a case for the Tactical Web HUD."""
    meta = case_data["meta"]
    case_id = str(meta["case_id"])
    capacity = int(meta["capacity"])
    waves = case_data.get("waves", [])
    num_nodes = len(case_data.get("locations", []))

    radio_logs = case_data.get("radio_log", [])
    full_log = "_".join(str(r["text"]) for r in sorted(radio_logs, key=lambda x: int(x.get("part", 0))))
    patterns = [str(p["pattern"]) for p in case_data.get("radio_patterns", [])]
    sample_pat = patterns[0] if patterns else ""
    sample_hits = len(kmp_search_overlapping(full_log, sample_pat)["positions"]) if sample_pat else 0

    reports = case_data.get("radio_reports", [])
    ed_res = (
        edit_distance_dp(str(reports[0]["report_a"]), str(reports[0]["report_b"]))
        if reports
        else {"distance": 0}
    )
    huf_res = huffman_encode(full_log)
    fix_res = fixed_6bit_encode(full_log)

    days_out = []
    for spec in DAY_SPECS:
        day = spec["day"]
        dest = int(meta[spec["dest_key"]])
        blocked = _get_blocked_roads_for_day(waves, spec)
        world = _apply_daily_world_changes(case_data, day)

        route_pri = dijkstra_heap_and_bfs(world["locations"], world["roads"], 0, dest, blocked)
        mst_pri = kruskal_mst_reachable(world["locations"], world["roads"], 0, blocked)

        if day <= 6 and route_pri["reachable"]:
            cargo_pri = knapsack_dp(world["crates"], capacity)
            cargo_base = knapsack_greedy_ratio(world["crates"], capacity)
            trip_status = "DISPATCHED"
        elif day == 7 and route_pri["reachable"]:
            cargo_pri = {"chosen": [], "total_value": 0, "total_weight": 0}
            cargo_base = {"chosen": [], "total_value": 0, "total_weight": 0}
            trip_status = "EVACUATION_ONE_WAY"
        else:
            cargo_pri = {"chosen": [], "total_value": 0, "total_weight": 0}
            cargo_base = {"chosen": [], "total_value": 0, "total_weight": 0}
            trip_status = "SKIPPED_UNREACHABLE"

        win_val_pri = schedule_max_value_dp_bsearch(world["windows"])
        win_cnt_pri = schedule_max_count_greedy(world["windows"])
        win_val_base = schedule_value_greedy_baseline(world["windows"])
        alarm_pri = release_alarms_max_heap(world["incidents"])

        vis_nodes = []
        vis_edges = []
        if num_nodes <= 250:
            vis_nodes = [{"loc_id": int(l["loc_id"]), "penalty": int(l["penalty"])} for l in world["locations"]]
            vis_edges = [
                {
                    "u": int(r["u"]),
                    "v": int(r["v"]),
                    "blocked": int(r.get("road_no", r.get("road_id", -1))) in blocked,
                }
                for r in world["roads"]
            ]

        mst_pairs = [
            f"{min(int(e['u']), int(e['v']))}-{max(int(e['u']), int(e['v']))}"
            for e in mst_pri["mst_edges"]
        ]

        days_out.append({
            "day": day,
            "event": spec["event"],
            "dest": dest,
            "blocked_count": len(blocked),
            "trip_status": trip_status,
            "reachable": route_pri["reachable"],
            "reachable_nodes_count": len(route_pri["reachable_nodes"]),
            "primary_route_cost": route_pri["cost"],
            "cheapest_path": route_pri["cheapest_path"],
            "fewest_roads_path": route_pri["fewest_roads_path"],
            "primary_cargo_val": cargo_pri["total_value"],
            "baseline_cargo_val": cargo_base["total_value"],
            "primary_cargo_wt": cargo_pri["total_weight"],
            "capacity": capacity,
            "chosen_crates": [
                {
                    "crate_id": int(c["crate_id"]),
                    "cat": int(c["cat"]),
                    "weight": int(c["weight"]),
                    "value": int(c["value"]),
                }
                for c in cargo_pri["chosen"]
            ],
            "avail_windows": len(world["windows"]),
            "total_windows": world["total_windows_before_filter"],
            "primary_win_val": win_val_pri["total_value"],
            "baseline_win_val": win_val_base["total_value"],
            "primary_win_cnt": win_cnt_pri["count"],
            "chosen_windows": [
                {
                    "window_id": int(w["window_id"]),
                    "start": int(w["start"]),
                    "finish": int(w["finish"]),
                    "value": int(w["value"]),
                }
                for w in win_val_pri["chosen"]
            ],
            "top_alarms": alarm_pri["release_order"][:15],
            "mst_cable_cost": mst_pri["total_cable_cost"],
            "mst_edge_pairs": mst_pairs,
            "vis_nodes": vis_nodes,
            "vis_edges": vis_edges,
        })

    return {
        "case_id": case_id,
        "tier": str(meta.get("tier", "?")),
        "scenario": str(meta.get("scenario", "?")),
        "num_nodes": num_nodes,
        "radio_summary": {
            "sample_pattern": sample_pat,
            "sample_hits": sample_hits,
            "edit_distance": ed_res["distance"],
            "huffman_bits": huf_res["total_bits"],
            "fixed_6bit_bits": fix_res["total_bits"],
            "compression_ratio": round(huf_res["total_bits"] / max(1, fix_res["total_bits"]), 3),
            "log_preview": full_log[:180] + ("..." if len(full_log) > 180 else ""),
        },
        "days": days_out,
    }


def start_server(master_dir: str = "data/master/dataset", port: int = 8737, open_browser: bool = True):
    ds = MasterDataset(master_dir)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass  # keep terminal clean

        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path == "/":
                body = HTML_PAGE.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif parsed.path == "/api/case":
                qs = urllib.parse.parse_qs(parsed.query)
                cid = qs.get("case_id", ["1-02"])[0]
                try:
                    case_data = ds.get_case(cid)
                    payload = json.dumps(build_ui_payload(case_data)).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)
                except KeyError:
                    self.send_response(404)
                    self.end_headers()
            else:
                self.send_response(404)
                self.end_headers()

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{port}"
    print(f"\n>>> LIFELINE TACTICAL COMMAND HUD LIVE AT: {url}")
    print(">>> Press Ctrl+C in this terminal when finished taking screenshots.\n")
    if open_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n>>> Tactical HUD server stopped.")
        server.server_close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="LIFELINE Bonus Tactical Web HUD")
    parser.add_argument("--master-dir", default="data/master/dataset")
    parser.add_argument("--port", type=int, default=8737)
    args = parser.parse_args()
    start_server(master_dir=args.master_dir, port=args.port, open_browser=True)