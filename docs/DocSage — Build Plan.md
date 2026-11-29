# DocSage — Build Plan

A principal-level architecture and implementation plan for DocSage, a system where users upload documents (PDF, Word, Excel, Text), which are chunked, embedded, and indexed for retrieval-augmented question answering with source citations.

## 1. Tech Stack Decisions

| Layer | Choice | Why |
| --- | --- | --- |
| Parsing | `pypdf`/`pdfplumber` (PDF), `python-docx` (Word), `openpyxl` (Excel), native read (txt) | Each format needs different page/row-level metadata extraction — a generic loader loses the data needed for citations |
| Chunking | `langchain-text-splitters`' `RecursiveCharacterTextSplitter`, or hand-rolled | Keeps semantic boundaries (paragraphs/sentences) intact better than fixed-size splitting |
| Embeddings | **Ollama** (`nomic-embed-text`) for fully local, or **HF** `sentence-transformers/all-MiniLM-L6-v2` for lightweight CPU use | Both are free/self-hosted — no API key, no per-token cost, good for a demo/internal tool |
| Vector DB | **Chroma** (persistent client) | Simpler than FAISS for metadata filtering (source filename, page number) needed for citations; FAISS is a good fallback if indexing speed becomes a bottleneck |
| LLM | **Ollama** (`llama3.1:8b` or `qwen2.5:7b`) locally, with a HF Inference API fallback | Keeps everything on-prem if needed; swap in a HF endpoint for better quality without re-architecting |
| UI | Streamlit | Matches the stated stack; fast to iterate |

Think of this as a small set of services behind a thin orchestration layer rather than a monolithic script — it makes it easy to later swap Chroma → Postgres/pgvector or Ollama → a hosted LLM without touching ingestion or UI code.

## 2. Project Structure

```
docsage/
├── app.py                  # Streamlit entrypoint
├── ingestion/
│   ├── loaders.py          # per-file-type extraction, returns (text, metadata)
│   ├── chunker.py          # splits text, preserves source/page metadata
│   └── pipeline.py         # orchestrates load → chunk → embed → store
├── retrieval/
│   ├── embeddings.py       # wraps Ollama/HF embedding calls
│   ├── vectorstore.py      # Chroma client: add(), search()
│   └── rag_chain.py        # retrieve + build prompt + call LLM
├── llm/
│   └── client.py           # Ollama/HF chat completion wrapper
├── config.py                # model names, chunk size, top_k, persist dir
└── data/
    └── chroma_db/           # persisted vector store
```

## 3. Component Design

### Loaders — preserve page/location metadata (critical for citations)

```python
# ingestion/loaders.py
from pypdf import PdfReader
from docx import Document
import openpyxl


def load_pdf(path):
    reader = PdfReader(path)
    return [
        {"text": page.extract_text() or "", "source": path, "page": i + 1}
        for i, page in enumerate(reader.pages)
    ]


def load_docx(path):
    doc = Document(path)
    # Word has no "pages" at the API level — chunk by paragraph group instead
    text = "\n".join(p.text for p in doc.paragraphs)
    return [{"text": text, "source": path, "page": None}]


def load_xlsx(path):
    wb = openpyxl.load_workbook(path, data_only=True)
    out = []
    for sheet in wb.worksheets:
        rows = "\n".join(
            " | ".join(str(c) for c in row if c is not None)
            for row in sheet.iter_rows(values_only=True)
        )
        out.append({"text": rows, "source": path, "page": sheet.title})
    return out


def load_txt(path):
    with open(path, encoding="utf-8") as f:
        return [{"text": f.read(), "source": path, "page": None}]


LOADERS = {".pdf": load_pdf, ".docx": load_docx, ".xlsx": load_xlsx, ".txt": load_txt}
```

### Chunking — keep metadata attached to every chunk

```python
# ingestion/chunker.py
from langchain_text_splitters import RecursiveCharacterTextSplitter

splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=120)


def chunk_documents(raw_docs):
    chunks = []
    for doc in raw_docs:
        for piece in splitter.split_text(doc["text"]):
            chunks.append(
                {"text": piece, "metadata": {"source": doc["source"], "page": doc["page"]}}
            )
    return chunks
```

### Vector store — Chroma with metadata filtering

```python
# retrieval/vectorstore.py
import chromadb
from chromadb.utils import embedding_functions

client = chromadb.PersistentClient(path="data/chroma_db")


def get_collection(embed_fn):
    return client.get_or_create_collection("docs", embedding_function=embed_fn)


def add_chunks(collection, chunks):
    collection.add(
        documents=[c["text"] for c in chunks],
        metadatas=[c["metadata"] for c in chunks],
        ids=[f"{c['metadata']['source']}-{i}" for i, c in enumerate(chunks)],
    )


def search(collection, query, top_k=4):
    return collection.query(query_texts=[query], n_results=top_k)
```

### Grounded generation — the key prompt-engineering piece

```python
# retrieval/rag_chain.py
SYSTEM_PROMPT = """Answer ONLY using the provided context.
If the answer isn't in the context, say "I couldn't find this in the uploaded documents."
Cite the source filename and page/sheet for every claim, like [source.pdf, p.3]."""


def build_prompt(question, results):
    context_blocks = []
    for doc, meta in zip(results["documents"][0], results["metadatas"][0]):
        tag = f"{meta['source']} p.{meta['page']}" if meta["page"] else meta["source"]
        context_blocks.append(f"[{tag}]\n{doc}")
    context = "\n\n".join(context_blocks)
    return f"Context:\n{context}\n\nQuestion: {question}"
```

### LLM client — Ollama primary, HF fallback

```python
# llm/client.py
import ollama


def generate(prompt, system=SYSTEM_PROMPT, model="llama3.1:8b"):
    resp = ollama.chat(
        model=model,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
    )
    return resp["message"]["content"]
```

For HF, swap this for `huggingface_hub.InferenceClient(...).chat_completion(...)` behind the same function signature — the rest of the app doesn't need to know which backend is active.

## 4. Implementation Roadmap

&#91;embedded content: four-phase roadmap: MVP to production hardening\]

Each phase hands off to the next; nothing needs to be perfect before the next phase starts.

## 5. Streamlit UI Sketch

```python
# app.py
import streamlit as st

st.title("DocSage")

uploaded = st.file_uploader(
    "Upload documents", accept_multiple_files=True, type=["pdf", "docx", "xlsx", "txt"]
)
if uploaded and st.button("Index documents"):
    # save temp → load_documents() → chunk_documents() → add_chunks()
    st.success(f"Indexed {len(uploaded)} file(s)")

question = st.chat_input("Ask a question about your documents")
if question:
    results = search(collection, question, top_k=4)
    answer = generate(build_prompt(question, results))
    st.write(answer)
    with st.expander("Sources"):
        for meta in results["metadatas"][0]:
            st.caption(f"{meta['source']} — page {meta['page']}")
```
