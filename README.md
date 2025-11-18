# Citations Remover

Utilities for stripping inline citations and “Works Cited” sections from Word documents, plus a Chrome extension and sample assets for experimentation.

## Python CLI

Install globally via `uv tool install` (no venv activation needed):

```
uv tool install --from /Users/user/repos/citations-remover citations-remover
```

Or install in editable mode inside this repo (exposes the command via `.venv`):

```
uv pip install -e .
```

Clean documents next to their originals:

```
citations-clean -f '*.docx'
```

Or mirror the previous behavior of copying into a separate directory:

```
citations-clean --input-dir sample --output-dir cleaned
```

## Chrome Extension

See `chrome_extension/README.md` for instructions on configuring the Docs API OAuth client and loading the MV3 extension that performs the same cleanup directly inside Google Docs.

