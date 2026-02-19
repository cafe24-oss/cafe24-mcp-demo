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
        "해당 상품을 주문할 것인지 여부 확인 후 주문을 한다면 checkout-url 툴을 사용하여 체크아웃 URL을 생성해주세요."
        # 응답 형식
        "모든 응답은 한글로 작성해주세요."
    ),
  tools=[
      MCPToolset(
          connection_params=StreamableHTTPConnectionParams(
              # TODO: IMPORTANT! Change the path below to your remote MCP Server path
              url=os.getenv("MALL_MCP_SERVER_URL", "https://{MALL_ID}.cafe24.com/api/mcp")
          )      
      ),
  ],
)

 
