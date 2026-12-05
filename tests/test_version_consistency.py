"""Every version surface in this repo must say the same thing.

The 0.9.7 release of tiny-router bumped pyproject.toml to 0.9.7 and left
package.json, __version__ and the README badge at 0.9.6. The version test
caught it on every matrix row. A test that reads only the files its author
was thinking about is a guard over those files, not over the version.

This file reads EVERY surface it can find:
  - pyproject.toml      [project] version
  - mcp_filter.py      __version__
  - CHANGELOG.md       the newest released version heading
  - README.md          every version it mentions
"""

import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as fh:
        return fh.read()


def pyproject_version():
    text = read("pyproject.toml")
    m = re.search(r'^version\s*=\s*"([^"]+)"', text, re.MULTILINE)
    assert m, "pyproject.toml has no [project] version"
    return m.group(1)


def module_version():
    text = read("mcp_filter.py")
    m = re.search(r'^__version__\s*=\s*"([^"]+)"', text, re.MULTILINE)
    assert m, "mcp_filter.py has no __version__"
    return m.group(1)


def changelog_version():
    text = read("CHANGELOG.md")
    m = re.search(r"^## \[([0-9]+\.[0-9]+\.[0-9]+)\]", text, re.MULTILINE)
    assert m, "CHANGELOG.md has no released version heading"
    return m.group(1)


def test_module_version_matches_pyproject():
    assert module_version() == pyproject_version()


def test_changelog_heading_matches_pyproject():
    assert changelog_version() == pyproject_version()


def test_readme_mentions_the_current_version():
    """The README is what a reader sees. If it names a version, it must be current."""
    text = read("README.md")
    assert pyproject_version() in text, (
        "README.md never mentions the current version %s" % pyproject_version()
    )


def test_readme_does_not_mention_a_newer_version():
    """A stale badge is a decoration; a too-new one is a lie about the future."""
    text = read("README.md")
    found = set(re.findall(r"\b([0-9]+\.[0-9]+\.[0-9]+)\b", text))
    current = pyproject_version()
    # The README names 0.1.0 once, in the "was written to fail against 0.1.0"
    # sentence, which is a historical statement about a past release and is
    # allowed. Anything else must be flagged for review.
    allowed_historical = {"0.1.0"}
    stray = found - {current} - allowed_historical
    assert not stray, (
        "README.md mentions versions that are neither current nor the known "
        "historical one: %s" % sorted(stray)
    )
