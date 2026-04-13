"""
ATM Journal Agent
=================
Runs on each ATM (Windows 10) as a Windows Service.
Watches the journal folder and sends any new .txt file to the central server.

Requirements:
    pip install watchdog requests

Configuration:
    Edit the CONFIG section below before deploying.
"""

import os
import time
import json
import logging
import hashlib
import threading
import requests
from pathlib import Path
from datetime import datetime
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

# ─────────────────────────────────────────────
#  CONFIG  — edit these before deploying
# ─────────────────────────────────────────────
CONFIG = {
    "atm_id":         "ATM-01",                         # Unique ID for this ATM
    "watch_folder":   r"C:\ATM\Journals",               # Folder where journal .txt files appear
    "server_url":     "http://192.168.1.100:8000",      # Your Ubuntu server IP and port
    "secret_token":   "CHANGE_THIS_SECRET_TOKEN_123",   # Must match server config
    "retry_interval": 60,                               # Seconds between retries on failure
    "log_file":       r"C:\ATM\agent_log.txt",          # Local log file path
    "archive_folder": r"C:\ATM\Journals\sent",          # Local archive after successful send
}
# ─────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(CONFIG["log_file"]),
        logging.StreamHandler()
    ]
)
log = logging.getLogger("atm-agent")


def file_checksum(path: str) -> str:
    """MD5 checksum of a file for integrity verification."""
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def send_file(filepath: str) -> bool:
    """
    Send a single file to the central server.
    Returns True on success, False on failure.
    """
    try:
        filename = os.path.basename(filepath)
        checksum = file_checksum(filepath)
        file_size = os.path.getsize(filepath)

        log.info(f"Sending: {filename} ({file_size} bytes, md5={checksum})")

        with open(filepath, "rb") as f:
            response = requests.post(
                f"{CONFIG['server_url']}/upload",
                headers={
                    "X-ATM-ID":    CONFIG["atm_id"],
                    "X-Secret":    CONFIG["secret_token"],
                    "X-Checksum":  checksum,
                    "X-Timestamp": datetime.utcnow().isoformat(),
                },
                files={"file": (filename, f, "text/plain")},
                timeout=30
            )

        if response.status_code == 200:
            log.info(f"SUCCESS: {filename} delivered to server.")
            return True
        else:
            log.warning(f"Server rejected {filename}: HTTP {response.status_code} — {response.text}")
            return False

    except requests.exceptions.ConnectionError:
        log.warning(f"Network error sending {filepath}. Will retry in {CONFIG['retry_interval']}s.")
        return False
    except Exception as e:
        log.error(f"Unexpected error sending {filepath}: {e}")
        return False


def archive_file(filepath: str):
    """Move successfully sent file to archive folder."""
    archive_dir = CONFIG["archive_folder"]
    os.makedirs(archive_dir, exist_ok=True)
    filename = os.path.basename(filepath)
    dest = os.path.join(archive_dir, filename)
    # If same name already exists in archive, add timestamp
    if os.path.exists(dest):
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        name, ext = os.path.splitext(filename)
        dest = os.path.join(archive_dir, f"{name}_{ts}{ext}")
    os.rename(filepath, dest)
    log.info(f"Archived to: {dest}")


class RetryQueue:
    """
    Thread-safe queue that holds files waiting to be sent.
    Retries failed files automatically.
    """
    def __init__(self):
        self._queue = []
        self._lock  = threading.Lock()

    def add(self, filepath: str):
        with self._lock:
            if filepath not in self._queue:
                self._queue.append(filepath)
                log.info(f"Queued: {filepath} (queue size: {len(self._queue)})")

    def process(self):
        """Process all items in the queue. Called by the retry loop."""
        with self._lock:
            pending = list(self._queue)

        for filepath in pending:
            if not os.path.exists(filepath):
                log.warning(f"File no longer exists, removing from queue: {filepath}")
                with self._lock:
                    self._queue.remove(filepath)
                continue

            success = send_file(filepath)
            if success:
                archive_file(filepath)
                with self._lock:
                    if filepath in self._queue:
                        self._queue.remove(filepath)

    def size(self):
        with self._lock:
            return len(self._queue)


# Global retry queue shared between watcher and retry thread
retry_queue = RetryQueue()


class JournalFileHandler(FileSystemEventHandler):
    """
    Watchdog event handler.
    Triggered immediately when a new .txt file appears in the watch folder.
    """
    def on_created(self, event):
        if event.is_directory:
            return
        filepath = event.src_path
        if filepath.lower().endswith(".txt"):
            log.info(f"New file detected: {filepath}")
            # Small delay to make sure ATM software finished writing the file
            time.sleep(2)
            retry_queue.add(filepath)
            retry_queue.process()

    def on_modified(self, event):
        # Some ATM software writes then closes — treat modify same as create
        if event.is_directory:
            return
        filepath = event.src_path
        if filepath.lower().endswith(".txt"):
            # Only queue if not already in queue
            if filepath not in retry_queue._queue:
                log.info(f"File modified: {filepath}")
                time.sleep(2)
                retry_queue.add(filepath)
                retry_queue.process()


def retry_loop():
    """
    Background thread: every retry_interval seconds,
    try to resend any files still in the queue (network was down, etc.)
    """
    while True:
        time.sleep(CONFIG["retry_interval"])
        if retry_queue.size() > 0:
            log.info(f"Retry loop: {retry_queue.size()} file(s) pending, retrying...")
            retry_queue.process()


def scan_existing_files():
    """
    On startup, scan the watch folder for any .txt files that
    were created while the agent was not running and queue them.
    """
    folder = CONFIG["watch_folder"]
    log.info(f"Scanning existing files in: {folder}")
    count = 0
    for f in Path(folder).glob("*.txt"):
        retry_queue.add(str(f))
        count += 1
    if count > 0:
        log.info(f"Found {count} existing file(s), sending now...")
        retry_queue.process()
    else:
        log.info("No existing files found.")


def main():
    log.info("=" * 50)
    log.info(f"ATM Journal Agent starting — ID: {CONFIG['atm_id']}")
    log.info(f"Watching: {CONFIG['watch_folder']}")
    log.info(f"Server:   {CONFIG['server_url']}")
    log.info("=" * 50)

    os.makedirs(CONFIG["watch_folder"], exist_ok=True)

    # 1. Send any files that accumulated while agent was stopped
    scan_existing_files()

    # 2. Start background retry thread
    t = threading.Thread(target=retry_loop, daemon=True)
    t.start()
    log.info(f"Retry thread started (every {CONFIG['retry_interval']}s)")

    # 3. Start folder watcher
    handler  = JournalFileHandler()
    observer = Observer()
    observer.schedule(handler, CONFIG["watch_folder"], recursive=False)
    observer.start()
    log.info("Folder watcher active. Waiting for journal files...")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        log.info("Agent stopping...")
        observer.stop()
    observer.join()
    log.info("Agent stopped.")


if __name__ == "__main__":
    main()
