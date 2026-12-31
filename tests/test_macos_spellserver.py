# -*- coding: utf-8 -*-
"""Tests for the macOS Punakyna.service NSSpellServer adapter."""

import plistlib
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SERVICE_DIR = REPO / "adapters" / "macos" / "Punakyna.service"
SWIFT_FILE = SERVICE_DIR / "PunakynaSpellServer.swift"
INFO_PLIST = SERVICE_DIR / "Info.plist"
README_FILE = SERVICE_DIR / "README.md"


def _load_plist() -> dict:
    assert INFO_PLIST.is_file(), f"Missing {INFO_PLIST}"
    with INFO_PLIST.open("rb") as fh:
        data = plistlib.load(fh)
    assert isinstance(data, dict)
    return data


def test_info_plist_valid_and_required_bundle_keys():
    data = _load_plist()
    assert data["CFBundleIdentifier"] == "fi.punakyna.spellserver"
    assert data["CFBundleName"] == "Punakyna"
    assert data["CFBundleShortVersionString"] == "0.1.32"
    assert data["CFBundleVersion"] == "0.1.32"
    assert (
        isinstance(data["CFBundleExecutable"], str)
        and data["CFBundleExecutable"].strip()
    )
    assert data["CFBundlePackageType"] == "BNDL"
    assert (
        isinstance(data["NSPrincipalClass"], str) and data["NSPrincipalClass"].strip()
    )


def test_info_plist_nsservices_finnish_spell_server():
    data = _load_plist()
    services = data.get("NSServices")
    assert isinstance(services, list) and len(services) >= 1

    finnish_spell_entries = [
        entry
        for entry in services
        if isinstance(entry, dict)
        and "fi" in (entry.get("NSLanguages") or [])
        and (entry.get("NSSpellChecker") or entry.get("NSMessage"))
    ]
    assert finnish_spell_entries, (
        "NSServices must advertise a Finnish ('fi') spell checker entry"
    )

    entry = finnish_spell_entries[0]
    assert entry.get("NSPortName")
    assert entry.get("NSSpellChecker")
    assert entry.get("NSLanguages") == ["fi"]

    # Ensure NSSpellCheckerService / NSSpellServer advertisement is present.
    serialized = repr(entry)
    assert "NSSpellCheckerService" in serialized or "NSSpellServer" in serialized


def test_swift_declares_nsspellserverdelegate_conformance():
    src = SWIFT_FILE.read_text(encoding="utf-8")
    assert "NSSpellServerDelegate" in src
    assert "TODO(Mac)" in src


def test_readme_documents_swiftc_typecheck_and_status():
    text = README_FILE.read_text(encoding="utf-8")
    assert "swiftc -parse-as-library" in text
    assert "-typecheck" in text
    assert "TODO" in text or "odottaa" in text.lower() or "pending" in text.lower()


@pytest.mark.skipif(
    sys.platform != "darwin" or shutil.which("swiftc") is None,
    reason="Requires macOS with swiftc installed",
)
def test_swiftc_parse_as_library_typecheck():
    proc = subprocess.run(
        ["swiftc", "-parse-as-library", "-typecheck", str(SWIFT_FILE)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, (
        f"swiftc failed:\nstdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
    )
    assert "error:" not in proc.stderr.lower()
