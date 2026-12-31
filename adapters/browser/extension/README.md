# Laajennosluonnos (EI TESTATTU SELAIMESSA)

Minimaalinen MV3-luonnos testatun native-isännän ympärille: toimintopainikkeen
klikkaus lähettää valitun tekstin native-isännälle (`include_stats: true`),
kirjaa vastauksen debug-lokiksi konsoliin ja renderöi sivulle kelluvan
`#punakyna-summary`-yhteenvetopaneelin (`role="status"`, `aria-live="polite"`,
sulje-painike `×`).

Paneelin sisältö:
- **Tilastorivi**: `Sanat`, `Virkkeet`, `LIX`, `Lukuaika` sekä `Pitkät (>15)`
  (näytetään kun yli 15 sanan virkkeitä on > 0).
- **Löydökset** (enintään 10 kpl + lukumäärä jäljelle jäävistä): värikoodattu
  vakavuusmerkki (`error`, `warning`, `style`, `info`), säännön tunniste ja
  viesti.
- **Korjausehdotukset**: enintään 3 vihreää korjauslastua per löydös.
- **XSS-suojaus**: kaikki dynaaminen sisältö asetetaan `textContent`-kautta
  (ei `innerHTML`-injektiota).

Puuttuu: inline-korostukset sivuun, kenttäintegraatio (input/textarea/
contenteditable), asetukset, Firefox/Chrome-paketointi, loppukäyttäjän
asennusohje. Edellyttää isäntämanifestin rekisteröinnin (käyttäjän
hyväksynnällä — ks. `../README.md` ja `docs/threat-model.md`).
