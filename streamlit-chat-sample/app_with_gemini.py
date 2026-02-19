# app_with_gemini.py
# -*- coding: utf-8 -*-
import os
import json
from typing import Any, Dict, List

import streamlit as st
from dotenv import load_dotenv
import google.generativeai as genai

# MCP 관련 기능 import
from mcps import create_mcp_manager_from_env

# =========================
# 환경 변수 로드
# =========================
load_dotenv('./.env')

# Google Gemini
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")

# 툴콜 상한
MAX_TOOL_CALLS = int(os.getenv("MAX_TOOL_CALLS", "3"))

# =========================
# Gemini 클라이언트 설정
# =========================
if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)
    model = genai.GenerativeModel(GEMINI_MODEL)
else:
    model = None

# =========================
# MCP 매니저 초기화
# =========================
mcp_manager = create_mcp_manager_from_env()

# =========================
# Streamlit 설정
# =========================
st.set_page_config(page_title="MCP (HTTP) x Streamlit Chat — Multi MCP Support (Gemini)", page_icon="🧩", layout="centered")
st.title("🧩 MCP (HTTP) x Streamlit Chat — Multi MCP Support (Gemini)")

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
        {"role": "assistant", "content": "안녕하세요! Catalog MCP와 Mall MCP 도구를 함께 활용해 도와드릴게요. (Gemini 모델 사용)"}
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

# LLM 카테고리 선택 이유 저장용 전역 변수
llm_category_reason = ""

# =========================
# 간단한 Gemini 함수 호출 처리
# =========================
def create_simple_gemini_tools():
    """MCP 도구를 간단한 Gemini 함수로 변환합니다."""
    if not mcp_manager.norm_tools:
        return None

    # 간단한 함수 선언 생성
    tools = []
    for tool in mcp_manager.norm_tools:
        try:
            # 기본 함수 정보만 사용
            func_def = {
                "name": tool["name"].replace(":", "_"),
                "description": tool.get("description", ""),
                "parameters": {
                    "type": "object",
                    "properties": {},
                    "required": []
                }
            }

            # 파라미터가 있으면 추가
            if "parameters" in tool and isinstance(tool["parameters"], dict):
                params = tool["parameters"]
                if "properties" in params:
                    func_def["parameters"]["properties"] = params["properties"]
                if "required" in params:
                    func_def["parameters"]["required"] = params["required"]

            tools.append(func_def)
        except Exception as e:
            print(f"도구 변환 실패 {tool.get('name', 'unknown')}: {e}")
            continue

    return tools if tools else None

# =========================
# 핵심 키워드 추출 함수들
# =========================
def extract_product_keyword(text: str) -> str:
    """텍스트에서 상품 관련 핵심 키워드만 추출"""
    text = text.lower()

    # 상품 키워드 우선순위 (구체적인 것부터)
    product_keywords = [
        "선글라스", "썬글라스",
        "티셔츠", "셔츠", "블라우스",
        "바지", "팬츠", "슬랙스", "청바지", "데님",
        "신발", "구두", "운동화", "스니커즈", "부츠",
        "가방", "백팩", "핸드백", "토트백",
        "시계", "워치",
        "모자", "캡", "햇", "비니",
        "목걸이", "귀걸이", "반지", "팔찌", "브로치",
        "원피스", "드레스", "스커트",
        "자켓", "코트", "점퍼", "패딩",
        "양말", "스타킹", "속옷",
        "벨트", "넥타이", "스카프"
    ]

    # 가장 먼저 매칭되는 키워드 반환
    for keyword in product_keywords:
        if keyword in text:
            return keyword

    # 매칭되는 키워드가 없으면 일반적인 카테고리 추출
    category_keywords = ["상의", "하의", "아우터", "액세서리", "신발", "가방"]
    for keyword in category_keywords:
        if keyword in text:
            return keyword

    # 아무것도 없으면 빈 문자열
    return ""

def extract_gender(text: str) -> str:
    """텍스트에서 성별 정보 추출"""
    text = text.lower()

    if any(word in text for word in ["남성", "남자", "남"]):
        return "남성"
    elif any(word in text for word in ["여성", "여자", "여"]):
        return "여성"

    return ""

