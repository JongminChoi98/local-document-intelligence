# Local Document Intelligence — Developer Overview

- 초기 MVP 기준 버전: v0.1.0
- 초기 MVP 기준 Commit: 3b70615
- 적용 범위: main 브랜치 및 안정화 변경 사항
- 개발 상태: 단일 사용자 로컬 개발 프로토타입

## 1. 프로젝트 개요

Local Document Intelligence는 회사 내부 문서를 기반으로
자연어 검색, 질의응답 및 정보 분석을 수행하기 위한
로컬 AI 애플리케이션이다.

첫 번째 적용 대상으로 차량 A/S 정비 이력을 선정하였다.

문서번호를 지정하면 최대 6개 기록의 원본을 확인하고 증상·원인·조치·사용 부품을 문서별로 읽을 수 있다.
일반 자연어 검색은 유사 사례 탐색용이다. 후보 밖의 정답, 후보 안에서 놓친 정답 또는 비슷한 다른 고장이 있을 수 있다.
전체 등록 기록의 통계와 업무 현장의 운영 판단은 v0.1.1 로컬 개발 프로토타입의 지원 범위 밖이다.

장기적으로는 A/S 정비 기록뿐만 아니라 다양한 사내 문서를
활용할 수 있는 범용 Document Intelligence 시스템을 목표로 한다.

## 2. 개발 목적

- 사내 문서에 대한 자연어 검색 및 질의응답
- 기존 정비 사례 검색 및 비교 분석
- 반복적인 고장 유형과 조치 사례 확인
- AI 답변에 대한 원본 문서 추적
- 외부 생성형 AI API에 의존하지 않는 로컬 추론
- 향후 사내 지식 관리 시스템으로 확장

## 3. 개발 접근 방식

초기에는 Ollama와 Open WebUI를 활용하여
Local LLM 및 RAG의 기본 동작을 검증하였다.

이후 범용 문서 처리 과정에서 발생하는 불필요한 데이터,
검색 품질 및 Context Window 문제를 개선하고
RAG 내부 구조를 직접 제어하기 위해 Python 기반의
독립적인 애플리케이션을 구현하였다.

LangChain, LlamaIndex 등의 RAG 프레임워크에 의존하지 않고
문서 처리, Embedding, 검색, 프롬프트 구성 및 LLM 연동의
핵심 로직을 직접 구현하였다.

현재 자체 애플리케이션은 Open WebUI 없이 실행 가능하다.

## 4. 핵심 AI 기술

### 4.1 Local LLM

Ollama를 통해 로컬 환경에서 생성형 AI 모델을 실행한다.

기본 생성 모델은 qwen3.5:4b-q4_K_M이다.

Qwen은 의미 검색의 관련 문서를 고르고, 대화 문맥을 이용해 검색 질문을 재구성한다.
답변 모델은 필요한 경우 검증된 원본 필드의 키와 근거 유무를 선택한다.
화면에 표시하는 사실은 애플리케이션이 해당 필드에서 인용하고, 지원하는 수량 계산은 Python이 수행한다.

### 4.2 RAG

RAG(Retrieval-Augmented Generation)는 사용자 질문과
관련된 문서를 검색하고, 해당 문서를 LLM에 제공하여
답변을 생성하는 기술이다.

모델의 가중치를 재학습하는 Fine-tuning과 달리
기존 모델을 유지하면서 새로운 문서를 검색 대상으로
추가하거나 갱신할 수 있다.

### 4.3 Text Embedding

Embedding은 텍스트를 수치 벡터로 변환하는 과정이다.

본 시스템은 BGE-M3 모델을 사용하여 문서와 질문을
1024차원의 벡터로 변환한다.

문서와 질문의 벡터를 비교하여 의미적으로 관련된
정비 기록을 검색한다.

### 4.4 Hybrid Search

의미 기반 검색과 키워드 기반 검색을 결합한다.

- Dense Search: 코사인 유사도 기반 벡터 검색
- Keyword Search: 문자열 및 키워드 일치 기반 검색
- RRF: Reciprocal Rank Fusion을 통한 검색 순위 결합
- Exact ID Match: 명시된 문서번호의 정확 일치 필터링

