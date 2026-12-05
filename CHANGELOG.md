# Changelog

All notable changes to tiny-mcp-filter are documented here. Format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [0.2.0] - 2026-12-05

### Fixed

- **Security: a path rule could be passed by a traversal.** `allowed_patterns`
  matched with `re.match` against the **raw string**, so
  `/home/user/public/../../etc/passwd` satisfied a
  `^/home/user/public/.*` rule and was ALLOWED. The new `path_args` option
  resolves the value with `os.path.realpath` before the pattern is applied;
  the same call is now rejected.

- **A missing argument satisfied a rule about that argument.** `read_file`
  with no `path` argument was allowed even though the policy had a rule for
  `path`. A missing argument is now rejected, unless the argument is named in
  `allow_missing`.

- **A blocked tool could be re-allowed by the allow-list.** `allowed_tools`
  was checked before `blocked_tools`, so a tool on both lists was allowed. The
  block list is now checked first.

### Added

- `numeric_bounds` — the README of 0.1.0 claimed "argument validation:
  ensure numeric arguments are within safe bounds" and the module had no such
  feature. Values outside the inclusive range are rejected, a non-numeric
  value where a number is required is rejected, and `bool` is not accepted as
  a number (`bool` is a subclass of `int`).
- `allow_missing` — the explicit way to permit an argument the policy has a
  rule for.
- `read_only_prefixes` — the read-only prefix set was a hardcoded tuple with
  no way to configure it.
- `path_args` — resolves path arguments before their pattern is applied.
- `MCPFilter.check_request()`, `filter_request()`, `error_response()` —
  request-level filtering that returns the standard JSON-RPC `-32602`
  invalid-params error.
- `INVALID_PARAMS`, `READ_ONLY_PREFIXES` — exported constants.
- `__version__` — the module had none, so no version claim could be checked.

### Tests

31 tests, all passing. The security-relevant tests were written to fail
against 0.1.0 and verified to do so: the traversal test, the missing-argument
test, and the block-before-allow-list test each fail on the 0.1.0 code.

## [0.1.0] - 2026-12-05

- Initial commit. Regex-based filtering, a read-only prefix heuristic, and an
  allow-list. No tests, no CI, no `__version__`, and a README that described
  two features (numeric bounds, argument validation) the module did not have.
