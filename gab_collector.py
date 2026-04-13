#!/usr/bin/env python3
"""
GAB Collector — Linux SMB Share Listener
==========================================
Runs via cron at midnight. For each GAB:
  1. Tries to mount its SMB shared folder
  2. Copies new files into atm-journals/<GAB_ID>/<date>/
  3. Records success or ALERT in alerts.json (shown in the web dashboard)

Configuration: edit GAB_CONFIG below with your credentials.

Requirements:
    sudo apt install cifs-utils
    pip install --break-system-packages pysmb

Run manually:
    python3 gab_collector.py

Cron (runs every day at midnight):
    0 0 * * * /usr/bin/python3 /home/mo06/Downloads/ATM/gab_collector.py >> /home/mo06/Downloads/ATM/collector.log 2>&1
"""

import os
import json
import time
import shutil
import logging
import subprocess
from pathlib import Path
from datetime import datetime

# ─── CONFIGURATION ─────────────────────────────────────────────────────────────
# Fill in each GAB's IP, share name, username, and password.
# The collector will try each GAB in order, wait RETRY_WAIT_SECONDS between them.

GAB_CONFIG = [
    {
        "id":       "GAB-01",
        "ip":       "192.168.100.94",        # IP of the Windows ATM machine
        "share":    "bci",             # SMB share name (e.g. \\192.168.1.101\ATM_LOGS)
        "username": "P C",            # Windows username
        "password": "22840260",            # Windows password
        "remote_path": "",                  # subfolder inside the share, leave "" for root
    },
    {
        "id":       "GAB-02",
        "ip":       "192.168.1.102",
        "share":    "ATM_LOGS",
        "username": "CHANGE_ME",
        "password": "CHANGE_ME",
        "remote_path": "",
    },
    {
        "id":       "GAB-03",
        "ip":       "192.168.1.103",
        "share":    "ATM_LOGS",
        "username": "CHANGE_ME",
        "password": "CHANGE_ME",
        "remote_path": "",
    },
    # ← Add as many GABs as you need, same structure
]

STORAGE_ROOT     = Path(__file__).parent / "atm-journals"   # same folder your web app uses
MOUNT_BASE       = Path("/mnt/gab_mounts")                  # temp mount points
ALERTS_FILE      = Path(__file__).parent / "alerts.json"    # read by web dashboard
RETRY_WAIT_SECS  = 180   # 3 minutes between GABs (or after failure)
MOUNT_TIMEOUT    = 30    # seconds to wait for mount

# ─── LOGGING ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("gab-collector")

# ─── ALERT HELPERS ─────────────────────────────────────────────────────────────

