# Punakynä for LibreOffice

## Install and update (Apple-silicon Mac)

1. Download `punakyna-full-macos.oxt` from the
   [latest release](https://github.com/ollisulopuisto/punakyna/releases/latest)
   and open it, or add it in Tools > Extensions. Restart LibreOffice.
   Everything the checker needs is inside the package: engine, Finnish
   dictionary and native libraries. No Homebrew, terminal, accounts or setup.
2. Write in Finnish: the text's language must be Finnish, which a
   Finnish-locale document already is. Try `Me olen likaisia.` with F7 — the
   suggestion is `olen` → `olemme`. The same fixes appear in the right-click
   menu and as underlines while you type.
3. Later versions: Tools > Extensions > **Check for Updates**. LibreOffice's own
   automatic update check, if enabled, looks at extensions too. It asks before
   installing; nothing is replaced silently.

Updates come from a small feed file, `punakyna.update.xml`, on the fixed
`update-feed` release. The release workflow rewrites it after each publication.
Test builds from before 0.1.12 point to an older address and must be replaced by hand once.

## Upgrading from the old server-based extension

For installs older than 0.1.33 that used a manually started server:

1. Stop the old Punakynä server with Ctrl+C, or restart the Mac. This one-time
   cleanup prevents server fallback from hiding a bundled engine failure.
2. Remove the old Punakynä extension in Tools > Extension Manager, quit
   LibreOffice completely, then add `punakyna-full-macos.oxt`.

## What is verified, and what is not

The Apple-silicon OXT bundles the Python engine, arm64 native libraries,
Finnish dictionary and component license texts. Intel Macs are not covered.

Verified in CI on every release: the bundled engine loads and checks text
standalone with no Homebrew fallback, and in a real LibreOffice.app on a
GitHub macOS runner the extension installs, is called through UNO, produces
the expected suggestion, applies a correction programmatically, and reports
version updates. Not verified: the F7 dialog, visible underlines and applying
a fix through the UI on a user's own Mac.

The extension prefers the local engine and can fall back to a configured
loopback server. `PUNAKYNA_LO_MODE=local` forces local mode;
`PUNAKYNA_LO_MODE=server` forces the legacy server path. Text stays local.
Background grammar underlines may still require an enabled Finnish spelling
provider in LibreOffice. Installing Voikko can replace the configured Finnish
proofreader list: re-enable Punakynä in Writing Aids if needed.

## Build and source distribution

`make_oxt.py` packs the engine and, when present, the `bundle/` staging tree.
`ci_collect_macos.py` and `bundle_native.py` collect the pinned sources,
licenses, native library closure and dictionary, then relink and check the
closure. See `SOURCES-README.md`. Distribute the corresponding-source archive
alongside the OXT. Do not treat short-lived Actions artifacts as permanent
source distribution.

`.github/workflows/release.yml` builds, tests and publishes the OXT with every
release. `build-full-oxt.yml` run by hand makes a draft test candidate. Neither uses
Actions artifacts or cache: files pass through a draft GitHub release.

### Rebuilding `voikko-fi` 2.6 from source (upstream reference)

CI here does **not** re-compile `voikko-fi` from source: it copies the
dictionary installed by Homebrew's `libvoikko` formula and distributes the
pinned corresponding-source tarball alongside the package. To rebuild the
unweighted VFST dictionary from the upstream `voikko-fi 2.6` source archive:

- **Dependencies:** `libvoikko` installed first (provides `voikkovfstc`),
  `foma` (the lexical compiler CLI; headers/libs not required), `python3`,
  and GNU `make`.
- **Build & install:**

  ```sh
  make vvfst
  make vvfst-install DESTDIR=/path/to/voikko-root
  ```

- **Output layout:** format 5 dictionary under `5/mor-standard` (matching
  `bundle/native/dict/5/mor-standard` in the OXT and `Resources/voikko/dict/5/mor-standard`
  in `Punakynä.app`).

## Legacy developer server path

For development only: install libvoikko and its Finnish dictionary, run
`python -m punakyna --serve`, enroll with
`python -m punakyna --enroll-app libreoffice`, build with `make_oxt.py`, and
install the resulting OXT. The server preflight checks native engine setup at
startup. This is not the normal bundled-package installation flow.

## macOS crash/signature regression gate

The first bundled test build failed in LibreOffice 26.8.2.2 on macOS 15.8.1:
CODESIGNING / Invalid Page during ctypes dlopen. Relinking had invalidated
the embedded signatures. All final dylibs must now be ad-hoc signed AFTER
load-command edits, pass strict codesign verification, and pass the final
OXT's cross-platform CodeDirectory page-hash check. Do not bypass OS signing
checks or modify LibreOffice.app to work around a bad package.

On a real arm64 Mac, run `test_macos_host.py --oxt <finished.oxt>
--uno-python <Python-with-LibreOffice-uno>`. It uses a disposable profile,
refuses an existing server on 8377, forces local mode, inserts the regression
text, waits for background checking, calls the real proofreader through UNO,
applies a suggestion programmatically and checks document text/process
survival. The number in the test is a dummy. This harness is NOT a simulation
and refuses other platforms. It needs a real LibreOffice/UNO Python setup.

Before delivery, additionally verify in the actual Mac GUI: visible Finnish
grammar underline, F7 suggestion, and applying the suggestion through the UI.
The harness's programmatic replacement does not prove these UI interactions.
Record OXT SHA-256, macOS/LibreOffice versions, exact commands and outcomes.
Unrun tests are not passes.


The workflow uses the standard public-repository arm64 macos-15 runner, installs the
actual LibreOffice host, runs the signature/engine/UNO-host gates, and stages
successful files in a draft GitHub release. A failed host gate stops before the
upload, and `release.yml` then publishes nothing. GUI validation remains manual.
