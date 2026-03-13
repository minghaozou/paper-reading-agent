from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Dict, Any

from dotenv import load_dotenv
from openai import OpenAI
from pypdf import PdfReader


BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DAILY_DIR = BASE_DIR / "outputs" / "daily_reads"
OUTPUT_MANUAL_DIR = BASE_DIR / "outputs" / "manual_reads"
PROMPT_FILE = BASE_DIR / "prompts" / "deep_read_prompt.txt"


def extract_text_from_pdf(pdf_path: Path) -> str:
    reader = PdfReader(str(pdf_path))
    pages = []
    for page in reader.pages:
        try:
            pages.append(page.extract_text() or "")
        except Exception:
            pages.append("")
    return "\n\n".join(pages).strip()


def sanitize_slug(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[-\s]+", "_", text)
    return text[:120]


def load_prompt() -> str:
    if PROMPT_FILE.exists():
        return PROMPT_FILE.read_text(encoding="utf-8")
    return (
            "You are an expert research assistant helping a PhD student read machine learning "
            "research papers. Explain the paper deeply and intuitively. Output JSON with keys: "
            "big_picture, section_by_section, key_results, intuition."
        )


def build_user_prompt(paper_title: str, paper_text: str) -> str:
    return f"""
Please analyze the following machine learning paper.

Paper title:
{paper_title}

Paper text:
{paper_text}

Return valid JSON only, with exactly these keys:
- big_picture
- section_by_section
- key_results
- intuition

Each value should be markdown content, not JSON objects.

Requirements for section_by_section:
- Write detailed explanations, not short bullets.
- For each major section, explain:
  1. the role of the section in the paper,
  2. the main argument or contribution of the section,
  3. the intuition behind the section,
  4. how this section connects to the overall logic of the paper,
  5. what the reader should pay particular attention to.
- Use real paragraphs.
- Be specific.

Requirements for key_results:
- Focus on the main results rather than equations.
- Summarize the most important theorem-level, proposition-level, empirical, or conceptual findings.
- For each result, explain:
  1. what the result says,
  2. why it matters,
  3. what assumptions or limitations are important,
  4. whether it is rigorously established or more interpretive.

Requirements for intuition:
- Be intuitive and explanatory.
- Use simple mental models when possible.
- Help the reader understand why the results make sense.

Do not produce shallow summaries.
""".strip()


def call_openai(prompt_system: str, prompt_user: str) -> Dict[str, str]:
    client = OpenAI()

    model_name = os.environ.get("OPENAI_MODEL", "gpt-5")
    response = client.responses.create(
        model=model_name,
        instructions=prompt_system,
        input=prompt_user,
    )

    text = response.output_text.strip()

    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Model did not return valid JSON. Raw output:\n{text[:2000]}") from exc

    required = ["big_picture", "section_by_section", "key_results", "intuition"]
    for key in required:
        if key not in data or not isinstance(data[key], str):
            raise ValueError(f"Missing or invalid key in model output: {key}")

    return data


def write_outputs(output_root: Path, result: Dict[str, str]) -> None:
    output_root.mkdir(parents=True, exist_ok=True)

    (output_root / "01_big_picture.md").write_text(result["big_picture"], encoding="utf-8")
    (output_root / "02_section_by_section.md").write_text(result["section_by_section"], encoding="utf-8")
    (output_root / "03_key_results.md").write_text(result["key_results"], encoding="utf-8")
    (output_root / "04_intuition.md").write_text(result["intuition"], encoding="utf-8")


def main() -> int:
    load_dotenv()

    if len(sys.argv) < 3:
        print("Usage:")
        print("  python scripts/analyze_paper.py <pdf_path> <daily|manual>")
        return 1

    pdf_path = Path(sys.argv[1]).resolve()
    mode = sys.argv[2].strip().lower()

    if not pdf_path.exists():
        print(f"[ERROR] PDF not found: {pdf_path}")
        return 1

    if mode not in {"daily", "manual"}:
        print("[ERROR] mode must be 'daily' or 'manual'")
        return 1

    if not os.environ.get("OPENAI_API_KEY"):
        print("[ERROR] OPENAI_API_KEY is not set.")
        return 1

    print(f"[INFO] Reading PDF: {pdf_path}")
    raw_text = extract_text_from_pdf(pdf_path)

    if not raw_text:
        print("[ERROR] Could not extract text from PDF.")
        return 1

    # Keep the first chunk for MVP stability
    # Later you can upgrade this to section-aware chunking.
    max_chars = 120000
    paper_text = raw_text[:max_chars]

    paper_title = pdf_path.stem
    slug = sanitize_slug(paper_title)

    output_root = (OUTPUT_DAILY_DIR if mode == "daily" else OUTPUT_MANUAL_DIR) / slug

    prompt_system = load_prompt()
    prompt_user = build_user_prompt(paper_title, paper_text)

    try:
        result = call_openai(prompt_system, prompt_user)
    except Exception as exc:
        print(f"[ERROR] LLM analysis failed: {exc}")
        return 1

    write_outputs(output_root, result)

    print(f"[OK] Wrote outputs to: {output_root}")
    return 0


if __name__ == "__main__":
    sys.exit(main())