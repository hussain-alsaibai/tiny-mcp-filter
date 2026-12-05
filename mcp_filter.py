"""tiny-mcp-filter: Zero-dependency tool-call filtering for MCP servers.

The module intercepts a tool call BEFORE the handler runs and answers one
question: may this call proceed? A call that may not is rejected with the
standard JSON-RPC invalid-params code (-32602).

Zero dependencies. Pure standard library. Python 3.8+.

MIT.
"""

import os
import re
from typing import Any, Dict, Optional, Sequence, Tuple

__version__ = "0.2.0"

__all__ = [
    "INVALID_PARAMS",
    "READ_ONLY_PREFIXES",
    "Policy",
    "MCPFilter",
    "filter_request",
    "error_response",
]

#: JSON-RPC error code for invalid parameters.
INVALID_PARAMS = -32602

#: Default tool-name prefixes treated as read-only by ``Policy(read_only=True)``.
#: This is a heuristic, not an authorization decision: a prefix match cannot
#: tell ``read_secret_file`` from ``read_public_file``. Use ``allowed_tools``
#: or ``blocked_tools`` when the exact set matters.
READ_ONLY_PREFIXES = ("get", "list", "read", "search", "inspect")


class Policy:
    """The rules a tool call is judged against.

    Parameters
    ----------
    allowed_tools:
        If given, only these tool names are permitted.
    blocked_tools:
        Tool names that are never permitted. Checked first.
    read_only:
        Permit only tool names starting with one of ``read_only_prefixes``.
    read_only_prefixes:
        Overrides the default read-only prefixes.
    allowed_patterns:
        ``{tool_name: {arg_name: regex}}``. The regex is applied with
        ``re.match`` semantics (anchored at the start). A call whose argument
        is absent is REJECTED unless ``allow_missing`` names that argument.
    path_args:
        ``{tool_name: [arg_name, ...]}``. Arguments listed here are resolved
        with ``os.path.realpath`` BEFORE their pattern is applied, so a value
        that only looks inside the allowed root (``/root/public/../private``)
        is rejected instead of matching the pattern as a string.
    numeric_bounds:
        ``{tool_name: {arg_name: (minimum, maximum)}}``. Values outside the
        inclusive range are rejected. A non-numeric value for a bounded
        argument is rejected too.
    allow_missing:
        ``{tool_name: [arg_name, ...]}``. Arguments that may be absent even
        though the tool has a rule for them.
    """

    def __init__(
        self,
        allowed_tools: Optional[Sequence[str]] = None,
        blocked_tools: Optional[Sequence[str]] = None,
        read_only: bool = False,
        allowed_patterns: Optional[Dict[str, Dict[str, str]]] = None,
        path_args: Optional[Dict[str, Sequence[str]]] = None,
        numeric_bounds: Optional[Dict[str, Dict[str, Tuple[float, float]]]] = None,
        allow_missing: Optional[Dict[str, Sequence[str]]] = None,
        read_only_prefixes: Optional[Sequence[str]] = None,
    ) -> None:
        self.allowed_tools = list(allowed_tools) if allowed_tools is not None else None
        self.blocked_tools = list(blocked_tools or [])
        self.read_only = read_only
        self.read_only_prefixes = tuple(read_only_prefixes or READ_ONLY_PREFIXES)
        self.allowed_patterns = {
            tool: dict(args) for tool, args in (allowed_patterns or {}).items()
        }
        self.path_args = {
            tool: list(args) for tool, args in (path_args or {}).items()
        }
        self.numeric_bounds = {
            tool: {arg: (bounds[0], bounds[1]) for arg, bounds in args.items()}
            for tool, args in (numeric_bounds or {}).items()
        }
        self.allow_missing = {
            tool: list(args) for tool, args in (allow_missing or {}).items()
        }
        self._compiled_patterns = {
            tool: {arg: re.compile(pat) for arg, pat in args.items()}
            for tool, args in self.allowed_patterns.items()
        }

    # -- helpers -----------------------------------------------------------

    def _may_be_missing(self, tool_name: str, arg_name: str) -> bool:
        return arg_name in self.allow_missing.get(tool_name, [])

    def _normalize_path(self, tool_name: str, arg_name: str, value: Any) -> Any:
        """Resolve a path argument so a traversal cannot match as a string."""
        if arg_name not in self.path_args.get(tool_name, []):
            return value
        try:
            return os.path.realpath(str(value))
        except (TypeError, ValueError, OSError):
            return value

    # -- the check ---------------------------------------------------------

    def check(
        self, tool_name: str, arguments: Optional[Dict[str, Any]] = None
    ) -> Tuple[bool, str]:
        """Return ``(allowed, reason)`` for one tool call.

        ``reason`` is empty when the call is allowed.
        """
        arguments = arguments or {}

        # 1. Explicitly blocked.
        if tool_name in self.blocked_tools:
            return False, "Tool '%s' is explicitly blocked." % tool_name

        # 2. Read-only mode. Checked before the allow-list so a tool that is
        #    both allowed and non-read is still stopped here.
        if self.read_only:
            lowered = tool_name.lower()
            if not any(lowered.startswith(p) for p in self.read_only_prefixes):
                return (
                    False,
                    "Server is in read-only mode; '%s' is not a permitted read tool."
                    % tool_name,
                )

        # 3. Allow-list.
        if self.allowed_tools is not None and tool_name not in self.allowed_tools:
            return False, "Tool '%s' is not in the allowed list." % tool_name

        # 4. Numeric bounds.
        for arg_name, (low, high) in self.numeric_bounds.get(tool_name, {}).items():
            if arg_name not in arguments:
                if self._may_be_missing(tool_name, arg_name):
                    continue
                return (
                    False,
                    "Argument '%s' for tool '%s' is required and bounded."
                    % (arg_name, tool_name),
                )
            raw = arguments[arg_name]
            if isinstance(raw, bool) or not isinstance(raw, (int, float)):
                return (
                    False,
                    "Argument '%s' for tool '%s' must be a number."
                    % (arg_name, tool_name),
                )
            if not (low <= raw <= high):
                return (
                    False,
                    "Argument '%s' for tool '%s' is out of range (%s..%s)."
                    % (arg_name, tool_name, low, high),
                )

        # 5. Argument patterns.
        for arg_name, pattern in self._compiled_patterns.get(tool_name, {}).items():
            if arg_name not in arguments:
                if self._may_be_missing(tool_name, arg_name):
                    continue
                return (
                    False,
                    "Argument '%s' for tool '%s' is required by policy."
                    % (arg_name, tool_name),
                )
            value = self._normalize_path(tool_name, arg_name, arguments[arg_name])
            if not pattern.match(str(value)):
                return (
                    False,
                    "Argument '%s' for tool '%s' violates safety pattern."
                    % (arg_name, tool_name),
                )

        return True, ""


