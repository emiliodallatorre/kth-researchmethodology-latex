"""Repeatable metrics of the final report for the grading assessment.

Usage: python3 .claude/skills/assess-report/metrics.py [path/to/report.tex] [--pdf path/to/report.pdf]

Prints a JSON object. Counts are approximate (LaTeX markup is stripped with
regular expressions), but they are computed the same way every time, so they
can be compared between assessments.
"""

import argparse
import json
import re
import subprocess
from pathlib import Path

DEFAULT_REPORT = Path("final-report/II2202-final-report.tex")


def _strip(text: str) -> str:
    text = re.sub(r"(?<!\\)%.*", "", text)
    text = re.sub(r"\\begin\{(figure|table|tikzpicture|longtable|tabularx|tabular)\}.*?\\end\{\1\}", " ",
                  text, flags=re.S)
    text = re.sub(r"\\\[.*?\\\]", " ", text, flags=re.S)
    text = re.sub(r"\\\(.*?\\\)", " X ", text, flags=re.S)
    text = re.sub(r"\\[a-zA-Z]+\*?(\[[^\]]*\])?", " ", text)
    return re.sub(r"[{}]", " ", text)


def _words(text: str) -> int:
    return len(re.findall(r"[A-Za-z][A-Za-z'-]*", _strip(text)))


def _between(text: str, start: str, end: str) -> str:
    begin = text.find(start)
    if begin < 0:
        return ""
    finish = text.find(end, begin)
    return text[begin:finish if finish >= 0 else len(text)]


def pdf_pages(pdf: Path) -> dict:
    """Total pages and the page where the references start."""
    result = {"total_pages": None, "references_page": None, "main_text_pages": None}
    if not pdf.is_file():
        return result
    try:
        info = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True, check=True).stdout
        total = int(re.search(r"Pages:\s+(\d+)", info).group(1))
        result["total_pages"] = total
        for page in range(1, total + 1):
            text = subprocess.run(["pdftotext", "-f", str(page), "-l", str(page), str(pdf), "-"],
                                  capture_output=True, text=True).stdout
            if re.search(r"^References\s*$", text, flags=re.M):
                result["references_page"] = page
                # Page 1 is the cover page with the abstract.
                result["main_text_pages"] = page - 2
                break
    except (OSError, subprocess.CalledProcessError, AttributeError):
        pass
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("report", nargs="?", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--pdf", type=Path, help="compiled PDF, for page counts")
    args = parser.parse_args()
    tex = args.report.read_text(encoding="utf-8")

    body = _between(tex, "\\section{Introduction}", "\\begin{thebibliography}")
    sections = {}
    for match in re.finditer(r"\\section\{([^}]*)\}(.*?)(?=\\section\{|$)", body, flags=re.S):
        sections[match.group(1)] = _words(match.group(2))
    subsections = {}
    for match in re.finditer(r"\\subsection\{([^}]*)\}(.*?)(?=\\(?:sub)?section\{|$)", body, flags=re.S):
        subsections[match.group(1)] = _words(match.group(2))
    abstract = _between(tex, "\\unnumberedheading{Abstract}", "\\newpage")
    appendix = tex[tex.find("\\appendix"):] if "\\appendix" in tex else ""

    cite_keys = [key.strip() for group in re.findall(r"\\cite\{([^}]*)\}", body) for key in group.split(",")]
    bibitems = re.findall(r"\\bibitem\{([^}]*)\}", tex)
    bibliography = _between(tex, "\\begin{thebibliography}", "\\end{thebibliography}")
    years = []
    for entry in re.split(r"\\bibitem\{[^}]*\}", bibliography)[1:]:
        # Publication year only: ignore URLs, DOIs and access dates.
        entry = re.sub(r"Available:.*|\\url\{[^}]*\}|accessed [A-Za-z]+ \d{4}", " ", entry, flags=re.S)
        found = re.findall(r"\b(19[5-9]\d|20[0-4]\d)\b", entry)
        years.append(int(found[-1]) if found else None)
    ai_section = _between(body, "\\subsection{Use of AI tools}", "\\section{")
    feedback = _between(appendix, "\\label{app:feedback}", "\\end{table}")

    metrics = {
        "report": str(args.report),
        "abstract_words": _words(abstract),
        "main_text_words": _words(body),
        "section_words": sections,
        "subsection_words": subsections,
        "citations_in_text": len(cite_keys),
        "distinct_sources_cited": len(set(cite_keys)),
        "bibliography_entries": len(bibitems),
        "uncited_entries": sorted(set(bibitems) - set(cite_keys)),
        "missing_entries": sorted(set(cite_keys) - set(bibitems)),
        "sources_since_2020": sum(year is not None and year >= 2020 for year in years),
        "sources_without_year": sum(year is None for year in years),
        "figures_main_text": len(re.findall(r"\\begin\{figure\}", body)),
        "tables_main_text": len(re.findall(r"\\begin\{table\}", body)),
        "tikz_diagrams": len(re.findall(r"\\begin\{tikzpicture\}", tex)),
        "appendix_sections": re.findall(r"\\section\{([^}]*)\}", appendix),
        "ai_use_section_words": _words(ai_section),
        "ai_use_appendix_present": bool(re.search(r"\\section\{[^}]*(AI|artificial intelligence)[^}]*\}",
                                                   appendix, flags=re.I)),
        "feedback_table_rows": len(re.findall(r"\\\\\s*\n", feedback)) - 1 if feedback else 0,
        "postit_notes": len(re.findall(r"\\begin\{postit\}", tex)),
        "todo_markers": len(re.findall(r"TODO|\[URL to be added\]", tex)),
        "hedges": len(re.findall(r"\b(probably|likely|may|might|could)\b", _strip(body), flags=re.I)),
        "research_questions": len(re.findall(r"\\textbf\{RQ\d", _between(tex, "\\subsection{Research problem",
                                                                          "\\section{Research method}"))),
        "hypotheses": len(re.findall(r"\\textbf\{H\d", tex)),
    }
    if args.pdf:
        metrics.update(pdf_pages(args.pdf))
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