현재 Keyword Search는 단순 문자열 일치 방식이며,
BM25 및 전용 Reranker는 적용하지 않았다.

문서번호를 명시하면 ChromaDB에서 해당 원문과 출처를 입력 순서로 조회한다.
KAS-숫자6자리-숫자 및 TEST-AS-숫자 형식과 이미 등록된 기타 번호를 인식한다.
대소문자·전각 표기는 정규화하며 같은 요청의 중복 번호는 한 번만 센다.
최대 6건까지 비교한다. 미등록 지원 형식 번호, 모호한 번호, 한도 초과는
화면에 안내하고 답변 생성을 생략한다. 정확 조회에는 코사인 점수가 없다.

일반 의미 질문은 Dense·Keyword 순위를 RRF(K=60)로 합친다. 단건 기본값은 후보 6건과 반환 최대 3건이다.
현재 질문에 ‘두 사례’, ‘여러 차량’, ‘기록별’ 등 복수 기록 단서가 있으면 후보 6건을 한 번에 Qwen에 제시하고
기본 최대 3건을 반환한다. 한 사례 안에서 증상과 조치를 비교하는 질문은 일반 범위를 사용한다.
암시적인 복수 요청은 단건으로 처리될 수 있다. 명시 문서번호 조회가 먼저 적용된다.

선별된 문서는 RRF 순서를 유지한다. 반환 한도를 넘으면 선별·반환·제외 수와 제외 문서번호가 부분 결과 안내에 남는다.
웹에서는 표시된 번호로 다시 조회할 수 있다. CLI에서는 복수 사례 질문에 `--top-k 6`을 지정해 후보 6건에서 선별된 문서를 최대 6건까지 받을 수 있다.
관련성 선별의 입력 한도, 유효한 빈 결과, 분류 오류, 원본 검증 실패, 답변 모델 입력 한도는 각 단계에서 안내한다.

선별 모델은 기본 Qwen으로 고정하며 Thinking OFF, Temperature 0,
컨텍스트 16384, 출력 상한 256 토큰을 사용한다. 사이드바에서 설정하는 모델과
추론 옵션은 질문 재구성과 최종 답변에 적용한다.

### 4.5 Conversational RAG

이전 대화를 활용하여 후속 질문의 문맥을 파악한다.

예시:

- 첫 번째 질문: 테스트 차량 1호의 고장 원인이 무엇인가?
- 후속 질문: 그러면 어떤 부품을 교체했는가?
- 재구성 질문: 테스트 차량 1호의 정비 과정에서
  교체한 부품은 무엇인가?

재구성된 질문을 기반으로 관련 문서를 다시 검색한다.

현재 질문에 명시된 문서번호의 누락·추가·교체·순서 변경을 확인하면 원래 질문으로 검색한다.
현재 질문에 번호가 없으면 최근 사용자 메시지나 실제 출처에서 확인되는 번호만 보완할 수 있다.
재구성 실패 시 원래 질문에 번호가 있으면 그 질문을 사용하고, 없으면 재질문을 요청한다.

질문 재구성에는 이전 대화를 활용한다. 답변의 필드명과 값은 검증한 원본에서 가져오며,
현재 질문은 계산 범위와 명시적으로 요청한 필드를 결정한다.

### 4.6 Source Reference

검색된 문서의 문서번호, 파일명, 시트명 및
원본 셀 위치 정보를 관리한다.

사용자는 AI 답변에 표시된 참조 문서를 확인하고
원본 Excel 파일을 다운로드할 수 있다.

참조 문서 표시는 답변의 정확성을 자동으로
보증하는 기능은 아니다.

## 5. 시스템 아키텍처

### 5.1 Document Ingestion Pipeline

```mermaid
flowchart TD
    A[Excel Document] --> B[Document Parser]
    B --> C[Data Normalization]
    C --> D[Text Serialization]
    D --> E[BGE-M3 Embedding]
    E --> S[Save Original Excel]
    S --> F[(ChromaDB)]
```

