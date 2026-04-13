"""
PATCH for app.py — Add GAB Alerts Panel to the Dashboard
=========================================================
Apply these 3 changes to your existing app.py.
Nothing else changes — your design stays exactly the same.
"""

# ══════════════════════════════════════════════════════════════
# CHANGE 1 — Add ALERTS_FILE path near the top of app.py,
#            right after the other CONFIG constants:
# ══════════════════════════════════════════════════════════════

ALERTS_FILE = "alerts.json"   # written by gab_collector.py


# ══════════════════════════════════════════════════════════════
# CHANGE 2 — Add this helper function anywhere above the routes:
# ══════════════════════════════════════════════════════════════

def build_alerts_rows():
    """Read alerts.json and return HTML rows for the alerts table."""
    rows = []
    try:
        if os.path.exists(ALERTS_FILE):
            with open(ALERTS_FILE, "r", encoding="utf-8") as f:
                entries = json.load(f)
            for e in entries[:50]:          # show last 50 alerts
                status = str(e.get("status", "")).upper()
                if status == "OK":
                    badge = "ok-badge"
                elif status == "WARN":
                    badge = "warn-badge"    # add this CSS class (see Change 3)
                else:
                    badge = "err-badge"

                rows.append(f"""<tr>
  <td class="timestamp" data-label="Heure">{escape(str(e.get('time','')))}</td>
  <td data-label="GAB">{escape(str(e.get('gab_id','')))}</td>
  <td class="{badge}" data-label="Statut">{escape(status)}</td>
  <td data-label="Message">{escape(str(e.get('message','')))}</td>
</tr>""")
    except Exception:
        pass

    if not rows:
        return "<tr><td colspan='4' style='color:#6b7c93;text-align:center;padding:2rem'>Aucune alerte disponible</td></tr>"
    return "\n".join(rows)


# ══════════════════════════════════════════════════════════════
# CHANGE 3 — In DASHBOARD_HTML:
#
# A) Add this CSS inside the <style> block (near .err-badge):
# ══════════════════════════════════════════════════════════════

EXTRA_CSS = """
    .warn-badge { font-weight: 700; color: var(--warning); }

    /* Alert badge in topbar */
    .alert-indicator { display:inline-flex;align-items:center;gap:6px;padding:7px 13px;
      border-radius:999px;font-size:12px;font-weight:700;cursor:pointer;
      background:var(--warning-bg);color:var(--warning);border:1px solid #f1dfb5;
      text-decoration:none; }
    .alert-indicator.has-failures { background:var(--danger-bg);color:var(--danger);border:1px solid #f3c7c2; }
    .alert-dot { width:8px;height:8px;border-radius:50%;background:currentColor;animation:blink 1.2s infinite; }
    @keyframes blink { 0%,100%{opacity:1}50%{opacity:.3} }
"""

# ──────────────────────────────────────────────────────────────
# B) Add this section in DASHBOARD_HTML right after the
#    "Activité récente" section (before </div> closing container):
# ──────────────────────────────────────────────────────────────

ALERTS_SECTION_HTML = """
  <div class="section">
    <div class="section-header">
      <div class="section-title">🔔 Alertes de collecte GAB</div>
      <div class="section-note">Statut du collecteur nocturne (cron minuit)</div>
    </div>
    <div class="table-card">
      <table>
        <thead><tr><th>Heure</th><th>GAB</th><th>Statut</th><th>Message</th></tr></thead>
        <tbody>{{ alerts_rows | safe }}</tbody>
      </table>
    </div>
  </div>
"""

# ──────────────────────────────────────────────────────────────
# C) In the dashboard() route function, add alerts_rows to the
#    render_template_string call:
# ──────────────────────────────────────────────────────────────

# BEFORE (inside render_template_string):
#     storage_root  = STORAGE_ROOT,
#     atm_json      = atm_json,
# )

# AFTER:
#     storage_root  = STORAGE_ROOT,
#     atm_json      = atm_json,
#     alerts_rows   = build_alerts_rows(),    # ← add this line
# )
