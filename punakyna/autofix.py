"""Koneellisesti johdetut korjausehdotukset kieliopintarkistimen osumille.

libvoikko antaa GC-virheelle ehdotuksen osalle koodeista (7 = iso
alkukirjain, 2 = ylimääräinen väli, 3 = väli välimerkin edessä, 8 = toistuva
sana). Tämä moduuli täydentää ne koodit, joissa korjaus on mekaaninen mutta
libvoikko ei ehdota mitään (16 = sidesana virkkeen lopussa), ja estää
ehdotukset, jotka rikkoisivat tekstin: URL-, sähköposti- ja polkutunnistetta
ei koskaan aloiteta isolla alkukirjaimella.

Korjaus kattaa aina saman spanin kuin osuma (tai koodissa 16 sitä
laajemman, jotta myös edeltävä pilkku lähtee), jotta kutsuja voi soveltaa
sen suoraan osuman päälle.
"""
import re
from dataclasses import dataclass, field
from typing import List

# Korjauksen laji; kutsuja voi käyttää tätä päätöksentekoon, näkyvyyteen tai
# siihen, saako korjauksen soveltaa automaattisesti.
FIX_CAPITALIZE = 'capitalize'
FIX_DELETE = 'delete'
FIX_SPACE = 'space'
FIX_DEDUPE = 'dedupe'

_RE_SCHEME = re.compile(r'^[A-Za-z][A-Za-z0-9+.\-]*://')
_RE_EMAIL = re.compile(r'^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$')
_RE_PATH = re.compile(r'^[\w.\-]+(?:/[\w.\-]+)+/?$')
_RE_WWW = re.compile(r'^www\.\S+$', re.IGNORECASE)


@dataclass(slots=True)
class Fix:
    """Yksi mekaaninen korjaus: span alkuperäisessä tekstissä + korvaava teksti."""

    start: int
    end: int
    replacements: List[str] = field(default_factory=list)
    kind: str = ''


def is_token_like(frag):
    """Onko frag URL, sähköpostiosoite, polku tai muu vastaava tunniste.

    Tunnisteen kirjainkotoa ei korjata: se rikkoisi linkin tai komennon.
    """
    if not frag:
        return False
    if _RE_SCHEME.match(frag) or _RE_EMAIL.match(frag) or _RE_WWW.match(frag):
        return True
    return bool(_RE_PATH.match(frag))


def _capitalize(frag):
    if not frag or is_token_like(frag):
        return None
    first = frag[0]
    if not first.islower():
        return None
    return [first.upper() + frag[1:]], FIX_CAPITALIZE


def _single_word(frag):
    parts = frag.split()
    if len(parts) == 2 and parts[0].lower() == parts[1].lower():
        return [parts[0]], FIX_DEDUPE
    return None


def gc_fix(text, code, start, length):
    """Palauta mekaaninen korjaus GC-koodille tai None.

    None tarkoittaa, ettei korjaus ole yksiselitteinen: silloin osuma jää
    selitykseksi ilman ehdotusta, kuten ennenkin.
    """
    end = start + length
    if start < 0 or end > len(text) or end <= start:
        return None
    frag = text[start:end]

    if code == 7:  # sana on kirjoitettava isolla alkukirjaimella
        res = _capitalize(frag)
        return Fix(start, end, *res) if res else None
    if code == 2:  # ylimääräisiä välilyöntejä: yksi välilyönti
        if '\n' in frag:
            return None
        return Fix(start, end, [' '], FIX_SPACE)
    if code == 3:  # väli välimerkin edessä: pois
        stripped = frag.lstrip(' \t')
        if stripped and stripped != frag:
            return Fix(start, end, [stripped], FIX_SPACE)
        return None
    if code == 8:  # sana kahteen kertaan: yksi esiintymä
        res = _single_word(frag)
        return Fix(start, end, *res) if res else None
    if code == 16:  # sidesana virkkeen viimeisenä sanana: poista se
        return _drop_trailing_conjunction(text, start, end)
    return None


def _drop_trailing_conjunction(text, start, end):
    """Poista loppuva sidesana, kun sitä edeltää pilkku, sana tai numero.

    "Osta maitoa, ja." -> "Osta maitoa."  (span 11-15)
    "Minä menen ja."   -> "Minä menen."   (span 10-13)

    Pilkun tapauksessa myös pilkku lähtee. Muun välimerkin perässä korjaus
    ei ole yksiselitteinen: pelkän sidesanan poistaminen jättäisi edellisen
    välimerkin roikkumaan ("Tämä on loppu. Ja." -> "Tämä on loppu..",
    "Osta maitoa; ja." -> "Osta maitoa;."), joten ne osumat jäävät
    selitykseksi ilman ehdotusta.
    """
    s = start
    while s > 0 and text[s - 1] in ' \t':
        s -= 1
    if s == 0:
        return None
    if text[s - 1] == ',':
        s -= 1
        while s > 0 and text[s - 1] in ' \t':
            s -= 1
    elif not text[s - 1].isalnum():
        return None
    return Fix(s, end, [''], FIX_DELETE)
