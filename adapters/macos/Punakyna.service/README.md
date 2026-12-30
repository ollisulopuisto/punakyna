# Punakyna.service - macOS NSSpellServer-sovitin

Suunnitelma: [docs/macos-integration.md](../../../docs/macos-integration.md).

## Tila

- `PunakynaSpellServer.swift` **tyyppitarkistuu puhtaasti** macOS:lla
  (`swiftc -parse-as-library -typecheck`).
- `Info.plist` on validi Apple plist XML (`fi.punakyna.spellserver`, versio
  `0.1.32`), joka ilmoittaa suomenkielisen (`fi`) `NSSpellServer`- /
  `NSSpellCheckerService`-palvelun.
- **Odottaa vielä manuaalista Mac-vahvistusta (`TODO(Mac)`):** delegaatti on
  vielä runko (HTTP-kutsut paikalliseen `127.0.0.1:8377/check`-rajapintaan
  bearer-tunnuksella ja UTF-16 `NSRange`-muunnokset toteuttamatta), eikä
  interaktiivista macOS Spelling-paneelin ajonaikaista testausta tai
  `checkGrammar`-delegaatin tukea nyky-macOS:lla ole vielä vahvistettu.
  Palvelua ei ole asennettu.

## Tyyppitarkistus ja käännös

Tyyppitarkistus (ei luo binääriä):

```sh
swiftc -parse-as-library -typecheck adapters/macos/Punakyna.service/PunakynaSpellServer.swift
```

Käännös suoritettavaksi binääriksi:

```sh
swiftc -parse-as-library adapters/macos/Punakyna.service/PunakynaSpellServer.swift -o Punakyna
```

`Info.plist`-syntaksin tarkistus:

```sh
plutil -lint adapters/macos/Punakyna.service/Info.plist
```
