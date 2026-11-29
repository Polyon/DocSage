# Quickstart: Core Backend — Modular RAG Engine

This validates that the `rag_core` module and its default model
configuration work end-to-end on a fresh machine. Windows PowerShell commands
shown; see inline notes for macOS/Linux equivalents.

## 1. Prerequisites

- Python 3.11+
- [Ollama](https://ollama.com/download) installed and running locally
- Git

## 2. Create and activate the virtual environment

```powershell
cd D:\MyGitUpload\DocSage
python -m venv .venv
.venv\Scripts\Activate.ps1
```

*(macOS/Linux: `source .venv/bin/activate`)*

## 3. Install the project in editable mode

```powershell
pip install -e ".[app,dev]"
```

This installs `rag_core`, plus the optional `app` extra (Streamlit, kept out of
the core dependencies per Principle I) and the `dev` extra (pytest, ruff), all
declared in `pyproject.toml` (see research.md §1).

## 4. Pull the default models

```powershell
ollama pull gemma3:4b
ollama pull nomic-embed-text:v1.5
```

Optional higher-capability tier and rollback fallback, matching the model
registry in research.md §8:

```powershell
ollama pull gpt-oss:20b
ollama pull llama3.1:8b
```

## 5. Configure

Copy the example config and adjust if needed (chunk size, relevance
threshold, persist path, active model key):

```powershell
Copy-Item config.example.toml config.toml
```

`ACTIVE_MODEL` defaults to `ollama:gemma3:4b`; `FALLBACK_MODEL` defaults to
`ollama:llama3.1:8b` (Principle V).

## 6. Validate the public contract end-to-end

```powershell
python -c @"
from rag_core import RAGEngine, RAGConfig

engine = RAGEngine(session_id='quickstart', config=RAGConfig.from_file('config.toml'))
result = engine.ingest(['docs/DocSage — Build Plan.md'])
print(result)

answer = engine.query('What vector store does DocSage use?')
print(answer.status, answer.answer_text)
print(answer.citations)

engine.reset()
"@
```

**Expected outcome**:
- `ingest()` reports the file as `indexed` with `chunk_count > 0`.
- `query()` returns `status: "answered"` with an answer referencing Chroma,
  and `citations` pointing back to the ingested file.
- `reset()` completes without error, and a subsequent `query()` call on the
  same `session_id` returns `status: "no_documents_indexed"`.

## 7. Run the automated checks

```powershell
pytest tests/contract -v
pytest tests/integration -v
pytest -m eval          # evaluation harness from research.md §7
```

## 8. Run the Streamlit app (optional, manual UI check)

```powershell
streamlit run apps/streamlit_app/app.py
```