1. Excel 원본에서 실제 정비 기록 시트를 선택한다.
2. 필요한 셀 데이터를 추출한다.
3. 정비 정보를 19개 표준 필드로 구조화한다.
4. 구조화된 데이터를 검색용 텍스트로 변환한다.
5. BGE-M3를 통해 Embedding 벡터를 생성한다.
6. 벡터, 텍스트 및 원본 출처를 ChromaDB에 저장한다.

현재는 A/S 일지 한 건을 하나의 검색 단위로 관리한다.

PDF Parser는 별도로 구현되어 있지만
PDF 데이터의 정규화 및 검색 등록은 아직 지원하지 않는다.

### 5.2 Question Answering Pipeline

```mermaid
flowchart TD
    A[User Question] --> C[Query Rewriting]
    B[(Chat History)] --> C
    C --> D[Search Query]
    D --> T{Explicit ID?}
    T -->|No| E[Query Embedding]
    T -->|No| G[Keyword Search]
    E --> F[Dense Search]
    DB[(ChromaDB)] --> F
    DB --> G
    F --> H[RRF]
    G --> H
    T -->|Yes| X[Explicit ID lookup]
    DB --> X
    H --> P[Local Qwen relevance selection]
    P --> I[Retrieved Documents]
    X --> I
    P --> N[No match or selection notice]
    X --> M[ID lookup notice]
    N --> B
    M --> B
    I --> V[Verify each original workbook]
    V --> J[Verified fields]
    V --> S[Verification status per document]
    J --> K[Select and quote fields]
    J --> Q[Direct lookup or Python quantity subtotal]
    Q --> L[Answer and Source References]
    K --> L
    S --> L
    L --> B
```

첫 질문은 Query Rewriting을 생략하며,
후속 질문에서는 최근 대화 내용을 활용한다.

기본 반환 범위는 일반 질문 3건, 복수 사례 의미 검색 3건, 명시 번호 조회 6건이다. 각 원본 Excel의 문서번호와 직렬화한 정규화 본문이 색인과 일치하는지 검사한다. 일부만 일치하면 확인된 문서로 부분 결과를 제시하고 제외한 번호와 사유를 표시한다. 모두 실패하면 원본 검증 실패를 안내한다. `vector_store.ingest`로 파일명만 등록한 문서는 허용된 원본 위치에 일치하는 Excel이 있어야 확인할 수 있다.

명시 번호와 단순 필드 요청은 원문 값을 바로 반환한다. 다른 사실 질문은 모델이 고른 필드에 현재 질문에서 명시한 필드를 보완하고, 요청된 빈 항목에는 ‘미기록’을 표시한다. ‘증상’은 고객 접수와 현장 확인을 모두 포함한다. 모델에 전달할 필드가 컨텍스트 한도를 넘거나 응답을 검증할 수 없으면 그 사유를 표시한다.

부품 수량은 현재 질문에 지정한 문서 중 원본을 검증한 문서의 조치 부품(D20)에서 계산한다.
예를 들어 ‘TEST-AS-001과 TEST-AS-002의 사용 부품 수량 합계를 알려줘’라고 요청할 수 있다.
허용된 품목명과 선택적 규격에 정수·계수 단위가 붙은 단순 목록을 판독한다.
‘12V LED 모듈 2개’에서는 2개를 계산한다. 허용 품목에 수량이 없거나 길이만 기재되면 수량은 미확인이고,
같은 단순 목록 안의 명확한 다른 품목은 확인 소계에 넣을 수 있다.

품목명은 띄어쓰기와 영문 대소문자를 정규화해 비교한다. 미등록 품목명, 규격이 달라도 같은 셀에서 반복된 품목명,
불출·실사용이나 지급·반납 등 업무 단계가 섞인 표기,
소계·총계 행, 기타 복합 표기가 있으면 해당 셀 전체의 계산을 보류하고 원문과 이유를 표시한다.
다른 검증 문서의 명시 수량은 단위별 확인 소계로만 제시한다. 단위 환산, 수불·재고 관리,
전체 등록 문서의 사용량 분석은 향후 범위로 둔다.

### 5.3 Application Architecture

