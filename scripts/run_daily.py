from __future__ import annotations

import subprocess
import sys
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
LIBRARY_PDF_DIR = BASE_DIR / "library" / "pdfs"


def newest_pdf() -> Path | None:
    pdfs = list(LIBRARY_PDF_DIR.glob("*.pdf"))
    if not pdfs:
        return None
    return max(pdfs, key=lambda p: p.stat().st_mtime)


def main() -> int:
    discover_cmd = [sys.executable, str(BASE_DIR / "scripts" / "discover_paper.py")]
    result = subprocess.run(discover_cmd)

    if result.returncode != 0:
        return result.returncode

    pdf_path = newest_pdf()
    if pdf_path is None:
        print("[INFO] No PDF available to analyze.")
        return 0

    analyze_cmd = [
        sys.executable,
        str(BASE_DIR / "scripts" / "analyze_paper.py"),
        str(pdf_path),
        "daily",
    ]
    return subprocess.run(analyze_cmd).returncode


if __name__ == "__main__":
    raise SystemExit(main())