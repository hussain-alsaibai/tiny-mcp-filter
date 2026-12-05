# tiny-mcp-filter

> **Zero-dependency tool-call filtering for Model Context Protocol (MCP) servers.**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.8+](https://img.shields.io/badge/python-3.8+-green.svg)](https://www.python.org/)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen.svg)](#)

`tiny-mcp-filter` is a tiny, single-file Python library for securing MCP servers. It provides a middleware layer to intercept, inspect, and filter tool-call requests before they reach your handlers.

## Why?

AI agents with tool access are powerful, but dangerous. An agent might decide to `rm -rf /` if you give it a shell tool, or leak secrets if it finds a `read_file` tool.

MCP servers currently lack a standardized, lightweight way to enforce safety policies. `tiny-mcp-filter` fills that gap with a zero-dependency, easy-to-vendor implementation.

## Features

- ✅ **Regex-based filtering**: Block tools or arguments matching specific patterns.
- ✅ **Argument validation**: Ensure numeric arguments are within safe bounds.
- ✅ **Read-only mode**: Easily restrict an entire server to safe "read" tools.
- ✅ **Stateless**: No database or external state required.
- ✅ **Standard-compliant**: Returns standard MCP error codes (`-32602` for invalid params).

## Usage

```python
from mcp_filter import MCPFilter, Policy

# Define a safety policy
policy = Policy(
    blocked_tools=["delete_user", "format_disk"],
    read_only=True,  # Blocks any tool not starting with 'get', 'list', or 'read'
    allowed_patterns={
        "read_file": {
            "path": r"^/home/user/public/.*"  # Only allow reading from public dir
        }
    }
)

filter = MCPFilter(policy)

# Use in your MCP request handler
def handle_request(request):
    if request["method"] == "callTool":
        tool_name = request["params"]["name"]
        arguments = request["params"].get("arguments", {})
        
        allowed, reason = filter.check(tool_name, arguments)
        if not allowed:
            return {
                "jsonrpc": "2.0",
                "id": request["id"],
                "error": {
                    "code": -32602,
                    "message": f"Tool call blocked: {reason}"
                }
            }
            
    return execute_tool(request)
```

## Installation

Just copy `mcp_filter.py` into your project.

## License

MIT
