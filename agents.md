# Objective
The goal is to create a scripts that help to remove citations from word document easily.

# Sample
Sample document is available in the sample folder

# Usage
- `uv run --with python-docx python scripts/clean_citations.py --input-dir sample --output-dir cleaned`
- Cleaned copies are written to the `cleaned` folder; originals remain untouched.


# Do
- use uv, the venv is already created in this project
- create a new copy of clean documents

# Don't
- edit the original source file