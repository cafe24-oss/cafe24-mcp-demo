# app.py
# -*- coding: utf-8 -*-
import os
import json
from typing import Any, Dict, List

import streamlit as st
from dotenv import load_dotenv
from openai import OpenAI

# MCP 관련 기능 import
from mcps import create_mcp_manager_from_env

# =========================
# 환경 변수 로드
# =========================
load_dotenv()

# OpenAI
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

# 툴콜 상한
MAX_TOOL_CALLS = int(os.getenv("MAX_TOOL_CALLS", "3"))

# =========================
# OpenAI 클라이언트
# =========================
ai = OpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None

# =========================
# MCP 매니저 초기화
# =========================
mcp_manager = create_mcp_manager_from_env()

# =========================
# Streamlit 설정
# =========================
st.set_page_config(page_title="MCP (HTTP) x Streamlit Chat — Multi MCP Support", page_icon="🧩", layout="centered")
st.title("🧩 MCP (HTTP) x Streamlit Chat — Multi MCP Support")

with st.sidebar:
    st.subheader("설정")
    st.caption("환경변수(.env)로 바꾸는 것을 권장합니다.")

    # 동적으로 MCP 설정 표시
    for config in mcp_manager.configs:
        st.text_input(f"{config.name} RPC URL", value=config.rpc_url, key=f"cfg_{config.namespace}_rpc_url")
        st.text_input(f"{config.name} Authorization", value=config.auth_header or "", key=f"cfg_{config.namespace}_auth", type="password")

    if st.button("연결 재설정"):
        st.cache_resource.clear()
        st.rerun()

# =========================
# 세션 상태 초기화
# =========================
if "messages" not in st.session_state:
    st.session_state.messages: List[Dict[str, Any]] = [
        {"role": "assistant", "content": "안녕하세요! Catalog MCP와 Mall MCP 도구를 함께 활용해 도와드릴게요."}
    ]

# =========================
# MCP 클라이언트 초기화 및 툴 로드
# =========================
@st.cache_resource(show_spinner=False)
def initialize_mcp_manager(_manager):
    """MCP 매니저를 초기화하고 툴을 로드합니다."""
    _manager.initialize_clients()
    _manager.load_all_tools()
    return _manager

# MCP 매니저 초기화
mcp_manager = initialize_mcp_manager(mcp_manager)

# =========================
# OpenAI 호출 + 툴콜 체인
# =========================
def run_llm_with_tools(user_text: str, thinking_container=None) -> str:
    if not ai:
        return "OpenAI API 키가 설정되어 있지 않습니다 (.env의 OPENAI_API_KEY)."

    # 네임스페이스 목록을 동적으로 생성
    namespace_examples = ", ".join([f"'{config.namespace}:tool_name'" for config in mcp_manager.configs])

    sys = (
        "You are a helpful assistant. "
        "You can call available MCP tools (over JSON-RPC HTTP) when helpful. "
        "Use tools minimally, validate parameters, and return concise answers. "
        f"Tool names are namespaced like {namespace_examples}."
    )

    messages = [
        {"role": "system", "content": sys},
        *st.session_state.messages,
        {"role": "user", "content": user_text},
    ]

    def update_thinking(text):
        if thinking_container:
            thinking_container.markdown(f"💭 {text}")

    update_thinking("질문을 분석하고 있습니다...")

    seen_calls = set()
    for iteration in range(MAX_TOOL_CALLS):
        update_thinking(f"AI 모델에 요청 중... ({iteration + 1}/{MAX_TOOL_CALLS})")

        resp = ai.chat.completions.create(
            model=OPENAI_MODEL,
            messages=messages,
            tools=mcp_manager.openai_tools if mcp_manager.openai_tools else None,
            tool_choice="auto" if mcp_manager.openai_tools else "none",
        )
        choice = resp.choices[0]
        tool_calls = getattr(choice.message, "tool_calls", None)

        if tool_calls and len(tool_calls) > 0:
            tc = tool_calls[0]
            if tc.type == "function":
                safe_name = tc.function.name  # OpenAI에 노출된 '안전 이름'
                mapped = mcp_manager.tool_name_index.get(safe_name, {})
                namespaced_name = mapped.get("namespaced", safe_name)

                update_thinking(f"도구 호출 준비: {namespaced_name}")

                try:
                    args = json.loads(tc.function.arguments or "{}")
                except Exception:
                    args = {}

                # 중복 호출 방지 (원래 namespaced 기준)
                call_sig = (namespaced_name, json.dumps(args, sort_keys=True, ensure_ascii=False))
                if call_sig in seen_calls:
                    update_thinking("중복 호출 감지, 중단합니다.")
                    messages.append({"role": "assistant", "content": "같은 도구 호출이 반복되어 중단합니다."})
                    break
                seen_calls.add(call_sig)

                update_thinking(f"도구 실행 중: {namespaced_name}")
                result = mcp_manager.route_and_call_tool(namespaced_name, args)
                update_thinking(f"도구 실행 완료: {namespaced_name}")

                # 대화에 툴호출/결과 주입
                messages.append({"role": "assistant", "tool_calls": [tc], "content": ""})
                messages.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps(result, ensure_ascii=False),
                })
                continue

        # 툴콜이 없으면 최종 답변 반환
        update_thinking("최종 답변을 생성하고 있습니다...")
        return choice.message.content or " "

    return "툴 호출이 연속으로 이어져 중단했습니다. 요청을 조금 더 구체화해 주세요."

# =========================
# 사이드바 상태
# =========================
with st.sidebar:
    st.subheader("상태")

    # 동적으로 MCP 연결 상태 표시
    connection_status = mcp_manager.get_connection_status()
    for name, is_connected in connection_status.items():
        st.write(f"🔌 {name} MCP: {'✅' if is_connected else '❌'}")

    st.write(f"🧠 OpenAI: {'✅' if ai else '❌'}")

    # 세션 ID 표시
    session_ids = mcp_manager.get_session_ids()
    for namespace, sid in session_ids.items():
        if sid:
            st.caption(f"{namespace} mcp-session-id: {sid[:8]}…")

    if mcp_manager.norm_tools:
        with st.expander("사용 가능한 MCP 도구 (namespaced)"):
            for t in mcp_manager.norm_tools:
                st.code(t["name"])
    st.divider()
    if st.button("대화 초기화"):
        st.session_state.messages = [{"role": "assistant", "content": "대화를 새로 시작했어요. 무엇을 도와드릴까요?"}]
        st.rerun()

# =========================
# 채팅 UI
# =========================
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

prompt = st.chat_input("Type a message…")
if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)
    with st.chat_message("assistant"):
        # 생각 과정을 보여줄 컨테이너 생성
        thinking_container = st.empty()
        with st.spinner("생각 중..."):
            answer = run_llm_with_tools(prompt, thinking_container)
        # 생각 과정 표시를 지우고 최종 답변 표시
        thinking_container.empty()
        st.markdown(answer)
    st.session_state.messages.append({"role": "assistant", "content": answer})
