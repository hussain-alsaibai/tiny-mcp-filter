"""Tests for tiny-mcp-filter.

Every security-relevant test here was written to FAIL against 0.1.0, the
version that shipped before the traversal fix. The 0.1.0 defects this file
pins down:

  * an allowed_patterns regex was matched against the raw string, so
    "/home/user/public/../../etc/passwd" passed a "^/home/user/public/.*"
    rule;
  * the README advertised "argument validation ... numeric arguments are
    within safe bounds" and the module had no numeric rule at all;
  * an argument the policy had a rule for could be OMITTED and the call
    was allowed;
  * read_only mode was a prefix heuristic with no way to say which
    prefixes count, so "read_secret_file" passed as a read tool.

Run: python -m pytest -v
"""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mcp_filter import (  # noqa: E402
    INVALID_PARAMS,
    MCPFilter,
    Policy,
    error_response,
    filter_request,
)


def make_policy(**kwargs):
    defaults = dict(
        blocked_tools=["delete_user", "format_disk"],
        read_only=True,
        allowed_patterns={"read_file": {"path": r"^/home/user/public/.*"}},
        path_args={"read_file": ["path"]},
        numeric_bounds={"get_user": {"count": (1, 100)}},
    )
    defaults.update(kwargs)
    return Policy(**defaults)


# --------------------------------------------------------------------------
# blocked tools
# --------------------------------------------------------------------------


def test_blocked_tool_is_rejected():
    allowed, reason = make_policy().check("delete_user", {})
    assert not allowed
    assert "explicitly blocked" in reason


def test_blocked_tool_checked_before_allow_list():
    """A tool in BOTH lists must be rejected, not allowed."""
    policy = Policy(allowed_tools=["delete_user"], blocked_tools=["delete_user"])
    allowed, _ = policy.check("delete_user", {})
    assert not allowed


# --------------------------------------------------------------------------
# read-only mode
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "tool,arguments",
    [
        ("get_users", {}),
        ("list_files", {}),
        ("read_file", {"path": "/home/user/public/a.txt"}),
        ("search_docs", {}),
        ("inspect_x", {}),
    ],
)
def test_read_only_permits_read_prefixes(tool, arguments):
    allowed, _ = make_policy().check(tool, arguments)
    assert allowed


def test_read_only_rejects_write_tool():
    allowed, reason = make_policy().check("write_file", {})
    assert not allowed
    assert "read-only mode" in reason


def test_read_only_prefixes_are_configurable():
    """The default prefix set is a heuristic; it must be overridable."""
    policy = Policy(read_only=True, read_only_prefixes=["peek"])
    assert policy.check("peek_at", {})[0]
    assert not policy.check("read_secret_file", {})[0]


# --------------------------------------------------------------------------
# allowed patterns
# --------------------------------------------------------------------------


def test_allowed_path_inside_root_is_accepted():
    allowed, _ = make_policy().check("read_file", {"path": "/home/user/public/a.txt"})
    assert allowed


def test_path_outside_root_is_rejected():
    allowed, reason = make_policy().check("read_file", {"path": "/etc/passwd"})
    assert not allowed
    assert "violates safety pattern" in reason


def test_traversal_inside_the_allowed_prefix_is_rejected():
    """The 0.1.0 defect: the regex saw the raw string, not the resolved path.

    "/home/user/public/../../etc/passwd" starts with the allowed prefix as a
    STRING. It does not resolve inside the allowed root.
    """
    allowed, reason = make_policy().check(
        "read_file", {"path": "/home/user/public/../../etc/passwd"}
    )
    assert not allowed
    assert "violates safety pattern" in reason


def test_traversal_to_a_sibling_directory_is_rejected():
    allowed, _ = make_policy().check(
        "read_file", {"path": "/home/user/public/../private/keys.txt"}
    )
    assert not allowed


