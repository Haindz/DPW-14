"""Unit Tests for Ruff Linter Configuration & Rules Enforcement.

Contract & Specification Reference:
- Layer 4 Contract: 05-LAYER-4-CI-CD-AND-DEPLOYMENT.md
- Task 4.3 (Section 4.A)
"""

import subprocess
import tomllib
from pathlib import Path

import pytest

LINTER_CONFIG_PATH = Path("linters/ruff.toml")


@pytest.fixture
def ruff_config() -> dict:
    """Load and parse linters/ruff.toml as a dictionary."""
    if not LINTER_CONFIG_PATH.exists():
        # Fallback to parent directory search if pytest run from different cwd
        alt_path = Path("../linters/ruff.toml")
        if alt_path.exists():
            return tomllib.loads(alt_path.read_text(encoding="utf-8"))
    assert LINTER_CONFIG_PATH.exists(), f"Configuration file missing: {LINTER_CONFIG_PATH}"
    return tomllib.loads(LINTER_CONFIG_PATH.read_text(encoding="utf-8"))


def test_ruff_config_file_exists():
    """Verify linters/ruff.toml file is present."""
    p = LINTER_CONFIG_PATH if LINTER_CONFIG_PATH.exists() else Path("../linters/ruff.toml")
    assert p.is_file(), f"Expected ruff.toml to be a file at {p}"


def test_ruff_target_version_is_python_311(ruff_config: dict):
    """Verify target-version is pinned to Python 3.11 per Layer 4 contract."""
    target = ruff_config.get("target-version")
    assert target == "py311", f"Expected target-version 'py311', got '{target}'"


def test_ruff_line_length_configured(ruff_config: dict):
    """Verify line-length is configured and within reasonable PEP 8 bounds."""
    length = ruff_config.get("line-length")
    assert isinstance(length, int), "line-length must be an integer"
    assert 88 <= length <= 120, f"Expected line-length between 88 and 120, got {length}"


def test_ruff_mandatory_rule_sets_enabled(ruff_config: dict):
    """Verify essential linting rule sets are selected (E, W, F, I, B, UP)."""
    lint = ruff_config.get("lint", {})
    select_rules = set(lint.get("select", []))

    mandatory = {"E", "W", "F", "I", "B", "UP"}
    missing = mandatory - select_rules
    assert not missing, f"Missing mandatory lint rule sets: {missing}"


def test_ruff_format_section_configured(ruff_config: dict):
    """Verify [format] section exists with quote and indent styling."""
    fmt = ruff_config.get("format", {})
    assert fmt, "[format] table must be defined in ruff.toml"
    assert fmt.get("quote-style") in ("double", "single")
    assert fmt.get("indent-style") in ("space", "tab")


def test_ruff_flags_unused_import(tmp_path: Path):
    """Functional test: Verify Ruff actively flags unused import (F401)."""
    dirty_file = tmp_path / "dirty.py"
    dirty_file.write_text("import sys\nimport os\n\nprint(sys.version)\n", encoding="utf-8")

    cfg_arg = str(LINTER_CONFIG_PATH if LINTER_CONFIG_PATH.exists() else Path("../linters/ruff.toml"))
    cmd = ["ruff", "check", "--no-cache", str(dirty_file), "--config", cfg_arg]
    result = subprocess.run(cmd, capture_output=True, text=True)

    assert result.returncode != 0, "Ruff should fail on unused import"
    assert "F401" in result.stdout or "F401" in result.stderr


def test_ruff_flags_unsorted_imports(tmp_path: Path):
    """Functional test: Verify Ruff actively flags unsorted imports (I001)."""
    unsorted_file = tmp_path / "unsorted.py"
    unsorted_file.write_text("import sys\nimport ast\n\nprint(sys.version, ast.__name__)\n", encoding="utf-8")

    cfg_arg = str(LINTER_CONFIG_PATH if LINTER_CONFIG_PATH.exists() else Path("../linters/ruff.toml"))
    cmd = ["ruff", "check", "--no-cache", str(unsorted_file), "--config", cfg_arg]
    result = subprocess.run(cmd, capture_output=True, text=True)

    assert result.returncode != 0, "Ruff should fail on unsorted imports"
    assert "I001" in result.stdout or "I001" in result.stderr
