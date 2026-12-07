# Local Document Intelligence

A local retrieval-augmented generation (RAG) application for vehicle maintenance records. It combines hybrid search with local Ollama models to find related cases and answer questions using verified records.

Version: v0.1.1

Status: Completed local prototype

## Features

- Upload and process vehicle maintenance Excel records, individually or in batches.
- Find similar maintenance cases with hybrid search, or look up and compare records by document ID.
- Read answers that cite verified workbook fields. Partial answers identify records that could not be verified.
- Calculate part quantities by unit and see which entries were excluded from the total.
- Manage indexed records, download original workbooks, and reopen saved conversations.

## Technology Stack

| Component | Technology |
|---|---|
| Language | Python |
| LLM runtime | Ollama |
| Generation model | Qwen3.5 4B |
| Embedding model | BGE-M3 |
| Vector database | ChromaDB |
| Chat database | SQLite |
| Web interface | Streamlit |

## Quick Start

Install Git and uv, and start Ollama locally. Run the following commands for a new checkout.

```bash
git clone https://github.com/JongminChoi98/local-document-intelligence.git
cd local-document-intelligence

uv python install 3.12.16
uv sync --locked

ollama pull qwen3.5:4b-q4_K_M
ollama pull bge-m3:567m

uv run python -m streamlit run app.py
```

Open [http://127.0.0.1:8501](http://127.0.0.1:8501), register supported Excel workbooks in the sidebar, and ask a question about the records.

## Documentation

- [Setup Guide](docs/developer-setup.md)
- [System Architecture](docs/architecture.md)

## Limitations

- Excel registration supports one predefined maintenance template with the `AS일지_2026` sheet.
- Semantic search examines up to six candidates and returns up to three records by default. It can miss relevant records or include unrelated cases.
- Direct lookup and comparison support up to six distinct document IDs per question.
- Parts counts require explicit document IDs and verified records. Missing quantities remain unknown. Mixed entries such as issued and consumed parts are withheld from calculation.
- General-purpose document processing, PDF retrieval, OCR, and corpus-wide statistics are outside the supported scope.

v0.1.1 is intended for single-user local development. Production use, performance on real-world maintenance records, and full offline operation remain unverified.

## Data Privacy

Inference and storage run locally. Disable Ollama cloud features in the local service configuration. Keep original documents, runtime databases, model files, and chat history outside Git.
