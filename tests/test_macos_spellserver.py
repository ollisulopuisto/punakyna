# -*- coding: utf-8 -*-
"""Tests for the macOS Punakyna.service NSSpellServer adapter."""

import http.server
import json
import os
import plistlib
import re
import shutil
import subprocess
import sys
import threading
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
        [
            "swiftc",
            "-parse-as-library",
            "-typecheck",
            "-warnings-as-errors",
            str(SWIFT_FILE),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, (
        f"swiftc failed:\nstdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
    )
    assert "error:" not in proc.stderr.lower()


def _swift_source_without_main() -> str:
    src = SWIFT_FILE.read_text(encoding="utf-8")
    # Strip the @main entry point so a test harness can link the real types directly.
    stripped = re.sub(r"@main\s+struct\s+PunakynaServiceMain\s*\{.*\}\s*$", "", src, flags=re.S)
    return stripped


def _compile_harness(tmp_path: Path, main_swift: str) -> Path:
    lib_file = tmp_path / "PunakynaSpellServerNoMain.swift"
    harness_file = tmp_path / "Harness.swift"
    binary = tmp_path / "harness"
    lib_file.write_text(_swift_source_without_main(), encoding="utf-8")
    wrapped = (
        "import Foundation\n\n"
        "@main\n"
        "struct HarnessMain {\n"
        "    static func main() throws {\n"
        + main_swift.replace("import Foundation", "")
        + "\n    }\n}\n"
    )
    harness_file.write_text(wrapped, encoding="utf-8")
    proc = subprocess.run(
        [
            "swiftc",
            "-parse-as-library",
            "-warnings-as-errors",
            str(lib_file),
            str(harness_file),
            "-o",
            str(binary),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, (
        f"swiftc harness failed:\nstdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
    )
    return binary


def test_security_invariants_and_no_dummy_todo_stubs():
    src = SWIFT_FILE.read_text(encoding="utf-8")

    # No TODO(Mac) stub returning dummy NSNotFound or nil unconditionally.
    assert "return NSRange(location: NSNotFound, length: 0)  // TODO(Mac)" not in src
    assert "return nil  // TODO(Mac)" not in src
    assert "TODO(Mac): toteuta" not in src

    # Loopback-only HTTP client invariants.
    assert "127.0.0.1" in src
    assert "PUNAKYNA_PORT" in src
    assert "URLSessionConfiguration.ephemeral" in src
    assert "connectionProxyDictionary = [:]" in src
    assert "httpShouldSetCookies = false" in src
    assert "willPerformHTTPRedirection" in src
    assert "completionHandler(nil)" in src

    # Token validation invariants (0o600, macos-service, PUNAKYNA_CONFIG).
    assert "PUNAKYNA_CONFIG" in src
    assert "macos-service" in src
    assert "0o600" in src
    assert "S_IFLNK" in src or "O_NOFOLLOW" in src

    # Grammar dictionary keys matching NSSpellServer.h.
    assert "NSGrammarRange" in src
    assert "NSGrammarUserDescription" in src
    assert "NSGrammarCorrections" in src

    # Zero text/token logging.
    for forbidden in ("NSLog(", "os_log(", "Logger(", "print("):
        assert forbidden not in src, f"Unexpected logging call {forbidden} in {SWIFT_FILE}"


@pytest.mark.skipif(
    sys.platform != "darwin" or shutil.which("swiftc") is None,
    reason="Requires macOS with swiftc installed",
)
def test_swiftc_compiles_binary(tmp_path):
    binary = tmp_path / "Punakyna"
    proc = subprocess.run(
        [
            "swiftc",
            "-parse-as-library",
            "-warnings-as-errors",
            str(SWIFT_FILE),
            "-o",
            str(binary),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, (
        f"swiftc compile failed:\nstdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
    )
    assert binary.is_file() and os.access(binary, os.X_OK)


def _utf16_range(text: str, start: int, end: int) -> tuple[int, int]:
    loc = len(text[:start].encode("utf-16-le")) // 2
    length = len(text[start:end].encode("utf-16-le")) // 2
    return (loc, length)


@pytest.mark.skipif(
    sys.platform != "darwin" or shutil.which("swiftc") is None,
    reason="Requires macOS with swiftc installed",
)
def test_offset_map_utf16_and_scalar_roundtrip(tmp_path):
    cases = [
        ("hello world", 6, 11),
        ("Äiti söi jääkaapista", 0, 4),
        ("Äiti söi jääkaapista", 9, 20),
        ("a\u0308iti", 0, 2),
        ("a\u0308iti", 2, 5),
        ("Hei 🎉 maailma", 4, 5),
        ("Hei 🎉 maailma", 6, 13),
        ("Hän 🎉 osti 🚀 omenaa", 11, 12),
        ("Hän 🎉 osti 🚀 omenaa", 13, 19),
        ("👨\u200d💻 koodaa", 0, 3),
        ("👨\u200d💻 koodaa", 4, 10),
        ("tyhjä", 3, 3),
    ]
    payload = [
        {"text": t, "start": s, "end": e, "expLoc": _utf16_range(t, s, e)[0], "expLen": _utf16_range(t, s, e)[1]}
        for (t, s, e) in cases
    ]
    payload_file = tmp_path / "cases.json"
    payload_file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    harness = """
import Foundation

struct Case: Decodable {
    let text: String
    let start: Int
    let end: Int
    let expLoc: Int
    let expLen: Int
}

func fail(_ msg: String) -> Never {
    fputs("FAIL: \\(msg)\\n", stderr)
    exit(1)
}

let url = URL(fileURLWithPath: CommandLine.arguments[1])
let data = try Data(contentsOf: url)
let cases = try JSONDecoder().decode([Case].self, from: data)

for c in cases {
    guard let r = OffsetMap.nsRange(in: c.text, scalarStart: c.start, scalarEnd: c.end) else {
        fail("nil nsRange for (\\(c.start), \\(c.end)) in \\(c.text)")
    }
    if r.location != c.expLoc || r.length != c.expLen {
        fail("nsRange mismatch for \\(c.text) [\\(c.start)..<\\(c.end)]: got {\\(r.location), \\(r.length)} want {\\(c.expLoc), \\(c.expLen)}")
    }
    guard let back = OffsetMap.scalarRange(in: c.text, nsRange: r) else {
        fail("nil scalarRange for {\\(r.location), \\(r.length)} in \\(c.text)")
    }
    if back.start != c.start || back.end != c.end {
        fail("scalarRange mismatch for \\(c.text): got (\\(back.start), \\(back.end)) want (\\(c.start), \\(c.end))")
    }
}

// Bounds & error cases
if OffsetMap.nsRange(in: "abc", scalarStart: -1, scalarEnd: 1) != nil { fail("negative start accepted") }
if OffsetMap.nsRange(in: "abc", scalarStart: 2, scalarEnd: 1) != nil { fail("reversed range accepted") }
if OffsetMap.nsRange(in: "abc", scalarStart: 0, scalarEnd: 4) != nil { fail("out-of-bounds end accepted") }
if OffsetMap.scalarRange(in: "a🎉b", nsRange: NSRange(location: 2, length: 1)) != nil {
    fail("mid-surrogate split accepted")
}
if OffsetMap.scalarRange(in: "abc", nsRange: NSRange(location: NSNotFound, length: 0)) != nil {
    fail("NSNotFound accepted")
}
exit(0)
"""
    binary = _compile_harness(tmp_path, harness)
    proc = subprocess.run([str(binary), str(payload_file)], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"Offset harness failed:\nstdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"


@pytest.mark.skipif(
    sys.platform != "darwin" or shutil.which("swiftc") is None,
    reason="Requires macOS with swiftc installed",
)
def test_token_store_enforces_0600_symlink_and_length(tmp_path):
    valid_token = "a" * 43
    valid_file = tmp_path / "valid"
    valid_file.write_text(valid_token + "\n", encoding="utf-8")
    os.chmod(valid_file, 0o600)

    bad_perm = tmp_path / "bad_perm"
    bad_perm.write_text(valid_token + "\n", encoding="utf-8")
    os.chmod(bad_perm, 0o644)

    symlink_file = tmp_path / "link"
    os.symlink(valid_file, symlink_file)

    short_file = tmp_path / "short"
    short_file.write_text("short\n", encoding="utf-8")
    os.chmod(short_file, 0o600)

    missing_file = tmp_path / "missing"

    harness = """
import Foundation

func expect(_ cond: Bool, _ msg: String) {
    if !cond {
        fputs("FAIL: \\(msg)\\n", stderr)
        exit(1)
    }
}

let args = CommandLine.arguments
expect(TokenStore.readToken(at: args[1]) == String(repeating: "a", count: 43), "valid 0o600 rejected")
expect(TokenStore.readToken(at: args[2]) == nil, "0o644 token accepted")
expect(TokenStore.readToken(at: args[3]) == nil, "symlink token accepted")
expect(TokenStore.readToken(at: args[4]) == nil, "short token accepted")
expect(TokenStore.readToken(at: args[5]) == nil, "missing token accepted")
exit(0)
"""
    binary = _compile_harness(tmp_path, harness)
    proc = subprocess.run(
        [str(binary), str(valid_file), str(bad_perm), str(symlink_file), str(short_file), str(missing_file)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"TokenStore harness failed:\nstdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"


@pytest.mark.skipif(
    sys.platform != "darwin" or shutil.which("swiftc") is None,
    reason="Requires macOS with swiftc installed",
)
def test_loopback_delegate_http_and_redirect_refusal(tmp_path):
    token = "t" * 44
    cfg_dir = tmp_path / "cfg"
    tokens_dir = cfg_dir / "tokens"
    tokens_dir.mkdir(parents=True)
    tok_path = tokens_dir / "macos-service"
    tok_path.write_text(token + "\n", encoding="utf-8")
    os.chmod(tok_path, 0o600)

    received: list[dict] = []
    redirect_hits: list[str] = []

    class RedirectTargetHandler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            redirect_hits.append(self.path)
            self.send_response(200)
            self.end_headers()

        def do_GET(self):
            redirect_hits.append(self.path)
            self.send_response(200)
            self.end_headers()

        def log_message(self, format, *args):
            pass

    target_srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), RedirectTargetHandler)
    target_port = target_srv.server_address[1]
    threading.Thread(target=target_srv.serve_forever, daemon=True).start()

    mode = {"value": "normal"}

    class MockHandler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            received.append({
                "path": self.path,
                "auth": self.headers.get("Authorization"),
                "ctype": self.headers.get("Content-Type"),
                "body": body,
            })
            if mode["value"] == "redirect":
                self.send_response(302)
                self.send_header("Location", f"http://127.0.0.1:{target_port}/steal")
                self.end_headers()
                return
            if not body.get("use_rules") and body.get("use_spelling") and not body.get("use_suggest"):
                # "Hän 🎉 koirra" -> codepoint 6..12, UTF-16 7..13 (loc=7, len=6)
                suggs = [{
                    "rule": "SPELL",
                    "category": "spelling",
                    "severity": "error",
                    "start": 6,
                    "end": 12,
                    "message": "Tuntematon sana",
                    "replacements": [],
                }]
            elif not body.get("use_rules") and body.get("use_spelling") and body.get("use_suggest"):
                suggs = [{
                    "rule": "SPELL",
                    "category": "spelling",
                    "severity": "error",
                    "start": 0,
                    "end": len(body["text"]),
                    "message": "Tuntematon sana",
                    "replacements": ["koira", "koiran"],
                }]
            else:
                suggs = [{
                    "rule": "TEST_GRAMMAR",
                    "category": "grammar",
                    "severity": "warning",
                    "start": 4,
                    "end": 10,
                    "message": "Kielioppihuomautus",
                    "replacements": ["korjaus"],
                }]
            out = json.dumps({"suggestions": suggs}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        def log_message(self, format, *args):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), MockHandler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    try:
        harness = """
import Foundation

func expect(_ cond: Bool, _ msg: String) {
    if !cond {
        fputs("FAIL: \\(msg)\\n", stderr)
        exit(1)
    }
}

let mode = CommandLine.arguments[1]
let delegate = PunakynaSpellDelegate()
let server = NSSpellServer()

if mode == "normal" {
    var wc = 0
    // Non-Finnish language must not trigger request
    let skipped = delegate.spellServer(server, findMisspelledWordIn: "koirra", language: "en", wordCount: &wc, countOnly: false)
    expect(skipped.location == NSNotFound && wc == -1, "non-Finnish not skipped")

    let r = delegate.spellServer(server, findMisspelledWordIn: "Hän 🎉 koirra", language: "fi_FI", wordCount: &wc, countOnly: false)
    expect(r.location == 7 && r.length == 6 && wc == -1, "bad spell range: {\\(r.location), \\(r.length)}")

    let guesses = delegate.spellServer(server, suggestGuessesForWord: "koirra", inLanguage: "fi-FI")
    expect(guesses == ["koira", "koiran"], "bad guesses: \\(String(describing: guesses))")

    var details: NSArray? = nil
    let gr = delegate.spellServer(server, checkGrammarIn: "Hän 🎉 koirra", language: "fi", details: &details)
    expect(gr.location == 4 && gr.length == 7, "bad grammar range: {\\(gr.location), \\(gr.length)}")
    guard let arr = details, arr.count == 1, let dict = arr[0] as? [String: Any] else {
        expect(false, "missing grammar details")
        exit(1)
    }
    let subVal = dict[NSGrammarRange] as? NSValue
    expect(subVal?.rangeValue.location == 0 && subVal?.rangeValue.length == 7, "bad NSGrammarRange")
    expect(dict[NSGrammarUserDescription] as? String == "Kielioppihuomautus", "bad NSGrammarUserDescription")
    expect(dict[NSGrammarCorrections] as? [String] == ["korjaus"], "bad NSGrammarCorrections")
} else if mode == "redirect" {
    var wc = 0
    let r = delegate.spellServer(server, findMisspelledWordIn: "Hän 🎉 koirra", language: "fi", wordCount: &wc, countOnly: false)
    expect(r.location == NSNotFound, "redirect should return NSNotFound")
}
exit(0)
"""
        binary = _compile_harness(tmp_path, harness)
        env = os.environ.copy()
        env["PUNAKYNA_CONFIG"] = str(cfg_dir)
        env["PUNAKYNA_PORT"] = str(port)

        p1 = subprocess.run([str(binary), "normal"], env=env, capture_output=True, text=True, check=False)
        assert p1.returncode == 0, f"normal mode failed:\nstdout:\n{p1.stdout}\nstderr:\n{p1.stderr}"
        assert len(received) == 3
        for req in received:
            assert req["path"] == "/check"
            assert req["auth"] == f"Bearer {token}"
            assert req["ctype"] == "application/json"
        assert received[0]["body"] == {
            "text": "Hän 🎉 koirra",
            "use_rules": False,
            "use_spelling": True,
            "use_suggest": False,
        }
        assert received[1]["body"] == {
            "text": "koirra",
            "use_rules": False,
            "use_spelling": True,
            "use_suggest": True,
        }
        assert received[2]["body"] == {
            "text": "Hän 🎉 koirra",
            "use_rules": True,
            "use_spelling": False,
            "use_suggest": True,
        }

        mode["value"] = "redirect"
        p2 = subprocess.run([str(binary), "redirect"], env=env, capture_output=True, text=True, check=False)
        assert p2.returncode == 0, f"redirect mode failed:\nstdout:\n{p2.stdout}\nstderr:\n{p2.stderr}"
        assert redirect_hits == [], f"Bearer token leaked on redirect: {redirect_hits}"
    finally:
        srv.shutdown()
        srv.server_close()
        target_srv.shutdown()
        target_srv.server_close()


@pytest.mark.skipif(
    sys.platform != "darwin" or shutil.which("swiftc") is None,
    reason="Requires macOS with swiftc installed",
)
def test_stopped_server_returns_not_found_gracefully(tmp_path):
    token = "s" * 44
    cfg_dir = tmp_path / "cfg"
    tokens_dir = cfg_dir / "tokens"
    tokens_dir.mkdir(parents=True)
    tok_path = tokens_dir / "macos-service"
    tok_path.write_text(token + "\n", encoding="utf-8")
    os.chmod(tok_path, 0o600)

    # Pick an unbound loopback port
    import socket

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        closed_port = s.getsockname()[1]

    harness = """
import Foundation
let delegate = PunakynaSpellDelegate()
let server = NSSpellServer()
var wc = 0
let r = delegate.spellServer(server, findMisspelledWordIn: "koirra", language: "fi", wordCount: &wc, countOnly: false)
if r.location != NSNotFound || wc != -1 { exit(1) }
if delegate.spellServer(server, suggestGuessesForWord: "koirra", inLanguage: "fi") != nil { exit(2) }
var details: NSArray? = nil
let gr = delegate.spellServer(server, checkGrammarIn: "Hei maailma", language: "fi", details: &details)
if gr.location != NSNotFound { exit(3) }
exit(0)
"""
    binary = _compile_harness(tmp_path, harness)
    env = os.environ.copy()
    env["PUNAKYNA_CONFIG"] = str(cfg_dir)
    env["PUNAKYNA_PORT"] = str(closed_port)
    proc = subprocess.run([str(binary)], env=env, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"stopped server test failed (rc={proc.returncode}): {proc.stderr}"
