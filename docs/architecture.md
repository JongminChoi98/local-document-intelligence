# System Architecture

Version: v0.1.0

Scope: Current main branch, including stabilization changes.
The original MVP remains available under the v0.1.0 tag.

## Document Ingestion Pipeline

Excel Upload
    -> Document Parser
    -> Rule-based Normalization
    -> Text Serialization
    -> BGE-M3 Embedding
    -> Save Original Excel
    -> ChromaDB

Failed ingestion performs compensating file cleanup.
Files referenced by the database are retained.
Files are also retained when database state cannot be verified.
This is not a fully atomic transaction.

## Question Answering Pipeline

User Question
    -> Conversation History
    -> Query Rewriting
    -> Exact ID lookup or semantic candidate retrieval
    -> Validated records
    -> Direct field lookup, model-selected field evidence or narrative generation
    -> Answer and Retrieved Sources

## Hybrid Retrieval

For semantic questions the application embeds the query with BGE-M3, ranks
records by dense similarity and keyword matches, and fuses the ranks with
RRF (K = 60). For the default Top-3 request, the selector sees the text and
IDs of the first six candidates. It runs the default local Qwen model with
thinking disabled, temperature 0 and structured JSON output. Answer settings
in the sidebar apply to rewriting and answer generation. Larger CLI Top-K
requests classify up to that many candidates in batches of six.

The returned IDs must be unique and belong to the candidates. Accepted records
keep their RRF order. An empty list skips answer generation. An invalid,
truncated, oversized or unavailable classification yields a retry notice.
The absence of a cosine threshold improves recall on synthetic field language.
A record outside the candidate pool cannot be recovered by selection.

Explicit IDs take a separate path. The application reads the collection's IDs
and looks up the requested records directly without embedding or classification.
It recognizes KAS-######-<digits>, TEST-AS-<digits>, and registered literal IDs,
using NFKC and case folding. Missing IDs in the two recognized formats, ambiguous
matches and requests for more than six distinct IDs yield a notice. A comparison
never substitutes another case for a missing record. Matched documents retain
the user's order and do not have cosine scores.

For an explicit multi-document request, the application reserves response and
template space using a conservative UTF-8 byte bound on the input. If the
documents cannot fit as a group, it asks the user to split the request or increase
the context window. The answer path checks the input size before model calls, including requests
with a single record. Structured responses must account for every document.
Invalid output yields a notice with the retrieved sources. Narrative comparisons
also check citation coverage and generation length.

## Answer evidence

For factual questions, the app reads each retrieved record's original Excel
through the existing source-path checks and parser. Both the document ID and
the reserialized normalized record must match the indexed text. This requires
no database migration. Plain explicit-ID requests for named fields can render
the values directly. Other factual requests make one answer-model call to
select fields and indicate whether each record supports the question. The
renderer validates each document key and field selection, and quotes original
values under their own labels. A parts entry cannot create a new action in this
rendering path. A model can still choose the wrong field or misjudge support.

Recognized aggregate or synthesis requests, as well as missing, unreadable or
mismatched originals, use the existing narrative path with the indexed text.
Its prompt distinguishes cause, action and parts; the generated prose still
requires factual review. Large workbooks add local read cost on factual requests.

## Query Rewrite Recovery

The first question bypasses rewriting. On follow-ups, the rewritten question
must preserve the current question's explicit IDs in order. On a mismatch or
rewrite failure the original explicit question is used. Without a current ID, a
rewrite may use an ID from recent user messages or retrieved sources. An
ungrounded ID, empty or truncated rewrite, or rewrite failure without an
explicit ID requests clarification.

Answer generation prompts instruct the model to preserve
source uncertainty and technical terminology.
This does not guarantee factual accuracy.

The current implementation targets small local datasets.

## Project Modules

| Module | Responsibility |
|---|---|
| app.py | Streamlit user interface |
| chat_store.py | Persistent chat management |
| parsers/ | Excel and PDF extraction |
| preprocessors/ | Maintenance record normalization |
| embeddings/ | Text serialization and embedding |
| vector_store/ | ChromaDB and document management |
| retrieval/ | Dense and hybrid retrieval |
| llm/ | Ollama generation and model settings |
| rag/ | RAG and conversational pipelines |
| ingestion/ | Automated document ingestion |
| config/ | Runtime configuration |
| docs/ | Project documentation |
| scripts/ | Environment startup scripts |
| storage/ | Local runtime data |

## Runtime Storage

| Path | Purpose |
|---|---|
| storage/input/ | Original documents |
| storage/input/uploads/ | Uploaded documents |
| storage/processed/ | Standalone CLI extraction output |
| storage/normalized/ | Standalone CLI normalization output |
| storage/embeddings/ | Standalone CLI embedding output |
| storage/chroma/ | Vector database |
| storage/chat_history.db | Persistent chat history |
| storage/open-webui/ | Earlier Open WebUI PoC data |

Web ingestion processes extraction, normalization,
serialization, and embedding in memory.

The original upload is stored under
storage/input/uploads/<uuid>/<filename>.

The resulting text, vector, and source metadata
are stored in ChromaDB.

Removing a document from retrieval does not delete its original file.

## Runtime Boundaries

- Ollama: 127.0.0.1:11434
- Streamlit: 127.0.0.1:8501
- Open WebUI (optional): 127.0.0.1:8080

The custom application does not require Open WebUI.

## Design Decisions

- Reuse local models through Ollama.
- Keep embedding and generation models independent.
- Separate document processing from retrieval and generation.
- Store chat history separately from the knowledge database.
- Preserve original source references.
- Keep runtime and company data outside Git.
- Defer generalized document preprocessing.

## Deployment Scope

Single-user local prototype.

Production deployment requires authentication,
authorization, security validation, backup procedures,
and quantitative evaluation.
