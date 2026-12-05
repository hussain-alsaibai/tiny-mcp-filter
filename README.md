# tiny-mcp-filter

> **Zero-dependency tool-call filtering for Model Context Protocol (MCP) servers.**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.8+](https://img.shields.io/badge/python-3.8+-green.svg)](https://www.python.org/)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen.svg)](#)
[![Version](https://img.shields.io/badge/version-0.2.0-blue.svg)](CHANGELOG.md)
[![Tests](https://img.shields.io/badge/tests-37%20passing-brightgreen.svg)](#)

`tiny-mcp-filter` is a single-file Python library for securing MCP servers. It
provides a middleware layer to intercept, inspect, and filter tool-call requests
before they reach your handlers.

## Why?

AI agents with tool access are powerful, but dangerous. An agent might decide to
`rm -rf /` if you give it a shell tool, or leak secrets if it finds a
`read_file` tool.

MCP servers currently lack a standardized, lightweight way to enforce safety
policies. `tiny-mcp-filter` fills that gap with a zero-dependency,
easy-to-vendor implementation.

## Features

- ✅ **Regex-based filtering** — block tools or arguments matching specific patterns.
- ✅ **Path-aware argument rules** — resolve a path before matching it, so
  `/root/public/../private` cannot pass a `^/root/public/.*` rule.
- ✅ **Numeric bounds** — ensure numeric arguments are within safe limits, and
  reject a non-numeric value where a number is required.
- ✅ **Read-only mode** — restrict a server to safe "read" tools, with a
  configurable prefix set.
- ✅ **Stateless** — no database or external state required.
- ✅ **Standard-compliant** — returns standard MCP error codes (`-32602` for
  invalid params).

## Usage

```python
from mcp_filter import MCPFilter, Policy

# Define a safety policy
policy = Policy(
    blocked_tools=["delete_user", "format_disk"],
    read_only=True,                      # Blocks any tool not starting with 'get', 'list', 'read', ...
    allowed_patterns={
        "read_file": {
            "path": r"^/home/user/public/.*"   # Only allow reading from public dir
        }
    },
    # Resolve the path before matching it. Without this, a traversal that
    # merely *starts* with the allowed prefix passes the regex.
    path_args={"read_file": ["path"]},
    numeric_bounds={"get_user": {"count": (1, 100)}},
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

Or filter a whole request in one call:

```python
from mcp_filter import filter_request

def handle(request):
    response = filter_request(request, policy)   # None means "allowed"
    if response is not None:
        return response
    return execute_tool(request)
```

## The rules, in the order they are checked

| # | Rule | Rejects when |
|---|------|---------------|
| 1 | `blocked_tools` | the tool name is on the block list |
| 2 | `read_only` | the tool name does not start with a read prefix |
| 3 | `allowed_tools` | the list is set and the tool is not on it |
| 4 | `numeric_bounds` | the value is outside the range, is not a number, or is missing |
| 5 | `allowed_patterns` | the resolved value does not match the pattern, or the argument is missing |

**Rule 1 runs before rule 3.** A tool that is on both lists is blocked, not
allowed.

**A missing argument is not a passing argument.** If a policy has a rule for
`path`, a call that omits `path` is rejected — unless the argument is listed
in `allow_missing`.

## API

| Symbol | Purpose |
|--------|---------|
| `Policy(...)` | the rules |
| `Policy.check(tool_name, arguments)` | `(allowed, reason)` for one call |
| `MCPFilter(policy)` | wraps a policy |
| `MCPFilter.check_request(request)` | an error response for a blocked call, or `None` |
| `filter_request(request, policy)` | convenience wrapper |
| `error_response(request_id, message)` | builds a JSON-RPC `-32602` error |
| `INVALID_PARAMS` | `-32602` |
| `READ_ONLY_PREFIXES` | `("get", "list", "read", "search", "inspect")` |

## Security notes

**Read-only mode is a heuristic, not authorization.** A prefix match cannot tell
`read_secret_file` from `read_public_file`. When the exact set matters, use
`allowed_tools` or `blocked_tools`.

**A path rule is only as good as the resolution.** `allowed_patterns` matches
with `re.match` against the **string** you pass. To make a path rule
meaningful, list the argument in `path_args` so it is resolved with
`os.path.realpath` first. Without that, this call is ALLOWED:

```python
from mcp_filter import Policy

naive = Policy(allowed_patterns={"read_file": {"path": r"^/home/user/public/.*"}})
safe = Policy(
    allowed_patterns={"read_file": {"path": r"^/home/user/public/.*"}},
    path_args={"read_file": ["path"]},
)

call = {"path": "/home/user/public/../../etc/passwd"}
print(naive.check("read_file", call))   # -> (True, '')  the string starts with the prefix
print(safe.check("read_file", call))    # -> (False, ...) the path does not resolve inside it
```

With `path_args={"read_file": ["path"]}` the same call is rejected.

## Installation

Copy `mcp_filter.py` into your project — it has no dependencies and works on
Python 3.8+.

To install from source:

```bash
pip install git+https://github.com/hussain-alsaibai/tiny-mcp-filter.git
```

**Not published on PyPI (verified 2026-12-05).** `pip install
tiny-mcp-filter` returns **HTTP 404** on the PyPI JSON API.

## Tests

```bash
python -m pytest -v
```

**Last verified: 2026-12-05 — 37 tests passing** on Python 3.11
(`uv venv /home/node/.venvs/tr --python 3.11`). The security-relevant tests
were written to fail against 0.1.0 and verified to do so.

## Changelog

See [CHANGELOG.md](CHANGELOG.md).

## License

MIT — see [LICENSE](LICENSE).
