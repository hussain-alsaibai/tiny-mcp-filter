"""tiny-mcp-filter: Zero-dependency tool-call filtering for MCP servers.
"""

import re
from typing import Any, Dict, List, Optional, Tuple, Union

class Policy:
    def __init__(
        self,
        allowed_tools: Optional[List[str]] = None,
        blocked_tools: Optional[List[str]] = None,
        read_only: bool = False,
        allowed_patterns: Optional[Dict[str, Dict[str, str]]] = None,
    ):
        self.allowed_tools = allowed_tools
        self.blocked_tools = blocked_tools or []
        self.read_only = read_only
        self.allowed_patterns = allowed_patterns or {}
        self._compiled_patterns = {
            tool: {arg: re.compile(pat) for arg, pat in args.items()}
            for tool, args in self.allowed_patterns.items()
        }

    def check(self, tool_name: str, arguments: Dict[str, Any]) -> Tuple[bool, str]:
        # 1. Explicitly blocked
        if tool_name in self.blocked_tools:
            return False, f"Tool '{tool_name}' is explicitly blocked."

        # 2. Read-only mode
        if self.read_only:
            safe_prefixes = ("get", "list", "read", "search", "inspect")
            if not any(tool_name.lower().startswith(p) for p in safe_prefixes):
                return False, f"Server is in read-only mode; '{tool_name}' is not a permitted read tool."

        # 3. Allowed tools list (if provided)
        if self.allowed_tools is not None and tool_name not in self.allowed_tools:
            return False, f"Tool '{tool_name}' is not in the allowed list."

        # 4. Pattern matching on arguments
        if tool_name in self._compiled_patterns:
            patterns = self._compiled_patterns[tool_name]
            for arg_name, pattern in patterns.items():
                if arg_name in arguments:
                    val = str(arguments[arg_name])
                    if not pattern.match(val):
                        return False, f"Argument '{arg_name}' for tool '{tool_name}' violates safety pattern."
        
        return True, ""

class MCPFilter:
    def __init__(self, policy: Policy):
        self.policy = policy

    def check(self, tool_name: str, arguments: Dict[str, Any]) -> Tuple[bool, str]:
        return self.policy.check(tool_name, arguments)