def load_alerts():
    if ALERTS_FILE.exists():
        try:
            with open(ALERTS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return []

def save_alert(gab_id: str, status: str, message: str):
    """Append an alert entry. The web dashboard reads this file."""
    alerts = load_alerts()
    alerts.insert(0, {
        "time":    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "gab_id":  gab_id,
        "status":  status,   # "OK", "FAILED", "WARN"
        "message": message,
    })
    # Keep only the last 500 alerts
    alerts = alerts[:500]
    with open(ALERTS_FILE, "w", encoding="utf-8") as f:
        json.dump(alerts, f, ensure_ascii=False, indent=2)

# ─── MOUNT / UNMOUNT ───────────────────────────────────────────────────────────

def mount_share(gab: dict, mount_point: Path) -> bool:
    """Mount the GAB's SMB share. Returns True on success."""
    mount_point.mkdir(parents=True, exist_ok=True)

    # Build the SMB URL
    share_path = f"//{gab['ip']}/{gab['share']}"
    options = (
        f"username={gab['username']},"
        f"password={gab['password']},"
        "vers=3.0,"       # try SMB3; fall back to 2.0 if needed
        "iocharset=utf8,"
        "uid=0,gid=0,"
        "file_mode=0644,dir_mode=0755"
    )

    cmd = ["mount", "-t", "cifs", share_path, str(mount_point), "-o", options]
    log.info(f"[{gab['id']}] Mounting {share_path} → {mount_point}")

    try:
        result = subprocess.run(cmd, timeout=MOUNT_TIMEOUT, capture_output=True, text=True)
        if result.returncode == 0:
            log.info(f"[{gab['id']}] Mount OK")
            return True
        else:
            log.error(f"[{gab['id']}] Mount FAILED: {result.stderr.strip()}")
            return False
    except subprocess.TimeoutExpired:
        log.error(f"[{gab['id']}] Mount timed out after {MOUNT_TIMEOUT}s")
        return False
    except Exception as e:
        log.error(f"[{gab['id']}] Mount error: {e}")
        return False

def unmount_share(mount_point: Path):
    """Unmount cleanly."""
    try:
        subprocess.run(["umount", "-l", str(mount_point)], timeout=10, capture_output=True)
        log.info(f"Unmounted {mount_point}")
    except Exception as e:
        log.warning(f"Unmount warning: {e}")

# ─── FILE COPY ─────────────────────────────────────────────────────────────────

def collect_files(gab: dict, mount_point: Path) -> tuple[int, int]:
    """
    Walk the mounted share and copy files into atm-journals/<GAB_ID>/<date>/.
    Returns (files_copied, files_skipped).
    """
    source = mount_point / gab.get("remote_path", "")
    if not source.exists():
        log.warning(f"[{gab['id']}] Remote path does not exist: {source}")
        return 0, 0

    today     = datetime.now().strftime("%Y-%m-%d")
    dest_dir  = STORAGE_ROOT / gab["id"] / today
    dest_dir.mkdir(parents=True, exist_ok=True)

    copied  = 0
    skipped = 0

    for src_file in source.rglob("*"):
        if not src_file.is_file():
            continue

        dest_file = dest_dir / src_file.name

        # Skip if already copied (same size = already have it)
        if dest_file.exists() and dest_file.stat().st_size == src_file.stat().st_size:
            skipped += 1
            continue

        try:
            shutil.copy2(str(src_file), str(dest_file))
            log.info(f"[{gab['id']}] Copied: {src_file.name}")
            copied += 1
        except Exception as e:
            log.error(f"[{gab['id']}] Failed to copy {src_file.name}: {e}")

    return copied, skipped

# ─── MAIN LOOP ─────────────────────────────────────────────────────────────────

def run():
    log.info("=" * 60)
    log.info(f"GAB Collector started — {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    log.info(f"Processing {len(GAB_CONFIG)} GAB(s)")
    log.info("=" * 60)

    STORAGE_ROOT.mkdir(parents=True, exist_ok=True)
    MOUNT_BASE.mkdir(parents=True, exist_ok=True)

    for i, gab in enumerate(GAB_CONFIG):
        gab_id      = gab["id"]
        mount_point = MOUNT_BASE / gab_id

        log.info(f"\n[{gab_id}] ─── Starting collection ({i+1}/{len(GAB_CONFIG)}) ───")

        # 1. Try to mount
        mounted = mount_share(gab, mount_point)

        if not mounted:
            msg = f"Could not mount SMB share at //{gab['ip']}/{gab['share']}"
            log.error(f"[{gab_id}] ALERT: {msg}")
            save_alert(gab_id, "FAILED", msg)

            # Wait before moving to next GAB
            if i < len(GAB_CONFIG) - 1:
                log.info(f"Waiting {RETRY_WAIT_SECS}s before next GAB…")
                time.sleep(RETRY_WAIT_SECS)
            continue

        # 2. Copy files
        try:
            copied, skipped = collect_files(gab, mount_point)
            msg = f"Collected {copied} new file(s), {skipped} already existed"
            log.info(f"[{gab_id}] {msg}")

            if copied == 0 and skipped == 0:
                save_alert(gab_id, "WARN", "Mounted OK but share appears empty — no files found")
            else:
                save_alert(gab_id, "OK", msg)

        except Exception as e:
            save_alert(gab_id, "FAILED", f"Error during file collection: {e}")
            log.error(f"[{gab_id}] Collection error: {e}")

        finally:
            unmount_share(mount_point)

        # 3. Wait before next GAB
        if i < len(GAB_CONFIG) - 1:
            log.info(f"Waiting {RETRY_WAIT_SECS}s before next GAB…")
            time.sleep(RETRY_WAIT_SECS)

    log.info("\n" + "=" * 60)
    log.info("GAB Collector finished.")
    log.info("=" * 60)

if __name__ == "__main__":
    run()