```mermaid
flowchart TD
    U[User Browser] <--> UI[Streamlit Application]

    UI --> ING[Ingestion Pipeline]
    UI --> RAG[RAG Pipeline]
    UI <--> CHAT[Chat Manager]
    UI --> DOC[Document Management]

    ING --> EMB[Embedding Client]
    ING --> VDB[(ChromaDB)]

    RAG --> EMB
    RAG --> RET[Hybrid Retrieval]
    RET --> VDB
    RAG --> LLM[LLM Client]

    EMB --> O[Ollama Runtime]
    LLM --> O

    CHAT <--> SQL[(SQLite)]
    DOC --> VDB
    DOC --> FILES[Original Documents]
    ING --> FILES
```

ChromaDB는 정비 지식을 검색하기 위한 저장소이며,
SQLite는 사용자 채팅 이력을 관리하기 위한 저장소이다.

두 데이터베이스는 독립적으로 관리한다.

## 6. Technology Stack

| Layer | Technology | Purpose |
|---|---|---|
| Development OS | WSL2 Ubuntu | Linux 기반 개발 환경 |
| Language | Python 3.12.16 | 애플리케이션 개발 |
| Package Manager | uv | 의존성 및 가상환경 관리 |
| LLM Runtime | Ollama | 로컬 AI 모델 실행 |
| Generation Model | Qwen3.5 4B Q4_K_M | 자연어 답변 생성 |
| Embedding Model | BGE-M3 | 의미 기반 벡터 생성 |
| Vector Database | ChromaDB | 벡터 저장 및 검색 |
| Relational Database | SQLite | 채팅 이력 저장 |
| Excel Parser | openpyxl | Excel 셀 데이터 추출 |
| PDF Parser | pypdf | PDF 텍스트 추출 |
| Retrieval | Dense, Keyword, RRF | 관련 문서 검색 |
| Web Framework | Streamlit | 웹 사용자 인터페이스 |
| Version Control | Git, GitHub | 소스 및 버전 관리 |

## 7. 주요 기술 선정 근거

### Ollama

로컬 AI 모델을 REST API로 실행하고 관리할 수 있다.
애플리케이션과 모델 실행 환경을 분리할 수 있으며,
생성 모델 변경에 따른 애플리케이션 수정 범위를 줄인다.

### Qwen3.5 4B

초기 개발 환경인 8GB VRAM GPU에서 로컬 추론을
수행할 수 있는 모델로 선정하였다.

다른 모델 대비 성능 우위가 검증된 것은 아니며,
향후 모델별 답변 정확도 및 속도 비교가 필요하다.

### BGE-M3

한국어를 포함한 다국어 텍스트의 의미 기반 검색을
지원하는 Embedding 모델로 선정하였다.

현재 구현에서는 BGE-M3의 Dense Embedding을 사용한다.

### ChromaDB

별도의 데이터베이스 서버 없이 로컬 환경에서
벡터 데이터를 저장하고 검색할 수 있다.

초기 소규모 RAG 애플리케이션 구현에 적합하다.

### SQLite

채팅방, 질문, 답변 및 참조 문서를
별도의 데이터베이스 서버 없이 저장할 수 있다.

### Streamlit

Frontend와 Backend를 별도로 개발하지 않고
Python 기반으로 웹 인터페이스를 빠르게 구현할 수 있다.

현재는 기술 검증 및 프로토타입 개발을 우선하며,
실제 서비스 운영 시 웹 아키텍처 변경을 검토한다.

## 8. 프로젝트 모듈 구성

| Module | Responsibility |
|---|---|
| app.py | 웹 사용자 인터페이스 |
| chat_store.py | SQLite 채팅 이력 관리 |
| parsers/ | Excel 및 PDF 데이터 추출 |
| preprocessors/ | 정비 데이터 구조화 |
| embeddings/ | 텍스트 변환 및 벡터 생성 |
| vector_store/ | 벡터 DB 및 문서 관리 |
| retrieval/ | Dense Search 및 Hybrid Search |
| llm/ | Ollama API 및 모델 설정 |
| rag/ | RAG 및 Conversational RAG |
| ingestion/ | 자동 문서 등록 |
| config/ | 실행 환경 설정 |
| scripts/ | 환경 실행 스크립트 |
| docs/ | 프로젝트 문서 |
| storage/ | 로컬 실행 및 데이터 저장 |

