import os
import re
import json
import time
import requests
import threading
import subprocess
from urllib.parse import urlparse
from typing import Any, Dict, List, Optional, cast
from openwiki_py.auth.tokens import get_oauth_access_token, get_oauth_provider_id_for_access_token_env_key

OPENWIKI_VERSION = "1.0.0"

class StdioJsonRpcClient:
    def __init__(self, command: str, args: List[str], env: Dict[str, str]) -> None:
        full_env = os.environ.copy()
        full_env.update(env)
        
        self.process = subprocess.Popen(
            [command] + args,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env=full_env,
            text=True,
            bufsize=1
        )
        self.next_id = 1
        self.responses: Dict[int, Any] = {}
        self.cond = threading.Condition()
        self.thread = threading.Thread(target=self._read_loop, daemon=True)
        self.thread.start()

    def _read_loop(self) -> None:
        while True:
            if self.process.stdout is None:
                break
            line = self.process.stdout.readline()
            if not line:
                break
            try:
                msg = json.loads(line.strip())
                if isinstance(msg, dict) and "id" in msg:
                    with self.cond:
                        self.responses[msg["id"]] = msg
                        self.cond.notify_all()
            except Exception:
                pass

    def request(self, method: str, params: Dict[str, Any], timeout: float = 60.0) -> Any:
        req_id = self.next_id
        self.next_id += 1
        payload = {
            "jsonrpc": "2.0",
            "id": req_id,
            "method": method,
            "params": params
        }
        if self.process.stdin is None:
            raise RuntimeError("Subprocess stdin is closed.")
        self.process.stdin.write(json.dumps(payload) + "\n")
        self.process.stdin.flush()
        
        limit_time = time.time() + timeout
        with self.cond:
            while req_id not in self.responses:
                remaining = limit_time - time.time()
                if remaining <= 0:
                    raise TimeoutError(f"MCP request {method} timed out.")
                self.cond.wait(remaining)
            res = self.responses.pop(req_id)
            if "error" in res:
                err = res["error"]
                msg = err.get("message", "MCP request failed.")
                raise RuntimeError(msg)
            return res.get("result")

    def notify(self, method: str) -> None:
        payload = {
            "jsonrpc": "2.0",
            "method": method
        }
        if self.process.stdin is None:
            return
        self.process.stdin.write(json.dumps(payload) + "\n")
        self.process.stdin.flush()

    def initialize(self) -> None:
        self.request("initialize", {
            "capabilities": {},
            "clientInfo": {
                "name": "openwiki",
                "version": OPENWIKI_VERSION
            },
            "protocolVersion": "2025-06-18"
        })
        self.notify("notifications/initialized")

    def close(self) -> None:
        try:
            if self.process.stdin:
                self.process.stdin.close()
        except Exception:
            pass
        try:
            self.process.terminate()
            self.process.wait(timeout=1.0)
        except Exception:
            try:
                self.process.kill()
            except Exception:
                pass

class HttpJsonRpcClient:
    def __init__(self, url: str, headers: Dict[str, str]) -> None:
        self.url = url
        self.headers = headers
        self.session_id: Optional[str] = None
        self.next_id = 1

    def request(self, method: str, params: Dict[str, Any]) -> Any:
        req_id = self.next_id
        self.next_id += 1
        
        headers = {
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
            "MCP-Protocol-Version": "2025-06-18",
            **self.headers
        }
        if self.session_id:
            headers["Mcp-Session-Id"] = self.session_id
            
        payload = {
            "jsonrpc": "2.0",
            "id": req_id,
            "method": method,
            "params": params
        }
        
        res = requests.post(self.url, json=cast(Any, payload), headers=headers)
        session_id = res.headers.get("mcp-session-id")
        if session_id:
            self.session_id = session_id
            
        if res.status_code == 202:
            return {}
            
        if not res.ok:
            raise RuntimeError(f"MCP HTTP request failed: {res.status_code}")
            
        content_type = res.headers.get("content-type", "")
        content = res.text
        
        if not content.strip():
            return {}
            
        if "text/event-stream" in content_type:
            events = []
            current = ""
            for line in content.splitlines():
                if line.startswith("data:"):
                    current += line[5:].strip()
                elif not line.strip() and current:
                    events.append(current)
                    current = ""
            if current:
                events.append(current)
                
            for event in events:
                try:
                    data = json.loads(event)
                    if "id" in data or "result" in data or "error" in data:
                        if "error" in data:
                            raise RuntimeError(data["error"].get("message", "MCP request failed."))
                        return data.get("result")
                except json.JSONDecodeError:
                    pass
            return {}
            
        data = res.json()
        if "error" in data:
            raise RuntimeError(data["error"].get("message", "MCP request failed."))
        return data.get("result")

    def notify(self, method: str) -> None:
        headers = {
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
            "MCP-Protocol-Version": "2025-06-18",
            **self.headers
        }
        if self.session_id:
            headers["Mcp-Session-Id"] = self.session_id
            
        payload = {
            "jsonrpc": "2.0",
            "method": method
        }
        requests.post(self.url, json=payload, headers=headers)

    def initialize(self) -> None:
        self.request("initialize", {
            "capabilities": {},
            "clientInfo": {
                "name": "openwiki",
                "version": OPENWIKI_VERSION
            },
            "protocolVersion": "2025-06-18"
        })
        self.notify("notifications/initialized")

