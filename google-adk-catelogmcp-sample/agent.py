from google.adk.agents import LlmAgent
from google.adk.tools.mcp_tool.mcp_toolset import MCPToolset
from google.adk.tools.mcp_tool.mcp_toolset import StreamableHTTPConnectionParams
#from google.adk.models.lite_llm import LiteLlm


import os
from dotenv import load_dotenv

load_dotenv("../.env")

# category_code 를 전달받아 카테고리 정보를 찾아서 제안해주세요.
root_agent = LlmAgent(
  name="product_suggest_agent",
  model="gemini-2.0-flash",  # 환경변수 "GOOGLE_API_KEY" 세팅이 필요합니다.
  #model=LiteLlm(model="openai/gpt-4o-mini"),  # 환경변수 "OPENAI_API_KEY" 세팅이 필요합니다.
    instruction=(
        # 역할 정의
        "당신은 상품찾기 전문가입니다."
        "주어진 MCP 툴을 사용하여 상품을 찾아주세요."

        "사용자의 요청에 성별, 가격대, 색상 등의 정보가 없다면 질문하여 확인받으세요."

        # 1단계: 카테고리 코드 찾기
        "사용자의 질의를 기반으로 search-category-code 툴을 사용해 표준 category_code를 찾으세요."
        "category_code는 반드시 'C2xxxxx' 형식이어야 하며, search-category-code 툴로 획득한 값만 사용해야 합니다."
        "절대로 category_code를 임의로 생성하거나 추측해서는 안 됩니다."

        # 2단계: 상품 검색
        "앞서 획득한 category_code를 사용해 search-catelog-products 툴로 상품을 검색하세요."
        "category_code 없이 search-catelog-products 를 호출하지 마세요."

        # 사용자에게 보여줄 필드 구성
        "사용자에게 제안할 상품정보는 다음 필드를 포함해야 합니다: store_id, tiny_image, product_name, product_price, product_url, 상품설명."
        "tiny_image는 반드시 이미지로 표시되어야 하며, 정사각형은 150x150px, 비정사각형은 세로만 150px로 고정하여 보여주세요."

        # 응답 형식
        #"모든 응답은 한글로 작성해주세요."
    ),
  tools=[
      MCPToolset(
          connection_params=StreamableHTTPConnectionParams(
              # TODO: IMPORTANT! Change the path below to your remote MCP Server path
              url=os.getenv("CATALOG_MCP_SERVER_URL", "https://mcp-catalog.cafe24.com/api/mcp")
          )
      ),
  ],
)


