from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any, Dict, Optional

from pypdf import PdfReader


BASE_DIR = Path(__file__).resolve().parent.parent
SEEN_FILE = BASE_DIR / "state" / "seen_papers.json"


def load_seen() -> list[Dict[str, Any]]:
    if not SEEN_FILE.exists():
        return []
    try:
        return json.loads(SEEN_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def save_seen(seen: list[Dict[str, Any]]) -> None:
    SEEN_FILE.parent.mkdir(parents=True, exist_ok=True)
    SEEN_FILE.write_text(
        json.dumps(seen, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )


def extract_arxiv_id_from_filename(filename: str) -> Optional[str]:
    # matches things like 2501.12345 or 2501.12345v2
    match = re.search(r"(\d{4}\.\d{4,5})(v\d+)?", filename)
    if match:
        base_id = match.group(1)
        version = match.group(2) or ""
        return base_id + version
    return None


def extract_title_from_pdf(pdf_path: Path) -> str:
    try:
        reader = PdfReader(str(pdf_path))
        if not reader.pages:
            return pdf_path.stem
        first_page_text = reader.pages[0].extract_text() or ""
        lines = [line.strip() for line in first_page_text.splitlines() if line.strip()]
        if not lines:
            return pdf_path.stem

        # very naive heuristic:
        # pick the first reasonably long line
        for line in lines[:15]:
            if len(line) > 20:
                return line
        return lines[0]
    except Exception:
        return pdf_path.stem


def upsert_seen_manual_pdf(pdf_path: Path, status: str = "processed") -> None:
    seen = load_seen()

    arxiv_id = extract_arxiv_id_from_filename(pdf_path.name)
    title = extract_title_from_pdf(pdf_path)

    # avoid duplicates by paper_id or title or local path
    for item in seen:
        if arxiv_id and item.get("paper_id") == arxiv_id:
            item["status"] = status
            item["date_seen"] = time.strftime("%Y-%m-%d")
            item["local_pdf_path"] = str(pdf_path.relative_to(BASE_DIR))
            save_seen(seen)
            return

        if item.get("local_pdf_path") == str(pdf_path.relative_to(BASE_DIR)):
            item["status"] = status
            item["date_seen"] = time.strftime("%Y-%m-%d")
            save_seen(seen)
            return

    seen.append(
        {
            "paper_id": arxiv_id if arxiv_id else f"manual_{pdf_path.stem}",
            "title": title,
            "topic": "manual",
            "published": "",
            "date_seen": time.strftime("%Y-%m-%d"),
            "status": status,
            "source": "manual_pdf",
            "local_pdf_path": str(pdf_path.relative_to(BASE_DIR)),
        }
    )
    save_seen(seen)