def validate_command(command: str) -> None:
    if not re.match(r"^[A-Za-z0-9._/@+-]{1,300}$", command):
        raise ValueError(f"Invalid MCP stdio command: {command}")

def validate_command_arg(arg: str) -> None:
    for char in arg:
        code = ord(char)
        if code in (0, 10, 13):
            raise ValueError("MCP stdio command args must not contain control characters.")

def validate_env_key(key: str) -> str:
    if not re.match(r"^[A-Z_][A-Z0-9_]*$", key):
        raise ValueError(f"Invalid env var reference: {key}")
    return key

def validate_header_name(key: str) -> str:
    if not re.match(r"^[A-Za-z0-9-]{1,100}$", key):
        raise ValueError(f"Invalid HTTP header name: {key}")
    return key

def validate_mcp_url(value: str) -> str:
    url = urlparse(value)
    is_localhost = url.hostname in ("localhost", "127.0.0.1", "::1")
    if url.scheme != "https" and not (url.scheme == "http" and is_localhost):
        raise ValueError("HTTP MCP URLs must use https, except localhost http.")
    return value

def resolve_env_reference(value: str) -> str:
    env_key = value[2:-1] if value.startswith("${") and value.endswith("}") else value
    validate_env_key(env_key)
    env_value = os.environ.get(env_key)
    if not env_value:
        raise ValueError(f"{env_key} is required for MCP connector ingestion.")
    return env_value

def resolve_child_env(env_refs: Dict[str, str]) -> Dict[str, str]:
    resolved = {}
    for k, v in env_refs.items():
        validate_env_key(k)
        resolved[k] = resolve_env_reference(v)
    return resolved

def resolve_header_env_reference(env_key: str) -> str:
    validate_env_key(env_key)
    provider_id = get_oauth_provider_id_for_access_token_env_key(env_key)
    if provider_id:
        return get_oauth_access_token(provider_id)
    return resolve_env_reference(env_key)

def resolve_template_env_references(value: str, key: str) -> str:
    if "${" not in value:
        lowered = f"{key} {value}".lower()
        if any(x in lowered for x in ("token", "secret", "authorization", "api-key", "api_key", "bearer")):
            raise ValueError(f"Header {key} must reference credentials with ${{ENV_VAR}}, not a literal value.")
        return value
        
    resolved = value
    matches = re.findall(r"\$\{([A-Z_][A-Z0-9_]*)\}", value)
    for env_key in matches:
        ref_val = resolve_header_env_reference(env_key)
        resolved = resolved.replace(f"${{{env_key}}}", ref_val)
    return resolved

def resolve_headers(headers: Dict[str, str]) -> Dict[str, str]:
    resolved = {}
    for k, v in headers.items():
        resolved[validate_header_name(k)] = resolve_template_env_references(v, k)
    return resolved

def get_resource_uri(operation: Dict[str, Any]) -> str:
    args = operation.get("args") or {}
    uri = args.get("uri") if isinstance(args, dict) else None
    if not uri:
        uri = operation.get("name")
    if not uri or not re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", uri):
        raise ValueError(f"Invalid MCP resource URI: {uri}")
    return uri

def execute_stdio_mcp_tool(config: Dict[str, Any], name: str, args: Dict[str, Any]) -> Any:
    transport = config.get("transport") or {}
    command = transport.get("command")
    if transport.get("type") != "stdio" or not command:
        raise ValueError("stdio MCP transport requires a command.")
        
    validate_command(command)
    for arg in transport.get("args") or []:
        validate_command_arg(arg)
        
    env = resolve_child_env(transport.get("env") or {})
    client = StdioJsonRpcClient(command, transport.get("args") or [], env)
    try:
        client.initialize()
        return client.request("tools/call", {
            "arguments": args,
            "name": name
        })
    finally:
        client.close()