class MCPFilter:
    """Wraps a :class:`Policy` and adds the JSON-RPC shaped response."""

    def __init__(self, policy: Policy) -> None:
        self.policy = policy

    def check(
        self, tool_name: str, arguments: Optional[Dict[str, Any]] = None
    ) -> Tuple[bool, str]:
        return self.policy.check(tool_name, arguments)

    def check_request(self, request: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Return an error response for a blocked call, or ``None`` to allow.

        Only ``callTool`` requests are filtered; anything else passes through.
        """
        if not isinstance(request, dict) or request.get("method") != "callTool":
            return None
        params = request.get("params") or {}
        tool_name = params.get("name")
        if not tool_name:
            return error_response(request.get("id"), "callTool is missing 'name'.")
        arguments = params.get("arguments") or {}
        allowed, reason = self.check(tool_name, arguments)
        if allowed:
            return None
        return error_response(request.get("id"), "Tool call blocked: %s" % reason)


def error_response(request_id: Any, message: str) -> Dict[str, Any]:
    """Build a JSON-RPC error object with the standard invalid-params code."""
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "error": {"code": INVALID_PARAMS, "message": message},
    }


def filter_request(
    request: Dict[str, Any], policy: Policy
) -> Optional[Dict[str, Any]]:
    """Convenience wrapper: return an error response, or ``None`` to allow."""
    return MCPFilter(policy).check_request(request)
