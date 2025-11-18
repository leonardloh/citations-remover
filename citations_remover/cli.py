#!/usr/bin/env python3
"""
Command-line interface for removing inline citations from Word documents.
"""

from __future__ import annotations

import argparse
import glob
from pathlib import Path
from typing import Iterable, Iterator, Sequence

from docx import Document
from docx.document import Document as DocumentType
from docx.text.paragraph import Paragraph
from docx.text.run import Run

# Characters commonly wrapped around inline citation markers.
PUNCT_STRIP = "[](){}<>.,;:-–— \u200b"
W_NAMESPACE = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NO_LEADING_SPACE = ",.;:!?%)]}"
DEFAULT_HEADING = "works cited"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Remove inline citations and trailing bibliography sections from .docx files."
    )
    parser.add_argument(
        "-f",
        "--files",
        nargs="+",
        metavar="PATTERN",
        help="Glob pattern(s) for .docx files (e.g. -f 'sample/*.docx').",
    )
    parser.add_argument(
        "--input-dir",
        type=Path,
        default=Path("sample"),
        help="Directory containing .docx files (ignored when --files is provided).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("cleaned"),
        help="Destination directory used with --input-dir (default: cleaned).",
    )
    parser.add_argument(
        "--heading",
        default=DEFAULT_HEADING,
        help="Heading that starts the trailing section to remove (default: 'works cited').",
    )
    return parser.parse_args()


def iter_paragraphs(container: object | None) -> Iterator[Paragraph]:
    """Yield every Paragraph contained in the provided docx element."""
    if container is None:
        return

    paragraphs: Iterable[Paragraph] = getattr(container, "paragraphs", [])
    for paragraph in paragraphs:
        yield paragraph

    tables = getattr(container, "tables", [])
    for table in tables:
        for row in table.rows:
            for cell in row.cells:
                yield from iter_paragraphs(cell)


def iter_all_paragraphs(document: DocumentType) -> Iterator[Paragraph]:
    """Iterate through paragraphs in the body, tables, headers, and footers."""
    yield from iter_paragraphs(document)
    for section in document.sections:
        header_parts = (
            section.header,
            section.first_page_header,
            section.even_page_header,
        )
        footer_parts = (
            section.footer,
            section.first_page_footer,
            section.even_page_footer,
        )
        for part in (*header_parts, *footer_parts):
            yield from iter_paragraphs(part)


def contains_reference_element(run: Run) -> bool:
    """Check if a run contains a w:footnoteReference or w:endnoteReference node."""
    element = run._element
    for tag in ("footnoteReference", "endnoteReference"):
        if element.find(f".//{{{W_NAMESPACE}}}{tag}") is not None:
            return True
    return False


def looks_like_citation(text: str) -> bool:
    stripped = text.strip()
    if not stripped:
        return False
    normalized = stripped.strip(PUNCT_STRIP)
    return bool(normalized) and normalized.isdigit()


def should_remove_run(run: Run) -> bool:
    text = run.text
    if contains_reference_element(run):
        return True
    if not text:
        return False
    if run.font.superscript and looks_like_citation(text):
        return True
    return looks_like_citation(text)


def clean_paragraph(paragraph: Paragraph) -> int:
    removed = 0
    runs = list(paragraph.runs)
    for idx, run in enumerate(runs):
        if should_remove_run(run):
            prev_run = runs[idx - 1] if idx > 0 else None
            next_run = runs[idx + 1] if idx + 1 < len(runs) else None
            run.text = ""
            tidy_spacing(prev_run, next_run)
            removed += 1
    return removed


def tidy_spacing(prev_run: Run | None, next_run: Run | None) -> None:
    """Collapse spaces that would otherwise precede punctuation after removal."""
    if (
        prev_run
        and prev_run.text
        and prev_run.text.endswith(" ")
        and next_run
        and next_run.text
    ):
        first_char = next_run.text.lstrip()[:1]
        if first_char and first_char in NO_LEADING_SPACE:
            prev_run.text = prev_run.text.rstrip()


def element_text(element) -> str:
    """Return all textual content contained within the provided XML element."""
    parts: list[str] = []
    for node in element.iter():
        if node.tag == f"{{{W_NAMESPACE}}}t" and node.text:
            parts.append(node.text)
    return "".join(parts)


def remove_trailing_section(
    document: DocumentType, heading_text: str = DEFAULT_HEADING
) -> bool:
    """Remove the first paragraph matching heading_text and every element after it."""
    target = heading_text.casefold()
    body = document._body._element
    found = False
    for child in list(body):
        if not found:
            text = element_text(child).strip()
            if text and text.casefold() == target:
                found = True
                body.remove(child)
        else:
            body.remove(child)
    return found


def clean_document(document: DocumentType, heading_text: str) -> tuple[int, bool]:
    removed_runs = 0
    for paragraph in iter_all_paragraphs(document):
        removed_runs += clean_paragraph(paragraph)
    removed_section = remove_trailing_section(document, heading_text)
    return removed_runs, removed_section


def process_file(
    source_path: Path, destination_path: Path, heading_text: str
) -> tuple[int, bool]:
    document = Document(source_path)
    removed_runs, removed_section = clean_document(document, heading_text)
    destination_path.parent.mkdir(parents=True, exist_ok=True)
    document.save(destination_path)
    return removed_runs, removed_section


def expand_file_patterns(patterns: Sequence[str]) -> list[Path]:
    ordered: dict[Path, None] = {}
    for pattern in patterns:
        for match in glob.glob(pattern, recursive=True):
            path = Path(match).expanduser()
            if path.is_file() and path.suffix.lower() == ".docx":
                ordered[path.resolve()] = None
    return list(ordered.keys())


def build_jobs(args: argparse.Namespace) -> list[tuple[Path, Path]]:
    if args.files:
        docx_files = expand_file_patterns(args.files)
        if not docx_files:
            raise SystemExit(
                "No .docx files matched the provided pattern(s). "
                "Double-check the glob or wrap it in quotes so the shell passes it through."
            )
        return [
            (
                path,
                path.with_name(f"{path.stem}_cleaned{path.suffix}"),
            )
            for path in docx_files
        ]

    input_dir: Path = args.input_dir
    if not input_dir.exists():
        raise SystemExit(f"Input directory not found: {input_dir}")
    docx_files = sorted(path for path in input_dir.glob("*.docx") if path.is_file())
    if not docx_files:
        raise SystemExit(f"No .docx files found in {input_dir}")
    output_dir: Path = args.output_dir
    return [(path, output_dir / path.name) for path in docx_files]


def main() -> None:
    args = parse_args()
    jobs = build_jobs(args)

    total_runs = 0
    sections_removed = 0

    for source_path, destination_path in jobs:
        removed, removed_section = process_file(
            source_path, destination_path, args.heading
        )
        total_runs += removed
        if removed_section:
            sections_removed += 1
        section_note = (
            "; removed trailing section" if removed_section else ""
        )
        print(
            f"Cleaned {source_path} -> {destination_path.name}: "
            f"removed {removed} inline citation run(s){section_note}"
        )

    print(
        f"Finished. {len(jobs)} file(s) cleaned, {total_runs} citation run(s) removed, "
        f"{sections_removed} trailing section(s) removed."
    )


if __name__ == "__main__":
    main()