def select_best_category(categories: list, user_text: str, product_keyword: str) -> dict:
    """LLM을 활용하여 카테고리 목록에서 가장 적합한 카테고리 선택"""
    if not categories:
        return {}

    # 카테고리가 1개면 바로 반환
    if len(categories) == 1:
        return categories[0]

    try:
        # 카테고리 정보를 텍스트로 정리
        category_options = []
        for i, cat in enumerate(categories, 1):
            large = cat.get("large_category", "")
            middle = cat.get("middle_category", "")
            small = cat.get("small_category", "")
            code = cat.get("category_code", "")
            distance = cat.get("distance", 0)

            category_text = f"{i}. {large}"
            if middle:
                category_text += f" > {middle}"
            if small:
                category_text += f" > {small}"
            category_text += f" (코드: {code}, 유사도: {distance:.3f})"

            category_options.append(category_text)

        # LLM에게 카테고리 선택 요청
        prompt = f"""사용자 요청: "{user_text}"
추출된 상품 키워드: "{product_keyword}"

다음 카테고리 중에서 사용자 요청에 가장 적합한 카테고리를 선택해주세요:

{chr(10).join(category_options)}

선택 기준:
1. 사용자가 찾는 상품과 가장 관련성이 높은 카테고리
2. 성별, 연령대 등 사용자 특성에 맞는 카테고리
3. 더 구체적이고 정확한 카테고리 우선

답변 형식:
선택: [숫자]
이유: [선택 이유를 한 줄로 설명]

예시:
선택: 2
이유: 성인 남성용 선글라스이므로 패션잡화 카테고리가 유아동 카테고리보다 적합함"""

        if model:
            response = model.generate_content(prompt)
            response_text = response.text.strip() if response.text else ""

            # 선택과 이유 파싱
            import re
            selected_index = None
            reason = ""

            # "선택: 숫자" 패턴 찾기
            choice_match = re.search(r'선택:\s*(\d+)', response_text)
            if choice_match:
                selected_index = int(choice_match.group(1)) - 1  # 1-based to 0-based
            else:
                # 폴백: 첫 번째 숫자 찾기
                numbers = re.findall(r'\d+', response_text)
                if numbers:
                    selected_index = int(numbers[0]) - 1

            # "이유:" 부분 찾기
            reason_match = re.search(r'이유:\s*(.+)', response_text)
            if reason_match:
                reason = reason_match.group(1).strip()

            if selected_index is not None and 0 <= selected_index < len(categories):
                # 전역 변수로 이유 저장 (디버깅용)
                global llm_category_reason
                llm_category_reason = reason
                return categories[selected_index]

        # LLM 호출 실패시 폴백: 첫 번째 카테고리 반환
        return categories[0]

    except Exception as e:
        # 오류 발생시 폴백: 첫 번째 카테고리 반환
        print(f"카테고리 선택 중 오류: {e}")
        return categories[0]

