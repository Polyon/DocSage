# DocSage Development Guidelines

Auto-generated from all feature plans. Last updated: 2026-11-29

## Active Technologies

- Python 3.11 (research.md §1) + `pypdf`/`pdfplumber`, `python-docx`, `openpyxl` (loaders); `langchain-text-splitters` (chunking); `chromadb` (vector store); `ollama` + `huggingface_hub` (model clients); `pytest` (tests) (feat-pmon-docsage-core)

## Project Structure

```text
rag_core/              # importable RAG module — no UI dependency
apps/streamlit_app/     # thin UI host, imports rag_core only
tests/
  contract/
  integration/
  unit/
```

## Commands

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[app,dev]"
pytest tests/contract tests/integration tests/unit
pytest -m eval
```

## Code Style

Python 3.11 (research.md §1): Follow standard conventions

## Recent Changes

- feat-pmon-docsage-core: Added Python 3.11 (research.md §1) + `pypdf`/`pdfplumber`, `python-docx`, `openpyxl` (loaders); `langchain-text-splitters` (chunking); `chromadb` (vector store); `ollama` + `huggingface_hub` (model clients); `pytest` (tests)

<!-- MANUAL ADDITIONS START -->
<!-- MANUAL ADDITIONS END -->
