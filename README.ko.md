# MCP (Model Context Protocol) Demo
cafe24 쇼핑몰에서 제공하는 MCP 를 활용할 수 있는 케이스에 대한 공유를 위한 데모 프로젝트 입니다.
현재 (2025.09 기준) Mall MCP, Catelog MCP 를 제공하고 있습니다. 아래는 각 MCP 가 수행할 수 있는 tools 정보를 나열한 내용입니다.

| MCP 종류        | 설명                                 | URL                                                                 | Tool 이름               | 기능 설명                                                                                   |
|----------------|--------------------------------------|----------------------------------------------------------------------|--------------------------|---------------------------------------------------------------------------------------------|
| **Mall MCP**   | 각 쇼핑몰에서 제공하는 MCP           | `https://{mall_id}.cafe24api.com/api/mcp`                             | `search-products`        | 상품 검색 도구. 상품명 외에 계절, 스타일, 장소, 용도 등 상황을 함께 입력해 정교한 검색 가능 |
|                |                                      |                                                                      | `search-product-detail`  | 상품번호에 해당하는 상품 상세 정보를 조회                                                  |
|                |                                      |                                                                      | `create-checkout-url`    | 지정한 상품의 체크아웃 URL 생성                                                             |
| **Catalog MCP** | 디컬렉션 등록 상품 정보를 제공 | `https://mcp-catalog.cafe24.com/api/mcp`                            | `search-category-code`   | 카테고리 코드를 검색하는 도구                                                              |
|                |                                      |                                                                      | `search-products`        | LLM을 활용해 최적의 검색 파라미터 생성하여 상품 검색                                        |

위 MCP 들은 아래 예시와 같은 방법으로 LLM Agent 에서 활용이 가능합니다.

[예시 목차]
1) Claude Desktop 을 활용한 MCP 연결
2) Cursor IDE 를 활용한 MCP 연결
3) Google ADK (Agent Development Kit) 를 활용한 MCP 연결
4) Streamlit 을 활용한 OpenAI MCP tools 채팅 인터페이스

## 1) Claude Desktop 을 활용한 MCP 연결
### 설정방법
"설정 > 개발자 > 구성 편집" 메뉴에서 mcpServers에 대한 설정을 진행할 수 있습니다.
해당 항목을 클릭하면 [claude_desktop_config.json](Claude/claude_desktop_config.json) 파일이 열리며, 아래와 같이 MCP 설정을 추가하면 됩니다.
(설정 저장 후 Claude Desktop을 재시작해야 반영됩니다.)

```json
{
  "mcpServers": {
    "cafe24-mall-mcp-sample": {
      "command": "npx",
      "args": [
        "mcp-remote",
        "https://{mall_id}.cafe24api.com/api/mcp"
      ]
    },
    "cafe24-catalog-mcp": {
      "command": "npx",
      "args": [
        "mcp-remote",
        "https://mcp-catalog.cafe24.com/api/mcp"
      ]
    }
    ....
  }
}
```

### 사용예시
```
사용자: "여자 30대가 입을만한 검정색 계열 원피스를 찾고 있어. 10만원대로 찾아줘. 상품링크도 보여줘
"
```
![Claude 샘플 1](resources/claude_sample.png)

## 2) Cursor IDE (Integrated Development Environment) 를 활용한 MCP 연결
아래는 개발 도구 Cursor 를 활용한 MCP 예시입니다.
### 설정방법
"Preferences > Cursor Settings > Tools & Integrations" 메뉴에서 mcpServers에 대한 설정을 할 수 있습니다.
이 설정은 ["~/.cursor/mcp.json"](.cursor/mcp.json) 파일을 통해 관리되며, MCP 항목을 아래와 같이 추가하면 됩니다.

```json
{
  "mcpServers": {
    "cafe24-mall-mcp-sample": {
      "url": "https://{mall_id}.cafe24api.com/api/mcp"
    },
    "cafe24-catalog-mcp": {
      "url": "https://mcp-catalog.cafe24.com/api/mcp"
    }
    ...
  }
}
```

### 사용예시
```
사용자: "여자 30대가 입을만한 검정색 계열 원피스를 찾고 있어. 10만원대로 찾아줘. 상품링크도 보여줘
"
```
![Cursor 샘플 1](resources/cursor_sample.png)



## 3) Google ADK (Agent Development Kit) 를 활용한 MCP 연결
아래는 Google ADK 를 활용하여 LLMAgent 에 MCPToolSet 을 적용한 예시 입니다.
### 빠른 시작

```bash
# 1. 가상환경 생성 및 활성화
python -m venv .venv
source .venv/bin/activate  # macOS/Linux

# 2. 의존성 설치
pip install -r requirements.txt

# 3. 환경변수 설정 (.env 파일 생성 후 API 키 입력)
cp .env.example .env  # 또는 수동으로 .env 파일 생성
# .env 파일에서 GOOGLE_API_KEY 설정

```

