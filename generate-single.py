#!/usr/bin/env python3
"""
Build a single markdown file as a print-ready A4 booklet (A5 pages, 2-up, saddle-stitch),
like the annual diaries but in a single column.

Usage:
    python generate-single.py <file.md> [--title TITLE] [--subtitle SUBTITLE]

Example:
    python generate-single.py input/Diaries/1981-1990/1982/Morocco.md
    -> ./output/1982-morocco.md
       ./output/1982-morocco-a5.pdf       (reading copy, A5 pages in order)
       ./output/1982-morocco-booklet.pdf  (A4 landscape, print double-sided, fold & staple)

The cover title defaults to the file name, and the subtitle to the parent folder name
if that is a year.
"""

import argparse
import importlib.util
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent

# generate-diary.py has a hyphen in its name, so it can't be imported normally
_spec = importlib.util.spec_from_file_location("generate_diary", HERE / "generate-diary.py")
diary = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(diary)


def latex_escape(text: str) -> str:
    return re.sub(r"([&%$#_{}])", r"\\\1", text)


def main():
    ap = argparse.ArgumentParser(description="Single markdown file -> A4 booklet PDF")
    ap.add_argument("file")
    ap.add_argument("--title")
    ap.add_argument("--subtitle")
    ap.add_argument("--font", default="Faculty Glyphic")
    ap.add_argument("--size", default="10pt", help="extarticle sizes: 8,9,10,11,12,14pt")
    args = ap.parse_args()

    source = Path(args.file).expanduser().resolve()
    if not source.is_file() or source.suffix.lower() != ".md":
        raise SystemExit(f"Error: not a markdown file: {args.file}")

    year = source.parent.name if re.fullmatch(r"(19|20)\d{2}", source.parent.name) else ""
    title = args.title or source.stem
    subtitle = args.subtitle if args.subtitle is not None else year

    out_dir = Path("output")
    out_dir.mkdir(exist_ok=True)
    name = "-".join(filter(None, [year, source.stem]))
    stem = re.sub(r"[^\w-]+", "-", name.lower()).strip("-")
    out_md, a5, booklet = (out_dir / f"{stem}.md", out_dir / f"{stem}-a5.pdf",
                           out_dir / f"{stem}-booklet.pdf")
    if out_md.resolve() == source:
        raise SystemExit("Error: the output would overwrite the input file")

    cover = (f"\\thispagestyle{{empty}}\n\n\\vspace*{{\\fill}}\n\n"
             f"\\begin{{center}}{{\\fontsize{{32}}{{40}}\\selectfont {latex_escape(title)}}}\\\\[1em]"
             f"{{\\Large {latex_escape(subtitle)}}}\\end{{center}}\n\n\\vspace*{{\\fill}}\n\n\\newpage\n")
    body = diary.clean(source.read_text(encoding="utf-8"))
    out_md.write_text(f"{cover}\n{body}\n", encoding="utf-8")

    subprocess.run([
        "pandoc", str(out_md),
        "--pdf-engine=xelatex",
        "--from", "markdown+raw_tex-implicit_figures-yaml_metadata_block",
        f"--include-in-header={HERE / 'diary-header.tex'}",
        f"--include-in-header={HERE / 'single-header.tex'}",
        f"--lua-filter={HERE / 'single-filter.lua'}",
        f"--resource-path={source.parent}",
        "-V", "documentclass=extarticle",
        "-V", f"fontsize={args.size}",
        "-V", "papersize=a5",
        "-V", "geometry:paperwidth=148mm,paperheight=210mm,top=14mm,bottom=16mm,inner=16mm,outer=11mm",
        "-V", f"mainfont={args.font}", "-V", "mainfontoptions=AutoFakeBold=2",
        "-V", "monofont=DejaVu Sans Mono",
        "-o", str(a5),
    ], check=True)

    # Impose: pads to a multiple of 4, reorders, puts 2 A5 pages per A4 sheet
    subprocess.run(["pdfbook2", "--paper=a4paper", "--no-crop",
                    "-o", "0", "-i", "0", "-t", "0", str(a5)], check=True)
    a5.with_name(a5.stem + "-book.pdf").replace(booklet)
    print(f"Reading copy: {a5}\nBooklet:      {booklet}")
    diary.print_sequence(booklet)


if __name__ == "__main__":
    main()
