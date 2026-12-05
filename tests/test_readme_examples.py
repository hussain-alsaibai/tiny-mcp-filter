"""Every python block in README.md must run.

A README code block is a claim with no executor. On 2026-11-09 a census of
371 blocks across 62 published repositories found 19 that were real code or
doc errors. This file makes the claim executable for THIS repo.

Blocks that reference a server object the repo does not define (an
execute_tool, an MCP client) are skipped by name, not by number, so a new
block cannot slip through by shifting the indices.
"""

import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

#: Substrings that mark a block as needing a live MCP server.
SKIP_MARKERS = ("def handle_request", "execute_tool(request)")


def python_blocks():
    with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as fh:
        return re.findall(r"```python\n(.*?)```", fh.read(), re.DOTALL)


def test_readme_has_python_blocks():
    assert python_blocks(), "README.md has no python blocks to check"


def test_every_python_block_runs():
    failures = []
    for index, block in enumerate(python_blocks()):
        if any(marker in block for marker in SKIP_MARKERS):
            continue
        path = os.path.join(ROOT, ".readme_block_%d.py" % index)
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(block)
            proc = subprocess.run(
                [sys.executable, path],
                capture_output=True,
                text=True,
                cwd=ROOT,
                timeout=60,
            )
            if proc.returncode != 0:
                failures.append(
                    "block %d exited %d: %s"
                    % (index, proc.returncode, proc.stderr.strip()[:400])
                )
        finally:
            if os.path.exists(path):
                os.unlink(path)
    assert not failures, "README blocks that do not run:\n" + "\n".join(failures)
