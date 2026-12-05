# AGENTS.md

## What this repo is

`tiny-mcp-filter` is a single-file, zero-dependency Python library that decides
whether an MCP tool call may proceed. It is a guard, not a framework: there is
no server, no client, no transport.

## Layout

| Path | What it is |
|------|------------|
| `mcp_filter.py` | the whole library — `Policy`, `MCPFilter`, `filter_request`, `error_response` |
| `tests/test_mcp_filter.py` | behaviour of every rule, including the security rules |
| `tests/test_version_consistency.py` | every version surface must agree |
| `tests/test_readme_examples.py` | every python block in the README must run |

## Rules for changes

1. **Zero dependencies.** Standard library only. If a change needs a package,
   it does not belong here.
2. **A new rule needs a test that fails without it.** Write the test first,
   run it against the current code, and record that it failed.
3. **A new option needs a README entry, a CHANGELOG entry, and a version bump.**
   `tests/test_version_consistency.py` reads `pyproject.toml`, `__version__`,
   the CHANGELOG heading and the README — a new surface that nothing reads is
   the drift this test exists to prevent.
4. **A new README example must run.** `tests/test_readme_examples.py` executes
   every python block.
5. **Keep `__all__` in step with the public API.**

## Security invariants

These are the properties the tests exist to hold. Changing any of them is a
breaking change, not a refactor.

- **A path rule must resolve before it matches.** `path_args` names the
  arguments that are resolved with `os.path.realpath` before their pattern is
  applied. Without that step a traversal passes any prefix-anchored regex.
- **A missing argument does not satisfy a rule about that argument.** Use
  `allow_missing` to permit an omission deliberately.
- **`blocked_tools` is checked first.** A tool on both the block list and the
  allow list is blocked.
- **`read_only` is a heuristic.** It matches tool-name prefixes and cannot tell
  `read_secret_file` from `read_public_file`. The README says so; do not let
  it drift into being described as authorization.

## How to run the tests

```bash
python -m pytest -v
```

## Versioning

Semver. `0.x` means the API may still change. Bump `pyproject.toml`,
`mcp_filter.py`'s `__version__`, the CHANGELOG heading and the README badge in
the same commit — `tests/test_version_consistency.py` fails otherwise.
