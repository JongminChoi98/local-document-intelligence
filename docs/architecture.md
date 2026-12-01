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

The v0.1.1 release target covers local, single-user use of the supported A/S
workbook. Semantic search supports case exploration. An empty selection describes
only the candidates examined in that request. Explicit lookup can check records
whose IDs are already known.

User Question
    -> Conversation History
    -> Query Rewriting
    -> Exact ID lookup or semantic candidate retrieval
    -> Per-document Excel verification
    -> Direct lookup, model-selected fields or Python parts-count subtotals
    -> Answer and Retrieved Sources

## Hybrid Retrieval

Semantic retrieval ranks the local collection with dense similarity, keyword
matches and RRF (K = 60). Single-case questions present the first six records
to the Qwen selector and return up to three by default. For a multi-case
question the default is 6 candidates and up to 3 returned records. The
comparison window is classified in one call. The model, relevance prompt and
schema rules are shared with the single-case path.

A local rule looks for explicit plural record or vehicle cues in the current
user question, such as ‘두 사례’, ‘여러 차량’, or ‘기록별’. Comparing symptoms
and action within one case uses the ordinary budget. A follow-up uses the
current wording for the budget and the rewritten question for ranking.
An implicit request can therefore retain the single-case budget. Exact IDs
take precedence. An explicit semantic Top-K overrides the automatic default
up to six for a recognized comparison (for example `--top-k 6`). Larger
single-case CLI Top-K values continue to use batches of six.

Selected records keep RRF order. The answer payload records candidate, selected
and returned counts in `retrieval_coverage` for completed semantic selections.
When the cap excludes selected records, the answer displays their count and
IDs. The `omitted_ids` list is separate from verified `sources`. An exact-ID follow-up
can retrieve them in the user's order.
Comparison scope refers to the examined candidate pool. Per-document source
verification runs on returned records and reports its own exclusions. If both
limits apply, both notices are shown.

The selector checks the entire batch against its context budget before calling
the model. An oversized candidate batch returns a scope-narrowing notice.
A valid empty selection skips answer generation and reports the candidate scope. Invalid output or an
unavailable classifier yields a separate retry notice. The answer's field
model independently checks the verified input and stops if that context is
too large. None of these failure paths claims a complete comparison.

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

A count requires explicit document IDs in the current question and a matching
original workbook for each record used. Python reads the service parts cell
(D20) as a flat list. Each item must match a supported part name (including
multi-word names), optionally with a recognized voltage, current, length or
thread specification. The maintained list of names and specification forms is
in [the quantity parser](../rag/quantities.py).

A count is a non-negative integer of up to nine digits followed by a supported
unit (`개`, `EA`, `롤`, `세트`, `SET`, `장`, `쌍`). English unit labels are
case-insensitive. Examples include `12V LED 모듈 2개` and `볼트: 4개`.
Newlines, semicolons and list commas can separate items. A recognized part
with no count, or only a length, remains an unknown quantity. Other clear
items in the same simple list can contribute to a subtotal.

Part names are compared after normalizing spacing and letter case. If the
same recognized part name occurs twice in one cell, even with different
specifications, the whole cell is withheld. Unrecognized names, role labels,
summary lines and other unsupported structures also withhold the whole cell.
For example, `불출: 평와셔 5개; 실제 사용: 평와셔 2개` combines two stages of
one transaction. The answer quotes the cell and explains the hold. If other
verified documents contain clear counts, it shows their subtotals by unit
and identifies the missing scope. An exact total requires a complete count
in a common unit. Inventory reconciliation, filtered statistics, averages
and collection-wide consumption are outside this calculation's scope.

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
