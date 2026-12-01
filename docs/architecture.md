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
    -> Per-document Excel verification
    -> Direct lookup, model-selected fields or Python parts-count subtotals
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

Model-based field selection reserves space for the template and completion
using a conservative UTF-8 byte bound. Large requests receive a context-limit
notice. Direct lookups and counts operate on validated fields in Python.

## Answer evidence

For each retrieved document, the app resolves its Excel reference within the
allowed input directory, parses and normalizes the workbook, then checks both
the document ID and the serialized record against the indexed text. A missing
file, unusable reference, parse failure, wrong ID or content mismatch has a
separate verification outcome. CLI ingestion stores the supplied reference;
a basename can be verified when the matching workbook is in the input root.

Only verified records enter the answer prompt, source list and calculation.
If some checks fail, the answer names the verified scope and lists the excluded
IDs and reasons. If all fail, it reports that records were retrieved but their
originals could not be verified. The answer payload preserves the per-document
outcomes in `source_verification`. Verification occurs when answering a new
question. Reopening a saved reply displays its stored result.

A plain explicit-ID field request returns the recorded values directly. For
other factual requests, the answer model selects field keys for each verified
record. The renderer also includes the fields it recognizes in the user's
original request and labels empty requested fields as missing. A request for
symptoms covers both the customer report and the on-site observation.
Qualitative comparisons show document-scoped evidence. When someone asks
whether a particular operation was recorded, the app can report the absence
of the literal operation term and show the action and parts entries.

## Parts quantities

A count requires a group of explicit document IDs in the current question.
The app parses the free-text service parts cell (D20) of each verified record.
It recognizes a named item ending in a non-negative integer of up to nine
digits and a supported count unit (`개`, `EA`, `롤`, `세트`, `SET`, `장`, `쌍`).
Newlines, semicolons and list commas can separate items. Units have their own
totals; English unit labels are case-insensitive. A missing quantity remains
unknown. Explicit zero and a statement that no parts were used retain their
original meaning.

Voltage, dimensions and length alone supply no item count. Ambiguous ranges,
package rates, inventory, returns or summary lines can make an item or cell
unusable. With an unknown item or an unverified document, the response shows
only confirmed subtotals. A request for a specific subset, an average, or a
collection-wide statistic receives a scope or capability notice. The answer
model never supplies a numerical aggregate.

## Query Rewrite Recovery

The first question bypasses rewriting. On follow-ups, the rewritten question
must preserve the current question's explicit IDs in order. On a mismatch or
rewrite failure the original explicit question is used. Without a current ID, a
rewrite may use an ID from recent user messages or retrieved sources. An
ungrounded ID, empty or truncated rewrite, or rewrite failure without an
explicit ID requests clarification.

The field renderer quotes the recorded text, including uncertainty markers,
technical terms and specifications. Relevance and field selection still require review.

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
