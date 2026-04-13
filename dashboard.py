
"""
Tableau de bord des opérations ATM
----------------------------------
Version complète : design original + panneau GAB + détail ATM + ping + filtre fichiers

Lancer :
    python dashboard.py

Ouvrir :
    http://VOTRE-IP-SERVEUR:8080
"""

import os
import json
import subprocess
import platform
from html import escape
from pathlib import Path
from datetime import datetime
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

STORAGE_ROOT = "atm-journals"
ACTIVITY_LOG = "/var/log/atm-activity.json"

# ─── ATM IP MAP ────────────────────────────────────────────────────────────────
# Edit this to map ATM folder names to their real IPs
ATM_IP_MAP = {
    "ATM-01": "192.168.100.147",
}


def ping_host(ip):
    """Returns True if host responds to ping."""
    if not ip:
        return None
    param = "-n" if platform.system().lower() == "windows" else "-c"
    try:
        result = subprocess.run(
            ["ping", param, "1", "-W", "1", ip],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=3
        )
        return result.returncode == 0
    except Exception:
        return None


# ─── HTML ──────────────────────────────────────────────────────────────────────

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta http-equiv="refresh" content="20">
  <title>Tableau de bord des opérations ATM</title>
  <style>
    :root {
      --bg: #f3f6fa;
      --surface: #ffffff;
      --surface-alt: #f8fafc;
      --border: #d9e2ec;
      --border-strong: #c4d0dd;
      --text: #102a43;
      --text-soft: #486581;
      --text-muted: #6b7c93;
      --primary: #0f3d6e;
      --primary-soft: #eaf1f8;
      --success: #18794e;
      --success-bg: #e9f7ef;
      --warning: #b7791f;
      --warning-bg: #fff7e6;
      --danger: #b42318;
      --danger-bg: #fff0ee;
      --shadow-sm: 0 1px 2px rgba(16,42,67,0.04);
      --shadow-md: 0 10px 30px rgba(16,42,67,0.06);
      --radius: 14px;
      --radius-sm: 10px;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    html, body { background: var(--bg); color: var(--text); font-family: "Segoe UI", Roboto, Arial, sans-serif; font-size: 14px; line-height: 1.5; }
    body { min-height: 100vh; }
    .container { max-width: 1360px; margin: 0 auto; padding: 28px; }

    /* TOPBAR */
    .topbar { display: flex; justify-content: space-between; align-items: center; gap: 20px; margin-bottom: 24px; padding: 22px 24px; background: var(--surface); border: 1px solid var(--border); border-radius: 18px; box-shadow: var(--shadow-sm); }
    .brand { display: flex; align-items: center; gap: 16px; }
    .brand-mark { width: 48px; height: 48px; border-radius: 12px; background: linear-gradient(180deg,#184a7a 0%,#0f3d6e 100%); color: #fff; display: flex; align-items: center; justify-content: center; font-weight: 700; font-size: 15px; letter-spacing: .08em; box-shadow: inset 0 1px 0 rgba(255,255,255,0.15); }
    .brand-text h1 { font-size: 22px; font-weight: 700; letter-spacing: -.02em; color: var(--primary); margin-bottom: 4px; }
    .brand-text p { color: var(--text-soft); font-size: 13px; }
    .topbar-right { display: flex; align-items: center; gap: 14px; }
    .status-panel { text-align: right; min-width: 220px; }
    .status-line { display: inline-flex; align-items: center; gap: 8px; font-size: 12px; font-weight: 600; color: var(--success); padding: 8px 12px; border-radius: 999px; background: var(--success-bg); border: 1px solid #cfe9d9; margin-bottom: 8px; }
    .status-dot { width: 8px; height: 8px; border-radius: 50%; background: var(--success); }
    .status-panel .time { color: var(--text-muted); font-size: 12px; }

    /* GAB BUTTON */
    .gab-btn { display: inline-flex; align-items: center; gap: 8px; padding: 10px 20px; background: var(--primary); color: #fff; border: none; border-radius: 10px; font-size: 14px; font-weight: 700; cursor: pointer; letter-spacing: .02em; transition: background .15s; white-space: nowrap; }
    .gab-btn:hover { background: #184a7a; }
    .gab-btn svg { width: 18px; height: 18px; }

    /* STATS */
    .stats { display: grid; grid-template-columns: repeat(4,minmax(0,1fr)); gap: 16px; margin-bottom: 24px; }
    .stat-card { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); padding: 20px 22px; box-shadow: var(--shadow-sm); }
    .stat-label { font-size: 12px; color: var(--text-muted); margin-bottom: 10px; text-transform: uppercase; letter-spacing: .04em; font-weight: 600; }
    .stat-value { font-size: 30px; font-weight: 700; letter-spacing: -.03em; color: var(--primary); }
    .stat-value.success { color: var(--success); }
    .stat-value.warning { color: var(--warning); }

    /* SECTION */
    .section { margin-bottom: 28px; }
    .section-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 14px; gap: 12px; }
    .section-title { font-size: 15px; font-weight: 700; color: var(--primary); }
    .section-note { font-size: 12px; color: var(--text-muted); }

    /* ATM GRID */
    .atm-grid { display: grid; grid-template-columns: repeat(auto-fill,minmax(330px,1fr)); gap: 16px; }
    .atm-card { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); box-shadow: var(--shadow-sm); overflow: hidden; transition: transform .15s ease, box-shadow .15s ease, border-color .15s ease; }
    .atm-card:hover { transform: translateY(-2px); box-shadow: var(--shadow-md); border-color: var(--border-strong); }
    .atm-card.online { border-left: 5px solid var(--success); }
    .atm-card.warning { border-left: 5px solid var(--warning); }
    .atm-card.offline { border-left: 5px solid var(--danger); }
    .atm-header { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; padding: 18px 18px 14px; border-bottom: 1px solid var(--border); background: var(--surface-alt); }
    .atm-title { display: flex; flex-direction: column; gap: 4px; }
    .atm-name { font-size: 16px; font-weight: 700; color: var(--text); }
    .atm-subtitle { font-size: 12px; color: var(--text-muted); }
    .atm-status { display: inline-flex; align-items: center; gap: 6px; padding: 6px 10px; border-radius: 999px; font-size: 12px; font-weight: 700; white-space: nowrap; }
    .atm-status.online { background: var(--success-bg); color: var(--success); border: 1px solid #cfe9d9; }
    .atm-status.warning { background: var(--warning-bg); color: var(--warning); border: 1px solid #f1dfb5; }
    .atm-status.offline { background: var(--danger-bg); color: var(--danger); border: 1px solid #f3c7c2; }
    .atm-body { padding: 18px; }
    .atm-metrics { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-bottom: 14px; }
    .metric { padding: 12px; border: 1px solid var(--border); border-radius: 12px; background: #fbfdff; }
    .metric-label { font-size: 11px; color: var(--text-muted); margin-bottom: 6px; text-transform: uppercase; letter-spacing: .03em; font-weight: 600; }
    .metric-value { font-size: 18px; font-weight: 700; color: var(--text); }
    .atm-row { display: flex; justify-content: space-between; gap: 16px; padding: 10px 0; border-top: 1px dashed #e6edf5; }
    .atm-row:first-of-type { border-top: none; padding-top: 0; }
    .atm-row-label { color: var(--text-soft); font-size: 13px; }
    .atm-row-value { color: var(--text); font-weight: 600; font-size: 13px; text-align: right; }
    .date-list { margin-top: 14px; display: flex; flex-wrap: wrap; gap: 8px; }
    .date-chip { display: inline-flex; align-items: center; padding: 6px 10px; font-size: 12px; border-radius: 999px; background: var(--primary-soft); color: var(--primary); border: 1px solid #d8e5f1; font-weight: 600; }

    /* TABLE */
    .table-card { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); overflow: hidden; box-shadow: var(--shadow-sm); }
    table { width: 100%; border-collapse: collapse; }
    thead th { text-align: left; font-size: 12px; text-transform: uppercase; letter-spacing: .04em; color: var(--text-muted); background: #f7faff; border-bottom: 1px solid var(--border); padding: 14px 16px; }
    tbody td { padding: 14px 16px; border-bottom: 1px solid #edf2f7; font-size: 13px; color: var(--text); vertical-align: top; }
    tbody tr:hover td { background: #fafcff; }
    tbody tr:last-child td { border-bottom: none; }
    .timestamp { color: var(--text-muted); white-space: nowrap; }
    .ok-badge { font-weight: 700; color: var(--success); }
    .err-badge { font-weight: 700; color: var(--danger); }
    .empty-state { background: var(--surface); border: 1px dashed var(--border-strong); border-radius: var(--radius); padding: 32px; text-align: center; color: var(--text-muted); }
    footer { margin-top: 24px; padding: 18px 4px 6px; color: var(--text-muted); font-size: 12px; text-align: center; }

    /* ── GAB PANEL (slide-over) ── */
    .overlay { display: none; position: fixed; inset: 0; background: rgba(16,42,67,0.35); z-index: 100; backdrop-filter: blur(2px); }
    .overlay.open { display: block; }
    .panel { position: fixed; top: 0; right: -520px; width: 520px; max-width: 100vw; height: 100vh; background: var(--surface); box-shadow: -8px 0 40px rgba(16,42,67,0.12); z-index: 101; display: flex; flex-direction: column; transition: right .25s cubic-bezier(.4,0,.2,1); overflow: hidden; }
    .panel.open { right: 0; }
    .panel-head { display: flex; align-items: center; justify-content: space-between; padding: 20px 24px; border-bottom: 1px solid var(--border); background: var(--surface-alt); flex-shrink: 0; }
    .panel-head h2 { font-size: 17px; font-weight: 700; color: var(--primary); }
    .panel-close { background: none; border: none; cursor: pointer; color: var(--text-muted); font-size: 20px; line-height: 1; padding: 4px 8px; border-radius: 6px; }
    .panel-close:hover { background: var(--border); }
    .panel-body { flex: 1; overflow-y: auto; padding: 20px 24px; }

    /* ATM LIST inside panel */
    .gab-list { display: flex; flex-direction: column; gap: 10px; }
    .gab-item { display: flex; align-items: center; justify-content: space-between; padding: 14px 16px; border: 1px solid var(--border); border-radius: 12px; cursor: pointer; transition: border-color .15s, box-shadow .15s; background: var(--surface); }
    .gab-item:hover { border-color: var(--primary); box-shadow: 0 0 0 3px var(--primary-soft); }
    .gab-item-left { display: flex; align-items: center; gap: 12px; }
    .gab-icon { width: 38px; height: 38px; border-radius: 10px; background: var(--primary-soft); display: flex; align-items: center; justify-content: center; font-weight: 700; font-size: 13px; color: var(--primary); border: 1px solid #d8e5f1; }
    .gab-item-name { font-weight: 700; font-size: 14px; color: var(--text); }
    .gab-item-sub { font-size: 12px; color: var(--text-muted); margin-top: 2px; }
    .pill { display: inline-flex; align-items: center; gap: 5px; padding: 4px 10px; border-radius: 999px; font-size: 12px; font-weight: 700; }
    .pill.online { background: var(--success-bg); color: var(--success); border: 1px solid #cfe9d9; }
    .pill.warning { background: var(--warning-bg); color: var(--warning); border: 1px solid #f1dfb5; }
    .pill.offline { background: var(--danger-bg); color: var(--danger); border: 1px solid #f3c7c2; }
    .pill-dot { width: 7px; height: 7px; border-radius: 50%; background: currentColor; }

    /* ATM DETAIL inside panel */
    .detail-back { display: inline-flex; align-items: center; gap: 6px; font-size: 13px; font-weight: 600; color: var(--primary); cursor: pointer; margin-bottom: 18px; background: none; border: none; padding: 0; }
    .detail-back:hover { text-decoration: underline; }
    .detail-title { font-size: 18px; font-weight: 700; color: var(--text); margin-bottom: 4px; }
    .detail-ip { font-size: 13px; color: var(--text-muted); margin-bottom: 16px; }
    .detail-section { font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: .05em; color: var(--text-muted); margin: 18px 0 10px; }
    .detail-row { display: flex; justify-content: space-between; padding: 10px 0; border-top: 1px solid #edf2f7; font-size: 13px; }
    .detail-row:first-of-type { border-top: none; }
    .detail-row-label { color: var(--text-soft); }
    .detail-row-value { font-weight: 600; color: var(--text); }
    .ping-ok { color: var(--success); font-weight: 700; }
    .ping-fail { color: var(--danger); font-weight: 700; }
    .ping-unknown { color: var(--text-muted); font-weight: 600; }

    /* FILE FILTER */
    .filter-bar { display: flex; gap: 10px; margin-bottom: 14px; flex-wrap: wrap; }
    .filter-input { flex: 1; min-width: 180px; padding: 9px 14px; border: 1px solid var(--border); border-radius: 10px; font-size: 13px; color: var(--text); background: var(--surface); outline: none; }
    .filter-input:focus { border-color: var(--primary); box-shadow: 0 0 0 3px var(--primary-soft); }
    .filter-select { padding: 9px 14px; border: 1px solid var(--border); border-radius: 10px; font-size: 13px; color: var(--text); background: var(--surface); cursor: pointer; outline: none; }
    .filter-select:focus { border-color: var(--primary); }
    .file-table { width: 100%; border-collapse: collapse; font-size: 13px; }
    .file-table th { text-align: left; font-size: 11px; text-transform: uppercase; letter-spacing: .04em; color: var(--text-muted); padding: 8px 10px; border-bottom: 1px solid var(--border); }
    .file-table td { padding: 10px 10px; border-bottom: 1px solid #edf2f7; vertical-align: middle; }
    .file-table tr:last-child td { border-bottom: none; }
    .file-table tr:hover td { background: #fafcff; }
    .dl-btn { display: inline-flex; align-items: center; gap: 5px; padding: 5px 12px; background: var(--primary-soft); color: var(--primary); border: 1px solid #d8e5f1; border-radius: 8px; font-size: 12px; font-weight: 700; text-decoration: none; transition: background .12s; }
    .dl-btn:hover { background: #d4e6f7; }
    .no-files { padding: 20px; text-align: center; color: var(--text-muted); font-size: 13px; }

    @media (max-width:1100px) { .stats { grid-template-columns: repeat(2,minmax(0,1fr)); } }
    @media (max-width:820px) { .topbar { flex-direction: column; align-items: flex-start; } .status-panel { text-align: left; min-width: auto; } }
    @media (max-width:640px) { .container { padding: 16px; } .stats { grid-template-columns: 1fr; } .atm-metrics { grid-template-columns: 1fr; } .atm-grid { grid-template-columns: 1fr; } thead { display: none; } table, tbody, tr, td { display: block; width: 100%; } tbody tr { border-bottom: 1px solid var(--border); } tbody td { padding: 8px 16px; border-bottom: none; } tbody td::before { content: attr(data-label); display: block; font-size: 11px; color: var(--text-muted); text-transform: uppercase; margin-bottom: 4px; font-weight: 700; letter-spacing: .03em; } .panel { width: 100vw; } }
  </style>
</head>
<body>
<div class="container">

  <!-- TOPBAR -->
  <div class="topbar">
    <div class="brand">
      <div class="brand-mark">ATM</div>
      <button class="gab-btn" onclick="openPanel()">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
          <rect x="2" y="7" width="20" height="14" rx="2"/><path d="M16 7V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v2"/><line x1="12" y1="12" x2="12" y2="16"/><line x1="10" y1="14" x2="14" y2="14"/>
        </svg>
        GAB
      </button>
      <div class="brand-text">
        <h1>Tableau de bord des opérations ATM</h1>
        <p>Surveillance centralisée des journaux, suivi des fichiers et vue d'ensemble de l'activité</p>
      </div>
    </div>
    <div class="topbar-right">
      <div class="status-panel">
        <div class="status-line"><span class="status-dot"></span>Système en ligne</div>
        <div class="time">Dernière actualisation : __CURRENT_TIME__</div>
      </div>
    </div>
  </div>

  <!-- STATS -->
  <div class="stats">
    <div class="stat-card"><div class="stat-label">Nombre total d'ATM</div><div class="stat-value">__TOTAL_ATMS__</div></div>
    <div class="stat-card"><div class="stat-label">Actifs aujourd'hui</div><div class="stat-value success">__ACTIVE_TODAY__</div></div>
    <div class="stat-card"><div class="stat-label">Fichiers journaux</div><div class="stat-value">__TOTAL_FILES__</div></div>
    <div class="stat-card"><div class="stat-label">Stockage utilisé</div><div class="stat-value warning">__TOTAL_SIZE__</div></div>
  </div>

  <!-- ATM GRID -->
  <div class="section">
    <div class="section-header">
      <div class="section-title">État du réseau ATM</div>
      <div class="section-note">Actualisation automatique toutes les 20 secondes</div>
    </div>
    <div class="atm-grid">__ATM_CARDS__</div>
  </div>

  <!-- ACTIVITY TABLE -->
  <div class="section">
    <div class="section-header">
      <div class="section-title">Activité récente</div>
      <div class="section-note">Derniers événements de traitement des journaux</div>
    </div>
    <div class="table-card">
      <table>
        <thead><tr><th>Heure</th><th>ID ATM</th><th>Nom du fichier</th><th>Statut</th><th>Détail</th></tr></thead>
        <tbody>__ACTIVITY_ROWS__</tbody>
      </table>
    </div>
  </div>

  <footer>Serveur des journaux ATM · Répertoire de stockage : __STORAGE_ROOT__ · Généré le __CURRENT_TIME__</footer>
</div>

<!-- OVERLAY -->
<div class="overlay" id="overlay" onclick="closePanel()"></div>

<!-- GAB SLIDE PANEL -->
<div class="panel" id="panel">
  <div class="panel-head">
    <h2 id="panel-title">📋 Liste des GAB</h2>
    <button class="panel-close" onclick="closePanel()">✕</button>
  </div>
  <div class="panel-body" id="panel-body">
    <!-- filled by JS -->
  </div>
</div>

<script>
// ── DATA injected from Python ──────────────────────────────────────────────
const ATM_DATA = __ATM_JSON__;

// ── Panel open/close ───────────────────────────────────────────────────────
function openPanel() {
  document.getElementById('overlay').classList.add('open');
  document.getElementById('panel').classList.add('open');
  showList();
}
function closePanel() {
  document.getElementById('overlay').classList.remove('open');
  document.getElementById('panel').classList.remove('open');
}

// ── ATM LIST VIEW ──────────────────────────────────────────────────────────
function showList() {
  document.getElementById('panel-title').textContent = '📋 Liste des GAB';
  const body = document.getElementById('panel-body');

  const statusLabel = { online: 'Opérationnel', warning: 'Attention requise', offline: 'Hors ligne' };

  let html = '<div class="gab-list">';
  for (const [id, d] of Object.entries(ATM_DATA)) {
    const st = d.status;
    const label = statusLabel[st] || st;
    const initials = id.replace(/[^A-Z0-9]/gi,'').slice(0,3).toUpperCase();
    html += `
      <div class="gab-item" onclick="showDetail('${escHtml(id)}')">
        <div class="gab-item-left">
          <div class="gab-icon">${escHtml(initials)}</div>
          <div>
            <div class="gab-item-name">${escHtml(id)}</div>
            <div class="gab-item-sub">IP : ${escHtml(d.ip || 'Non configurée')} &nbsp;·&nbsp; ${d.total_files} fichier(s)</div>
          </div>
        </div>
        <span class="pill ${st}"><span class="pill-dot"></span>${label}</span>
      </div>`;
  }
  html += '</div>';
  body.innerHTML = html;
}

// ── ATM DETAIL VIEW ────────────────────────────────────────────────────────
function showDetail(atmId) {
  const d = ATM_DATA[atmId];
  if (!d) return;
  document.getElementById('panel-title').textContent = atmId;

  const statusLabel = { online: 'Opérationnel', warning: 'Attention requise', offline: 'Hors ligne' };
  const st = d.status;

  let pingHtml;
  if (d.ping === true)       pingHtml = '<span class="ping-ok">✔ En ligne</span>';
  else if (d.ping === false)  pingHtml = '<span class="ping-fail">✘ Hors ligne</span>';
  else                        pingHtml = '<span class="ping-unknown">— IP non configurée</span>';

  // Build files array for filter
  const filesJson = JSON.stringify(d.files || []);

  let html = `
    <button class="detail-back" onclick="showList()">← Retour</button>
    <div class="detail-title">${escHtml(atmId)}</div>
    <div class="detail-ip">IP : ${escHtml(d.ip || 'Non configurée')}</div>

    <div class="detail-section">Informations générales</div>
    <div class="detail-row"><span class="detail-row-label">Statut journal</span><span class="detail-row-value"><span class="pill ${st}">${statusLabel[st]||st}</span></span></div>
    <div class="detail-row"><span class="detail-row-label">Ping réseau</span><span class="detail-row-value">${pingHtml}</span></div>
    <div class="detail-row"><span class="detail-row-label">Dernière activité</span><span class="detail-row-value">${escHtml(d.last_seen)}</span></div>
    <div class="detail-row"><span class="detail-row-label">Dernier fichier de sauvegarde</span><span class="detail-row-value">${escHtml(d.last_backup)}</span></div>
    <div class="detail-row"><span class="detail-row-label">Total fichiers</span><span class="detail-row-value">${d.total_files}</span></div>
    <div class="detail-row"><span class="detail-row-label">Volume stocké</span><span class="detail-row-value">${escHtml(d.total_size_kb)} Ko</span></div>

    <div class="detail-section">Fichiers journaux</div>
    <div class="filter-bar">
      <input class="filter-input" id="filter-name" placeholder="Filtrer par nom de fichier…" oninput="filterFiles('${escAttr(atmId)}')" />
      <select class="filter-select" id="filter-date" onchange="filterFiles('${escAttr(atmId)}')">
        <option value="">Toutes les dates</option>
        ${d.dates.map(dt => `<option value="${escAttr(dt)}">${escHtml(dt)}</option>`).join('')}
      </select>
    </div>
    <div id="file-results">
      <table class="file-table">
        <thead><tr><th>#</th><th>Nom du fichier</th><th>Date</th><th>Taille</th><th>Action</th></tr></thead>
        <tbody id="file-tbody"></tbody>
      </table>
    </div>`;

  document.getElementById('panel-body').innerHTML = html;

  // Store files in a hidden element for JS to filter
  window._currentFiles = d.files || [];
  renderFileTable(window._currentFiles);
}

function filterFiles(atmId) {
  const nameQ = document.getElementById('filter-name').value.toLowerCase();
  const dateQ = document.getElementById('filter-date').value;
  let files = window._currentFiles || [];

  if (nameQ) files = files.filter(f => f.name.toLowerCase().includes(nameQ));
  if (dateQ) files = files.filter(f => f.date === dateQ);
  renderFileTable(files);
}

function renderFileTable(files) {
  const tbody = document.getElementById('file-tbody');
  if (!files.length) {
    tbody.innerHTML = '<tr><td colspan="5" class="no-files">Aucun fichier trouvé</td></tr>';
    return;
  }
  tbody.innerHTML = files.map((f, i) => {
    const ext = f.name.includes('.') ? f.name.split('.').pop().toUpperCase() : 'FILE';
    const extColors = {TXT:'#486581',FIN:'#0f3d6e',XLSX:'#18794e',PDF:'#b42318',CSV:'#b7791f'};
    const extColor = extColors[ext] || '#6b7c93';
    return `
    <tr>
      <td style="color:var(--text-muted);font-size:12px">${i+1}</td>
      <td style="font-weight:600">${escHtml(f.name)} <span style="display:inline-block;padding:1px 7px;border-radius:5px;font-size:10px;font-weight:700;background:${extColor}18;color:${extColor};border:1px solid ${extColor}33;margin-left:4px">${ext}</span></td>
      <td class="timestamp">${escHtml(f.date)}</td>
      <td class="timestamp">${f.size_kb} Ko</td>
      <td><a class="dl-btn" href="/download?file=${encodeURIComponent(f.path)}">⬇ Télécharger</a></td>
    </tr>`;
  }).join('');
}

// ── Helpers ────────────────────────────────────────────────────────────────
function escHtml(s) {
  return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}
function escAttr(s) {
  return String(s).replace(/'/g,"\\'");
}
</script>
</body>
</html>
"""


# ─── DATA HELPERS ──────────────────────────────────────────────────────────────

def format_size_from_kb(total_kb):
    if total_kb < 1024:
        return f"{total_kb:.1f} Ko"
    return f"{total_kb / 1024:.2f} Mo"


def get_storage_data():
    storage = Path(STORAGE_ROOT)
    atms = {}
    today = datetime.now().strftime("%Y-%m-%d")

    if not storage.exists():
        return atms

    for atm_dir in sorted(storage.iterdir()):
        if not atm_dir.is_dir():
            continue

        all_files = [f for f in atm_dir.rglob("*") if f.is_file()]
        dates = sorted([d.name for d in atm_dir.iterdir() if d.is_dir()])
        total_size_bytes = sum(f.stat().st_size for f in all_files)
        total_size_kb = round(total_size_bytes / 1024, 1)

        today_path = atm_dir / today
        today_files = [f for f in today_path.iterdir() if f.is_file()] if today_path.exists() else []

        last_seen = dates[-1] if dates else None
        if last_seen == today:
            status = "online"
        elif last_seen:
            status = "warning"
        else:
            status = "offline"

        # Last backup = most recently modified file (any type)
        last_backup = "—"
        if all_files:
            newest = max(all_files, key=lambda f: f.stat().st_mtime)
            last_backup = datetime.fromtimestamp(newest.stat().st_mtime).strftime("%Y-%m-%d %H:%M") + f"  ({newest.name})"

        # Build file list for JS — all file types
        file_list = []
        for f in sorted(all_files, key=lambda x: x.stat().st_mtime, reverse=True):
            parts = f.relative_to(atm_dir).parts
            file_date = parts[0] if len(parts) > 1 else "—"
            file_list.append({
                "name": f.name,
                "date": file_date,
                "size_kb": round(f.stat().st_size / 1024, 1),
                "path": str(f),
            })

        ip = ATM_IP_MAP.get(atm_dir.name)
        ping_result = ping_host(ip)

        atms[atm_dir.name] = {
            "status": status,
            "ip": ip or "",
            "ping": ping_result,
            "total_files": len(all_files),
            "today_files": len(today_files),
            "total_size_kb": total_size_kb,
            "dates": dates,
            "last_seen": last_seen or "jamais",
            "last_backup": last_backup,
            "files": file_list,
        }

    return atms


# ─── CARD BUILDER (original design) ───────────────────────────────────────────

def build_atm_card(atm_id, data):
    status = data["status"]
    status_label = {"online": "Opérationnel", "warning": "Attention requise", "offline": "Hors ligne"}.get(status, status.title())

    safe_id = escape(str(atm_id))
    safe_last = escape(str(data["last_seen"]))
    safe_size = escape(f"{data['total_size_kb']} Ko")
    safe_count = escape(str(len(data["dates"])))
    dates_html = "".join(f'<span class="date-chip">{escape(str(d))}</span>' for d in data["dates"][-5:])

    return f"""
    <div class="atm-card {status}">
      <div class="atm-header">
        <div class="atm-title">
          <div class="atm-name">{safe_id}</div>
          <div class="atm-subtitle">Nœud de collecte des journaux ATM</div>
        </div>
        <div class="atm-status {status}">{escape(status_label)}</div>
      </div>
      <div class="atm-body">
        <div class="atm-metrics">
          <div class="metric"><div class="metric-label">Fichiers du jour</div><div class="metric-value">{data['today_files']}</div></div>
          <div class="metric"><div class="metric-label">Total fichiers</div><div class="metric-value">{data['total_files']}</div></div>
        </div>
        <div class="atm-row"><span class="atm-row-label">Dernière activité</span><span class="atm-row-value">{safe_last}</span></div>
        <div class="atm-row"><span class="atm-row-label">Volume stocké</span><span class="atm-row-value">{safe_size}</span></div>
        <div class="atm-row"><span class="atm-row-label">Dates récentes des journaux</span><span class="atm-row-value">{safe_count} disponibles</span></div>
        <div class="date-list">{dates_html}</div>
      </div>
    </div>"""


# ─── ACTIVITY TABLE ────────────────────────────────────────────────────────────

def build_activity_rows(log_path=ACTIVITY_LOG):
    rows = []
    try:
        if os.path.exists(log_path):
            with open(log_path, "r", encoding="utf-8") as f:
                entries = json.load(f)
            for e in entries[:30]:
                status_text = str(e.get("status", ""))
                badge = "ok-badge" if status_text.upper() == "OK" else "err-badge"
                rows.append(f"""<tr>
  <td class="timestamp" data-label="Heure">{escape(str(e.get('time','')))}</td>
  <td data-label="ID ATM">{escape(str(e.get('atm_id','')))}</td>
  <td data-label="Nom du fichier">{escape(str(e.get('filename','')))}</td>
  <td class="{badge}" data-label="Statut">{escape(status_text)}</td>
  <td class="timestamp" data-label="Détail">{escape(str(e.get('detail','')))}</td>
</tr>""")
    except Exception:
        pass

    if not rows:
        storage = Path(STORAGE_ROOT)
        if storage.exists():
            try:
                all_files = sorted(
                    [f for f in storage.rglob("*") if f.is_file()],
                    key=lambda f: f.stat().st_mtime, reverse=True
                )
                for f in all_files[:20]:
                    parts = f.relative_to(storage).parts
                    atm_id = parts[0] if parts else "?"
                    mtime = datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")
                    size_kb = round(f.stat().st_size / 1024, 1)
                    rows.append(f"""<tr>
  <td class="timestamp" data-label="Heure">{escape(mtime)}</td>
  <td data-label="ID ATM">{escape(str(atm_id))}</td>
  <td data-label="Nom du fichier">{escape(f.name)}</td>
  <td class="ok-badge" data-label="Statut">ENREGISTRÉ</td>
  <td class="timestamp" data-label="Détail">{escape(str(size_kb))} Ko</td>
</tr>""")
            except Exception:
                pass

    if not rows:
        return "<tr><td colspan='5' style='color:#6b7c93;text-align:center;padding:2rem'>Aucune activité disponible</td></tr>"
    return "\n".join(rows)


# ─── HTTP HANDLER ──────────────────────────────────────────────────────────────

class DashboardHandler(BaseHTTPRequestHandler):

    def do_GET(self):
        parsed = urlparse(self.path)

        # ── DOWNLOAD ──
        if parsed.path == "/download":
            qs = parse_qs(parsed.query)
            file_param = qs.get("file", [None])[0]
            if not file_param:
                self._respond(400, "text/plain", b"Bad request")
                return
            full = Path(file_param).resolve()
            root = Path(STORAGE_ROOT).resolve()
            if not str(full).startswith(str(root)) or not full.exists():
                self._respond(403, "text/plain", b"Forbidden")
                return
            with open(full, "rb") as fh:
                data = fh.read()
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Disposition", f'attachment; filename="{full.name}"')
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        # ── DASHBOARD ──
        atms = get_storage_data()
        now = datetime.now()
        today = now.strftime("%Y-%m-%d")
        current_time = now.strftime("%Y-%m-%d %H:%M:%S")

        total_files = sum(d["total_files"] for d in atms.values())
        total_size_kb = sum(d["total_size_kb"] for d in atms.values())
        active_today = sum(1 for d in atms.values() if d["last_seen"] == today)

        status_priority = {"offline": 0, "warning": 1, "online": 2}
        sorted_atms = sorted(atms.items(), key=lambda x: (status_priority.get(x[1]["status"], 9), x[0].lower()))

        atm_cards = "\n".join(build_atm_card(aid, d) for aid, d in sorted_atms)
        if not atm_cards:
            atm_cards = "<div class='empty-state'>Aucun ATM connecté pour le moment. En attente d'activité journalière.</div>"

        # Serialize ATM data for JS (exclude heavy file list from card section, keep for panel)
        atm_json = json.dumps({aid: {
            "status": d["status"],
            "ip": d["ip"],
            "ping": d["ping"],
            "total_files": d["total_files"],
            "today_files": d["today_files"],
            "total_size_kb": d["total_size_kb"],
            "last_seen": d["last_seen"],
            "last_backup": d["last_backup"],
            "dates": d["dates"],
            "files": d["files"],
        } for aid, d in atms.items()}, ensure_ascii=False)

        html = (
            HTML_TEMPLATE
            .replace("__CURRENT_TIME__", escape(current_time))
            .replace("__TOTAL_ATMS__", str(len(atms)))
            .replace("__ACTIVE_TODAY__", str(active_today))
            .replace("__TOTAL_FILES__", str(total_files))
            .replace("__TOTAL_SIZE__", escape(format_size_from_kb(total_size_kb)))
            .replace("__ATM_CARDS__", atm_cards)
            .replace("__ACTIVITY_ROWS__", build_activity_rows())
            .replace("__STORAGE_ROOT__", escape(STORAGE_ROOT))
            .replace("__ATM_JSON__", atm_json)
        )

        self._respond(200, "text/html; charset=utf-8", html.encode("utf-8"))

    def _respond(self, code, content_type, body):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        pass


# ─── MAIN ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    port = 8080
    print(f"Tableau de bord disponible sur http://0.0.0.0:{port}")
    HTTPServer(("0.0.0.0", port), DashboardHandler).serve_forever()
