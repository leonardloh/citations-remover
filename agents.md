# Objective
The goal is to create a scripts that help to remove citations from word document easily.

# Sample
Sample document is available in the sample folder

# Usage
- Install the CLI locally: `uv pip install -e .` (run once).
- Clean matching files in-place: `citations-clean -f 'sample/*.docx'`
- Or process an entire directory: `citations-clean --input-dir sample --output-dir cleaned`
- Cleaned copies are written alongside originals (with `_cleaned`) or to the `cleaned` folder; originals remain untouched.


# Do
- use uv, the venv is already created in this project
- create a new copy of clean documents

# Don't
- edit the original source file