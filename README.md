# MCP (Model Context Protocol) Demo

This is a demo project to share use cases for leveraging the MCP provided by Cafe24 shopping malls.
As of September 2025, we offer Mall MCP and Catalog MCP. Below is a list of the tools each MCP can perform.

| MCP Type | Description | URL | Tool Name | Function Description |
| :--- | :--- | :--- | :--- | :--- |
| **Mall MCP** | MCP provided by each shopping mall | `https://{mall_id}.cafe24api.com/api/mcp` | `search-products` | Product search tool. Allows for precise searches by including context such as season, style, place, and purpose in addition to the product name. |
| | | | `search-product-detail` | Retrieves detailed information for a specific product number. |
| | | | `create-checkout-url` | Generates a checkout URL for a specified product. |
| **Catalog MCP** | Provides information on products registered in Catalog. | `https://mcp-catalog.cafe24.com/api/mcp` | `search-category-code` | A tool to search for category codes. |
| | | | `search-products` | Uses an LLM to generate optimal search parameters for product searches. |

The MCPs above can be utilized in an LLM Agent as shown in the examples below.

[Table of Contents]

1)  Connecting MCP with Claude Desktop
2)  Connecting MCP with Cursor IDE
3)  Connecting MCP with Google ADK (Agent Development Kit)
4)  MCP Tools Chat Interface using Streamlit

## 1\) Connecting MCP with Claude Desktop

### Configuration

You can configure mcpServers in the "Settings \> Developer \> Edit Configuration" menu.
Clicking this item will open the `claude_desktop_config.json` file, where you can add the MCP configuration as follows.
(You must restart Claude Desktop after saving the settings for them to take effect.)

```json
{
  "mcpServers": {
    "cafe24-mall-mcp": {
      "command": "npx",
      "args": [
        "mcp-remote",
        "https://{mall_id}.cafe24api.com/api/mcp"
      ]
    },
    "cafe24-catelog": {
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

### Usage Example

```
User: "I'm looking for a black dress suitable for a woman in her 30s. Find one for around 100,000 KRW and show me the product link."
```
![Claude 샘플 1](resources/claude_sample_en.png)

## 2\) Connecting MCP with Cursor IDE (Integrated Development Environment)

Below is an example of using MCP with the Cursor development tool.

### Configuration

You can configure mcpServers in the "Preferences \> Cursor Settings \> Tools & Integrations" menu.
This setting is managed through the `~/.cursor/mcp.json` file. Add the MCP items as shown below.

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

### Usage Example

```
User: "I'm looking for a black dress suitable for a woman in her 30s. Find one for around 100,000 KRW and show me the product link."
```
![Cursor 샘플 1](resources/cursor_sample_en.png)

## 3\) Connecting MCP with Google ADK (Agent Development Kit)

Below is an example of applying an MCPToolSet to an LLMAgent using Google ADK.

### Quick Start

```bash
# 1. Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate  # macOS/Linux

# 2. Install dependencies
pip install -r requirements.txt

# 3. Set environment variables (create a .env file and enter the API key)
cp .env.example .env  # or create the .env file manually
# Set GOOGLE_API_KEY in the .env file
```

### Project Structure

```
mcp-demo/
├── .env                          # Environment variable settings file (needs to be created)
└── google-adk-catelogmcp-sample/ # Agent sample for catalog mcp
    ├── __init__.py               # Python package initialization
    └── agent.py                  # Main agent code
    └── requirements.txt          # List of Python dependencies
└── google-adk-mallmcp-sample/    # Agent sample for mall mcp
    ├── __init__.py               # Python package initialization
    └── agent.py                  # Main agent code
```

### Project Setup Process

#### 1\. Environment Setup

##### Create and Activate Python Virtual Environment

```bash
python -m venv .venv
source .venv/bin/activate  # macOS/Linux
# or
.venv\Scripts\activate     # Windows
```

##### Install Dependencies

```bash
pip install -r google-adk-catelogmcp-sample/requirements.txt
```

#### 2\. Set Environment Variables

Create a `.env` file in the project root and add the following content:

```env
# Google API Key (required for using Gemini models)
GOOGLE_API_KEY=your_google_api_key_here

# OpenAI API Key (optional, needed for GPT models)
OPENAI_API_KEY=your_openai_api_key_here

# MCP Server URL (default value recommended)
CATALOG_MCP_SERVER_URL=https://mcp-catalog.cafe24.com/api/mcp
```

#### 3\. How to Issue API Keys

##### Google API Key (Required)

1.  Go to [Google AI Studio](https://aistudio.google.com/)
2.  Click "Get API Key"
3.  Create a new project or select an existing one
4.  After generating the API key, add it to the `.env` file

##### OpenAI API Key (Optional)

1.  Go to [OpenAI Platform](https://platform.openai.com/)
2.  Create a new key in the API Keys section
3.  Add the generated key to the `.env` file

### How to Run ADK

#### 1\. Run ADK Web

Use the provided execution script:

```bash
# Make sure the virtual environment is activated
source .venv/bin/activate

# Run google adk web from the project root
adk web --port 8080
```

#### Usage Example

```
User: "Recommend some black sandals for a woman in her 20s, under 100,000 KRW."
```
![MCP 샘플 1](resources/mcp_sample_1_en.png)

## 4\) MCP Tools Chat Interface using Streamlit

Below is an example implementation of an MCP tools chat interface using Streamlit. It supports both OpenAI and Google Gemini models.

### Project Structure

```
mcp-demo/
├── .env                     # Environment variable settings file (needs to be created)
└── streamlit-chat-sample/
    ├── .venv                # Virtual environment
    ├── .env                 # Environment variable settings
    ├── app.py               # Version using OpenAI model
    ├── app_with_gemini.py   # Version using Google Gemini model
    ├── mcps.py              # Code related to mcp configuration
    └── requirements.txt     # List of Python dependencies
```

### Quick Start

```bash
# 1. Create and activate a virtual environment
cd streamlit-chat-sample/
python -m venv .venv
source .venv/bin/activate  # macOS/Linux

# 2. Install dependencies
pip install -r requirements.txt

# 3. Set environment variables (create .env file)
# When using the OpenAI version:
OPENAI_API_KEY=your_openai_api_key_here
OPENAI_MODEL=gpt-4o-mini

# When using the Gemini version:
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-1.5-flash

# MCP Configuration
CATALOG_MCP_RPC_URL=https://mcp-catalog.cafe24.com/api/mcp
MALL_MCP_RPC_URL=https://{mall_id}.cafe24api.com/api/mcp

# 4. Run the Streamlit app
# OpenAI version:
python -m streamlit run app.py

# Or Gemini version:
python -m streamlit run app_with_gemini.py
```

#### Usage Example

```
User: "Recommend a black short-sleeved t-shirt for a man in his 30s to wear at the office, under 100,000 KRW."
```
![Streamlit 샘플 1](resources/streamlit_sample_en.png)


# License

This project was created for demonstration purposes.

# Contributing

Please submit bug reports or feature suggestions through issues.
