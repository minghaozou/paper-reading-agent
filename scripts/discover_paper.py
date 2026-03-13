from __future__ import annotations

import json
import re
import sys
import time
import urllib.parse
import xml.etree.ElementTree as ET
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import List, Dict, Any, Optional

import requests


BASE_DIR = Path(__file__).resolve().parent.parent
TOPICS_FILE = BASE_DIR / "topics" / "current_topics.txt"
SEEN_FILE = BASE_DIR / "state" / "seen_papers.json"
LIBRARY_PDF_DIR = BASE_DIR / "library" / "pdfs"
LIBRARY_META_DIR = BASE_DIR / "library" / "metadata"

ARXIV_API = "http://export.arxiv.org/api/query"


@dataclass
class Paper:
    paper_id: str
    title: str
    summary: str
    authors: List[str]
    published: str
    pdf_url: str
    topic: str


def ensure_dirs() -> None:
    LIBRARY_PDF_DIR.mkdir(parents=True, exist_ok=True)
    LIBRARY_META_DIR.mkdir(parents=True, exist_ok=True)
    SEEN_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not SEEN_FILE.exists():
        SEEN_FILE.write_text("[]", encoding="utf-8")


def load_topics() -> List[str]:
    if not TOPICS_FILE.exists():
        raise FileNotFoundError(f"Missing topics file: {TOPICS_FILE}")
    topics = [
        line.strip()
        for line in TOPICS_FILE.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not topics:
        raise ValueError("topics/current_topics.txt is empty.")
    return topics


def load_seen() -> List[Dict[str, Any]]:
    try:
        return json.loads(SEEN_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def save_seen(seen: List[Dict[str, Any]]) -> None:
    SEEN_FILE.write_text(json.dumps(seen, indent=2, ensure_ascii=False), encoding="utf-8")


def normalize_title(title: str) -> str:
    title = title.lower().strip()
    title = re.sub(r"\s+", " ", title)
    title = re.sub(r"[^\w\s]", "", title)
    return title


def fetch_arxiv_candidates(topic: str, max_results: int = 5) -> List[Paper]:
    query = f'all:"{topic}"'
    params = {
        "search_query": query,
        "start": 0,
        "max_results": max_results,
        "sortBy": "submittedDate",
        "sortOrder": "descending",
    }
    response = requests.get(ARXIV_API, params=params, timeout=30)
    response.raise_for_status()

    root = ET.fromstring(response.text)
    ns = {"atom": "http://www.w3.org/2005/Atom"}

    papers: List[Paper] = []

    for entry in root.findall("atom:entry", ns):
        entry_id = entry.findtext("atom:id", default="", namespaces=ns).strip()
        title = entry.findtext("atom:title", default="", namespaces=ns).strip()
        summary = entry.findtext("atom:summary", default="", namespaces=ns).strip()
        published = entry.findtext("atom:published", default="", namespaces=ns).strip()
        authors = [
            author.findtext("atom:name", default="", namespaces=ns).strip()
            for author in entry.findall("atom:author", ns)
        ]

        pdf_url = ""
        for link in entry.findall("atom:link", ns):
            if link.attrib.get("title") == "pdf":
                pdf_url = link.attrib.get("href", "").strip()
                break

        if not pdf_url and entry_id:
            pdf_url = entry_id.replace("/abs/", "/pdf/") + ".pdf"

        if not entry_id or not title or not pdf_url:
            continue

        paper_id = entry_id.rsplit("/", 1)[-1]

        papers.append(
            Paper(
                paper_id=paper_id,
                title=title,
                summary=summary,
                authors=authors,
                published=published,
                pdf_url=pdf_url,
                topic=topic,
            )
        )

    return papers


def choose_one_new_paper(candidates: List[Paper], seen: List[Dict[str, Any]]) -> Optional[Paper]:
    seen_ids = {item.get("paper_id") for item in seen}
    seen_titles = {normalize_title(item.get("title", "")) for item in seen}

    for paper in candidates:
        if paper.paper_id in seen_ids:
            continue
        if normalize_title(paper.title) in seen_titles:
            continue
        return paper
    return None


def slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[-\s]+", "_", text)
    return text[:120]


def download_pdf(paper: Paper) -> Path:
    response = requests.get(paper.pdf_url, timeout=60)
    response.raise_for_status()

    filename = f"{paper.paper_id}_{slugify(paper.title)}.pdf"
    pdf_path = LIBRARY_PDF_DIR / filename
    pdf_path.write_bytes(response.content)
    return pdf_path


def save_metadata(paper: Paper, pdf_path: Path) -> Path:
    meta = asdict(paper)
    meta["local_pdf_path"] = str(pdf_path.relative_to(BASE_DIR))

    meta_path = LIBRARY_META_DIR / f"{paper.paper_id}_{slugify(paper.title)}.json"
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return meta_path


def mark_seen(paper: Paper) -> None:
    seen = load_seen()
    seen.append(
        {
            "paper_id": paper.paper_id,
            "title": paper.title,
            "topic": paper.topic,
            "published": paper.published,
            "date_seen": time.strftime("%Y-%m-%d"),
            "status": "downloaded",
        }
    )
    save_seen(seen)


def main() -> int:
    ensure_dirs()
    topics = load_topics()
    seen = load_seen()

    all_candidates: List[Paper] = []
    for topic in topics:
        try:
            all_candidates.extend(fetch_arxiv_candidates(topic, max_results=5))
        except Exception as exc:
            print(f"[WARN] Failed topic '{topic}': {exc}")

    if not all_candidates:
        print("[INFO] No candidates found.")
        return 0

    # keep ordering from newest arXiv results as returned
    paper = choose_one_new_paper(all_candidates, seen)

    if paper is None:
        print("[INFO] No new paper found after dedup.")
        return 0

    try:
        pdf_path = download_pdf(paper)
        meta_path = save_metadata(paper, pdf_path)
        mark_seen(paper)
    except Exception as exc:
        print(f"[ERROR] Failed to download/save paper: {exc}")
        return 1

    print("[OK] Downloaded paper:")
    print(f"  Title: {paper.title}")
    print(f"  Topic: {paper.topic}")
    print(f"  PDF:   {pdf_path}")
    print(f"  Meta:  {meta_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())