상세 모듈 구성은 architecture.md를 참고한다.

## 9. 주요 설계 원칙

- 문서 처리, 검색, 답변 생성 및 UI의 역할 분리
- Embedding 모델과 생성 모델의 독립적인 구성
- 원본 데이터와 검색용 데이터의 분리
- 원본 문서 및 데이터 출처 보존
- 기존 기능의 재사용과 모듈 단위 확장
- 실제 회사 데이터와 소스 코드의 분리 관리
- 특정 외부 생성형 AI API에 의존하지 않는 구조

생성 모델만 변경할 경우 기존 Embedding 및
Vector Database를 재사용할 수 있다.

Embedding 모델이 변경될 경우에는 기존 문서의
재Embedding 및 검색 인덱스 재구성이 필요하다.

## 10. 현재 구현 및 검증 상태

| Feature | Status |
|---|---|
| Local LLM Inference | 기본 동작 확인 |
| Excel Parsing | 기본 동작 확인 |
| PDF Text Extraction | 기본 동작 확인 |
| Data Normalization | 특정 양식 지원 |
| Text Embedding | 기본 동작 확인 |
| Persistent Vector Database | 기본 동작 확인 |
| Dense Search | 기본 동작 확인 |
| Hybrid Search | 기본 동작 확인 |
| Traditional RAG | 기본 동작 확인 |
| Conversational RAG | 기본 동작 확인 |
| Multi-document Question Answering | 기본 동작 확인 |
| Excel Upload | 기본 동작 확인 |
| Batch Document Upload | 초기 MVP 통합 QA 동작 확인 |
| Document Management | 초기 MVP 통합 QA 삭제 동작 확인 |
| Original File Download | 기본 동작 확인 |
| Persistent Chat History | 초기 MVP 통합 QA 재시작 후 복원 확인 |
| Configurable LLM | 구현 완료, 실제 모델 교체 미검증 |

초기 MVP에 대한 독립 통합 QA를 수행하였다.

이후 답변 표현, 검색 관련성, 문서 등록 실패 정리 및
질문 재구성 실패 처리에 대한 안정화 변경을 적용하였다.

후속 안정화에서 새 합성 문서로 기존 검색과 후보 선별을 비교하고 번호 보존 및 다중 조회를 검증하였다.
이 집중 검증의 범위와 초기 통합 QA의 전체 항목은 다르다.

실제 업무 데이터 기반의 정량적 품질 평가,
다른 생성 모델 전환 및 완전한 오프라인 동작은
아직 충분히 검증되지 않았다.

## 11. 초기 개발 환경 및 관측 성능

### Development Hardware

| Component | Specification |
|---|---|
| CPU | AMD Ryzen 9 8945HS |
| RAM | 32GB |
| GPU | NVIDIA RTX 4060 Laptop |
| VRAM | 8GB |
| OS | Windows / WSL2 Ubuntu 26.04 LTS |

### Default Inference Configuration

| Parameter | Value |
|---|---|
| Generation Model | qwen3.5:4b-q4_K_M |
| Embedding Model | bge-m3:567m |
| Context Window | 16384 |
| Thinking | Disabled |
| Temperature | 0.1 |
| Max Output Tokens | 1024 |
| 단건 후보 / 기본 반환 | 6 / 최대 3 |
| 복수 사례 후보 / 기본 반환 | 6 / 최대 3 |
| 명시 문서번호 | 최대 6개 |

### Observed Response Time

| Scenario | Response Time |
|---|---:|
| 단일 문서 질의응답 | 2.09초 |
| 대화 문맥 기반 후속 질문 | 2.60초 |
| 정비 조치 내용 조회 | 4.14초 |
| 두 차량의 정비 이력 비교 | 17.54초 |

위 수치는 개발 과정에서 관측한 개별 실행 결과이다.

동일한 조건의 반복 벤치마크 결과가 아니며,
모델 성능이나 시스템 처리량을 보증하지 않는다.

## 12. 현재 기술적 한계

### Document Processing

