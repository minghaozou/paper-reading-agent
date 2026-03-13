from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

from paper_utils import upsert_seen_manual_pdf


BASE_DIR = Path(__file__).resolve().parent.parent
INBOX_DIR = BASE_DIR / "inbox" / "pdfs"
LIBRARY_DIR = BASE_DIR / "library" / "pdfs"


def process_pdf(pdf_path: Path) -> int:
    LIBRARY_DIR.mkdir(parents=True, exist_ok=True)

    target_path = LIBRARY_DIR / pdf_path.name
    shutil.move(str(pdf_path), str(target_path))

    cmd = [
        sys.executable,
        str(BASE_DIR / "scripts" / "analyze_paper.py"),
        str(target_path),
        "manual",
    ]
    rc = subprocess.run(cmd).returncode

    if rc == 0:
        upsert_seen_manual_pdf(target_path, status="processed")
    else:
        upsert_seen_manual_pdf(target_path, status="failed")

    return rc


def main() -> int:
    INBOX_DIR.mkdir(parents=True, exist_ok=True)
    pdfs = sorted(INBOX_DIR.glob("*.pdf"))

    if not pdfs:
        print("[INFO] No manual PDFs in inbox.")
        return 0

    for pdf in pdfs:
        rc = process_pdf(pdf)
        if rc != 0:
            print(f"[WARN] Failed processing {pdf.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())