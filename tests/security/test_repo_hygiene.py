"""No secrets in the repository, and test doubles stay out of the application."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

from conftest import REPO_ROOT

SECRET_PATTERNS = [
    re.compile(r"sk-ant-[A-Za-z0-9_-]{20,}"),
    re.compile(r"sk-[A-Za-z0-9]{32,}"),
    re.compile(r"AIza[0-9A-Za-z_-]{30,}"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
]
FORBIDDEN_NAMES = {".env"}
FORBIDDEN_SUFFIXES = {".keystore", ".jks", ".pem", ".db"}


def repo_files() -> list[Path]:
    """Files git would track: tracked plus untracked-but-not-ignored."""
    out = subprocess.run(  # noqa: S603
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],  # noqa: S607
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return [REPO_ROOT / line for line in out.splitlines() if line]


def test_no_secret_material_in_repo() -> None:
    files = repo_files()
    assert files, "expected git to list repository files"
    offenders: list[str] = []
    for path in files:
        if not path.is_file():
            continue
        if path.name in FORBIDDEN_NAMES or path.suffix in FORBIDDEN_SUFFIXES:
            offenders.append(f"{path.relative_to(REPO_ROOT)} (forbidden file type)")
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        if any(pattern.search(text) for pattern in SECRET_PATTERNS):
            offenders.append(str(path.relative_to(REPO_ROOT)))
    assert offenders == []


def test_env_example_has_names_only() -> None:
    for line in (REPO_ROOT / ".env.example").read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            name, _, value = line.partition("=")
            assert name.isupper()
            assert value == "", f"{name} must not carry a value in .env.example"


def test_application_code_does_not_import_test_doubles() -> None:
    for root in (REPO_ROOT / "nexus", REPO_ROOT / "apps"):
        for path in root.rglob("*.py"):
            source = path.read_text(encoding="utf-8")
            assert "fakes" not in source, path
            assert "FakeProvider" not in source, path
