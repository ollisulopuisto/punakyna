# Punakyna.service - macOS NSSpellServer-sovitin

Suunnitelma: [docs/macos-integration.md](../../../docs/macos-integration.md).

## Tila

- `PunakynaSpellServer.swift` **toteuttaa loopback-HTTP-asiakkaan** ja
  **kääntyy puhtaasti ilman varoituksia** macOS:lla
  (`swiftc -parse-as-library -typecheck -warnings-as-errors` sekä
  täysi binäärikäännös).
  - Lukee sovelluskohtaisen bearer-tunnuksen polusta
    `$PUNAKYNA_CONFIG/tokens/macos-service` (oletus
    `~/.config/punakyna/tokens/macos-service`); hylkää symboliset linkit,
    ei-tavalliset tiedostot, väärät oikeudet (`!= 0o600`) ja liian lyhyet
    tunnukset (`< 32`).
  - Yhteydet vain loopback-osoitteeseen `http://127.0.0.1:<port>/check`
    (`PUNAKYNA_PORT`, oletus `8377`).
  - `URLSessionConfiguration.ephemeral` (ei välimuistia, evästeitä tai
    välityspalvelimia), 2,0 s aikakatkaisu, uudelleenohjausten esto
    (`completionHandler(nil)`) ja 4 Mt:n vastausraja.
  - Ei lokita tarkistettavaa tekstiä eikä tunnusta.
  - `OffsetMap`-muunnokset Python-koodipisteiden (`UnicodeScalarView`) ja
    UTF-16 `NSRange`-alueiden välillä sekä delegaattimetodit
    (`findMisspelledWordIn`, `suggestGuessesForWord`, `checkGrammarIn`)
    on yksikkötestattu (`tests/test_macos_spellserver.py`).
- `Info.plist` on validi Apple plist XML (`fi.punakyna.spellserver`, versio
  `0.1.32`), joka ilmoittaa suomenkielisen (`fi`) `NSSpellServer`- /
  `NSSpellCheckerService`-palvelun.
- **Odottaa vielä manuaalista Mac-vahvistusta (`TODO(Mac)`):** interaktiivista
  macOS Spelling-paneelin ajonaikaista savutestausta ja `checkGrammar`-delegaatin
  käyttäytymistä oikeassa järjestelmänlaajuisessa käyttöliittymässä ei ole
  vielä vahvistettu. Palvelua ei ole asennettu.

## Tyyppitarkistus ja käännös

Tyyppitarkistus (ei luo binääriä):

```sh
swiftc -parse-as-library -typecheck -warnings-as-errors adapters/macos/Punakyna.service/PunakynaSpellServer.swift
```

Käännös suoritettavaksi binääriksi:

```sh
swiftc -parse-as-library -warnings-as-errors adapters/macos/Punakyna.service/PunakynaSpellServer.swift -o Punakyna
```

`Info.plist`-syntaksin tarkistus:

```sh
plutil -lint adapters/macos/Punakyna.service/Info.plist
```