### 프로젝트 구조

```
mcp-demo/
├── .env                          # 환경변수 설정 파일 (생성 필요)
└── google-adk-catelogmcp-sample/ # catelog mcp 관련 agent 샘플
    ├── __init__.py                   # Python 패키지 초기화
    └── agent.py                      # 메인 에이전트 코드
    └── requirements.txt              # Python 의존성 패키지 목록
└── google-adk-mallmcp-sample/    # mall mcp 관련 agent 샘플
    ├── __init__.py                   # Python 패키지 초기화
    └── agent.py                      # 메인 에이전트 코드
```

### 프로젝트 구성 과정

#### 1. 환경 설정

##### Python 가상환경 생성 및 활성화
```bash
python -m venv .venv
source .venv/bin/activate  # macOS/Linux
# 또는
.venv\Scripts\activate     # Windows
```

##### 의존성 패키지 설치
```bash
pip install -r google-adk-catelogmcp-sample/requirements.txt
```

#### 2. 환경변수 설정

프로젝트 루트에 `.env` 파일을 생성하고 다음 내용을 추가하세요:

```env
# Google API 키 (Gemini 모델 사용시 필수)
GOOGLE_API_KEY=your_google_api_key_here

# OpenAI API 키 (GPT 모델 사용시 필요 - 선택사항)
OPENAI_API_KEY=your_openai_api_key_here

# MCP 서버 URL (기본값 사용 권장)
CATALOG_MCP_SERVER_URL=https://mcp-catalog.cafe24.com/api/mcp
```

#### 3. API 키 발급 방법

##### Google API 키 (필수)
1. [Google AI Studio](https://aistudio.google.com/)에 접속
2. "Get API Key" 클릭
3. 새 프로젝트 생성 또는 기존 프로젝트 선택
4. API 키 생성 후 `.env` 파일에 추가

##### OpenAI API 키 (선택사항)
1. [OpenAI Platform](https://platform.openai.com/)에 접속
2. API Keys 섹션에서 새 키 생성
3. 생성된 키를 `.env` 파일에 추가

### ADK 실행 방법

#### 1. ADK Web 실행

 제공된 실행 스크립트를 사용합니다:

```bash
# 가상환경 활성화 확인
source .venv/bin/activate

# 프로젝트 root 에서 google adk web 실행
adk web --port 8080
```

#### 사용 예시

```
사용자: "20대 여자 샌들 블랙계열 10만원대로 추천해봐"
```
![MCP 샘플 1](resources/mcp_sample_1.png)
![MCP 샘플 2](resources/mcp_sample_2.png)

## 4) Streamlit 을 활용한 MCP tools 채팅 인터페이스
아래는 Streamlit 을 활용한 MCP tools 채팅 인터페이스 구현 예시입니다. OpenAI와 Google Gemini 두 가지 모델을 지원합니다.

### 프로젝트 구조

```
mcp-demo/
├── .env                     # 환경변수 설정 파일 (생성 필요)
└── streamlit-chat-sample/
    ├── .venv                # 가상환경
    ├── .env                 # 환경변수 세팅
    ├── app.py               # OpenAI 모델 사용 버전
    ├── app_with_gemini.py   # Google Gemini 모델 사용 버전
    ├── mcps.py              # mcp 설정관련 코드
    └── requirements.txt     # Python 의존성 패키지 목록
```

### 빠른 시작
```bash
# 1. 가상환경 생성 및 활성화
cd streamlit-chat-sample/
python -m venv .venv
source .venv/bin/activate  # macOS/Linux

# 2. 의존성 설치
pip install -r requirements.txt

# 3. 환경변수 설정 (.env 파일 생성)
# OpenAI 버전 사용시:
OPENAI_API_KEY=your_openai_api_key_here
OPENAI_MODEL=gpt-4o-mini

# Gemini 버전 사용시:
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-1.5-flash

# MCP 설정
CATALOG_MCP_RPC_URL=https://mcp-catalog.cafe24.com/api/mcp
MALL_MCP_RPC_URL=https://{mall_id}.cafe24api.com/api/mcp

# 4. Streamlit 앱 실행
# OpenAI 버전:
python -m streamlit run app.py

# 또는 Gemini 버전:
python -m streamlit run app_with_gemini.py
```

#### 사용 예시

```
사용자: "30대 남자 사무실에서 입을 검정 반팔티좀 추천좀 10만원 이하로"
```
![Streamlit 샘플 1](resources/streamlit_sample.png)


# 라이센스

이 프로젝트는 데모 목적으로 제작되었습니다.

# 기여

버그 리포트나 기능 제안은 이슈를 통해 제출해주세요.