- A/S Excel 일지의 양식이 일관되지 않음
- 고정 셀 매핑 방식의 전처리
- 지원하지 않는 문서 양식의 등록 제한
- PDF 정규화 및 검색 연동 미구현
- OCR 및 이미지 분석 미구현

### Retrieval and Generation

- 소규모 문서 집합에 최적화된 검색 구조
- 일반 검색에서 유사 고장 오선택과 정답 누락이 관찰됐다. 후보 범위 밖 정답, 선별 누락, 반환 한도 제외를 구분해 추적한다.
- BM25 및 Reranking 미적용
- 원본·문서별 필드 키의 검사는 구현했다. 모델의 관련성 판정과 필드 선택의 의미상 정확성은 추가 검증이 필요하다.
- 전체 건수 및 통계 분석의 완전성 미보장

### Application and Security

- 단일 사용자 로컬 환경 기준
- 사용자 인증 및 권한 관리 미구현
- 문서 개정 이력 관리 미구현
- 등록 실패 시 보상 정리 적용
- 완전한 트랜잭션 및 강제 종료 복구 미구현
- 감사 로그 및 운영 백업 체계 미구현
- 완전한 오프라인 동작 및 네트워크 통신 미검증

## 13. 데이터 보안 및 관리

원본 문서, Vector Database 및 채팅 이력은
storage/에 저장한다.

웹 등록 과정의 중간 데이터는 메모리에서 처리하며,
CLI 개별 실행 시에는 중간 산출물을 파일로 저장할 수 있다.

storage/는 Git 관리 대상에서 제외한다.

- 실제 회사 문서 및 개인정보는 GitHub에 등록하지 않는다.
- 개발 및 QA에는 합성 테스트 데이터를 우선 사용한다.
- Ollama 및 Streamlit은 기본적으로 Loopback 주소를 사용한다.
- Ollama Cloud 기능 비활성화 설정을 적용한다.

단, 로컬 실행 설정만으로 모든 외부 네트워크 통신이
차단되었다고 판단해서는 안 된다.

보안 검증 이전에는 승인되지 않은 기밀 문서 처리 및
실제 사내 운영 환경 배포를 진행하지 않는다.

## 14. 향후 개발 방향

### Document Intelligence

- 다양한 문서 양식 지원
- 항목명 기반 동적 데이터 추출
- Rule-based 및 LLM-based Hybrid 전처리
- PDF 검색 연동 및 OCR
- 문서 처리 정확도 검증

### Retrieval and AI

- BM25 및 고급 Keyword Search
- Metadata Filtering
- Reranking
- 검색 및 답변 정확도 정량 평가
- 모델별 품질 및 응답 속도 비교

### Application

- UI/UX 개선
- Streaming 응답
- 문서 개정 관리
- 등록 트랜잭션 및 장애 복구 강화

### Production Readiness

- 사용자 인증 및 RBAC
- Audit Log
- 백업 및 복구
- 데이터 보존 정책
- 외부 통신 및 보안 검증
- 사내 서버 배포 구조 검토

상세 개발 계획은 roadmap.md에서 관리한다.

## 15. 결론

초기 MVP(v0.1.0)에서 시작한 이 프로젝트는
문서 처리, Embedding, Hybrid Search, Local LLM,
Conversational RAG 및 웹 인터페이스를 통합한
Python 기반 로컬 AI 프로토타입이다.

현재 차량 A/S 정비 기록을 활용한 기본 RAG 기능을
구현하였으며, 향후 범용 사내 문서 활용 시스템으로
확장할 수 있도록 모듈 단위로 구성하였다.

실제 사내 적용 전에는 승인된 대표 표본을 사용해 정비 담당자가 검색 누락·오선택,
필수 원문 필드와 부품 실사용 수량을 독립적으로 대조해야 한다. 인증·접근권한,
보관·삭제, 백업 복원 및 네트워크 경계는 운영 준비로 별도 검증한다.

## Related Documents

- [Project README](../README.md)
- [System Architecture](architecture.md)
- [Developer Setup Guide](developer-setup.md)
- [Local LLM Validation](archive/local-llm-validation.md)
- [Initial RAG PoC Validation](archive/rag-poc-validation.md)
- [Development Roadmap](roadmap.md)
