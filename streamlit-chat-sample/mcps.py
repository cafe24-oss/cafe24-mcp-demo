# mcps.py
# -*- coding: utf-8 -*-
"""
MCP (Model Context Protocol) 관련 기능들을 모듈화한 파일
새로운 MCP 서버를 추가할 때 이 파일만 수정하면 됩니다.
"""

import os
import re
import json
import uuid
import hashlib
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import streamlit as st


@dataclass
class MCPConfig:
    """MCP 서버 설정 정보"""
    name: str  # 표시용 이름
    namespace: str  # 네임스페이스 (툴명 앞에 붙는 prefix)
    rpc_url: str  # JSON-RPC 엔드포인트 URL
    auth_header: Optional[str] = None  # Authorization 헤더


class JsonRpcError(RuntimeError):
    """JSON-RPC 에러 클래스"""
    def __init__(self, code: int, message: str, data: Any = None):
        super().__init__(f"JSON-RPC error {code}: {message}")
        self.code = code
        self.data = data


class HttpMCP:
    """JSON-RPC over HTTP client for MCP (`initialize`, `tools/list`, `tools/call`).
    - `initialize` 응답 헤더의 `mcp-session-id`를 저장하고 이후 모든 요청 헤더에 포함.
    """

    def __init__(self, rpc_url: str, auth_header: Optional[str] = None):
        self.rpc_url = rpc_url
        self.session = requests.Session()
        retries = Retry(
            total=3,
            backoff_factor=0.3,
            status_forcelist=(408, 429, 500, 502, 503, 504),
            allowed_methods=frozenset(["POST"]),
        )
        self.session.mount("http://", HTTPAdapter(max_retries=retries))
        self.session.mount("https://", HTTPAdapter(max_retries=retries))
        self.headers: Dict[str, str] = {"Content-Type": "application/json"}
        if auth_header:
            self.headers["Authorization"] = auth_header
        self._mcp_session_id: Optional[str] = None

    def _post(self, payload: Dict[str, Any]) -> requests.Response:
        if self._mcp_session_id:
            self.headers["mcp-session-id"] = self._mcp_session_id

        self.headers["User-Agent"] = "streamlit-chat-sample"

        debug_mcp = os.getenv("DEBUG_MCP", "0") == "1"
        if debug_mcp:
            st.sidebar.caption(f"[DEBUG req] {self.rpc_url}")
            st.sidebar.code(json.dumps(payload, ensure_ascii=False))

        resp = self.session.post(self.rpc_url, headers=self.headers, json=payload, timeout=20)

        if debug_mcp:
            st.sidebar.caption(f"[DEBUG resp] {resp.status_code}")
            try:
                st.sidebar.code(resp.text[:1000])
            except Exception:
                pass

        if resp.status_code >= 400:
            msg = f"HTTP {resp.status_code} {resp.reason} | URL={self.rpc_url} | BODY={resp.text[:1000]}"
            raise requests.HTTPError(msg, response=resp)
        return resp

    def _rpc(self, method: str, params: Optional[Dict[str, Any]] = None) -> Any:
        payload = {"jsonrpc": "2.0", "id": str(uuid.uuid4()), "method": method}
        if params is not None:
            payload["params"] = params
        resp = self._post(payload)
        body = resp.json()
        if "error" in body and body["error"] is not None:
            err = body["error"]
            raise JsonRpcError(err.get("code", -32000), err.get("message", "Unknown error"), err.get("data"))
        return body.get("result")

    def initialize(self) -> Optional[Dict[str, Any]]:
        """서버에 따라 initialize가 필요. 응답 헤더의 mcp-session-id를 저장."""
        payload = {
            "jsonrpc": "2.0",
            "id": str(uuid.uuid4()),
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {
                    "name": "curl-test",
                    "version": "1.0.0"
                }
            },
        }
        try:
            resp = self._post(payload)
            # 헤더에서 mcp-session-id 확보 (대/소문자 무관)
            sid = resp.headers.get("mcp-session-id") or resp.headers.get("MCP-Session-Id")
            if sid:
                self._mcp_session_id = sid
                # 이후 호출에 자동 포함되도록 헤더에 주입
                self.headers["mcp-session-id"] = sid
            body = resp.json()
            if "error" in body and body["error"] is not None:
                err = body["error"]
                raise JsonRpcError(err.get("code", -32000), err.get("message", "Unknown error"), err.get("data"))
            return body.get("result")
        except JsonRpcError:
            raise
        except Exception:
            # initialize가 불필요한 서버일 수도 있음 → 조용히 무시
            return None

    def list_tools(self) -> List[Dict[str, Any]]:
        result = self._rpc("tools/list", {})
        tools = result.get("tools", result)
        if not isinstance(tools, list):
            raise RuntimeError("Unexpected result shape for tools/list")
        return tools

    def call_tool(self, name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        result = self._rpc("tools/call", {"name": name, "arguments": arguments or {}})
        return result.get("data", result)


class MCPManager:
    """여러 MCP 서버를 관리하는 클래스"""

    def __init__(self):
        self.configs: List[MCPConfig] = []
        self.clients: Dict[str, Optional[HttpMCP]] = {}
        self.norm_tools: List[Dict[str, Any]] = []
        self.openai_tools: List[Dict[str, Any]] = []
        self.tool_name_index: Dict[str, Dict[str, Any]] = {}

    def add_mcp_config(self, config: MCPConfig):
        """새로운 MCP 설정을 추가합니다."""
        self.configs.append(config)

    def get_mcp_configs_from_env(self) -> List[MCPConfig]:
        """환경변수에서 MCP 설정들을 읽어옵니다."""
        configs = []

        # Catalog MCP (기본/현재 존재)
        dc_url = os.getenv("DC_MCP_HTTP_RPC_URL", "https://mcp-catalog.cafe24.com/api/mcp").rstrip("/")
        dc_auth = os.getenv("DC_MCP_HTTP_AUTH", "")
        dc_namespace = os.getenv("DC_NAMESPACE", "dcollection")
        if dc_url:
            configs.append(MCPConfig(
                name="Dcollection",
                namespace=dc_namespace,
                rpc_url=dc_url,
                auth_header=dc_auth or None
            ))

        # MCP 서버는 여기에서 추가를 해주시면 됩니다.

        return configs

    def initialize_clients(self):
        """설정된 MCP들에 대해 클라이언트를 초기화합니다."""
        self.clients.clear()

        for config in self.configs:
            try:
                client = HttpMCP(config.rpc_url, config.auth_header)
                client.initialize()  # 세션 ID 확보
                _ = client.list_tools()  # 연결/권한 점검
                self.clients[config.namespace] = client
            except Exception as e:
                st.sidebar.error(f"{config.name} MCP 연결 실패: {e}")
                self.clients[config.namespace] = None

    def get_client(self, namespace: str) -> Optional[HttpMCP]:
        """네임스페이스로 클라이언트를 가져옵니다."""
        return self.clients.get(namespace)

    def _normalize_tools_with_namespace(self, raw_tools: List[Dict[str, Any]], namespace: str) -> List[Dict[str, Any]]:
        """툴 목록에 네임스페이스를 부여하여 정규화합니다."""
        out: List[Dict[str, Any]] = []
        for t in raw_tools:
            out.append({
                "name": f"{namespace}:{t.get('name')}",  # 원래 툴명에 네임스페이스 부여
                "description": f"[{namespace}] " + t.get("description", "MCP tool"),
                "parameters": t.get("inputSchema", {"type": "object", "properties": {}}),
                "ns": namespace,
                "orig_name": t.get("name"),
            })
        return out

    def load_all_tools(self):
        """모든 연결된 MCP에서 툴 목록을 가져와 정규화합니다."""
        self.norm_tools.clear()

        for config in self.configs:
            client = self.clients.get(config.namespace)
            if client:
                try:
                    tools = client.list_tools()
                    normalized = self._normalize_tools_with_namespace(tools, config.namespace)
                    self.norm_tools.extend(normalized)
                except Exception as e:
                    st.sidebar.error(f"[{config.namespace}] MCP 툴 목록 조회 실패: {e}")

        # OpenAI 호환 툴 목록 생성
        self.openai_tools, self.tool_name_index = self._build_openai_tools_and_index(self.norm_tools)

    def _sanitize_tool_name(self, namespaced: str) -> str:
        """
        OpenAI 함수명 정규식 ^[a-zA-Z0-9_-]+$ 준수를 위해 unsafe 문자 -> '_' 치환.
        너무 길면 해시 접미사 부여.
        """
        safe = re.sub(r'[^a-zA-Z0-9_-]', '_', namespaced)
        if len(safe) > 64:
            h = hashlib.sha1(namespaced.encode('utf-8')).hexdigest()[:8]
            safe = safe[:55] + '_' + h
        return safe

    def _build_openai_tools_and_index(self, norm: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, Dict[str, Any]]]:
        """
        정규화된 툴 목록을 OpenAI 호환 형태로 변환하고 이름 매핑 인덱스를 생성합니다.
        """
        tools: List[Dict[str, Any]] = []
        name_index: Dict[str, Dict[str, Any]] = {}
        used: set[str] = set()

        for t in norm:
            namespaced = t["name"]  # 예: "mall:order.get_status"
            safe = self._sanitize_tool_name(namespaced)
            if safe in used:
                h = hashlib.sha1(namespaced.encode('utf-8')).hexdigest()[:6]
                safe = f"{safe}_{h}"
            used.add(safe)

            name_index[safe] = {"namespaced": namespaced, "ns": t.get("ns"), "orig": t.get("orig_name")}

            tools.append({
                "type": "function",
                "function": {
                    "name": safe,                        # ★ OpenAI에 노출될 안전 이름
                    "description": t["description"],
                    "parameters": t["parameters"],
                    "strict": False,                     # 스키마 불완전성 대비
                },
            })

        return tools, name_index

    def route_and_call_tool(self, namespaced_name: str, args: Dict[str, Any]) -> Dict[str, Any] | str:
        """네임스페이스를 기반으로 적절한 MCP 클라이언트에 툴 호출을 라우팅합니다."""
        # "namespace:tool" 분리
        if ":" in namespaced_name:
            ns, orig = namespaced_name.split(":", 1)
        else:
            # 하위호환: 네임스페이스가 없으면 첫 번째 설정의 네임스페이스로 간주
            ns = self.configs[0].namespace if self.configs else "default"
            orig = namespaced_name

        client = self.get_client(ns)
        if not client:
            return f"[MCP 미연결] '{ns}' 네임스페이스의 MCP 클라이언트가 없습니다."

        try:
            return client.call_tool(orig, args)
        except JsonRpcError as jre:
            detail = f"{jre}"
            if jre.data:
                try:
                    detail += f" | data={json.dumps(jre.data, ensure_ascii=False)[:300]}"
                except Exception:
                    pass
            return f"[MCP 오류/{ns}] {detail}"
        except Exception as e:
            return f"[MCP 호출 실패/{ns}] {e}"

    def get_connection_status(self) -> Dict[str, bool]:
        """각 MCP의 연결 상태를 반환합니다."""
        status = {}
        for config in self.configs:
            status[config.name] = self.clients.get(config.namespace) is not None
        return status

    def get_session_ids(self) -> Dict[str, Optional[str]]:
        """각 MCP의 세션 ID를 반환합니다."""
        session_ids = {}
        for config in self.configs:
            client = self.clients.get(config.namespace)
            if client:
                session_ids[config.namespace] = getattr(client, "_mcp_session_id", None)
        return session_ids


def create_mcp_manager_from_env() -> MCPManager:
    """환경변수 기반으로 MCP 매니저를 생성합니다."""
    manager = MCPManager()
    configs = manager.get_mcp_configs_from_env()

    for config in configs:
        manager.add_mcp_config(config)

    return manager
