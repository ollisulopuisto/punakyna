#!/usr/bin/env python3
"""Rakentaa Punakynä.app:n ja DMG:n (macOS, arm64).

Sovellus on itsenäinen: mukana relokoitava Python (python-build-standalone
uv:n kautta), Punakynä, libvoikko riippuvuuksineen ja suomen sanasto.
Contents/MacOS/punakyna on käännetty käynnistin, jota Postilaatikko kutsuu
(`punakyna --serve --port 0 --token-stdin --exit-with-parent`).

Käyttö:
    python3 packaging/macos/build_app.py [--sign IDENTITEETTI] [--skip-sources]

--sign:          codesign-identiteetti (oletus '-' = ad hoc, paikallinen
                 kehitys). CI:ssä Developer ID; silloin myös hardened runtime
                 ja aikaleima, jotta notarointi onnistuu.
--skip-sources:  ei hae vastaavia lähdepaketteja (paikallinen kehitys).
                 Julkaisuun ne haetaan aina (GPL: libvoikko, voikko-fi).

Allekirjoitus tehdään VIIMEISENÄ kaikkien install_name_tool-muutosten
jälkeen (opittu OXT:n kaatumisesta: vanhentuneet sivutiivisteet).
"""
import argparse
import os
import plistlib
import shutil
import subprocess
import sys
import tomllib

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, '..', '..'))
OXT = os.path.join(REPO, 'adapters', 'libreoffice', 'xproofreader')
sys.path.insert(0, OXT)

APP_NAME = 'Punakynä'
BUNDLE_ID = 'io.github.ollisulopuisto.punakyna'
PYTHON_VERSION = '3.13'
# Not needed at runtime: shrinks the app by tens of megabytes.
PRUNE = ['test', 'idlelib', 'tkinter', 'turtledemo', 'ensurepip', 'lib2to3',
         'pydoc_data', '__phello__']


def run(*args, **kw):
    return subprocess.run(list(args), check=True, **kw)


def out(*args):
    return subprocess.run(list(args), check=True, capture_output=True, text=True).stdout.strip()


def standalone_python():
    """Prefix of a relocatable uv-managed CPython (installs it if needed)."""
    run('uv', 'python', 'install', PYTHON_VERSION)
    exe = out('uv', 'python', 'find', '--managed-python', PYTHON_VERSION)
    return os.path.dirname(os.path.dirname(os.path.realpath(exe)))


def copy_python(prefix, dest):
    shutil.copytree(prefix, dest, symlinks=True)
    for sub in ('include', 'share'):
        shutil.rmtree(os.path.join(dest, sub), ignore_errors=True)
    lib = os.path.join(dest, 'lib')
    for name in os.listdir(lib):
        if name.startswith(('tcl', 'tk', 'itcl', 'thread')) or name.startswith('libtcl') or name.startswith('libtk'):
            path = os.path.join(lib, name)
            shutil.rmtree(path) if os.path.isdir(path) else os.remove(path)
    stdlib = os.path.join(lib, 'python' + PYTHON_VERSION)
    for name in PRUNE:
        shutil.rmtree(os.path.join(stdlib, name), ignore_errors=True)
    # The library's own ID still names uv's folder; make it app-relative.
    libpython = os.path.join(lib, f'libpython{PYTHON_VERSION}.dylib')
    if os.path.exists(libpython):
        run('install_name_tool', '-id', f'@executable_path/../lib/libpython{PYTHON_VERSION}.dylib', libpython)
    # python-build-standalone marks itself externally managed; this copy is ours.
    marker = os.path.join(stdlib, 'EXTERNALLY-MANAGED')
    if os.path.exists(marker):
        os.remove(marker)


def install_punakyna(python):
    run('uv', 'pip', 'install', '--python', python, '--no-cache', REPO)


def _list_staged_dylibs(staging_dir):
    """Return sorted regular/symlinked .dylib filenames from staging_dir."""
    return [
        name for name in sorted(os.listdir(staging_dir))
        if name.endswith('.dylib') and os.path.isfile(os.path.join(staging_dir, name))
    ]


def stage_voikko(dest, skip_sources):
    """libvoikko + dependency closure from Homebrew, the dictionary, licences."""
    import ci_collect_macos as collect
    import bundle_native as native
    if skip_sources:
        libs = collect.stage_dylibs()
    else:
        # Release: collect.main() stages dylibs, fetches every bundled
        # component's source package (dist/corresponding-sources/, attached
        # to the release for GPL compliance), and writes SOURCES.txt. It also
        # invokes bundle_native.py into the unused LO bundle/ dir because
        # ci_collect_macos.py owns the brew-package license mapping; calling it
        # once here avoids a redundant stage_dylibs() pass and duplication.
        collect.main()
        libs = _list_staged_dylibs(collect.STAGING_LIBS)
    lib_dir = os.path.join(dest, 'lib')
    os.makedirs(lib_dir, exist_ok=True)
    for name in libs:
        shutil.copyfile(os.path.join(collect.STAGING_LIBS, name), os.path.join(lib_dir, name))
    native._macos_fixups(lib_dir)
    native._macos_verify(lib_dir)
    prefix = collect.brew_prefix('libvoikko')
    dict_src = os.path.join(prefix, 'lib', 'voikko')
    if not os.path.isdir(os.path.join(dict_src, '5')):
        dict_src = os.path.join(prefix, 'share', 'voikko')
    shutil.copytree(os.path.realpath(dict_src), os.path.join(dest, 'dict'))
    licences = os.path.join(dest, 'licenses')
    if skip_sources:
        os.makedirs(licences, exist_ok=True)
        with open(os.path.join(licences, 'DEVELOPMENT-BUILD.txt'), 'w') as f:
            f.write('Kehitysversio: lähdepaketteja ja lisenssejä ei koottu (--skip-sources).\n'
                    'Julkaisuversio sisältää ne (libvoikko, hfstospell ja riippuvuudet, voikko-fi).\n')
    else:
        shutil.copytree(collect.STAGING_LIC, licences, dirs_exist_ok=True)
    return libs


