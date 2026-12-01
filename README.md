# Local Document Intelligence

A local RAG application for vehicle A/S maintenance records,
built with Python, Ollama, ChromaDB, SQLite, and Streamlit.

## Project Status

Version: v0.1.0
Status: MVP / Local Prototype

### Intended scope for v0.1.1

The release target is a single-user local development prototype for one vehicle
A/S maintenance Excel template. The version above is the currently registered version.

| Task | Example question | What to expect |
|---|---|---|
| Look up or compare explicit records | `TEST-AS-002와 TEST-AS-001의 조치 내용 비교` | Up to six distinct IDs, in the requested order. Check the original workbook for each record. |
| Read recorded facts | `TEST-AS-001의 증상과 조치 내용을 알려줘` | Original field values with a document reference. Missing requested fields are labelled `미기록`. |
| Count parts in named records | `TEST-AS-001과 TEST-AS-002의 사용 부품 수량 합계` | Python totals explicit item counts by unit. Unknown quantities or unverifiable originals permit only confirmed subtotals. |
| Explore similar cases | `야간 표시가 흐려진 여러 차량의 조치 내용을 비교해줘` | The default search examines up to six candidates and returns up to three selected records. A relevant record may fall outside the candidates or be missed by the selector. |

A search with no selected cases describes that search window. When the return
limit cuts the selection, the answer lists the omitted IDs separately from its
citations. A failed source check identifies the affected ID and reason. Partial
answers use the verified originals.

For a parts count, use a recognized part name and an explicit count in D20,
for example `12V LED 모듈 2개`. A missing quantity stays unknown. The app
withholds the entire cell if an item has an unrecognized name, a part is
repeated, or the entry includes business labels such as
`불출: 평와셔 5개; 실제 사용: 평와셔 2개`. It displays the original cell and
the reason. Other verified records may contribute to a clearly labelled
subtotal. Inventory reconciliation and whole-fleet consumption analysis are outside
the supported scope.

Corpus-wide statistics, general-purpose document processing, PDF retrieval,
OCR, authentication and multi-user operation are future work. PDF text extraction
is available as a standalone tool.

## Start Here — Codex Onboarding

New to this project? Clone the repository, open the project
folder in Codex, and run the onboarding prompt below.

프로젝트를 처음 인수받은 개발자는 Codex에서
다음 프롬프트를 실행하는 것을 권장합니다.

### Copy and Paste into Codex

```text
나는 이 프로젝트를 처음 인수받은 개발자야.

AGENTS.md와 prompts/PROJECT_ONBOARDING.md를 읽고
프로젝트 온보딩 분석을 수행해 줘.

실제 소스 코드, Git 이력, 프로젝트 문서 및
현재 PC의 개발 환경을 확인해 줘.

프로젝트의 목적, 기술 구조, 구현 완료 사항,
미구현 사항, 미검증 사항 및 향후 개발 방향을
파악하고 내가 무엇부터 해야 하는지 알려줘.

이번 단계에서는 파일 수정, 패키지 설치,
환경 변경 및 QA 테스트를 수행하지 말고
읽기 전용 분석과 보고만 진행해 줘.
```

### Onboarding Resources

- [Agent Instructions](AGENTS.md)
- [Project Onboarding Prompt](prompts/PROJECT_ONBOARDING.md)

Recommended workflow:

1. Project onboarding and environment inspection
2. Developer setup and first application execution
3. Integration QA with Codex
4. Defect resolution and further development

Onboarding does not automatically install dependencies,
modify source code, or execute integration tests.

## Developer Documentation

Start here if you are new to this project.

| Step | Document | Description |
|---|---|---|
| 1 | [Developer Overview](docs/developer-overview.md) | Project objectives, AI technologies, and design decisions |
| 2 | [Developer Setup Guide](docs/developer-setup.md) | Environment installation, repository setup, execution, and smoke tests |
| 3 | [Codex QA Prompt](qa/CODEX_QA_PROMPT.md) | Independent integration testing and defect reporting |

### Technical References

- [System Architecture](docs/architecture.md)
- [Development Roadmap](docs/roadmap.md)

