"""
ATM Journal Central Server
===========================
Runs on Ubuntu. Receives journal files from all ATM agents,
stores them organized by ATM and date, and serves a status API.

Requirements:
    pip install fastapi uvicorn python-multipart

Run:
    uvicorn server:app --host 0.0.0.0 --port 8000
"""

import os
import hashlib
import logging
from pathlib import Path
from datetime import datetime
from fastapi import FastAPI, File, UploadFile, Header, HTTPException
from fastapi.responses import JSONResponse, HTMLResponse
from fastapi.middleware.cors import CORSMiddleware

# ─────────────────────────────────────────────
#  CONFIG
# ─────────────────────────────────────────────
CONFIG = {
    "secret_token":  "GFHCGFbvg#$!@#~",
    "storage_root":  "./atm-journals",   # ✅ local folder
    "log_file":      "./atm-server.log", # ✅ local log file
}
# ─────────────────────────────────────────────

# Create folders
os.makedirs(CONFIG["storage_root"], exist_ok=True)

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(CONFIG["log_file"]),
        logging.StreamHandler()
    ]
)

log = logging.getLogger("atm-server")

app = FastAPI(title="ATM Journal Server", version="1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

activity_log = []

def record_activity(atm_id, filename, status, detail=""):
    entry = {
        "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "atm_id": atm_id,
        "filename": filename,
        "status": status,
        "detail": detail,
    }
    activity_log.insert(0, entry)
    if len(activity_log) > 200:
        activity_log.pop()

def verify_checksum(content, expected):
    return hashlib.md5(content).hexdigest() == expected

@app.post("/upload")
async def upload_journal(
    file: UploadFile = File(...),
    x_atm_id: str = Header(...),
    x_secret: str = Header(...),
    x_checksum: str = Header(None),
):
    if x_secret != CONFIG["secret_token"]:
        raise HTTPException(status_code=401, detail="Invalid token")

    content = await file.read()

    if x_checksum and not verify_checksum(content, x_checksum):
        raise HTTPException(status_code=400, detail="Checksum mismatch")

    date_str = datetime.now().strftime("%Y-%m-%d")
    dest_dir = Path(CONFIG["storage_root"]) / x_atm_id / date_str
    dest_dir.mkdir(parents=True, exist_ok=True)

    dest_file = dest_dir / file.filename

    if dest_file.exists():
        ts = datetime.now().strftime("%H%M%S")
        dest_file = dest_dir / f"{Path(file.filename).stem}_{ts}.txt"

    with open(dest_file, "wb") as f:
        f.write(content)

    log.info(f"SAVED: {dest_file}")

    record_activity(x_atm_id, dest_file.name, "OK")

    return {"status": "ok", "file": str(dest_file)}

@app.get("/status")
async def status():
    return {
        "status": "running",
        "time": datetime.now().isoformat(),
        "recent_activity": activity_log[:10],
    }

@app.get("/health")
async def health():
    return {"status": "ok"}

@app.get("/", response_class=HTMLResponse)
async def home():
    return """
    <h1>ATM Server Running ✅</h1>
    <p><a href="/docs">API Docs</a></p>
    <p><a href="/status">Status</a></p>
    """
