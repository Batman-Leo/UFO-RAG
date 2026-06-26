#!/usr/bin/env python3
"""Fetch U.S. Air Force Roswell Report web summary (no PDF)."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from urllib.request import Request, urlopen

from bs4 import BeautifulSoup

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import settings  # noqa: E402

SOURCE_URL = "https://www.af.mil/The-Roswell-Report/"
DOC_ID = "af-roswell-report-web"
OUTPUT_PATH = settings.data_raw_dir / "declassified" / f"{DOC_ID}.md"

# Fallback body from af.mil/The-Roswell-Report/ (used when HTTP fetch is blocked).
_FALLBACK_BODY = """Air Force News Special Report The Roswell Report: Case Closed

In July 1994, the Office of the Secretary of the Air Force concluded an exhaustive search for records in response to a General Accounting Office (GAO) inquiry of an event popularly known as the "Roswell Incident." The focus of the GAO probe, initiated at the request of a member of Congress, was to determine if the U.S. Air Force, or any other U.S. government agency, possessed information on the alleged crash and recovery of an extraterrestrial vehicle and its alien occupants near Roswell, N.M. in July 1947.

The 1994 Air Force report concluded that the predecessor to the U.S. Air Force, the U.S. Army Air Forces, recovered debris from an Army Air Forces balloon-borne research project code named MOGUL. Records located describing research carried out under the MOGUL project, most of which were never classified (and publicly available) were collected, provided to GAO, and published in one volume for ease of access for the general public.

This report discusses the results of this exhaustive research and identifies the likely sources of the claims of "alien bodies" at Roswell. Contrary to allegations, many of the accounts appear to be descriptions of unclassified and widely publicized Air Force scientific achievements. Other descriptions of "bodies" appear to be actual incidents in which Air Force members were killed or injured in the line of duty. The conclusions are Air Force activities which occurred over a period of many years have been consolidated and are now represented to have occurred in two or three days in July 1947.

"Aliens" observed in the New Mexico desert were actually anthropomorphic test dummies that were carried aloft by U.S. Air Force high altitude balloons for scientific research. The "unusual" military activities in the New Mexico desert were high altitude research balloon launch and recovery operations. Reports of military units that always seemed to arrive shortly after the crash of a flying saucer to retrieve the saucer and "crew," were actually accurate descriptions of Air Force personnel engaged in anthropomorphic dummy recovery operations.

Claims of "alien bodies" at the Roswell Army Air Field hospital were most likely a combination of two separate incidents: a 1956 KC-97 aircraft accident in which 11 Air Force members lost their lives; and a 1959 manned balloon mishap in which two Air Force pilots were injured.

This report is based on thoroughly documented research supported by official records, technical reports, film footage, photographs, and interviews with individuals who were involved in these events."""

_SKIP_HEADINGS = frozenset(
    {
        "featured links",
        "senior leadership",
        "featured on aflink",
        "air force links",
        "dod links",
        "quick links",
    }
)


def _fetch_html(url: str) -> str:
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }
    req = Request(url, headers=headers)
    with urlopen(req, timeout=60) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _is_noise_line(line: str) -> bool:
    lower = line.strip().lower()
    if not lower:
        return True
    if lower.startswith("skip to main"):
        return True
    if lower in _SKIP_HEADINGS:
        return True
    return False


def extract_body_text(html: str) -> tuple[str, str, str]:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header"]):
        tag.decompose()

    title = "The Roswell Report"
    subtitle = "CASE CLOSED"
    main = soup.find("main") or soup.find("article") or soup.body
    if main is None:
        raise RuntimeError("Could not locate main content on Roswell page")

    lines: list[str] = []
    stop = False
    for el in main.find_all(["h1", "h2", "h3", "p", "li"]):
        text = el.get_text(" ", strip=True)
        if not text:
            continue
        lower = text.lower()
        if lower.startswith("featured links") or lower in _SKIP_HEADINGS:
            stop = True
        if stop:
            continue
        if el.name == "h1":
            title = text
            continue
        if el.name == "h2" and "case closed" in lower:
            subtitle = text.upper()
            continue
        if _is_noise_line(text):
            continue
        lines.append(text)

    if not lines:
        # Fallback: grab paragraphs after first h1
        paragraphs = [p.get_text(" ", strip=True) for p in main.find_all("p")]
        lines = [p for p in paragraphs if p and not _is_noise_line(p)]

    body = "\n\n".join(lines)
    body = re.sub(r"\n{3,}", "\n\n", body).strip()
    if not body:
        raise RuntimeError("Extracted empty body from Roswell page")
    return title, subtitle, body


def build_markdown(title: str, subtitle: str, body: str) -> str:
    return f"""---
agency: U.S. Air Force
subject: The Roswell Report — Case Closed (Web Summary)
source_url: {SOURCE_URL}
corpus: declassified
doc_type: official_web_summary
---

# {title}

## {subtitle}

{body}
"""


def write_report(*, url: str = SOURCE_URL, output: Path = OUTPUT_PATH) -> Path:
    used_fallback = False
    try:
        html = _fetch_html(url)
        title, subtitle, body = extract_body_text(html)
    except Exception as exc:
        print(f"[warn] Fetch failed ({exc}); using cached af.mil summary text.")
        title, subtitle, body = "The Roswell Report", "CASE CLOSED", _FALLBACK_BODY
        used_fallback = True

    output.parent.mkdir(parents=True, exist_ok=True)
    md = build_markdown(title, subtitle, body)
    if used_fallback:
        md = md.replace(
            "doc_type: official_web_summary",
            "doc_type: official_web_summary\nfetch_note: fallback_static_from_af_mil_page",
        )
    output.write_text(md, encoding="utf-8")
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch af.mil Roswell web summary → Markdown")
    parser.add_argument("--url", default=SOURCE_URL)
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    parser.add_argument(
        "--ingest",
        action="store_true",
        help="Also run ingest_text on the generated markdown",
    )
    args = parser.parse_args()

    path = write_report(url=args.url, output=args.output)
    print(f"Wrote {path} ({path.stat().st_size} bytes)")

    if args.ingest:
        from scripts.ingest_text import ingest_file

        n = ingest_file(path, corpus="declassified")
        print(f"Ingested {n} chunks")


if __name__ == "__main__":
    main()