def list_stdio_mcp_tools(config: Dict[str, Any]) -> List[Dict[str, Any]]:
    transport = config.get("transport") or {}
    command = transport.get("command")
    if transport.get("type") != "stdio" or not command:
        raise ValueError("stdio MCP transport requires a command.")
        
    validate_command(command)
    for arg in transport.get("args") or []:
        validate_command_arg(arg)
        
    env = resolve_child_env(transport.get("env") or {})
    client = StdioJsonRpcClient(command, transport.get("args") or [], env)
    try:
        client.initialize()
        res = client.request("tools/list", {})
        return res.get("tools") or []
    finally:
        client.close()

def execute_http_mcp_tool(config: Dict[str, Any], name: str, args: Dict[str, Any]) -> Any:
    transport = config.get("transport") or {}
    url = transport.get("url")
    if transport.get("type") != "http" or not url:
        raise ValueError("HTTP MCP transport requires a URL.")
        
    validated_url = validate_mcp_url(url)
    headers = resolve_headers(transport.get("headers") or {})
    client = HttpJsonRpcClient(validated_url, headers)
    client.initialize()
    return client.request("tools/call", {
        "arguments": args,
        "name": name
    })

def list_http_mcp_tools(config: Dict[str, Any]) -> List[Dict[str, Any]]:
    transport = config.get("transport") or {}
    url = transport.get("url")
    if transport.get("type") != "http" or not url:
        raise ValueError("HTTP MCP transport requires a URL.")
        
    validated_url = validate_mcp_url(url)
    headers = resolve_headers(transport.get("headers") or {})
    client = HttpJsonRpcClient(validated_url, headers)
    client.initialize()
    res = client.request("tools/list", {})
    return res.get("tools") or []

def execute_mcp_tool(config: Dict[str, Any], name: str, args: Dict[str, Any]) -> Any:
    transport = config.get("transport") or {}
    if transport.get("type") == "stdio":
        return execute_stdio_mcp_tool(config, name, args)
    return execute_http_mcp_tool(config, name, args)

def list_mcp_tools(config: Dict[str, Any]) -> Dict[str, Any]:
    transport = config.get("transport") or {}
    if transport.get("type") == "stdio":
        tools = list_stdio_mcp_tools(config)
    else:
        tools = list_http_mcp_tools(config)
    return {
        "tools": tools,
        "transport": transport
    }

def execute_mcp_read_only_operations(config: Dict[str, Any]) -> Dict[str, Any]:
    transport = config.get("transport") or {}
    operations = []
    
    if transport.get("type") == "stdio":
        command = transport.get("command")
        if not command:
            raise ValueError("stdio MCP transport requires a command.")
        validate_command(command)
        for arg in transport.get("args") or []:
            validate_command_arg(arg)
            
        env = resolve_child_env(transport.get("env") or {})
        stdio_client = StdioJsonRpcClient(command, transport.get("args") or [], env)
        try:
            stdio_client.initialize()
            for op in config.get("readOnlyOperations") or []:
                op_type = op.get("type")
                op_name = op.get("name")
                op_args = op.get("args") or {}
                
                if op_type == "tool":
                    res = stdio_client.request("tools/call", {
                        "arguments": op_args,
                        "name": op_name
                    })
                elif op_type == "resource":
                    res = stdio_client.request("resources/read", {
                        "uri": get_resource_uri(op)
                    })
                else:
                    raise ValueError(f"Invalid MCP operation type: {op_type}")
                    
                operations.append({
                    "name": op_name,
                    "result": res,
                    "type": op_type
                })
        finally:
            stdio_client.close()
    else:
        url = transport.get("url")
        if not url:
            raise ValueError("HTTP MCP transport requires a URL.")
        validated_url = validate_mcp_url(url)
        headers = resolve_headers(transport.get("headers") or {})
        http_client = HttpJsonRpcClient(validated_url, headers)
        http_client.initialize()
        for op in config.get("readOnlyOperations") or []:
            op_type = op.get("type")
            op_name = op.get("name")
            op_args = op.get("args") or {}
            
            if op_type == "tool":
                res = http_client.request("tools/call", {
                    "arguments": op_args,
                    "name": op_name
                })
            elif op_type == "resource":
                res = http_client.request("resources/read", {
                    "uri": get_resource_uri(op)
                })
            else:
                raise ValueError(f"Invalid MCP operation type: {op_type}")
                
            operations.append({
                "name": op_name,
                "result": res,
                "type": op_type
            })
            
    return {
        "operations": operations,
        "transport": transport
    }
