# 프로젝트 인수 체크리스트

처음 인수하는 개발자를 위해 현재 체크아웃의 상태를 한국어로 요약한다. 온보딩은 읽기 전용이다. 작업 범위와 데이터 보호 원칙은 [AGENTS.md](../AGENTS.md)를 따른다.

1. **기준 버전 확인.** `git status --short --branch`, `git rev-parse HEAD`, `git tag --points-at HEAD`로 브랜치·커밋·태그·미커밋 변경을 기록한다.
2. **구현 확인.** [README](../README.md)와 [System Architecture](../docs/architecture.md)를 읽고, `ingestion/pipeline.py`에서 Excel이 색인되는 경로와 `rag/pipeline.py`에서 원본 검증을 거쳐 답변하는 경로를 따라간다.
3. **환경 확인.** [Setup Guide](../docs/developer-setup.md)의 요구사항을 현재 Python·uv·Ollama 버전 및 설치 모델과 대조한다. 기존 서비스와 가상환경은 조회만 한다. 회사 문서, 기존 DB 및 채팅 이력은 열지 않는다.
4. **인계 내용 작성.** 실행 가능한 기능, 문서와 코드의 차이, 미검증 항목, 다음 작업에 필요한 조건을 정리한다. 과거 QA 결과를 인용하면 대상 커밋을 함께 적는다.

후속 개발 범위는 [로드맵](../docs/roadmap.md), 기능 변경 후 검증할 항목은 [회귀 체크리스트](../qa/CODEX_QA_PROMPT.md)를 참고한다.