### Run QA with Codex

Open this repository in Codex and provide the following instruction:

> Read qa/CODEX_QA_PROMPT.md and execute the integration QA
> procedure. Use synthetic test data and preserve the existing
> application source code and user data.

### Historical Development Records

The following documents describe the initial proof of concept.
They are not required to run the current application.

- [Local LLM Validation](docs/archive/local-llm-validation.md)
- [Open WebUI Setup](docs/archive/open-webui-setup.md)
- [Initial RAG PoC Validation](docs/archive/rag-poc-validation.md)

The original MVP source remains available under the v0.1.0 tag.
Developer documentation added after that tag is maintained on main.

## Features

- Local LLM inference using Ollama
- Excel and PDF text extraction
- Rule-based maintenance record normalization
- BGE-M3 document embeddings
- Persistent ChromaDB vector storage
- Semantic and hybrid search with RRF
- Direct document ID lookup and local Qwen selection of relevant candidate records
- Semantic comparisons report their candidate scope. When the return limit excludes selected records, the answer lists their IDs for direct lookup.
- Answers cite fields from Excel records whose document ID and normalized text match the index. Partial results identify each excluded document and the reason.
- Parts-count queries with explicit document IDs use Python to total supported integer quantities by unit. Missing quantities are reported separately.
- Conversational RAG with query rewriting and safe fallback
- Single and batch Excel document uploads
- Compensating cleanup for failed ingestion
- Document listing and removal from retrieval
- Original Excel document downloads
- Persistent chat history using SQLite
- Configurable LLM and inference settings

## Technology Stack

| Component | Technology |
|---|---|
| Language | Python 3.12.16 |
| Package Manager | uv |
| LLM Runtime | Ollama |
| Default LLM | Qwen3.5 4B Q4_K_M |
| Embedding | BGE-M3 (1024 dimensions) |
| Vector Database | ChromaDB |
| Chat Database | SQLite |
| Excel Parser | openpyxl |
| PDF Parser | pypdf |
| Web Interface | Streamlit |
| Retrieval | Dense Search, Keyword Search, RRF |
| Development OS | Ubuntu on WSL2 |

## Installation

Prerequisites:

- Git
- uv
- Ollama running locally

Clone the repository:

    git clone https://github.com/JongminChoi98/local-document-intelligence.git
    cd local-document-intelligence

Install Python and project dependencies:

    uv python install 3.12.16
    uv sync --locked

Download the required Ollama models:

    ollama pull qwen3.5:4b-q4_K_M
    ollama pull bge-m3:567m

Confirm that Ollama is running:

    ollama list

## Run the Application

    uv run python -m streamlit run app.py

Open the application at:

http://127.0.0.1:8501

## Usage

1. Start the application.
2. Upload supported A/S Excel records.
3. Register documents using the sidebar.
4. Ask questions about maintenance records.
5. Review answers and retrieved sources.
6. Download original documents when necessary.

## Default Inference Settings

| Parameter | Value |
|---|---|
| Thinking | Disabled |
| Context Window | 16384 |
| Temperature | 0.1 |
| Max Output Tokens | 1024 |
| Semantic candidates / default returned records | 6 / up to 3 |
| Explicit CLI Top-K for a semantic case comparison | Up to 6 |
| Explicit document IDs per question | Up to 6 |
| Embedding Model | bge-m3:567m |

## Current Limitations

- Excel normalization supports a specific maintenance template.
- Inconsistent document layouts may fail during registration.
- PDF extraction is implemented but not integrated into retrieval.
- OCR and image analysis are not implemented.
- The relevance selector can miss field paraphrases or select a record about a related fault. Its default local Qwen model must be available for semantic search.
- Production-scale retrieval and answer quality remain unverified.
- Alternative LLM configurations remain unverified.
- Multi-user authentication and authorization are not implemented.
- Full offline operation has not been verified.

## Data Security

The application is configured for local operation.

Original documents, generated embeddings, vector databases,
chat history, and runtime data are excluded from Git.

Do not commit confidential company documents or credentials.

This prototype is not yet approved for production deployment.
