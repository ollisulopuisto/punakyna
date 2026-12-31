#!/usr/bin/env python3
"""Download/import Kotus Nykysuomen sanalista (CC BY 4.0) outside git and test compounds.

Usage:
  uv run python scripts/import_kotus.py
  uv run python scripts/import_kotus.py --file /path/to/nykysuomensanalista2024.txt
  uv run python scripts/import_kotus.py --check-text "Tämä suomenkieli toimii." --json
  uv run python scripts/import_kotus.py --check-file teksti.txt --include-splits
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from punakyna import kotus  # noqa: E402


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description='Kotus Nykysuomen sanalista (CC BY 4.0) -tuonti ja yhdyssanaprototyyppi.'
    )
    p.add_argument('--file', help='Paikallinen Kotus TSV/TXT-tiedosto (muuten ladataan verkosta)')
    p.add_argument('--out-dir', help='Kohdehakemisto git-repon ulkopuolella (oletus: $PUNAKYNA_DATA/kotus tai ~/.cache/punakyna/kotus)')
    p.add_argument('--url', default=kotus.KOTUS_2024_URL, help='Latausosoite')
    p.add_argument('--sha256', default=kotus.KOTUS_2024_SHA256, help='Odotettu SHA-256-tarkistussumma')
    p.add_argument('--no-verify-sha256', action='store_true', help='Ohita SHA-256-tarkistus (esim. synteettinen testitiedosto)')
    p.add_argument('--allow-repo-path', action='store_true', help='Salli kirjoitus git-repon sisään (ei suositella)')
    p.add_argument('--check-text', help='Tarkista annettu teksti aiemmin tuodulla Kotus-hakemistolla')
    p.add_argument('--check-file', help='Tarkista tiedosto aiemmin tuodulla Kotus-hakemistolla')
    p.add_argument('--include-splits', action='store_true', help='Ota mukaan myös erilleen kirjoitettujen yhdyssanojen prototyyppihaku')
    p.add_argument('--json', action='store_true', help='Tulosta koneluettava JSON')
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        if args.check_text is not None or args.check_file is not None:
            lex = kotus.load_kotus_index(args.out_dir)
            text = (
                Path(args.check_file).read_text(encoding='utf-8')
                if args.check_file is not None
                else args.check_text
            )
            suggs = kotus.check_compounds_kotus(
                text, lex, include_splits=args.include_splits
            )
            if args.json:
                print(json.dumps({
                    'metadata': lex.metadata,
                    'findings': [
                        {
                            'rule': s.rule,
                            'category': s.category,
                            'severity': s.severity,
                            'start': s.start,
                            'end': s.end,
                            'text': text[s.start:s.end],
                            'message': s.message,
                            'replacements': s.replacements,
                        }
                        for s in suggs
                    ],
                }, ensure_ascii=False, indent=2))
            else:
                for s in suggs:
                    repl = f' -> {", ".join(s.replacements)}' if s.replacements else ''
                    print(f'{s.rule} [{s.start}:{s.end}] {text[s.start:s.end]!r}{repl}')
                print(f'Yhteensä: {len(suggs)} havaintoa ({lex.metadata.get("license", "CC BY 4.0")})')
            return 0

        meta = kotus.import_kotus(
            target_dir=args.out_dir,
            source_file=args.file,
            url=args.url,
            expected_sha256=args.sha256,
            verify_sha256=not args.no_verify_sha256,
            allow_repo_path=args.allow_repo_path,
        )
        if args.json:
            print(json.dumps(meta, ensure_ascii=False, indent=2))
        else:
            print(f'Tuotu Kotus-sanasto ({meta["license"]}): {meta["headword_count"]} hakusanaa, '
                  f'{meta["apart_pair_count"]} erilleen kirjoitettavaa paria.')
            print(f'SHA-256: {meta["sha256"]}')
            print(f'Lähdeviite: {meta["attribution"]}')
        return 0
    except (OSError, ValueError) as exc:
        print(f'Virhe: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