# =========================
# Gemini 호출 + 툴콜 체인
# =========================
def run_llm_with_tools(user_text: str) -> str:
    if not model:
        return "Gemini API 키가 설정되어 있지 않습니다 (.env의 GEMINI_API_KEY)."

    # 도구가 있는지 확인
    available_tools = create_simple_gemini_tools()

    # 시스템 프롬프트 생성
    system_prompt = (
        "You are a helpful assistant. "
        "You can call available MCP tools when helpful. "
        "Use tools minimally, validate parameters, and return concise answers in Korean."
    )

    # 도구 정보를 프롬프트에 추가
    if available_tools:
        tool_descriptions = []
        for tool in available_tools:
            tool_descriptions.append(f"- {tool['name']}: {tool['description']}")
        system_prompt += f"\n\nAvailable tools:\n" + "\n".join(tool_descriptions)

    # 이전 메시지들을 포함한 전체 컨텍스트 생성
    messages = [system_prompt]
    for msg in st.session_state.messages:
        if msg["role"] == "user":
            messages.append(f"User: {msg['content']}")
        elif msg["role"] == "assistant":
            messages.append(f"Assistant: {msg['content']}")
    messages.append(f"User: {user_text}")

    full_prompt = "\n\n".join(messages) + "\n\nAssistant:"

    # 도구 없이 일반 대화로 처리
    if not available_tools:
        try:
            response = model.generate_content(full_prompt)
            return response.text if response.text else "응답을 생성할 수 없습니다."
        except Exception as e:
            return f"Gemini API 호출 중 오류가 발생했습니다: {str(e)}"

    # 사용자 입력에 따라 직접 도구 호출
    seen_calls = set()

    # 먼저 적절한 도구 호출 시도
    tool_result = None
    debug_messages = []

    if any(keyword in user_text for keyword in ["상품", "검색", "추천", "찾", "선글라스", "옷", "의류", "신발"]):
        debug_messages.append(f"🔍 키워드 감지: 상품 검색 모드 활성화")

        try:
            # 카테고리 코드 먼저 검색
            category_search_tool = None
            product_search_tool = None

            for tool in available_tools:
                original_name = tool["name"].replace("_", ":", 1)
                if "search-category-code" in original_name:
                    category_search_tool = original_name
                    debug_messages.append(f"✅ 카테고리 검색 도구 발견: {original_name}")
                elif "search-catelog-products" in original_name:
                    product_search_tool = original_name
                    debug_messages.append(f"✅ 상품 검색 도구 발견: {original_name}")

            # 1단계: search-category-code로 카테고리 코드 검색
            if category_search_tool:
                debug_messages.append(f"📋 1단계: 카테고리 코드 검색 시작")

                # 핵심 키워드만 추출 (상품 + 성별)
                core_product = extract_product_keyword(user_text)
                gender = extract_gender(user_text)

                search_keyword = core_product
                if gender:
                    search_keyword += f" {gender}"

                debug_messages.append(f"🎯 핵심 키워드: '{search_keyword}' (상품: {core_product}, 성별: {gender or '없음'})")

                args = {"search_keyword": search_keyword}
                call_sig = (category_search_tool, json.dumps(args, sort_keys=True))

                if call_sig not in seen_calls:
                    seen_calls.add(call_sig)
                    debug_messages.append(f"🔍 카테고리 검색 키워드: '{search_keyword}'")

                    category_result = mcp_manager.route_and_call_tool(category_search_tool, args)
                    debug_messages.append(f"✅ 카테고리 검색 API 호출 완료")

                    # 카테고리 결과 상세 분석
                    category_code = None
                    category_name = None

                    if isinstance(category_result, dict):
                        categories = None

                        # 1. 직접 categories 키가 있는 경우
                        if "categories" in category_result and category_result["categories"]:
                            categories = category_result["categories"]

                        # 2. content 배열 안에 text로 JSON이 들어있는 경우
                        elif "content" in category_result and category_result["content"]:
                            try:
                                content = category_result["content"]
                                if isinstance(content, list) and len(content) > 0:
                                    text_content = content[0].get("text", "")
                                    if text_content:
                                        # JSON 문자열을 파싱
                                        categories = json.loads(text_content)
                                        debug_messages.append(f"📋 content에서 JSON 파싱 성공")
                            except (json.JSONDecodeError, KeyError, IndexError) as e:
                                debug_messages.append(f"⚠️ JSON 파싱 실패: {e}")

                        if categories and isinstance(categories, list) and len(categories) > 0:
                            debug_messages.append(f"📂 발견된 카테고리 수: {len(categories)}")

                            # 가장 적합한 카테고리 선택 (LLM 활용)
                            debug_messages.append(f"🤖 LLM을 활용한 카테고리 선택 중...")
                            selected_category = select_best_category(categories, user_text, core_product)
                            category_code = selected_category.get("category_code")

                            # 카테고리 이름 구성 (small_category 우선, 없으면 middle_category)
                            category_name = (selected_category.get("small_category") or
                                           selected_category.get("middle_category") or
                                           selected_category.get("large_category") or "알 수 없음")

                            debug_messages.append(f"🎯 선택된 카테고리: {category_name} (코드: {category_code})")

                            # LLM 선택 이유 표시
                            global llm_category_reason
                            if llm_category_reason:
                                debug_messages.append(f"💭 선택 이유: {llm_category_reason}")
                                llm_category_reason = ""  # 초기화

                            # 다른 후보들도 표시
                            if len(categories) > 1:
                                other_categories = []
                                for cat in categories[:3]:  # 최대 3개 표시
                                    if cat != selected_category:
                                        cat_name = (cat.get("small_category") or
                                                  cat.get("middle_category") or
                                                  cat.get("large_category") or "?")
                                        cat_code = cat.get("category_code", "?")
                                        other_categories.append(f"{cat_name} ({cat_code})")
                                if other_categories:
                                    debug_messages.append(f"📋 다른 후보: {', '.join(other_categories)}")
                        else:
                            debug_messages.append(f"❌ 카테고리 검색 결과 없음: {category_result}")
                    else:
                        debug_messages.append(f"⚠️ 예상과 다른 카테고리 응답 형식: {type(category_result)}")

                    # 2단계: search-catelog-products로 상품 검색
                    if category_code and product_search_tool:
                        debug_messages.append(f"🛍️ 2단계: 상품 검색 시작 (카테고리: {category_code})")

                        product_args = {"category_code": category_code}

                        # 상품명 키워드 추출 및 설정
                        product_keywords = []

                        # 구체적인 상품 키워드 매핑
                        keyword_mapping = {
                            "선글라스": ["선글라스", "썬글라스"],
                            "셔츠": ["셔츠", "티셔츠", "상의", "블라우스"],
                            "바지": ["바지", "팬츠", "하의", "슬랙스", "청바지", "데님"],
                            "신발": ["신발", "구두", "운동화", "스니커즈", "부츠"],
                            "가방": ["가방", "백팩", "핸드백", "토트백"],
                            "시계": ["시계", "워치"],
                            "모자": ["모자", "캡", "햇", "비니"],
                            "액세서리": ["목걸이", "귀걸이", "반지", "팔찌", "브로치"]
                        }

                        # 키워드 매칭
                        for product_type, keywords in keyword_mapping.items():
                            if any(keyword in user_text for keyword in keywords):
                                product_args["product_name"] = product_type
                                product_keywords.append(product_type)
                                break

                        if product_keywords:
                            debug_messages.append(f"🔍 상품 키워드: {', '.join(product_keywords)}")
                        else:
                            debug_messages.append(f"🔍 상품 키워드: 전체 검색")

                        debug_messages.append(f"📋 상품 검색 파라미터: {product_args}")

                        product_call_sig = (product_search_tool, json.dumps(product_args, sort_keys=True))
                        if product_call_sig not in seen_calls:
                            seen_calls.add(product_call_sig)

                            tool_result = mcp_manager.route_and_call_tool(product_search_tool, product_args)
                            debug_messages.append(f"✅ 상품 검색 API 호출 완료")

                            # 상품 검색 결과 파싱
                            products = None
                            if isinstance(tool_result, dict):
                                # 1. 직접 products 키가 있는 경우
                                if "products" in tool_result and tool_result["products"]:
                                    products = tool_result["products"]

                                # 2. content 배열 안에 text로 JSON이 들어있는 경우
                                elif "content" in tool_result and tool_result["content"]:
                                    try:
                                        content = tool_result["content"]
                                        if isinstance(content, list) and len(content) > 0:
                                            text_content = content[0].get("text", "")
                                            if text_content:
                                                # JSON 문자열을 파싱
                                                products = json.loads(text_content)
                                                debug_messages.append(f"📋 상품 content에서 JSON 파싱 성공")
                                    except (json.JSONDecodeError, KeyError, IndexError) as e:
                                        debug_messages.append(f"⚠️ 상품 JSON 파싱 실패: {e}")

                                # 3. result 안에 content가 있는 경우 (jsonrpc 형식)
                                elif "result" in tool_result and "content" in tool_result["result"]:
                                    try:
                                        result_content = tool_result["result"]["content"]
                                        if isinstance(result_content, list) and len(result_content) > 0:
                                            text_content = result_content[0].get("text", "")
                                            if text_content:
                                                products = json.loads(text_content)
                                                debug_messages.append(f"📋 result.content에서 JSON 파싱 성공")
                                    except (json.JSONDecodeError, KeyError, IndexError) as e:
                                        debug_messages.append(f"⚠️ result JSON 파싱 실패: {e}")

                            if products and isinstance(products, list):
                                product_count = len(products)
                                debug_messages.append(f"📦 검색된 상품 수: {product_count}개")

                                # tool_result를 표준 형식으로 변환
                                tool_result = {"products": products}
                            else:
                                debug_messages.append(f"⚠️ 상품 검색 결과를 파싱할 수 없습니다: {str(tool_result)[:200]}...")
                    else:
                        if not category_code:
                            debug_messages.append(f"❌ 카테고리 코드를 찾을 수 없어 상품 검색을 건너뜁니다")
                        if not product_search_tool:
                            debug_messages.append(f"❌ 상품 검색 도구를 찾을 수 없습니다")

        except Exception as e:
            return f"도구 호출 중 오류: {str(e)}"

    # 도구 결과가 있으면 이를 포함하여 응답 생성
    if tool_result or debug_messages:
        # 디버깅 정보 표시
        debug_info = "## 🔧 도구 호출 과정\n\n"
        for msg in debug_messages:
            debug_info += f"{msg}\n"
        debug_info += "\n---\n\n"

        if tool_result:
            # 결과 요약 생성
            if isinstance(tool_result, dict):
                if "products" in tool_result and tool_result["products"]:
                    products = tool_result["products"][:5]  # 최대 5개만 표시
                    debug_info += f"## 📦 검색 결과 ({len(tool_result['products'])}개 중 {len(products)}개 표시)\n\n"

                    for i, product in enumerate(products, 1):
                        name = product.get("product_name", "상품명 없음")
                        price = product.get("price", "가격 정보 없음")
                        shop = product.get("shop_name", "쇼핑몰 정보 없음")
                        url = product.get("product_url", "")

                        # 할인 정보
                        pc_discount_price = product.get("pc_discount_price")
                        is_pc_discount = product.get("is_pc_discount", False)
                        pc_discount_rate = product.get("pc_discount_rate", 0)

                        # 이미지
                        tiny_image = product.get("tiny_image", "")

                        # 색상 정보
                        colors = []
                        tags = product.get("product_standard_tags", [])
                        for tag in tags:
                            if tag.get("standard_tags_key") == "색상":
                                colors.append(tag.get("standard_tags_values"))

                        # 간단한 텍스트 형태로 상품 정보 표시
                        debug_info += f"### {i}. {name}\n\n"

                        # 이미지 표시 (마크다운 형태)
                        if tiny_image:
                            debug_info += f"![상품이미지]({tiny_image})\n\n"

                        # 가격 정보 (할인 포함)
                        if is_pc_discount and pc_discount_price and pc_discount_price != price:
                            debug_info += f"💰 **가격**: ~~{price}원~~ → **{pc_discount_price}원** ({pc_discount_rate}% 할인)\n\n"
                        else:
                            debug_info += f"💰 **가격**: **{price}원**\n\n"

                        debug_info += f"🏪 **쇼핑몰**: {shop}\n\n"

                        # 색상 정보
                        if colors:
                            color_str = ", ".join(colors[:3])  # 최대 3개 색상만 표시
                            if len(colors) > 3:
                                color_str += f" 외 {len(colors)-3}개"
                            debug_info += f"🎨 **색상**: {color_str}\n\n"

                        # 링크
                        if url:
                            debug_info += f"🔗 **상품 링크**: {url}\n\n"

                        debug_info += "---\n\n"
                elif "error" in tool_result:
                    debug_info += f"❌ **오류**: {tool_result['error']}\n"
                else:
                    debug_info += "❌ 검색 결과가 없습니다.\n"
            else:
                debug_info += f"⚠️ 예상과 다른 결과 형식:\n```\n{str(tool_result)[:500]}...\n```\n"
        else:
            debug_info += "❌ 도구 호출은 완료되었지만 결과가 없습니다.\n"

        return debug_info

    # 도구 호출이 없는 경우 일반 응답
    try:
        response = model.generate_content(full_prompt)
        return response.text if response.text else "응답을 생성할 수 없습니다."
    except Exception as e:
        return f"Gemini API 호출 중 오류가 발생했습니다: {str(e)}"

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

    st.write(f"🧠 Gemini: {'✅' if model else '❌'}")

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
        st.session_state.messages = [{"role": "assistant", "content": "대화를 새로 시작했어요. 무엇을 도와드릴까요? (Gemini 모델 사용)"}]
        st.rerun()

# =========================
# 채팅 UI
# =========================
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

prompt = st.chat_input("메시지를 입력하세요…")
if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)
    with st.chat_message("assistant"):
        with st.spinner("생각 중…"):
            answer = run_llm_with_tools(prompt)
            st.markdown(answer)
    st.session_state.messages.append({"role": "assistant", "content": answer})