def precompile(python_dir):
    """Bytecode is written now, before signing; at run time Python gets -B."""
    run(os.path.join(python_dir, 'bin', 'python3'), '-I', '-m', 'compileall', '-q', '-j', '0',
        os.path.join(python_dir, 'lib'), stdout=subprocess.DEVNULL)


def build_launcher(dest):
    run('clang', '-O2', '-arch', 'arm64', '-mmacosx-version-min=12.0',
        os.path.join(HERE, 'launcher.c'), '-o', dest)


def write_info_plist(contents, version):
    info = {
        'CFBundleName': APP_NAME,
        'CFBundleDisplayName': APP_NAME,
        'CFBundleIdentifier': BUNDLE_ID,
        'CFBundleExecutable': 'punakyna',
        'CFBundlePackageType': 'APPL',
        'CFBundleShortVersionString': version,
        'CFBundleVersion': version,
        'LSMinimumSystemVersion': '12.0',
        # No Dock icon or menu: Punakynä runs only when another app starts it.
        'LSUIElement': True,
        'NSHumanReadableCopyright': 'GPL-3.0-or-later; ks. Resources/voikko/licenses',
    }
    with open(os.path.join(contents, 'Info.plist'), 'wb') as f:
        plistlib.dump(info, f)


def macho_files(root):
    found = []
    for dirpath, _, files in os.walk(root):
        for name in files:
            path = os.path.join(dirpath, name)
            if os.path.islink(path):
                continue
            with open(path, 'rb') as f:
                magic = f.read(4)
            if magic in (b'\xcf\xfa\xed\xfe', b'\xca\xfe\xba\xbe', b'\xfe\xed\xfa\xcf'):
                found.append(path)
    return found


def sign(app, identity):
    """Sign every Mach-O inside-out, then the bundle, then verify."""
    release = identity != '-'
    common = ['--force', '--sign', identity]
    if release:
        common += ['--options', 'runtime', '--timestamp']
    else:
        common += ['--timestamp=none']
    main = os.path.join(app, 'Contents', 'MacOS', 'punakyna')
    inner = [p for p in macho_files(app) if p != main]
    # Deepest first, so a library is signed before anything that embeds it.
    for path in sorted(inner, key=lambda p: p.count(os.sep), reverse=True):
        run('codesign', *common, path)
    run('codesign', *common, main)
    run('codesign', *common, app)
    run('codesign', '--verify', '--deep', '--strict', '--verbose=2', app)


def make_dmg(app, dmg):
    staging = os.path.join(os.path.dirname(dmg), 'dmg-root')
    shutil.rmtree(staging, ignore_errors=True)
    os.makedirs(staging)
    shutil.copytree(app, os.path.join(staging, os.path.basename(app)), symlinks=True)
    os.symlink('/Applications', os.path.join(staging, 'Applications'))
    if os.path.exists(dmg):
        os.remove(dmg)
    run('hdiutil', 'create', '-volname', APP_NAME, '-srcfolder', staging, '-ov', '-format', 'UDZO', dmg)
    shutil.rmtree(staging)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--sign', default='-', help="codesign-identiteetti (oletus '-' = ad hoc)")
    parser.add_argument('--skip-sources', action='store_true', help='ei lähdepaketteja (kehitysversio)')
    parser.add_argument('--out', default=os.path.join(REPO, 'dist', 'macos'))
    parser.add_argument('--no-dmg', action='store_true')
    args = parser.parse_args()
    if sys.platform != 'darwin':
        sys.exit('Punakynä.app rakennetaan macOS:ssä.')

    with open(os.path.join(REPO, 'pyproject.toml'), 'rb') as f:
        version = tomllib.load(f)['project']['version']
    app = os.path.join(args.out, APP_NAME + '.app')
    shutil.rmtree(app, ignore_errors=True)
    contents = os.path.join(app, 'Contents')
    resources = os.path.join(contents, 'Resources')
    os.makedirs(os.path.join(contents, 'MacOS'))
    os.makedirs(resources)

    python_dir = os.path.join(resources, 'python')
    copy_python(standalone_python(), python_dir)
    install_punakyna(os.path.join(python_dir, 'bin', 'python3'))
    precompile(python_dir)
    libs = stage_voikko(os.path.join(resources, 'voikko'), args.skip_sources)
    build_launcher(os.path.join(contents, 'MacOS', 'punakyna'))
    write_info_plist(contents, version)
    sign(app, args.sign)
    print('Rakennettu:', app, '- natiivikirjastot:', ', '.join(libs))
    if not args.no_dmg:
        dmg = os.path.join(args.out, f'Punakyna-{version}-macos-arm64.dmg')
        make_dmg(app, dmg)
        print('DMG:', dmg)


if __name__ == '__main__':
    main()