def test_absolute_traversal_out_of_root_is_rejected():
    allowed, _ = make_policy().check(
        "read_file", {"path": "/home/user/public/../../../root/.ssh/id_rsa"}
    )
    assert not allowed


# --------------------------------------------------------------------------
# numeric bounds
# --------------------------------------------------------------------------


def test_numeric_value_inside_bounds_is_accepted():
    allowed, _ = make_policy().check("get_user", {"count": 10})
    assert allowed


def test_numeric_value_above_bound_is_rejected():
    allowed, reason = make_policy().check("get_user", {"count": 999999})
    assert not allowed
    assert "out of range" in reason


def test_numeric_value_below_bound_is_rejected():
    allowed, _ = make_policy().check("get_user", {"count": -1})
    assert not allowed


def test_non_numeric_value_for_a_bounded_argument_is_rejected():
    allowed, reason = make_policy().check("get_user", {"count": "999999"})
    assert not allowed
    assert "must be a number" in reason


def test_boolean_is_not_a_number():
    """bool is a subclass of int; True must not pass as count=1."""
    allowed, _ = make_policy().check("get_user", {"count": True})
    assert not allowed


# --------------------------------------------------------------------------
# missing arguments
# --------------------------------------------------------------------------


def test_missing_required_argument_is_rejected():
    """A rule about an argument that is not there is not satisfied."""
    allowed, reason = make_policy().check("read_file", {})
    assert not allowed
    assert "required" in reason


def test_missing_argument_can_be_allowed_explicitly():
    policy = make_policy(allow_missing={"read_file": ["path"]})
    allowed, _ = policy.check("read_file", {})
    assert allowed


def test_missing_bounded_argument_is_rejected():
    allowed, reason = make_policy().check("get_user", {})
    assert not allowed
    assert "required" in reason


# --------------------------------------------------------------------------
# allow list
# --------------------------------------------------------------------------


def test_allow_list_permits_listed_tool():
    policy = Policy(allowed_tools=["get_users"])
    assert policy.check("get_users", {})[0]


def test_allow_list_rejects_unlisted_tool():
    policy = Policy(allowed_tools=["get_users"])
    allowed, reason = policy.check("delete_user", {})
    assert not allowed
    assert "not in the allowed list" in reason


def test_no_allow_list_means_no_restriction():
    policy = Policy()
    assert policy.check("anything_at_all", {})[0]


# --------------------------------------------------------------------------
# request-level filtering
# --------------------------------------------------------------------------


def test_blocked_request_returns_jsonrpc_error():
    request = {
        "jsonrpc": "2.0",
        "id": 7,
        "method": "callTool",
        "params": {"name": "delete_user", "arguments": {}},
    }
    response = filter_request(request, make_policy())
    assert response is not None
    assert response["error"]["code"] == INVALID_PARAMS
    assert response["jsonrpc"] == "2.0"
    assert response["id"] == 7


def test_allowed_request_returns_none():
    request = {
        "jsonrpc": "2.0",
        "id": 8,
        "method": "callTool",
        "params": {"name": "get_users", "arguments": {}},
    }
    assert filter_request(request, make_policy()) is None


def test_non_calltool_request_passes_through():
    request = {"jsonrpc": "2.0", "id": 9, "method": "initialize", "params": {}}
    assert filter_request(request, make_policy()) is None


def test_calltool_without_a_name_is_an_error():
    request = {"jsonrpc": "2.0", "id": 10, "method": "callTool", "params": {}}
    response = filter_request(request, make_policy())
    assert response is not None
    assert response["error"]["code"] == INVALID_PARAMS


def test_error_response_shape():
    response = error_response(3, "nope")
    assert response == {
        "jsonrpc": "2.0",
        "id": 3,
        "error": {"code": INVALID_PARAMS, "message": "nope"},
    }


def test_filter_wrapper_is_usable_standalone():
    filt = MCPFilter(make_policy())
    assert filt.check("get_users", {})[0]
    assert not filt.check("delete_user", {})[0]
