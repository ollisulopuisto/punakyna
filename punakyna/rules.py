"""Tarkat säännöt: virheet, joita libvoikko VFST-morfologialla ei havaita.

Tarkkuus (vähän vääriä hälytyksiä) on tärkeämpää kuin herkkyys.
"""
import re
import sys
from dataclasses import dataclass, field
from typing import List

from .voikko_compat import Token


@dataclass(slots=True)
class Suggestion:
    rule: str
    category: str           # 'spelling' | 'grammar' | 'style'
    severity: str           # 'error' | 'warning' | 'style' | 'info'
    start: int              # merkkisijainti alkuperäisessä tekstissä
    end: int
    message: str
    replacements: List[str] = field(default_factory=list)


@dataclass(slots=True)
class _Tok:
    text: str
    start: int
    end: int
    ttype: object

    @property
    def is_word(self):
        return self.ttype == Token.WORD

    @property
    def lower(self):
        return self.text.lower()


class _Ctx:
    """Lausekohtainen esilaskettu konteksti säännöille."""
    __slots__ = ('text', 'off', 'words', 'low', 'wset', 'gaps', 'empty', 'voikko', 'cache', 'before', 'out')

    def __init__(self, text, off, words, voikko, cache, before=''):
        self.text, self.off, self.words = text, off, words
        self.low = [w.lower for w in words]
        self.wset = set(self.low)
        self.gaps = [text[a.end:b.start] for a, b in zip(words, words[1:])]
        self.empty = [not g.strip() for g in self.gaps]
        self.voikko, self.cache, self.before, self.out = voikko, cache, before, []

    def an(self, idx_or_word):
        w = self.words[idx_or_word].text if type(idx_or_word) is int else idx_or_word
        res = self.cache.get(w)
        if res is None:
            res = self.cache[w] = _slim_analyses(self.voikko.analyze(w))
        return res

    def add(self, start, end, msg, repl=None, *, rule, cat='style', sev='warning'):
        self.out.append(Suggestion(rule, cat, sev, self.off + start, self.off + end, msg, list(repl) if repl else []))

    def gap_start(self, i):
        """Alku, josta ", <sana>" -korjaus korvaa (sanaa edeltävä välilyönti mukaan)."""
        return self.words[i].start - (len(self.gaps[i - 1]) - len(self.gaps[i - 1].rstrip()))


# --- Taulukot ja sanastot ---

_fs = lambda s: frozenset(s.split())  # noqa: E731
_KEEP_KEYS = _fs('BASEFORM CLASS COMPARISON FSTOUTPUT INFINITIVE MOOD NEGATIVE NUMBER PARTICIPLE PERSON POSSESSIVE SIJAMUOTO TENSE VOICE')
_PROPER = _fs('sukunimi etunimi paikannimi')
_DIGITS = frozenset('0123456789')
_FIN_MOODS = _fs('indicative conditional potential')
_POSS_END = ('ni', 'si', 'nsa', 'nsä', 'mme', 'nne')
_OLLA_3P = _fs('on ovat')
_NEG_IMP_PL = _fs('älkää älköön älkööt älkäämme älkääkö älköönkö älköötkö')
_NEG_SG = _fs('en et ei enko etko eiko älä ettei')
_NEG_PL = _fs('emme ette eivät emmekö ettekö eivätkö etteivät') | _NEG_IMP_PL
_KIELTO = _fs('en et ei emme ette eivat enko etko eiko emmeko etteko eivatko ettei etteivat ala alkaa alkoon alkoot älä älkää älköön älkööt älkäämme')
_NEG_ALL = _NEG_SG | _NEG_PL | _KIELTO
_NEG_CLITICS = ('kaan', 'ko', 'ka', 'han', 'pa', 's')
_NEG_3RD = _fs('ei eivät eikö eivätkö')
_PRON_KIELTO = {'minä': 'en', 'sinä': 'et', 'hän': 'ei', 'me': 'emme', 'te': 'ette', 'he': 'eivät'}
_KIELTO_PERS = frozenset(_PRON_KIELTO.values())
_PIENET_ALKUT = _fs('tammikuu helmikuu maaliskuu huhtikuu toukokuu kesakuu heinakuu elokuu syyskuu lokakuu marraskuu joulukuu maanantai tiistai keskiviikko torstai perjantai lauantai sunnuntai viikko viikonloppu kevat kesa syksy talvi')
_NON_ADJ_SKIP = _fs('ja tai sekä eli mutta vaan sillä että jotta koska kun kunnes jos vaikka jollei ellei kunhan mikäli kuin on ovat oli olivat ei en et emme ette eivät ole olla niin vain myös jo vielä nyt siis kuten kanssa ilman yli alle ennen jälkeen mukaan aikana vuonna klo kello hän he me te minä sinä se ne tämä nämä tuo nuo joka jotka mikä mitkä mitä sitä moni monet usea useat harva harvat muu muut eri eräs eräät toinen toiset kumpikin molemmat sellainen sellaiset tällainen tällaiset kaikki')
_SG_SUBJ_SKIP = _fs('kaikki moni joku jokainen kukaan mikään')
_COORD = _fs('ja sekä tai eli että vaan mutta')
_3PL_END = ('vat', 'vät', 'ivat', 'ivät', 'isivat', 'isivät')
_NUM_NOM = _fs('kaksi kolme neljä viisi seitsemän kahdeksan yhdeksän kymmenen yksitoista kaksitoista kolmetoista neljätoista viisitoista kuusitoista seitsemäntoista kahdeksantoista yhdeksäntoista')
_NUM_BIG = _fs('sata tuhat miljoona miljardi')
_NUM_CTX_SKIP = _fs('kello klo numero luku sivu kohta pykälä vuonna ja tai sekä')
_COUNT_VERBS = _fs('on oli osti ostin ostivat myi myin myivät löysi löysin löysivät tilasi tilasin tilasivat kirjoitti kirjoitin kirjoittanut')
_ARITH_WORDS = _fs('plus miinus')
_ATTR_NOUN_SKIP = _fs('itse toisaalta kyllä')
_PRON_VERB_REQ = {'minä': ('1', 'singular'), 'mä': ('1', 'singular'), 'sinä': ('2', 'singular'), 'sä': ('2', 'singular'), 'hän': ('3', 'singular'), 'me': ('1', 'plural'), 'te': ('2', 'plural'), 'he': ('3', 'plural')}
_OLLA_PARADIGM = {
    ('present_simple', '1', 'singular'): 'olen', ('present_simple', '2', 'singular'): 'olet', ('present_simple', '3', 'singular'): 'on',
    ('present_simple', '1', 'plural'): 'olemme', ('present_simple', '2', 'plural'): 'olette', ('present_simple', '3', 'plural'): 'ovat',
    ('past_imperfective', '1', 'singular'): 'olin', ('past_imperfective', '2', 'singular'): 'olit', ('past_imperfective', '3', 'singular'): 'oli',
    ('past_imperfective', '1', 'plural'): 'olimme', ('past_imperfective', '2', 'plural'): 'olitte', ('past_imperfective', '3', 'plural'): 'olivat',
}
# Intransitiiviverbin perusmuoto -> (NUT-yksikkö, NUT-monikko), VISK §1292/§530.
_INTRANSITIVE_NUT = {
    'mennä': ('mennyt', 'menneet'), 'tulla': ('tullut', 'tulleet'), 'käydä': ('käynyt', 'käyneet'), 'kävellä': ('kävellyt', 'kävelleet'),
    'juosta': ('juossut', 'juosseet'), 'istua': ('istunut', 'istuneet'), 'seistä': ('seisonut', 'seisoneet'), 'nukkua': ('nukkunut', 'nukkuneet'),
    'asua': ('asunut', 'asuneet'), 'lähteä': ('lähtenyt', 'lähteneet'), 'saapua': ('saapunut', 'saapuneet'), 'palata': ('palannut', 'palanneet'),
    'jäädä': ('jäänyt', 'jääneet'), 'nousta': ('noussut', 'nousseet'), 'uida': ('uinut', 'uineet'), 'matkustaa': ('matkustanut', 'matkustaneet'),
    'tanssia': ('tanssinut', 'tanssineet'), 'nauraa': ('nauranut', 'nauraneet'), 'itkeä': ('itkenyt', 'itkeneet'), 'kulkea': ('kulkenut', 'kulkeneet'),
    'pysähtyä': ('pysähtynyt', 'pysähtyneet'), 'ratsastaa': ('ratsastanut', 'ratsastaneet'), 'hypätä': ('hypännyt', 'hypänneet'), 'kiivetä': ('kiivennyt', 'kiivenneet'),
    'pudota': ('pudonnut', 'pudonneet'), 'kaatua': ('kaatunut', 'kaatuneet'), 'syntyä': ('syntynyt', 'syntyneet'), 'kuolla': ('kuollut', 'kuolleet'),
    'herätä': ('herännyt', 'heränneet'), 'väsyä': ('väsynyt', 'väsyneet'), 'sairastua': ('sairastunut', 'sairastuneet'), 'ehtiä': ('ehtinyt', 'ehtineet'),
    'viipyä': ('viipynyt', 'viipyneet'), 'päästä': ('päässyt', 'päässeet'), 'pysyä': ('pysynyt', 'pysyneet'),
    'kadota': ('kadonnut', 'kadonneet'), 'eksyä': ('eksynyt', 'eksyneet'), 'nukahtaa': ('nukahtanut', 'nukahtaneet'),
    'myöhästyä': ('myöhästynyt', 'myöhästyneet'), 'onnistua': ('onnistunut', 'onnistuneet'), 'keskittyä': ('keskittynyt', 'keskittyneet'),
    'ryhtyä': ('ryhtynyt', 'ryhtyneet'), 'tyytyä': ('tyytynyt', 'tyytyneet'), 'suostua': ('suostunut', 'suostuneet'),
    'kieltäytyä': ('kieltäytynyt', 'kieltäytyneet'), 'unohtua': ('unohtunut', 'unohtuneet'), 'muuttua': ('muuttunut', 'muuttuneet'),
    'tapahtua': ('tapahtunut', 'tapahtuneet'), 'sattua': ('sattunut', 'sattuneet'), 'loppua': ('loppunut', 'loppuneet'),
    'päättyä': ('päättynyt', 'päättyneet'), 'hukkua': ('hukkunut', 'hukkuneet'), 'pelästyä': ('pelästynyt', 'pelästyneet'),
    'paleltua': ('paleltunut', 'paleltuneet'), 'haihtua': ('haihtunut', 'haihtuneet'), 'jäätyä': ('jäätynyt', 'jäätyneet'),
    'sammua': ('sammunut', 'sammuneet'), 'aueta': ('auennut', 'auenneet'), 'sulkeutua': ('sulkeutunut', 'sulkeutuneet'),
    'tottua': ('tottunut', 'tottuneet'),
    'vanheta': ('vanhennut', 'vanhenneet'), 'nuortua': ('nuortunut', 'nuortuneet'), 'kuivua': ('kuivunut', 'kuivuneet'),
    'kastua': ('kastunut', 'kastuneet'), 'murtua': ('murtunut', 'murtuneet'), 'hajota': ('hajonnut', 'hajonneet'),
    'repeytyä': ('repeytynyt', 'repeytyneet'), 'lohjeta': ('lohjennut', 'lohjenneet'), 'haljeta': ('haljennut', 'haljenneet'),
    'jäähtyä': ('jäähtynyt', 'jäähtyneet'), 'lämmetä': ('lämmennyt', 'lämmenneet'), 'kypsyä': ('kypsynyt', 'kypsyneet'),
    'homehtua': ('homehtunut', 'homehtuneet'), 'ruostua': ('ruostunut', 'ruostuneet'), 'rauhoittua': ('rauhoittunut', 'rauhoittuneet'),
    'huolestua': ('huolestunut', 'huolestuneet'), 'kyllästyä': ('kyllästynyt', 'kyllästyneet'), 'loukkaantua': ('loukkaantunut', 'loukkaantuneet'),
    'pyörtyä': ('pyörtynyt', 'pyörtyneet'), 'kompastua': ('kompastunut', 'kompastuneet'), 'toipua': ('toipunut', 'toipuneet'),
    'laihtua': ('laihtunut', 'laihtuneet'), 'ilahtua': ('ilahtunut', 'ilahtuneet'), 'ihastua': ('ihastunut', 'ihastuneet'),
    'hermostua': ('hermostunut', 'hermostuneet'), 'punastua': ('punastunut', 'punastuneet'), 'pilaantua': ('pilaantunut', 'pilaantuneet'),
    'mädäntyä': ('mädäntynyt', 'mädäntyneet'), 'tuhoutua': ('tuhoutunut', 'tuhoutuneet'), 'kotiutua': ('kotiutunut', 'kotiutuneet'),
    'vilustua': ('vilustunut', 'vilustuneet'), 'uupua': ('uupunut', 'uupuneet'), 'hengästyä': ('hengästynyt', 'hengästyneet'),
    'ikääntyä': ('ikääntynyt', 'ikääntyneet'), 'sokeutua': ('sokeutunut', 'sokeutuneet'), 'kuuroutua': ('kuuroutunut', 'kuuroutuneet'),
    'halvaantua': ('halvaantunut', 'halvaantuneet'), 'lamaantua': ('lamaantunut', 'lamaantuneet'), 'kuihtua': ('kuihtunut', 'kuihtuneet'),
    'lakastua': ('lakastunut', 'lakastuneet'), 'kovettua': ('kovettunut', 'kovettuneet'), 'taantua': ('taantunut', 'taantuneet'),
    'kehittyä': ('kehittynyt', 'kehittyneet'), 'vakiintua': ('vakiintunut', 'vakiintuneet'),
    'perehtyä': ('perehtynyt', 'perehtyneet'), 'sopeutua': ('sopeutunut', 'sopeutuneet'),
    'uppoutua': ('uppoutunut', 'uppoutuneet'), 'kotoutua': ('kotoutunut', 'kotoutuneet'),
    'hämmästyä': ('hämmästynyt', 'hämmästyneet'), 'järkyttyä': ('järkyttynyt', 'järkyttyneet'),
    'pettyä': ('pettynyt', 'pettyneet'), 'raivostua': ('raivostunut', 'raivostuneet'),
    'ystävystyä': ('ystävystynyt', 'ystävystyneet'), 'turhautua': ('turhautunut', 'turhautuneet'),
    'rohkaistua': ('rohkaistunut', 'rohkaistuneet'), 'tukehtua': ('tukehtunut', 'tukehtuneet'),
    'syrjäytyä': ('syrjäytynyt', 'syrjäytyneet'), 'tyyntyä': ('tyyntynyt', 'tyyntyneet'),
    'jähmettyä': ('jähmettynyt', 'jähmettyneet'), 'hiihtää': ('hiihtänyt', 'hiihtäneet'),
    'liikkua': ('liikkunut', 'liikkuneet'), 'pyöriä': ('pyörinyt', 'pyörineet'),
}
_OLLA_NON3 = {'olen': 'singular', 'olet': 'singular', 'olemme': 'plural', 'olette': 'plural', 'ovat': 'plural', 'olin': 'singular', 'olit': 'singular', 'olimme': 'plural', 'olitte': 'plural', 'olivat': 'plural'}
_NEG_FOR_OLE = _fs('en et emme ette eivät')
_PERFECT_ADV = _fs('jo vasta juuri aina myös vielä sitten koskaan kyllä eilen tänään vihdoin viimein äsken')
_TU_CLITICS = ('kaan', 'kään', 'kin', 'han', 'hän', 'ko', 'kö', 'pa', 'pä')
_SUBORD = _fs('että jotta koska kun kunnes jos vaikka jollei ellei kunhan mikäli joskin '
               'ettei etten ettet ettemme ettette etteivät '
               'jottei jotten jottet jottemme jottette jotteivät '
               'koskei koskeivät '
               'vaikkei vaikken vaikket vaikkemme vaikkette vaikkeivät '
               'ellen ellet ellemme ellette elleivät '
               'jollen jollet jollemme jollette jolleivät')
_SUBORD_KOSKEI_AMB = _fs('kosken kosket koskemme koskette')
_SUBORD_CHECK = _SUBORD | _SUBORD_KOSKEI_AMB
_KOSKEI_SUBJ = _fs('minä sinä me te meidän teidän')
_SUBORD_SKIP = _SUBORD | _fs('mutta vaan ja tai vai sekä eli kuin etenkin varsinkin erityisesti erityisen nimenomaan juuri vasta heti myös paitsi vain mitä entä')
_VAIKKA_SKIP = _fs('mitä mikä kuinka miten vaan vielä')
_REL_PLAIN = _fs('jonka jota jolle jolta jolla josta johon jossa jona joksi jonne jotka joiden joita joille joilta joilla joista joihin joissa joina joiksi minkä mitä mille miltä millä mistä mihin missä minne mitkä')
_REL_QUANT = _fs('joka mikä')
_REL_ALL = _REL_PLAIN | _REL_QUANT
_REL_SKIP = _fs('ja tai vai että mutta vaan sekä eli mitä entä mikä joka')
_REL_NOM = _fs('nimisana laatusana lukusana')
_RINN = _fs('ja tai sillä')
_RINN_SKIP = _SUBORD | _RINN | _fs('vai sekä eli mutta vaan kuin')
_KUIN_ALLOW = _fs('ikään ennen toisin samoin aivan niin')
_LV_CONJ = _fs('että jos kun ja tai mutta vaan sillä koska vaikka kuin niin eli sekä vai jotta mikäli')
_LJA_CONJ = _fs('ja sekä tai')
_GEN_SKIP = _fs('tahansa hyvänsä vain')
_IQ_MATRIX = _fs('kysyä tietää tiedustella arvata veikata ennustaa kuulla miettiä pohtia ihmetellä päätellä selvittää muistaa unohtaa ymmärtää kertoa nähdä huomata arvella tuumia määritellä tutkia selvitellä arvioida katsoa päättää testata arpoa tarkistaa tarkastella harkita')
_IQ_QWORDS = _fs('kuka ken kenet kenestä kenellä kenelle kenen keneltä keneen keneksi mikä mitä minkä missä mistä mihin millä mille miltä miksi miten milloin kuinka kumpi kumman kummassa kummasta kumpaan kummalla kummalle kummalta millainen millaista minkälainen monenko')
_TITLES = _fs('toimitusjohtaja johtaja päällikkö lehtori rehtori professori dosentti dekaani ekonomi maisteri tohtori lisensiaatti insinööri arkkitehti opettaja neuvos puheenjohtaja sihteeri kapteeni valmentaja päätoimittaja yliopettaja apulaisprofessori tutkija pääjohtaja konsuli ministeri arkkienkeli piispa rovasti pastori ylilääkäri lääkäri hammaslääkäri asessori esimies varatuomari ft')
_KUTEN_BREAK = _fs('ja sillä mutta kun joka eikä tai että koska')
_PAIR_SECONDS = (('toisaalta', ('toisaalta', 'yhtäältä')), ('milloin', ('milloin',)), ('osaksi', ('osaksi',)))
_PAIR_TRIG = _fs('mitä toisaalta yhtäältä milloin osaksi')
_PAIR_SKIP = _fs('ja sekä tai eli mutta vaan')
_SANAPARI_APART = {
    'itseasiassa': 'itse asiassa', 'kokoajan': 'koko ajan', 'aikalailla': 'aika lailla', 'kokolailla': 'koko lailla',
    'paikanpäällä': 'paikan päällä', 'kaupanpäälle': 'kaupan päälle', 'samantien': 'saman tien', 'todenteolla': 'toden teolla',
    'ensikertaa': 'ensi kertaa', 'vähänväliä': 'vähän väliä', 'tottakai': 'totta kai', 'alunperin': 'alun perin',
    'suurinpiirtein': 'suurin piirtein', 'muunmuassa': 'muun muassa', 'sensijaan': 'sen sijaan', 'jokatapauksessa': 'joka tapauksessa',
    'viimekädessä': 'viime kädessä', 'niinsanottu': 'niin sanottu', 'viimeaikoina': 'viime aikoina', 'samaanaikaan': 'samaan aikaan',
    'siitähuolimatta': 'siitä huolimatta', 'sentakia': 'sen takia', 'sitäpaitsi': 'sitä paitsi', 'kaikenkaikkiaan': 'kaiken kaikkiaan',
    'ennenkaikkea': 'ennen kaikkea', 'niinikään': 'niin ikään', 'loppujenlopuksi': 'loppujen lopuksi', 'kaikenlisäksi': 'kaiken lisäksi',
    'ensiviikolla': 'ensi viikolla', 'ensiviikon': 'ensi viikon', 'ensivuonna': 'ensi vuonna', 'viimeviikolla': 'viime viikolla',
    'tänäpäivänä': 'tänä päivänä', 'tällähetkellä': 'tällä hetkellä', 'sitävastoin': 'sitä vastoin', 'yhtälailla': 'yhtä lailla',
    'ennenpitkää': 'ennen pitkää', 'näinollen': 'näin ollen', 'senverran': 'sen verran', 'kertakaikkiaan': 'kerta kaikkiaan',
    'tarkalleenottaen': 'tarkalleen ottaen', 'yhtaikaa': 'yhtä aikaa', 'kaikenaikaa': 'kaiken aikaa',
    'jonkinverran': 'jonkin verran', 'vähänaikaa': 'vähän aikaa', 'siltäosin': 'siltä osin',
    'tämäntakia': 'tämän takia', 'silläaikaa': 'sillä aikaa', 'tälläkertaa': 'tällä kertaa',
    'käsikädessä': 'käsi kädessä', 'mukaanlukien': 'mukaan lukien', 'lukuunottamatta': 'lukuun ottamatta',
    'ensikerran': 'ensi kerran', 'ensialkuun': 'ensi alkuun', 'ensikädessä': 'ensi kädessä',
    'ensitilassa': 'ensi tilassa', 'ensivuoden': 'ensi vuoden', 'kädenkäänteessä': 'käden käänteessä',
    'jollaintapaa': 'jollain tapaa', 'jollaintavoin': 'jollain tavoin', 'jollaintavalla': 'jollain tavalla',
    'aikapaljon': 'aika paljon',
    'ajanmittaan': 'ajan mittaan', 'aikojensaatossa': 'aikojen saatossa', 'kaikenvaralta': 'kaiken varalta',
    'pitkänaikaa': 'pitkän aikaa', 'varmuudenvuoksi': 'varmuuden vuoksi', 'sanasanalta': 'sana sanalta',
    'näinmuodoin': 'näin muodoin', 'jollainmuotoa': 'jollain muotoa',
    'liianpaljon': 'liian paljon', 'liianvähän': 'liian vähän', 'liianmyöhään': 'liian myöhään',
    'kokopäivän': 'koko päivän', 'kokoyön': 'koko yön', 'kokovuoden': 'koko vuoden',
    'kokoelämän': 'koko elämän', 'kokomaan': 'koko maan',
    'ensinäkemältä': 'ensi näkemältä', 'ensikuulemalta': 'ensi kuulemalta', 'ensisilmäyksellä': 'ensi silmäyksellä',
    'ensihetkellä': 'ensi hetkellä', 'ensihetkestä': 'ensi hetkestä', 'ensikatsauksella': 'ensi katsauksella',
    'ensituntumalta': 'ensi tuntumalta', 'ensiyrittämällä': 'ensi yrittämällä',
    'kädenulottuvilla': 'käden ulottuvilla', 'vuosienvarrella': 'vuosien varrella', 'vuosiensaatossa': 'vuosien saatossa',
    'päivänpäätteeksi': 'päivän päätteeksi', 'todenperään': 'toden perään', 'alunalkujaan': 'alun alkujaan',
    'pitkänmatkaa': 'pitkän matkaa', 'vähänmatkaa': 'vähän matkaa', 'muutamanaikaa': 'muutaman aikaa',
    'ensikesänä': 'ensi kesänä', 'ensitalvena': 'ensi talvena', 'ensisyksynä': 'ensi syksynä',
    'ensikeväänä': 'ensi keväänä', 'ensikuussa': 'ensi kuussa',
    # Kotus 2024 (CC BY 4.0) -varmistetut sanaparit (ei ~-variantteja):
    'itsekukin': 'itse kukin', 'kiikunkaakun': 'kiikun kaakun', 'kipinkapin': 'kipin kapin',
    'mullinmallin': 'mullin mallin', 'nippanappa': 'nippa nappa', 'tillintallin': 'tillin tallin',
    'paikkapaikoin': 'paikka paikoin', 'vuoronperään': 'vuoron perään', 'yksintein': 'yksin tein',
    'autuaaksitekevä': 'autuaaksi tekevä', 'ihmeitätekevä': 'ihmeitä tekevä',
    'merkillepantava': 'merkille pantava', 'sanoinkuvaamaton': 'sanoin kuvaamaton', 'dragshow': 'drag show',
    # Kotus 2024 -varmistetut kielten nimet:
    'suomenkieli': 'suomen kieli', 'ruotsinkieli': 'ruotsin kieli', 'englanninkieli': 'englannin kieli',
    'saksankieli': 'saksan kieli', 'ranskankieli': 'ranskan kieli', 'espanjankieli': 'espanjan kieli',
    'italiankieli': 'italian kieli', 'venäjänkieli': 'venäjän kieli', 'japaninkieli': 'japanin kieli',
    'kiinankieli': 'kiinan kieli', 'koreankieli': 'korean kieli', 'arabiankieli': 'arabian kieli',
    'hepreankieli': 'heprean kieli', 'hindinkieli': 'hindin kieli', 'hollanninkieli': 'hollannin kieli',
    'norjankieli': 'norjan kieli', 'tanskankieli': 'tanskan kieli', 'islanninkieli': 'islannin kieli',
    'puolankieli': 'puolan kieli', 'tšekinkieli': 'tšekin kieli', 'unkarinkieli': 'unkarin kieli',
    'kreikankieli': 'kreikan kieli', 'latinankieli': 'latinan kieli', 'turkinkieli': 'turkin kieli',
    'eestinkieli': 'eestin kieli', 'vironkieli': 'viron kieli', 'portugalinkieli': 'portugalin kieli',
    'saamenkieli': 'saamen kieli', 'ukrainankieli': 'ukrainan kieli', 'bulgariankieli': 'bulgarian kieli',
    'kroatiankieli': 'kroatian kieli', 'serbiankieli': 'serbian kieli', 'romaniankieli': 'romanian kieli',
    'persiankieli': 'persian kieli', 'thainkieli': 'thain kieli', 'vietnaminkieli': 'vietnamin kieli',
    'latviankieli': 'latvian kieli', 'liettuankieli': 'liettuan kieli', 'iirinkieli': 'iirin kieli',
    'abhaasinkieli': 'abhaasin kieli', 'albaniankieli': 'albanian kieli',
    'azerbaidžaninkieli': 'azerbaidžanin kieli', 'azerinkieli': 'azerin kieli',
    'bosniankieli': 'bosnian kieli', 'farsinkieli': 'farsin kieli',
    'flaaminkieli': 'flaamin kieli', 'fäärinkieli': 'fäärin kieli',
    'gaelinkieli': 'gaelin kieli', 'hantinkieli': 'hantin kieli',
    'jakuutinkieli': 'jakuutin kieli', 'kalmukinkieli': 'kalmukin kieli',
    'karjalankieli': 'karjalan kieli', 'koltankieli': 'koltan kieli',
    'kominkieli': 'komin kieli', 'kveeninkieli': 'kveenin kieli',
    'kymrinkieli': 'kymrin kieli', 'liivinkieli': 'liivin kieli',
    'makedoniankieli': 'makedonian kieli', 'malaijinkieli': 'malaijin kieli',
    'mansinkieli': 'mansin kieli', 'maorinkieli': 'maorin kieli',
    'mongolinkieli': 'mongolin kieli', 'mordvankieli': 'mordvan kieli',
    'nenetsinkieli': 'nenetsin kieli', 'osmaninkieli': 'osmanin kieli',
    'retoromaaninkieli': 'retoromaanin kieli', 'romaninkieli': 'romanin kieli',
    'ruteeninkieli': 'ruteenin kieli', 'slovakinkieli': 'slovakin kieli',
    'sloveeninkieli': 'sloveenin kieli', 'somalinkieli': 'somalin kieli',
    'sumerinkieli': 'sumerin kieli', 'swahilinkieli': 'swahilin kieli',
    'tamilinkieli': 'tamilin kieli', 'tataarinkieli': 'tataarin kieli',
    'tiibetinkieli': 'tiibetin kieli', 'tšetšeeninkieli': 'tšetšeenin kieli',
    'udmurtinkieli': 'udmurtin kieli', 'uiguurinkieli': 'uiguurin kieli',
    'urdunkieli': 'urdun kieli', 'uzbekinkieli': 'uzbekin kieli',
    'valkovenäjänkieli': 'valkovenäjän kieli', 'vatjankieli': 'vatjan kieli',
    'vepsänkieli': 'vepsän kieli',
}
_SANAPARI_APART_FULL = {
    **_SANAPARI_APART,
    **{k + s: v + s for k, v in _SANAPARI_APART.items() for s in _TU_CLITICS if not (k.endswith('kai') and s == 'kin')},
}
_SANAPARI_JOIN = {
    ('jälki', 'käteen'): 'jälkikäteen', ('poikki', 'päin'): 'poikkipäin', ('poikki', 'puolin'): 'poikkipuolin',
    ('poikki', 'teloin'): 'poikkiteloin', ('yli', 'päänsä'): 'ylipäänsä',
    ('etu', 'käteen'): 'etukäteen', ('yli', 'päätänsä'): 'ylipäätänsä',
    ('ohi', 'mennen'): 'ohimennen', ('sivu', 'mennen'): 'sivumennen', ('liki', 'pitäen'): 'likipitäen',
    ('ylös', 'alaisin'): 'ylösalaisin', ('myötä', 'päivään'): 'myötäpäivään', ('etu', 'perin'): 'etuperin',
    ('pää', 'osin'): 'pääosin', ('pää', 'piirteittäin'): 'pääpiirteittäin', ('pää', 'sääntöisesti'): 'pääsääntöisesti',
}
_SANAPARI_TRIG = frozenset(_SANAPARI_APART_FULL) | frozenset(k[0] for k in _SANAPARI_JOIN)
_TO_KUIN = _fs('aivan ikään niin samoin sama samaa samanlainen samanarvoinen erilainen ennen')
_TO_KUN = _fs('heti silloin sitten asti jälkeen kerran')
_PLEONASM = (
    (('kuten', 'esimerkiksi'), 'Toisteinen ilmaus: käytä joko "kuten" tai "esimerkiksi".'),
    (('kuten', 'esim'), 'Toisteinen ilmaus: käytä joko "kuten" tai "esim.".'),
    (('kuten', 'mm'), 'Toisteinen ilmaus: käytä joko "kuten" tai "mm.".'),
    (('kuten', 'muun', 'muassa'), 'Toisteinen ilmaus: käytä joko "kuten" tai "muun muassa".'),
    (('esimerkiksi', 'mm'), 'Toisteinen ilmaus: käytä joko "esimerkiksi" tai "mm.".'),
    (('esimerkiksi', 'muun', 'muassa'), 'Toisteinen ilmaus: käytä joko "esimerkiksi" tai "muun muassa".'),
    (('esimerkiksi', 'kuten'), 'Toisteinen ilmaus: käytä joko "esimerkiksi" tai "kuten".'),
    (('muun', 'muassa', 'mm'), 'Toisteinen ilmaus: käytä joko "muun muassa" tai "mm.".'),
    (('siksi', 'koska'), 'Toisteinen ilmaus: käytä "siksi, että" tai pelkkää "koska".'),
    (('sen', 'takia', 'koska'), 'Toisteinen ilmaus: käytä "sen takia, että" tai pelkkää "koska".'),
    (('sen', 'vuoksi', 'koska'), 'Toisteinen ilmaus: käytä "sen vuoksi, että" tai pelkkää "koska".'),
    (('sen', 'tähden', 'koska'), 'Toisteinen ilmaus: käytä "sen tähden, että" tai pelkkää "koska".'),
    (('siinä', 'tapauksessa', 'jos'), 'Toisteinen ilmaus: käytä "siinä tapauksessa, että" tai pelkkää "jos".'),
    (('siitä', 'huolimatta', 'vaikka'), 'Toisteinen ilmaus: käytä "siitä huolimatta, että" tai pelkkää "vaikka".'),
    (('yhteinen', 'yhteistyö'), 'Toisteinen ilmaus: yhteistyö on luonteeltaan yhteistä; pelkkä "yhteistyö" riittää.'),
    (('yhteinen', 'yhteisymmärrys'), 'Toisteinen ilmaus: yhteisymmärrys on luonteeltaan yhteistä; pelkkä "yhteisymmärrys" riittää.'),
    (('iäkäs', 'vanhus'), 'Toisteinen ilmaus: vanhus on jo määritelmän mukaan iäkäs; pelkkä "vanhus" riittää.'),
    (('lopullinen', 'päätepiste'), 'Toisteinen ilmaus: päätepiste on jo lopullinen; pelkkä "päätepiste" riittää.'),
    (('etukäteen', 'ennakkoon'), 'Toisteinen ilmaus: käytä joko "etukäteen" tai "ennakkoon".'),
    (('sähköinen', 'e-kirja'), 'Toisteinen ilmaus: e-kirja on jo sähköinen; pelkkä "e-kirja" riittää.'),
    (('langaton', 'wlan'), 'Toisteinen ilmaus: WLAN on jo langaton; pelkkä "WLAN" riittää.'),
)
_PLEONASM_TRIG = _fs('kuten muun siksi siinä siitä sen esimerkiksi yhteinen iäkäs lopullinen etukäteen sähköinen langaton')
_JOHTO_VERBS = 'sanoi|sanoo|kysyi|kysyy|vastasi|vastaa|totesi|toteaa|kertoi|kertoo|huomautti|huomauttaa|lisäsi|lisää|jatkoi|jatkaa|kommentoi|selitti|selittää|väitti|väittää|ilmoitti|ilmoittaa|tiedotti|kirjoitti|kirjoittaa|huudahti|lausahti|toisti|myönsi|myöntää|väiteli|arveli|arvioi|paalutti|pahoitteli|kiitti'
_DEC_UNITS = r'(?:[\u00a0 ]?%|[\u00a0 ]?°[CF]|[\u00a0 ](?:kg|g|km|m|cm|mm|l|dl|cl|€|\$|£|euroa|prosenttia|prosenttiyksikköä|metriä|kilometriä|kiloa|grammaa|litraa|senttiä|astetta|vuotta|kuukautta|tuntia))'
_ABBR_SET = _fs('esim jne tms yms huom ks vrt')
_RE_WORD_LC = re.compile(r'[a-zåäö]+')
_UNIT_NODOT_TRIG = ('kg.', 'cm.', 'mm.', 'km.', 'dl.', 'cl.', 'ml.', 'kpl.')
_LOWER_FI = frozenset('abcdefghijklmnopqrstuvwxyzåäö')
_ALNUM_FI = frozenset('ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyzÅÄÖåäö0123456789')
_SP_PRE = frozenset('ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyzÅÄÖåäö)]”"')
_NUMG_BAD_PRE = frozenset('.,:;/-=+*^(#_')

_RE_ORD_BEFORE = re.compile(r'\d+\.\s*$')
_RE_COORD_BEFORE = re.compile(r'(?:^|\s)(?:ja|sekä|tai|eli|että)(?:\s|$)')
_RE_PLAIN_COUNT = re.compile(r'[2-9]|[1-9][0-9]{1,2}')
_INLINE_GAP = re.compile('[ \t\u00a0\u202f]+')
_RE_RIGHT_OP = re.compile(_INLINE_GAP.pattern + '[+−-]?[0-9]')
_RE_XP = re.compile(r'\[Xp\]([^\[]+)\[X\]')
_RE_JOHTO = re.compile(r'(.)[”"](\s+)(?:(\w+)\s+)?(' + _JOHTO_VERBS + r')\b')
_PCT_COMP_SUFS = 'inen|isen|ista|iset|isia|iseen|isella|isessa|isesta|iselta|iselle|isena|iseksi|isiin|isilla|isille|isilta|isissa|isista|isten|isien|isesti'
_RE_PCT_COMP = re.compile(r'(?<![\w.,/\-])(\d+(?:,\d+)?)(?:[ \t\u00a0]*-|[\t \u00a0]?)%:(' + _PCT_COMP_SUFS + r')(?![a-zåäö])', re.I)
_PCT_UNIT_SUFS = 'yksikkö|yksikön|yksikköä|yksiköllä|yksiköltä|yksikölle|yksiköstä|yksikössä|yksikköön|yksikkönä|yksiköksi|yksiköt|yksiköitä|yksiköiden|yksiköillä|yksiköiltä|yksiköille|yksiköissä|yksiköistä|yksiköihin|yksiköinä|yksiköiksi'
_RE_PCT_UNIT = re.compile(r'(?<![a-zåäöA-ZÅÄÖ/])(%)[ \t\u00a0]*-(' + _PCT_UNIT_SUFS + r'|yks\.?)(?![a-zåäö])', re.I)
_RE_PERCENT = re.compile(r'(?<![\w.,/%\-\u2212])([\u2212-]?\d+(?:,\d+)?)(%)(?!\w|:(?:' + _PCT_COMP_SUFS + r')(?![a-zåäö]))', re.I)
_RE_CURRENCY = re.compile(r'(?<![\w.,/-])(\d+(?:,\d+)?)([€$£])(?![\w])')
_RE_CURRENCY_PRE = re.compile(r'(?<![\w.,/\-])([€£])[ \t\u00a0]?((?:\d{1,3}(?:[ \u00a0]\d{3})+|\d+)(?:,\d+)?(?:[\u2013\-](?:\d{1,3}(?:[ \u00a0]\d{3})+|\d+)(?:,\d+)?)?)(?![\w/\-]|,\d|\.\d)')
# HUOM: m2/m3 eivat ole tassa alternaatissa. Ne kuuluvat TYPO_UNIT_POWERille
# (_RE_UNIT_POWER), ja jos molemmat saannöt osuvat samaan jaksoon, syntyy kaksi
# paallekkaista ehdotusta: hyvaksy-kaikki valitsee warningin ("50 m2") ja
# jattaa ylaindeksin tekematta. Yksi saanto per jaksotus.
_RE_UNIT_SP = re.compile(r'(?<![\w.,/\-\u2212])([\u2212-]?\d+(?:,\d+)?)(kg|mg|cm|mm|km|dl|cl|ml|ms|min|kW|MW|kHz|MHz|GHz|Hz|dB|°C|m²|m³|m|l|g|V)(?!\w)')
_POWER_SUP = {'2': '\u00b2', '3': '\u00b3'}
_RE_UNIT_POWER = re.compile(r'(?<![\w.,/\-\u2212])([\u2212-]?\d+(?:,\d+)?)[ \t\u00a0]*(cm|mm|km|dm|m)([23])(?!\w)')
_RE_UNIT_NODOT = re.compile(r'(?<![\w.,/\-])(\d+(?:,\d+)?[ \t\u00a0]+)(kg|cm|mm|km|dl|cl|ml|kpl)\.(?=[ \t]+[a-zåäö]|[,;:)])')
_RE_CLOCK_COLON = re.compile(r'\b(klo|kello) (\d{1,2}):(\d{2})(?![\d:])', re.I)
_RE_CLOCK_ZERO = re.compile(r'\b(klo|kello) (0\d)(?:\.(\d{2}))?(?![\d:,]|\.\d)', re.I)
_RE_DEC_PT = re.compile(r'(?<![\w.,/:\-])(\d{1,3})\.(\d{1,2})(?=' + _DEC_UNITS + r'(?![\w]))', re.I)
_RE_ABBR = re.compile(r'(?<![\w.-])(esim|jne|tms|yms|huom|ks|vrt)(?![\w.:-])', re.I)
_RE_ABBR_NODOT = re.compile(r'(?<![\w.])(klo|nro|hlö|psta|tri)\.(?=\s+\S)', re.I)
_RE_ABBR_KTS = re.compile(r'(?<![\w.])([Kk]ts)\.(?=\s|$|[),;:])')
_SP_BEFORE_TRIG = (' ?', ' !', ' ;', ' :', ' .', '\t?', '\t!', '\t;', '\t:', '\t.')
_MONTH_NOMS = ('tammikuu', 'helmikuu', 'maaliskuu', 'huhtikuu', 'toukokuu', 'kesäkuu', 'heinäkuu', 'elokuu', 'syyskuu', 'lokakuu', 'marraskuu', 'joulukuu')
_RE_NUMG5 = re.compile(r'([1-9]\d{4,8})(?!\d)(?![.,:;/\-]\d)')
_RE_NUMG4 = re.compile(r'([1-9]\d{3})(?=' + _DEC_UNITS + r'(?![\w]))')
_RE_NUMG_COMP = re.compile(r'\s*-[a-zåäö]')
_RE_SS_VV = re.compile(r'(?<![\w.])(ss|vv)(\.)(?![\w])')
_RE_QUOTE = re.compile(r'(?<!\d)"(?!\d)')
_RE_RANGE = re.compile(r'(?<![\w\u2013.%-])(\d{1,4})-(\d{1,4})(?!-\d|[\w\u2013])')
_RE_RANGE_SP = re.compile(r'(?<![\w\u2013.,%-])(\d{1,4})[ \t]+\u2013[ \t]+(\d{1,4})(?![\w\u2013%-]|[.,]\d)')
_RE_EQ_RHS = re.compile(r'[A-Za-zÅÄÖåäö]\d*(?:[+\-*/^][A-Za-zÅÄÖåäö]?\d*)*[\u00b2\u00b3\u00b9\u2070\u2074-\u2079]?')
_RE_ID_SUF = re.compile(r'-(numero|tunnus|nro|koodi)$')
_RE_DATE_ISO = re.compile(r'(?<![\w/.-])(\d{4})-(\d{2})-(\d{2})(?![\w/-]|[ T]\d{2}[:.]\d{2})')
_RE_DATE_ISO_A = re.compile(r'-(\d{2})-(\d{2})(?![\w/-]|[ T]\d{2}[:.]\d{2})')
_RE_DATE_SLASH = re.compile(r'(?<![\w/.])(\d{1,2})/(\d{1,2})/(\d{4})(?![\w/])')
_RE_DATE_SLASH_A = re.compile(r'/(\d{1,2})/(\d{4})(?![\w/])')
_RE_ELLIPSIS_DOTS = re.compile(r'\.{4,5}(?!\.)')
_RE_DOUBLE_DOT = re.compile(r'\.\.(?![./\\\]}>])')
# Etuliiketarkistus ("Nimi: ..") tehdaan rajatulla taaksepäin skannauksella.
# Sita ei saa korvata regexilla muodossa _RE.search(text[:m.start()]): se
# viipaloi koko etuliitteen jokaiselle osumalle ja tekee ajosta O(n^2).
_BLANK_LOOKBEHIND = 256


def _blank_before(text, pos):
    """Onko kohdan pos edessa kaksoispiste tai alaviiva (valilyonnit valissa)?"""
    i = pos - 1
    limit = pos - _BLANK_LOOKBEHIND
    if limit < 0:
        limit = 0
    while i >= limit and text[i].isspace():
        i -= 1
    return i >= 0 and text[i] in ':_'


_RE_COLON_RHS = re.compile(r'([a-zåäö]{3,}(?:-[a-zåäö]+)*)(?![\w/:])')
_CSS_PSEUDO = _fs('focus hover active visited checked disabled enabled empty root before after first last valid invalid target required optional placeholder selection link focus-visible focus-within')
_FI_COLON_SUFFIXES = _fs('ssa ssä sta stä lla llä lta ltä lle ksi tta ttä oon een iin aan ään hyn hun hon hen hin hön han hän ia iä ita itä ien iden itten ihin illa illä ilta iltä ille issa issä ista istä ina inä iksi ine kin kaan kään mme nne nsa nsä')
_RE_PLEONASM_ESIM = re.compile(r'\besim\.\s+esimerkiksi\b', re.I)
_RE_DATE_ZERO = re.compile(r'(?<![\w/.\-])(0?[1-9]|[12]\d|3[01])\.(0?[1-9]|1[0-2])\.(\d{4})(?![\w/\-]|\.\d)')
_RE_DATE_ZERO_A = re.compile(r'\.(0?[1-9]|1[0-2])\.(\d{4})(?![\w/\-]|\.\d)')
_RE_DATE_SPACE_GATE = re.compile(r'\d\.[ \t]+\d')
_RE_DATE_SPACE = re.compile(r'(?<![\w/.\-])([1-9]|[12]\d|3[01])\.[ \t]+([1-9]|1[0-2])\.[ \t]+(\d{4})(?![\w/\-]|\.\d)|(?<![\w/.\-])([1-9]|[12]\d|3[01])\.[ \t]+([1-9]|1[0-2])\.(?=[,;:!?)]|$)')
_DATE_LIST_BEFORE = _fs('ja tai sekä eli sijat sija numerot numero kohdat kohta luvut luku pykälät pykälä olivat ovat esimerkiksi esim mm kuin nimittäin')
_RE_DATE_ORD_AFTER = re.compile(r'\s*(?:,\s*\d+\.|(?:ja|tai|sekä)\s+\d+\.)')
_RE_DEGREE_SP = re.compile(r'(?<![\w.,/\-\u2212])([\u2212-]?\d+(?:,\d+)?)[ \t]*°[ \t]+([CF])(?!\w)')
_RE_DEGREE_ANGLE = re.compile(r'(?<![\w.,/\-\u2212])([\u2212-]?\d+(?:,\d+)?)[ \t]+°(?![ \t]*[CFK]\b)')
_RE_UNIT_CASE_COLON = re.compile(r'(?<![\w.,/\-])(\d+(?:,\d+)?)[ \t\u00a0]?([%€])(ssa|ssä|sta|stä|lla|llä|lta|ltä|lle|ksi|tta|ttä|oon|een|iin|na|nä|ta|tä|n|a|ä)(?![a-zåäö])')
_RE_DATE_MONTH = re.compile(r'(?<![\w.,/\-])([1-9]|[12]\d|3[01])\.([ \t\u00a0]+)(tammikuu|helmikuu|maaliskuu|huhtikuu|toukokuu|kesäkuu|heinäkuu|elokuu|syyskuu|lokakuu|marraskuu|joulukuu)(?![\w\-])')
_RE_DATE_MONTH_A = re.compile(r'\.([ \t\u00a0]+)(tammikuu|helmikuu|maaliskuu|huhtikuu|toukokuu|kesäkuu|heinäkuu|elokuu|syyskuu|lokakuu|marraskuu|joulukuu)(?![\w\-])')
_RE_SLASH_SP = re.compile(r'(?<![\w/])(km|m|g|kg|l|€|e|kpl)[ \t]+/[ \t]+(h|s|l|g|kg|min|vrk|kk|kpl|hlö|pv|v|vuosi)(?![\w/])')
_RE_NUM_BEFORE = re.compile(r'\d[ \t\u00a0]*$')
_RE_JA_TAI = re.compile(r'(?<![\w/])(ja)(?:[ \t]+/[ \t]+|/)(tai)(?![\w/])', re.I)
_RE_COMMA_SP = re.compile(r'(?<=[A-Za-zÅÄÖåäö])(,)(?=[A-Za-zÅÄÖåäö])')
_RE_PCT_GATE = re.compile(r'\d%')
_RE_NUM_HY_GATE = re.compile(r'\d[ \t]+([a-zåäö]{4,})')
_RE_PUNCT_SP = re.compile(r'([?!;])(?=[A-Za-zÅÄÖåäö])')
_PRON_GEN_POSS = (
    ('minä', 'minun', 'ni', 'ni'), ('sinä', 'sinun', 'si', 'si'), ('hän', 'hänen', 'an', 'än'),
    ('me', 'meidän', 'mme', 'mme'), ('te', 'teidän', 'nne', 'nne'), ('he', 'heidän', 'an', 'än'),
)
_POSTP_SPECS = (
    ('kanssa', 'kanssa', True, None), ('mielestä', 'mielestä', False, None),
    ('luona', 'luona', True, None), ('luokse', 'luokse', True, 'luokseen'),
    ('puolella', 'puolella', True, None), ('puolesta', 'puolesta', True, None),
    ('puolelle', 'puolelle', True, 'puolelleen'), ('puolelta', 'puolelta', True, None),
    ('takia', 'takia', True, None), ('vuoksi', 'vuokse', True, 'vuokseen'),
    ('jälkeen', 'jälkee', False, 'jälkeensä'), ('edessä', 'edessä', False, None),
    ('takana', 'takana', True, None), ('mukaan', 'mukaa', True, 'mukaansa'),
    ('alla', 'alla', True, None),
    ('vieressä', 'vieressä', False, None), ('vierestä', 'vierestä', False, None),
    ('viereen', 'vieree', False, 'viereensä'), ('vierelle', 'vierelle', False, 'vierelleen'),
    ('viereltä', 'viereltä', False, None),
    ('avulla', 'avulla', True, None), ('seurassa', 'seurassa', True, None),
    ('ansiosta', 'ansiosta', True, None), ('johdosta', 'johdosta', True, None),
    ('ohella', 'ohella', True, None), ('sijasta', 'sijasta', True, None),
    ('alapuolella', 'alapuolella', True, None), ('yläpuolella', 'yläpuolella', True, None),
    ('ulkopuolella', 'ulkopuolella', True, None), ('sisäpuolella', 'sisäpuolella', True, None),
    ('rinnalla', 'rinnalla', True, None), ('rinnalle', 'rinnalle', True, 'rinnalleen'),
    ('rinnalta', 'rinnalta', True, None),
    ('kannalta', 'kannalta', True, None), ('suhteen', 'suhtee', False, 'suhteensa'),
    ('välityksellä', 'välityksellä', False, None),
    ('keskuudessa', 'keskuudessa', True, None), ('keskuuteen', 'keskuutee', True, 'keskuuteensa'),
    ('keskuudesta', 'keskuudesta', True, None),
)
_POSTP_PRON = {
    (nom, postp): f'{gen} {p3 if (nom in ("hän", "he") and p3) else stem + (sb if back else sf)}'
    for postp, stem, back, p3 in _POSTP_SPECS
    for nom, gen, sb, sf in _PRON_GEN_POSS
}
_POSTP_PRON_GEN = {
    (gen, postp): f'{gen} {p3 if (nom in ("hän", "he") and p3) else stem + (sb if back else sf)}'
    for postp, stem, back, p3 in _POSTP_SPECS
    for nom, gen, sb, sf in _PRON_GEN_POSS
}
_POSTP_KEYS = frozenset(postp for postp, *_ in _POSTP_SPECS)
_PRON_PART = {'minä': 'minua', 'sinä': 'sinua', 'hän': 'häntä', 'me': 'meitä', 'te': 'teitä', 'he': 'heitä'}
_PRON_GEN_TO_PART = {'minun': 'minua', 'sinun': 'sinua', 'hänen': 'häntä', 'meidän': 'meitä', 'teidän': 'teitä', 'heidän': 'heitä'}
_NEG_NON3_PASS = _fs('en et emme ette eivät enkö etkö emmekö ettekö eivätkö älä')
_NEG_SUBJ_PRON = _fs('minä sinä hän me te he se ne tämä nämä tuo nuo')
_ADPOS_PART_PRE = _fs('ilman vailla vaille')
_ADPOS_PART_POST = _fs('varten vailla vaille')
_ADPOS_PART_KEYS = _ADPOS_PART_PRE | _ADPOS_PART_POST
_NUM_HY_STEMS = (
    'henki|kerroksi|osai|metri|litrai|kiloi|sentti|milli|tunti|päiväi|viikkoi|kuukauti|'
    'kertai|paikkai|huonei|kulmai|sivui|rivi|astei|grammai|voltti|watti|tuumai|'
    'vetoi|ovi|pyöräi|kieli|vaihei|väri|'
    'luokkai|arvoi|laatui|tasoi|pitui|painoi|kokoi|tehoi|nopeuksi|puolei|suuntai|'
    'akseli|sylinteri|moottori|hevosvoimai|gigai|megai|terai|bitti|kaistai|kanavai|'
    'taajuuksi|merkki|kirjaimi|kappalei|jalkai|käti|sormi|silmäi|päi|korvai'
)
_RE_NUM_HY = re.compile(
    r'(?<!\w)(\d*0)[ \t]+(luvu(?:lla|lle|lta|ssa|sta|n|t|ja|ina|issa|ista|ihin|illa|ille|ilta)|luku)(?![\w])'
    r'|(?<!\w)(\d+)[ \t]+(vuotia(?:s|an|at|ita|iden|ana|aksi|alla|alle|alta|assa|asta)|vuotin(?:en|sen)|vuotis[a-zåäö]*)(?!\w)'
    r'|(?<!\w)(\d+)[ \t]+((?:' + _NUM_HY_STEMS + r')(?:nen|sen|sta|stä|sella|sellä|selle|selta|seltä|sessa|sessä|sesta|sestä|seen|set|sia|siä|sien|silla|sillä|sille|silta|siltä|sissa|sissä|sista|sistä|siin|sena|senä|seksi))(?!\w)'
)
_NUM_HY_HINT = ('luv', 'vuot', 'luku', 'inen', 'isen', 'ista', 'istä', 'iset', 'isia', 'isiä', 'sien', 'iseen', 'isella', 'isellä', 'iselta', 'iseltä', 'isessa', 'isessä', 'isesta', 'isestä', 'isilta', 'isiltä', 'isille', 'isilla', 'isillä', 'isissa', 'isissä', 'isista', 'isistä', 'isiin', 'isena', 'isenä', 'iseksi', 'nen', 'sen')
_RE_PAREN_L = re.compile(r'\(([ \t]+)(?=[^)\s])')
_RE_PAREN_R = re.compile(r'(?<=[^(\s])([ \t]+)\)')
_RE_DASH_HY = re.compile(r'( --? )(?=[^\s+\-*/=0-9|])')
_RE_BARE_URL = re.compile(r'[a-z0-9-]+\.[a-z]{2,}/', re.I)


# --- Apufunktiot ---

def _slim_analyses(raw):
    if not raw:
        return ()
    intern = sys.intern
    keep = _KEEP_KEYS
    out = []
    for a in raw:
        slim = {}
        for k, v in a.items():
            if k in keep:
                slim[intern(k)] = intern(v) if type(v) is str and k not in ('BASEFORM', 'FSTOUTPUT') else v
        out.append(slim)
    return tuple(out)


def _analyze(voikko, word, cache):
    res = cache.get(word)
    if res is None:
        res = cache[word] = _slim_analyses(voikko.analyze(word))
    return res


def _neg_base(w):
    f = w.replace('ä', 'a').replace('ö', 'o')
    for suf in _NEG_CLITICS:
        if f.endswith(suf) and f[:-len(suf)] in _KIELTO:
            return f[:-len(suf)]
    return f


def _has_proper(an):
    return any(a.get('CLASS') in _PROPER for a in an)


def _fin_any(an):
    return any(a.get('CLASS') == 'teonsana' and a.get('MOOD') in _FIN_MOODS and not a.get('PARTICIPLE') and not a.get('INFINITIVE') for a in an)


def _fin_pers(an, act3=False):
    for a in an:
        if a.get('CLASS') == 'teonsana' and a.get('MOOD') in _FIN_MOODS and not a.get('PARTICIPLE') and not a.get('INFINITIVE') and a.get('NEGATIVE') not in ('true', True):
            if (a.get('PERSON') == '3' and a.get('VOICE') != 'passive') if act3 else a.get('PERSON') in ('1', '2', '3'):
                return True
    return False


def _nom_subj(an):
    return any(a.get('SIJAMUOTO') == 'nimento' and not a.get('PARTICIPLE') and a.get('CLASS') in ('nimisana', 'asemosana', 'etunimi', 'sukunimi', 'paikannimi') for a in an)


def _sg_nom_only(an):
    return bool(an) and all(a.get('CLASS') == 'nimisana' and a.get('NUMBER') == 'singular' and a.get('SIJAMUOTO') == 'nimento' for a in an)


def _pl_nom_only(an):
    return bool(an) and all(a.get('CLASS') == 'nimisana' and a.get('NUMBER') == 'plural' and a.get('SIJAMUOTO') == 'nimento' for a in an)


def _only_num(an, classes, skip_part=False, no_poss=False):
    if not an:
        return None
    nums = set()
    for a in an:
        if a.get('CLASS') not in classes or a.get('SIJAMUOTO') != 'nimento' or (skip_part and a.get('PARTICIPLE')) or (no_poss and a.get('POSSESSIVE')):
            return None
        nums.add(a.get('NUMBER'))
    return nums.pop() if len(nums) == 1 else None


def _case_like(orig, fixed):
    return fixed.upper() if orig.isupper() else fixed.capitalize() if orig[:1].isupper() else fixed


def _group_digits(num):
    parts = []
    while len(num) > 3:
        parts.append(num[-3:])
        num = num[:-3]
    parts.append(num)
    return '\u00a0'.join(reversed(parts))


def _coord_back(c, i, stop_words):
    for k in range(i - 1, max(-1, i - 6), -1):
        if c.low[k] in stop_words:
            return True
        if any(a.get('CLASS') == 'teonsana' and '[Tt]' in (a.get('FSTOUTPUT') or '') for a in c.an(k)):
            return False
    return False


def _url_or_email(text, start, end):
    ls, rs = text.rfind(' ', 0, start) + 1, text.find(' ', end)
    chunk = text[ls:rs if rs >= 0 else len(text)]
    return '://' in chunk or '@' in chunk or ('/' in chunk and bool(_RE_BARE_URL.search(chunk)))


# --- Perussäännöt ---

def _r_double_word(c):
    for i in range(len(c.words) - 1):
        if c.low[i] != c.low[i + 1] or not c.empty[i]:
            continue
        prev, cur = c.words[i], c.words[i + 1]
        if len(cur.text) >= 2 and not cur.text[:1].isupper() and not (prev.text[:1].isupper() and prev.start > 0):
            c.add(cur.start, cur.end, f'Sana "{cur.text}" toistuu peräkkäin.', rule='DOUBLE_WORD', cat='grammar', sev='error')


def _conneg_ok(an, plural, imp_pl=False):
    if imp_pl:
        return any(a.get('CLASS') == 'teonsana' and '[Tk]' in (a.get('FSTOUTPUT') or '') and a.get('NEGATIVE') in ('true', True) for a in an)
    for a in an:
        fst, cls = a.get('FSTOUTPUT') or '', a.get('CLASS')
        if '[Tk]' in fst or '[Ll][Rt]' in fst or (a.get('PERSON') == '4' and a.get('NEGATIVE') == 'true'):
            return True
        if cls == 'teonsana' and '[Tt]' in fst and a.get('NEGATIVE') in ('true', 'both'):
            return True
        if cls == 'laatusana' and '[Ll][Ru]' in fst and ('[Nm]' in fst) == plural:
            return True
        if a.get('MOOD') in ('conditional', 'potential') and a.get('PERSON') in ('3', '4'):
            return True
    return False


def _imp_conneg_later(c, i):
    """Onko käskykiellolla -ko/-kö-muoto myöhemmin ("älkää väsyneinä ajako") ennen seuraavaa kieltoa."""
    for w, low in zip(c.words[i + 1:], c.low[i + 1:]):
        if low.removesuffix('kä') in _NEG_ALL:
            return False
        if _conneg_ok(c.an(w.text), True, imp_pl=True):
            return True
    return False


def _r_negation(c):
    for i, low in enumerate(c.low):
        if low in _NEG_SG or low in _NEG_PL:
            tok, plural, imp_pl = c.words[i], low in _NEG_PL, low in _NEG_IMP_PL
            for nxt in c.words[i + 1:i + 4]:
                frag = c.text[tok.end:nxt.start]
                if any(ch in frag for ch in ',()"”*[]'):
                    break
                an = c.an(nxt.text)
                if any(a.get('CLASS') in ('laatusana', 'nimisana') and a.get('SIJAMUOTO') not in ('nimento', None) and not a.get('PARTICIPLE') for a in an):
                    continue
                is_a_inf = any(a.get('CLASS') == 'teonsana' and a.get('MOOD') == 'A-infinitive' for a in an)
                if low == 'ei' and i > 0 and ',' in c.gaps[i - 1] and is_a_inf:
                    break
                if is_a_inf and not imp_pl and nxt is c.words[i + 1]:
                    bad_inf = low in _NEG_NON3_PASS
                    if not bad_inf and low in ('ei', 'eikö', 'ettei') and i > 0 and c.empty[i - 1]:
                        pl = c.low[i - 1]
                        if pl in _NEG_SUBJ_PRON:
                            bad_inf = True
                        else:
                            pan = c.an(i - 1)
                            bad_inf = bool(pan) and all(
                                a.get('SIJAMUOTO') == 'nimento'
                                and a.get('CLASS') in ('nimisana', 'nimisana_laatusana', 'etunimi', 'sukunimi')
                                and not a.get('POSSESSIVE')
                                for a in pan
                            )
                    if bad_inf:
                        c.add(nxt.start, nxt.end,
                              f'Kieltoverbin "{tok.text}" kanssa käytetään konnegatiivia, ei perusmuotoa "{nxt.text}".',
                              rule='NEG_CONNEGATIVE', cat='grammar', sev='error')
                        break
                if not any((a.get('CLASS') == 'teonsana' and ('[Tt]' in (a.get('FSTOUTPUT') or '') or '[Tk]' in (a.get('FSTOUTPUT') or ''))) or a.get('PERSON') == '4' or (a.get('CLASS') == 'laatusana' and ('[Ll][Ru]' in (a.get('FSTOUTPUT') or '') or '[Ll][Rt]' in (a.get('FSTOUTPUT') or ''))) for a in an):
                    continue
                if not _conneg_ok(an, plural, imp_pl=imp_pl) and not (imp_pl and _imp_conneg_later(c, i)):
                    msg = (f'Kielteisen käskymuodon "{tok.text}" kanssa pääverbissä käytetään -ko/-kö-konnegatiivia (esim. "älkää tehkö", "älkää menkö").'
                           if imp_pl else
                           'Kieltoverbin liittomuoto: kieltoverbin kanssa käytetään konnegatiivia (esim. "en tiennyt", "emme tienneet", ei "en tienneet").')
                    c.add(nxt.start, nxt.end, msg, rule='NEG_CONNEGATIVE', cat='grammar', sev='error')
                break
        # Pilkku ("olin minä, ei hän") ja rinnastus ("sinä ja minä emme") eivät ole virheitä.
        if (i + 1 < len(c.words) and (want := _PRON_KIELTO.get(low)) and c.low[i + 1] in _KIELTO_PERS and c.low[i + 1] != want
                and c.empty[i] and not (i and (c.low[i - 1] in ('ja', 'sekä', 'tai', 'eli') or (c.low[i - 1] == 'että' and 'sekä' in c.wset)))):
            cur = c.words[i + 1]
            c.add(cur.start, cur.end, f'Kieltosanan kongruenssi: pronominin "{c.words[i].text}" kanssa käytetään muotoa "{want}".', [want], rule='NEG_NUMBER', cat='grammar', sev='error')


def _r_olla(c):
    for i in range(len(c.words) - 1):
        if c.low[i + 1] not in _OLLA_3P or c.low[i] == 'kaikki' or ',' in c.gaps[i]:
            continue
        prev, cur = c.words[i], c.words[i + 1]
        van = [a for a in c.an(i + 1) if a.get('CLASS') == 'teonsana']
        if not van:
            continue
        is_sg = any(a.get('BASEFORM') == 'olla' and a.get('NUMBER') == 'singular' and a.get('PERSON') == '3' and a.get('MOOD') == 'indicative' and a.get('TENSE') == 'present_simple' for a in van)
        is_pl = any(a.get('BASEFORM') == 'olla' and a.get('NUMBER') == 'plural' and a.get('PERSON') == '3' and a.get('MOOD') == 'indicative' and a.get('TENSE') == 'present_simple' for a in van)
        seka_etta = (is_sg and i >= 3 and c.low[i - 1] == 'että' and 'sekä' in c.low[max(0, i - 6):i - 1])
        if _coord_back(c, i, ('ja', 'sekä', 'tai')) and not seka_etta:
            continue
        pan = c.an(i)
        if not pan or _has_proper(pan) or any(a.get('CLASS') != 'nimisana' for a in pan) or c.low[i].endswith(_POSS_END) or (prev.text[:1].isupper() and i > 0 and not seka_etta):
            continue
        if (seka_etta or (is_sg and any(a.get('NUMBER') == 'plural' and a.get('SIJAMUOTO') == 'nimento' for a in pan) and not any(a.get('NUMBER') == 'singular' for a in pan))):
            if seka_etta and not any(a.get('SIJAMUOTO') == 'nimento' for a in pan):
                continue
            pass_ahead = False
            scan = c.words[i + 1:i + 12]
            in_paren = False
            for idx_s, w in enumerate(scan):
                if idx_s > 0:
                    gap = c.text[scan[idx_s - 1].end:w.start]
                    if any(ch in gap for ch in '.;:!?'):
                        break
                    if ',' in gap:
                        if in_paren:
                            in_paren = False
                        else:
                            # Ohita sulkeva välihuomautus ", ...,"; katkaise yksinäiseen pilkkuun.
                            rest = c.text[w.start:scan[-1].end]
                            if ',' in rest and not any(ch in rest.split(',', 1)[0] for ch in '.;:!?'):
                                in_paren = True
                                continue
                            break
                if in_paren:
                    continue
                if any(a.get('PARTICIPLE') in ('present_passive', 'past_passive') for a in c.an(w.text)):
                    pass_ahead = True
                    break
            if not pass_ahead:
                c.add(cur.start, cur.end, f'Kongruenssi: monikollinen subjekti ("{prev.text}") vaatii monikollisen verbin (esim. "ovat").', ['ovat'], rule='SV_AGREEMENT', cat='grammar', sev='error')
        elif is_pl and any(a.get('NUMBER') == 'singular' and a.get('SIJAMUOTO') == 'nimento' for a in pan) and not any(a.get('NUMBER') == 'plural' for a in pan):
            c.add(cur.start, cur.end, f'Kongruenssi: yksiköllinen subjekti ("{prev.text}") vaatii yksiköllisen verbin (esim. "on").', ['on'], rule='SV_AGREEMENT', cat='grammar', sev='error')


def _seka_etta_sg_verb(c, i):
    """Tunnistaa rakenteen 'sekä X että Y <yks. 3. p. verbi>' (ei olla, ei passiivi/partitiivi)."""
    if i < 3 or not c.empty[i]:
        return False
    seka_idx = None
    for k in range(i - 2, max(-1, i - 8), -1):
        if ',' in c.gaps[k]:
            return False
        if c.low[k] == 'sekä':
            seka_idx = k
            break
    if seka_idx is None:
        return False
    etta_idx = next((k for k in range(i - 1, seka_idx, -1) if c.low[k] == 'että'), None)
    if etta_idx is None or etta_idx == seka_idx + 1:
        return False
    if any((an := c.an(k)) and _fin_any(an) and not any(a.get('CLASS') in ('nimisana', 'laatusana', 'nimisana_laatusana') for a in an) for k in range(seka_idx + 1, i) if k != etta_idx):
        return False
    # Hylkää partitiivinen/omanto-subjekti NP1:ssä (esim. "sekä maitoa että mehua kului",
    # "sekä koiran että kissan omistaja nukkuu").
    np1_w = c.words[etta_idx - 1]
    if not np1_w.text.endswith('-'):
        np1_an = c.an(etta_idx - 1)
        if not np1_an or any(a.get('SIJAMUOTO') == 'osanto' for a in np1_an):
            return False
        if (i - 1 != etta_idx
                and any(a.get('SIJAMUOTO') == 'omanto' for a in np1_an)
                and not any(a.get('SIJAMUOTO') == 'nimento' for a in np1_an)):
            prev_an = c.an(i - 1)
            if (prev_an and any(a.get('SIJAMUOTO') == 'omanto' for a in prev_an)
                    and not any(a.get('SIJAMUOTO') == 'nimento' for a in prev_an)):
                return False
    pan = c.an(i)
    if not pan or not any(a.get('CLASS') in ('nimisana', 'etunimi', 'sukunimi') and a.get('NUMBER') == 'singular' and a.get('SIJAMUOTO') == 'nimento' for a in pan):
        return False
    if any(a.get('SIJAMUOTO') in ('osanto', 'omanto') or a.get('NUMBER') == 'plural' or a.get('POSSESSIVE') for a in pan):
        return False
    van = c.an(i + 1)
    if not van or any(a.get('BASEFORM') == 'olla' or a.get('VOICE') == 'passive' or a.get('PERSON') == '4' or a.get('NUMBER') == 'plural' or a.get('NEGATIVE') in ('true', True) for a in van):
        return False
    return any(
        a.get('CLASS') == 'teonsana' and a.get('PERSON') == '3' and a.get('NUMBER') == 'singular'
        and a.get('VOICE') != 'passive' and a.get('MOOD') in _FIN_MOODS
        and not a.get('PARTICIPLE') and not a.get('INFINITIVE')
        for a in van
    )


def _r_sg_subj_pl_verb(c):
    has_seka = 'sekä' in c.wset and 'että' in c.wset
    for i in range(len(c.words) - 1):
        clow = c.low[i + 1]
        if clow in _OLLA_3P:
            continue
        if has_seka and _seka_etta_sg_verb(c, i):
            cur = c.words[i + 1]
            c.add(cur.start, cur.end,
                  f'Kongruenssi: sekä–että-subjekti vaatii monikon verbin (verbi "{cur.text}" on yksikössä).',
                  rule='SV_NUMBER_NONOLLA', cat='grammar')
            continue
        if len(clow) < 5 or not clow.endswith(_3PL_END) or not c.empty[i]:
            continue
        prev, cur = c.words[i], c.words[i + 1]
        if c.low[i] in _SG_SUBJ_SKIP or (prev.text[:1].isupper() and i > 0) or (i == 0 and prev.text[:1].islower()):
            continue
        ord_ctx = c.text[:prev.start] if prev.start >= 8 else (c.before + c.text[:prev.start])
        if _coord_back(c, i, _COORD) or _RE_COORD_BEFORE.search(c.text[max(0, prev.start - 30):prev.start]) or _RE_ORD_BEFORE.search(ord_ctx):
            continue
        van = c.an(i + 1)
        if not any(a.get('CLASS') == 'teonsana' and a.get('PERSON') == '3' and a.get('NUMBER') == 'plural' and a.get('MOOD') in _FIN_MOODS for a in van) or any(a.get('BASEFORM') == 'olla' for a in van):
            continue
        pan = c.an(i)
        if _sg_nom_only(pan) and not _has_proper(pan) and not any(a.get('POSSESSIVE') for a in pan):
            c.add(cur.start, cur.end, f'Kongruenssi: yksiköllinen subjekti ("{prev.text}") ja monikon 3. persoonan verbi "{cur.text}". Tarkista luku.', rule='SV_NUMBER_NONOLLA', cat='grammar')


def _is_half_nom_noun(can):
    return (any(a.get('CLASS') == 'nimisana' and a.get('NUMBER') in ('singular', 'plural') and a.get('SIJAMUOTO') == 'nimento' and not a.get('POSSESSIVE') for a in can)
            and not any(a.get('SIJAMUOTO') in ('osanto', 'omanto') or a.get('CLASS') == 'lukusana' for a in can))


def _r_num_noun_case(c):
    for i in range(len(c.words) - 1):
        prev, cur = c.words[i], c.words[i + 1]
        is_half = c.low[i] == 'puolitoista'
        digit = bool(_RE_PLAIN_COUNT.fullmatch(prev.text))
        if (not is_half and c.low[i] not in _NUM_NOM and not digit) or c.gaps[i].strip() or (digit and not _INLINE_GAP.fullmatch(c.gaps[i])) or cur.text[:1].isupper():
            continue
        if (i > 0 and c.low[i - 1] in _NUM_CTX_SKIP) or c.low[i + 1] in _NUM_NOM or c.low[i + 1] in _NUM_BIG:
            continue
        if digit and (i == 0 or c.low[i - 1] not in _COUNT_VERBS or not _INLINE_GAP.fullmatch(c.text, c.words[i - 1].end, prev.start)):
            continue
        if digit and c.low[i + 1] in _ARITH_WORDS and _RE_RIGHT_OP.match(c.text, cur.end):
            continue
        can = c.an(i + 1)
        if is_half:
            if _is_half_nom_noun(can):
                c.add(cur.start, cur.end, f'Numeraalin "{prev.text}" jälkeen laskettava on yksikön partitiivissa (esim. "puolitoista vuotta"), ei nominatiivissa.', rule='NUM_NOUN_CASE', cat='grammar')
            elif (i + 2 < len(c.words) and c.empty[i + 1] and not c.words[i + 2].text[:1].isupper()
                  and any(a.get('CLASS') in ('laatusana', 'nimisana_laatusana') and a.get('SIJAMUOTO') == 'nimento' and not a.get('POSSESSIVE') for a in can)
                  and not any(a.get('SIJAMUOTO') in ('osanto', 'omanto') or a.get('CLASS') == 'lukusana' for a in can)
                  and _is_half_nom_noun(c.an(i + 2))):
                n2 = c.words[i + 2]
                c.add(n2.start, n2.end, f'Numeraalin "{prev.text}" jälkeen laskettava on yksikön partitiivissa (esim. "puolitoista vuotta"), ei nominatiivissa.', rule='NUM_NOUN_CASE', cat='grammar')
        elif (_sg_nom_only(can) or _pl_nom_only(can)) and not _has_proper(can) and not any(a.get('POSSESSIVE') for a in can):
            c.add(cur.start, cur.end, f'Numeraalin "{prev.text}" jälkeen laskettava on yksikön partitiivissa (esim. "kolme lasta"), ei nominatiivissa.', rule='NUM_NOUN_CASE', cat='grammar')


def _r_attr_agreement(c):
    # Bolt #2: bind context attributes locally and skip c.an() method wrapper.
    words, low, empty, cache, voikko = c.words, c.low, c.empty, c.cache, c.voikko
    n = len(words)
    for i in range(n - 1):
        lw = low[i]
        if not empty[i] or lw in _NON_ADJ_SKIP or low[i + 1] in _ATTR_NOUN_SKIP or len(lw) < 2:
            continue
        adj, noun = words[i], words[i + 1]
        if noun.text[:1].isupper() or (adj.text[:1].isupper() and i > 0):
            continue
        at = adj.text
        aan = cache.get(at)
        if aan is None:
            aan = cache[at] = _slim_analyses(voikko.analyze(at))
        a_num = _only_num(aan, ('laatusana', 'nimisana_laatusana'), skip_part=True)
        if not a_num:
            continue
        nt = noun.text
        nan = cache.get(nt)
        if nan is None:
            nan = cache[nt] = _slim_analyses(voikko.analyze(nt))
        n_num = _only_num(nan, ('nimisana',), no_poss=True)
        if not n_num or a_num == n_num or _has_proper(nan):
            continue
        if i + 2 < n:
            g1 = c.gaps[i + 1]
            if empty[i + 1] or any(ch in g1 for ch in '+-/'):
                wt = words[i + 2].text
                wan = cache.get(wt)
                if wan is None:
                    wan = cache[wt] = _slim_analyses(voikko.analyze(wt))
                if any(ch in g1 for ch in '+-/') or _only_num(wan, ('nimisana',), no_poss=True):
                    continue
        c.add(adj.start, noun.end, f'Kongruenssi: laatusana "{adj.text}" ja substantiivi "{noun.text}" ovat eri luvussa (esim. "isot talot", "iso talo").', rule='ATTR_AGREEMENT', cat='grammar')


def _r_lowercase_names(c):
    for i in range(1, len(c.words)):
        tok = c.words[i]
        if tok.text[:1].isupper():
            an = c.an(i)
            if not _has_proper(an) and any((a.get('BASEFORM') or '').lower() in _PIENET_ALKUT for a in an):
                c.add(tok.start, tok.end, 'Aakkosellisuus: kuukausien, viikonpäivien ja vuodenaikojen nimet kirjoitetaan pienellä alkukirjaimella. Jos sana on erisnimi (esim. sukunimi), älä muuta.', [c.low[i]], rule='CAP_COMMON_NOUN', cat='style', sev='style')


def _r_pron_verb(c):
    for i in range(len(c.words) - 1):
        req = _PRON_VERB_REQ.get(c.low[i])
        if not req or c.low[i + 1] in _KIELTO:
            continue
        all_an = c.an(i + 1)
        van = [a for a in all_an if a.get('CLASS') == 'teonsana' and a.get('MOOD') in ('indicative', 'potential', 'conditional', 'imperative')]
        if not van or len(van) < len(all_an):
            continue
        if any(a.get('NEGATIVE') in ('true', 'both', True) for a in van) and any(_neg_base(c.low[k]) in _KIELTO for k in range(max(0, i - 3), i)):
            continue
        pers = [(a.get('PERSON'), a.get('NUMBER')) for a in van if a.get('PERSON') in ('1', '2', '3')]
        if not pers or req in pers:
            continue
        fnd, prev, cur = pers[0], c.words[i], c.words[i + 1]
        form = _OLLA_PARADIGM.get((van[0].get('TENSE'), req[0], req[1])) if van[0].get('BASEFORM') == 'olla' else None
        c.add(cur.start, cur.end, f'Persoonakongruenssi: pronominin "{prev.text}" kanssa verbin tulee olla {"monikon" if req[1] == "plural" else "yksikön"} {req[0]}. persoonassa, mutta "{cur.text}" on {"yksikön" if fnd[1] == "singular" else "monikon"} {fnd[0]}. persoonaa.', [form] if form else [], rule='PRON_VERB_AGREEMENT', cat='grammar', sev='error')


def _split_tu_clitic(word):
    if word.endswith(('tu', 'ty')):
        return word, ''
    for suf in _TU_CLITICS:
        if word.endswith(suf) and word[:-len(suf)].endswith(('tu', 'ty')):
            return word[:-len(suf)], suf
    return '', ''


def _passive_only_participle_verb(analyses):
    verbs = set()
    for a in analyses:
        m = _RE_XP.search(a.get('FSTOUTPUT') or '') if a.get('CLASS') == 'laatusana' and a.get('PARTICIPLE') == 'past_passive' else None
        if not m:
            return None
        verbs.add(m.group(1))
    return verbs.pop() if len(verbs) == 1 else None


def check_active_perfect_passive_participle(sent_text, offset, words, voikko, cache):
    """"Minä olen menty" -> "olen mennyt" (VISK §1292)."""
    out = []
    for i, tok in enumerate(words):
        low = tok.lower
        num = _OLLA_NON3.get(low)
        if num is None and low == 'ole' and i > 0 and words[i - 1].lower in _NEG_FOR_OLE:
            num = 'plural' if words[i - 1].lower in ('emme', 'ette', 'eivät') else 'singular'
        if num is None:
            continue
        j = i + 1
        while j < len(words) and j - i <= 2 and words[j].lower in _PERFECT_ADV and not sent_text[words[j - 1].end:words[j].start].strip():
            j += 1
        if j >= len(words) or sent_text[words[j - 1].end:words[j].start].strip():
            continue
        nxt = words[j]
        base, clitic = _split_tu_clitic(nxt.lower)
        if not base or (verb := _passive_only_participle_verb(_analyze(voikko, nxt.text, cache))) not in _INTRANSITIVE_NUT:
            continue
        sg, pl = _INTRANSITIVE_NUT[verb]
        brepl = pl if num == 'plural' else sg
        q = clitic in ('ko', 'kö')
        repl = brepl if q else brepl + clitic
        ex = f'{words[i - 1].text}kö ole {brepl}' if low == 'ole' and i > 0 and words[i - 1].lower in _NEG_FOR_OLE else f'{tok.text}ko {brepl}'
        hint = f' Kysymysliite siirretään apuverbiin: "{ex}".' if q else ''
        out.append(Suggestion('PERFECT_PASSIVE_PARTICIPLE', 'grammar', 'error', offset + nxt.start, offset + nxt.end,
            f'Aktiivin perfekti muodostetaan NUT-partisiipilla ("{tok.text} {repl}"). TU-partisiippi kuuluu passiivin perfektiin, jossa apuverbi on yksikön 3. persoonassa ("on {nxt.text}").{hint}',
            [] if q else [repl]))
    return out


# --- Typografia ja merkit (ohjepankki) ---

def _range_ok(a, b):
    if (len(a) == 4 and 1800 <= int(a) <= 2199) or (len(b) == 4 and 1800 <= int(b) <= 2199):
        return not (len(a) == 4 and len(b) == 2 and 1 <= int(b) <= 12)
    return len(a) <= 2 and len(b) <= 2 and not (len(b) == 1 and len(a) >= 2)


def _iter_colon_sp(text):
    pos, tlen = 0, len(text)
    while (idx := text.find(':', pos)) >= 0:
        pos = idx + 1
        if idx < 3 or idx + 1 >= tlen or text[idx - 1] not in _LOWER_FI or text[idx + 1] not in _LOWER_FI:
            continue
        l = idx - 1
        while l > 0 and text[l - 1] in _LOWER_FI:
            l -= 1
        if idx - l < 3 or (l > 0 and (text[l - 1].isalnum() or text[l - 1] in '_/:')):
            continue
        if (m := _RE_COLON_RHS.match(text, idx + 1)):
            yield l, m.end(), text[l:idx], m.group(1)


def _iter_sp_before(text):
    hits, tlen = [], len(text)
    for ch in '?!;:.':
        if (' ' + ch) not in text and ('\t' + ch) not in text:
            continue
        pos = 0
        while (idx := text.find(ch, pos)) >= 0:
            pos = idx + 1
            if idx == 0 or text[idx - 1] not in ' \t':
                continue
            j = idx - 1
            while j > 0 and text[j - 1] in ' \t':
                j -= 1
            if j == 0 or text[j - 1] not in _SP_PRE:
                continue
            nxt = text[idx + 1] if idx + 1 < tlen else ''
            if (ch == '.' and nxt and (nxt == '.' or nxt == '_' or nxt.isalnum())) or (ch != '.' and nxt and nxt in ')DPp([/\\-='):
                continue
            hits.append((j, idx + 1, ch))
    hits.sort()
    return hits


def _iter_paren_r(text):
    pos = 0
    while (idx := text.find(')', pos)) >= 0:
        pos = idx + 1
        if idx == 0 or text[idx - 1] not in ' \t':
            continue
        j = idx - 1
        while j > 0 and text[j - 1] in ' \t':
            j -= 1
        if j > 0 and text[j - 1] != '(' and not text[j - 1].isspace():
            yield j, idx + 1


def _iter_anchored_digits(text, anchor_re, full_re, max_back):
    for am in anchor_re.finditer(text):
        s, lim = am.start(), max(0, am.start() - max_back)
        while s > lim and text[s - 1].isdigit():
            s -= 1
        if (m := full_re.match(text, s)):
            yield m


def _numg_pre_ok(text, s):
    return s == 0 or not (text[s - 1].isalnum() or text[s - 1] in _NUMG_BAD_PRE)


def _check_fulltext_typo(text, offset, has_digit):
    out, low = [], text.lower()
    if '....' in text:
        out += [Suggestion('TYPO_ELLIPSIS_DOTS', 'style', 'warning', offset + m.start(), offset + m.end(),
                           'Kolme pistettä merkitään tarkalleen kolmella pisteellä ("…"), ei neljällä tai useammalla.', ['\u2026'])
                for m in _RE_ELLIPSIS_DOTS.finditer(text)
                if (m.start() == 0 or text[m.start() - 1] != '.') and not _blank_before(text, m.start())]
    if '..' in text:
        out += [Suggestion('TYPO_DOUBLE_DOT', 'style', 'warning', offset + m.start(), offset + m.end(),
                           'Kahden pisteen sijaan käytetään yhtä pistettä (".") tai kolmea pistettä ("…").', ['.'])
                for m in _RE_DOUBLE_DOT.finditer(text)
                if (m.start() == 0 or text[m.start() - 1] not in './\\[({<')
                and not _url_or_email(text, m.start(), m.end())
                and not _blank_before(text, m.start())
                and not (m.start() > 0 and text[m.start() - 1].isalnum() and m.end() < len(text) and text[m.end()].isalnum())]
    if ':' in text:
        out += [Suggestion('TYPO_COLON_SPACE', 'style', 'warning', offset + s, offset + e,
                           f'Kaksoispisteen jälkeen tulee välilyönti ("{a}: {b}").', [f'{a}: {b}'])
                for s, e, a, b in _iter_colon_sp(text)
                if b not in _FI_COLON_SUFFIXES and b not in _CSS_PSEUDO and not _url_or_email(text, s, e)]
    if 'esim.' in low and 'esimerkiksi' in low:
        out += [Suggestion('STYLE_PLEONASM', 'style', 'style', offset + m.start(), offset + m.end(),
                           'Toisteinen ilmaus: käytä joko "esim." tai "esimerkiksi".')
                for m in _RE_PLEONASM_ESIM.finditer(text)]
    if '.' in text and any(k in low for k in ('klo.', 'nro.', 'hlö.', 'psta.', 'tri.')):
        out += [Suggestion('TYPO_ABBR_NO_DOT', 'spelling', 'warning', offset + m.start(), offset + m.end(),
                           f'Sisälyhenteen "{m.group(1).lower()}" perään ei tule pistettä.', [m.group(1)]) for m in _RE_ABBR_NODOT.finditer(text)]
    # Bolt: anchor lookbehind-free punctuation/colon/paren scans on C-level str.find.
    if any(s in text for s in _SP_BEFORE_TRIG):
        out += [Suggestion('TYPO_SPACE_BEFORE_PUNCT', 'style', 'warning', offset + s, offset + e,
                           f'Välimerkin "{ch}" eteen ei tule välilyöntiä.', [ch])
                for s, e, ch in _iter_sp_before(text)]
    if '?' in text or '!' in text or ';' in text:
        out += [Suggestion('TYPO_PUNCT_SPACE', 'style', 'warning', offset + m.start(1), offset + m.end(1),
                           f'Välimerkin "{m.group(1)}" jälkeen tulee välilyönti.', [m.group(1) + ' '])
                for m in _RE_PUNCT_SP.finditer(text)
                if m.start() > 0 and text[m.start() - 1] in _ALNUM_FI
                and not _url_or_email(text, m.start(), m.end())
                and not (m.group(1) == ';' and '&' in text[max(0, m.start() - 12):m.start()])]
    if ' - ' in text or ' -- ' in text:
        out += [Suggestion('TYPO_DASH_HYPHEN', 'style', 'style', offset + m.start(1), offset + m.end(1),
                           'Ajatusviivana käytetään pidempää viivaa (" – "), ei yhdysmerkkiä.', [' \u2013 '])
                for m in _RE_DASH_HY.finditer(text)
                if m.start() > 0 and not text[m.start() - 1].isspace() and text[m.start() - 1] not in '+-*/=(|'
                and not _url_or_email(text, m.start(), m.end())]
    if '( ' in text or '(\t' in text:
        out += [Suggestion('TYPO_PAREN_SPACE', 'style', 'warning', offset + m.start(), offset + m.end(),
                           'Sulkeen sisäpuolelle ei tule välilyöntiä.', ['(']) for m in _RE_PAREN_L.finditer(text)]
    if ' )' in text or '\t)' in text:
        out += [Suggestion('TYPO_PAREN_SPACE', 'style', 'warning', offset + s, offset + e,
                           'Sulkeen sisäpuolelle ei tule välilyöntiä.', [')']) for s, e in _iter_paren_r(text)]
    if not has_digit:
        return out
    if '%' in text and _RE_PCT_GATE.search(text):
        out += [Suggestion('TYPO_PERCENT_SPACE', 'style', 'warning', offset + m.start(), offset + m.end(),
                           'Numeron ja prosenttimerkin väliin tulee välilyönti ("10 %").', [m.group(1) + '\u00a0%'])
                for m in _RE_PERCENT.finditer(text)]
    if '%:' in text:
        out += [Suggestion('TYPO_PERCENT_COMPOUND', 'style', 'warning', offset + m.start(), offset + m.end(),
                           f'Prosenttinen-johdos kirjoitetaan auki yhdysmerkillä ("{m.group(1)}-prosentt{m.group(2).lower()}").',
                           [f'{m.group(1)}-prosentt{m.group(2).lower()}'])
                for m in _RE_PCT_COMP.finditer(text)]
    if 'klo' in low or 'kello' in low:
        if ':' in text:
            for m in _RE_CLOCK_COLON.finditer(text):
                if (hh := int(m.group(2))) <= 24 and int(m.group(3)) <= 59:
                    fix = f'{m.group(1)} {hh}.{m.group(3)}'
                    out.append(Suggestion('TYPO_CLOCK_FORMAT', 'style', 'style', offset + m.start(), offset + m.end(), f'Suomenkielisessä asiatekstissä tunnit ja minuutit erotetaan pisteellä ("{fix}"). Ohje on suositus.', [fix]))
        out += [Suggestion('TYPO_CLOCK_FORMAT', 'style', 'style', offset + m.start(), offset + m.end(), 'Kellonaikaan ei yleensä merkitä etunollaa ("klo 9.15"). Ohje on suositus.', [])
                for m in _RE_CLOCK_ZERO.finditer(text) if int(m.group(2)) <= 9]
    if '-' in text:
        for m in _iter_anchored_digits(text, _RE_DATE_ISO_A, _RE_DATE_ISO, 4):
            if 1 <= (mo := int(m.group(2))) <= 12 and 1 <= (d := int(m.group(3))) <= 31:
                fix = f'{d}.{mo}.{int(m.group(1))}'
                out.append(Suggestion('TYPO_DATE_FORMAT', 'style', 'warning', offset + m.start(), offset + m.end(), f'Suomenkielisessä tekstissä päiväys merkitään nousevasti pistein ("{fix}"). Laskeva ISO-muoto on standardinmukainen mutta ei suositeltu.', [fix]))
    if '/' in text:
        for m in _iter_anchored_digits(text, _RE_DATE_SLASH_A, _RE_DATE_SLASH, 2):
            a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if 0 < a <= 31 and 0 < b <= 31:
                repl = [f'{a}.{b}.{y}'] if a > 12 >= b else [f'{b}.{a}.{y}'] if b > 12 >= a else []
                out.append(Suggestion('TYPO_DATE_FORMAT', 'style', 'warning', offset + m.start(), offset + m.end(), 'Suomenkielisessä tekstissä päiväys merkitään pistein, ei kauttaviivoin ("3.4.2025").', repl))
    if '.' in text:
        if '0' in text:
            for m in _iter_anchored_digits(text, _RE_DATE_ZERO_A, _RE_DATE_ZERO, 2):
                d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
                if 1800 <= y <= 2199 and (m.group(1)[0] == '0' or m.group(2)[0] == '0'):
                    fix = f'{d}.{mo}.{y}'
                    out.append(Suggestion('TYPO_DATE_FORMAT', 'style', 'style', offset + m.start(), offset + m.end(),
                                          f'Suomenkielisessä päiväyksessä ei yleensä käytetä etunollia ("{fix}"). Ohje on suositus.', [fix]))
        if 'kuu' in text and any(mn in text for mn in _MONTH_NOMS):
            out += [Suggestion('TYPO_DATE_MONTH_CASE', 'grammar', 'warning', offset + m.start(), offset + m.end(),
                               f'Päiväyksessä kuukauden nimi on partitiivissa ("{m.group(1)}.{m.group(2)}{m.group(3)}ta").',
                               [f'{m.group(1)}.{m.group(2)}{m.group(3)}ta'])
                    for m in _iter_anchored_digits(text, _RE_DATE_MONTH_A, _RE_DATE_MONTH, 2)]
        if any(u in text for u in _UNIT_NODOT_TRIG):
            out += [Suggestion('TYPO_UNIT_NO_DOT', 'spelling', 'warning', offset + m.start(), offset + m.end(),
                               f'Mittayksikön "{m.group(2)}" perään ei tule pistettä.',
                               [f'{m.group(1)}{m.group(2)}'])
                    for m in _RE_UNIT_NODOT.finditer(text) if not _url_or_email(text, m.start(), m.end())]
        # Bolt #3: avoid scanning every ". " with lookbehind _RE_DATE_SPACE.
        if ('. ' in text or '.\t' in text) and _RE_DATE_SPACE_GATE.search(text):
            for m in _RE_DATE_SPACE.finditer(text):
                if m.group(1) is not None:
                    d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
                    if 1800 <= y <= 2199:
                        fix = f'{d}.{mo}.{y}'
                        out.append(Suggestion('TYPO_DATE_SPACE', 'style', 'warning', offset + m.start(), offset + m.end(),
                                              f'Päiväyksen pisteiden jälkeen ei tule välilyöntiä ("{fix}").', [fix]))
                else:
                    before_word = text[:m.start()].rstrip().rsplit(' ', 1)[-1].rstrip('.,;:!?').lower()
                    if before_word in _DATE_LIST_BEFORE or _RE_DATE_ORD_AFTER.match(text, m.end()):
                        continue
                    fix = f'{int(m.group(4))}.{int(m.group(5))}.'
                    out.append(Suggestion('TYPO_DATE_SPACE', 'style', 'warning', offset + m.start(), offset + m.end(),
                                          f'Päiväyksen pisteiden jälkeen ei tule välilyöntiä ("{fix}").', [fix]))
    for m in _RE_NUMG5.finditer(text):
        if not _numg_pre_ok(text, m.start()):
            continue
        num, prev = m.group(1), text[max(0, m.start() - 24):m.start()].rstrip().rsplit(' ', 1)[-1]
        if not (_RE_NUMG_COMP.match(text, m.end()) or (len(prev) >= 2 and prev.isalpha() and prev.isupper()) or (len(num) == 5 and text[m.end():].lstrip(' \u00a0')[:1].isupper())):
            fix = _group_digits(num)
            out.append(Suggestion('TYPO_NUMBER_GROUP', 'style', 'warning', offset + m.start(1), offset + m.end(1), f'Luku ryhmitellään kolmen numeron ryhmiin lopusta alkaen ("{fix}").', [fix]))
    for m in _RE_NUMG4.finditer(text):
        if not _numg_pre_ok(text, m.start()):
            continue
        fix = _group_digits(m.group(1))
        out.append(Suggestion('TYPO_NUMBER_GROUP', 'style', 'warning', offset + m.start(1), offset + m.end(1), f'Luku ryhmitellään kolmen numeron ryhmiin lopusta alkaen ("{fix}").', [fix]))
    return out


def check_typography(sent_text, offset, clock=False):
    has_digit = not _DIGITS.isdisjoint(sent_text)
    if clock:
        return _check_fulltext_typo(sent_text, offset, has_digit) if (has_digit or any(ch in sent_text for ch in '.?!;:-()')) else []
    out, low = [], sent_text.lower()
    if has_digit:
        if '€' in sent_text or '$' in sent_text or '£' in sent_text:
            out += [Suggestion('TYPO_CURRENCY_SPACE', 'style', 'warning', offset + m.start(), offset + m.end(), 'Numeron ja rahayksikön tunnuksen väliin tulee välilyönti ("29,90 €").', [m.group(1) + '\u00a0' + m.group(2)]) for m in _RE_CURRENCY.finditer(sent_text)]
        if '€' in sent_text or '£' in sent_text:
            for m in _RE_CURRENCY_PRE.finditer(sent_text):
                if not _url_or_email(sent_text, m.start(), m.end()):
                    sym, num = m.group(1), m.group(2).replace(' ', '\u00a0')
                    out.append(Suggestion('TYPO_CURRENCY_ORDER', 'style', 'warning', offset + m.start(), offset + m.end(),
                                          f'Suomenkielisessä tekstissä rahayksikön tunnus kirjoitetaan numeron jälkeen ("{num}\u00a0{sym}").',
                                          [f'{num}\u00a0{sym}']))
        if '°' in sent_text:
            if ' C' in sent_text or ' F' in sent_text or '\tC' in sent_text or '\tF' in sent_text:
                out += [Suggestion('TYPO_DEGREE_SPACE', 'style', 'warning', offset + m.start(), offset + m.end(),
                                   f'Astemerkki kuuluu yhteen lämpötilayksikön kanssa ("{m.group(1)} °{m.group(2)}").',
                                   [f'{m.group(1)}\u00a0°{m.group(2)}'])
                        for m in _RE_DEGREE_SP.finditer(sent_text)]
            if ' °' in sent_text or '\t°' in sent_text:
                out += [Suggestion('TYPO_DEGREE_SPACE', 'style', 'warning', offset + m.start(), offset + m.end(),
                                   f'Ilman asteikon tunnusta astemerkki kirjoitetaan kiinni numeroon ("{m.group(1)}°").',
                                   [f'{m.group(1)}°'])
                        for m in _RE_DEGREE_ANGLE.finditer(sent_text)]
        if '%' in sent_text or '€' in sent_text:
            out += [Suggestion('TYPO_UNIT_CASE_COLON', 'spelling', 'warning', offset + m.start(), offset + m.end(),
                               f'Taivutuspääte liitetään merkkiin "{m.group(2)}" kaksoispisteellä ("{m.group(1)} {m.group(2)}:{m.group(3)}").',
                               [f'{m.group(1)}\u00a0{m.group(2)}:{m.group(3)}'])
                    for m in _RE_UNIT_CASE_COLON.finditer(sent_text)]
        out += [Suggestion('TYPO_UNIT_SPACE', 'style', 'warning', offset + m.start(), offset + m.end(), f'Numeron ja mittayksikön väliin tulee välilyönti ("{m.group(1)} {m.group(2)}").', [f'{m.group(1)}\u00a0{m.group(2)}']) for m in _RE_UNIT_SP.finditer(sent_text)]
        if 'm' in sent_text and ('2' in sent_text or '3' in sent_text):
            out += [Suggestion('TYPO_UNIT_POWER', 'style', 'style', offset + m.start(), offset + m.end(),
                               f'Potenssiyksikkö merkitään yläindeksillä ("{m.group(1)}\u00a0{m.group(2)}{_POWER_SUP[m.group(3)]}").',
                               [f'{m.group(1)}\u00a0{m.group(2)}{_POWER_SUP[m.group(3)]}'])
                    for m in _RE_UNIT_POWER.finditer(sent_text)
                    if not _url_or_email(sent_text, m.start(), m.end())]
        if any(any(k in m.group(1) for k in _NUM_HY_HINT) for m in _RE_NUM_HY_GATE.finditer(sent_text)):
            for m in _RE_NUM_HY.finditer(sent_text):
                if m.group(1) is not None:
                    num, tail = m.group(1), m.group(2)
                elif m.group(3) is not None:
                    num, tail = m.group(3), m.group(4)
                else:
                    num, tail = m.group(5), m.group(6)
                fix = f'{num}-{tail}'
                out.append(Suggestion('TYPO_NUM_HYPHEN', 'style', 'warning', offset + m.start(), offset + m.end(),
                                      f'Numeron ja yhdyssanan loppuosan väliin tulee yhdysmerkki ("{fix}").', [fix]))
        if '.' in sent_text:
            out += [Suggestion('TYPO_DECIMAL_POINT', 'style', 'warning', offset + m.start(), offset + m.end(), f'Suomenkielisessä tekstissä desimaaliluvun erottimena on pilkku ("{m.group(1)},{m.group(2)}"), ei piste.', [f'{m.group(1)},{m.group(2)}']) for m in _RE_DEC_PT.finditer(sent_text)]
        if '-' in sent_text:
            for m in _RE_RANGE.finditer(sent_text):
                a, b = m.group(1), m.group(2)
                if not _range_ok(a, b):
                    continue
                prev = sent_text[max(0, m.start() - 12):m.start()].rstrip().rsplit(' ', 1)[-1].rstrip(':').lower()
                if len(a) == 4 and len(b) == 4 and (a[0] == '0' or b[0] == '0' or prev.split('-')[0] in ('issn', 'isbn', 'ismn', 'doi', 'sku', 'id') or _RE_ID_SUF.search(prev)):
                    continue
                before, after = sent_text[:m.start()].rstrip(), sent_text[m.end():].lstrip()
                if after.startswith('='):
                    tok = after[1:].lstrip().split()[0].rstrip('.,;:!?)]') if after[1:].strip() else ''
                    if tok and (tok[0].isdigit() or tok[0] in '+-(' or _RE_EQ_RHS.fullmatch(tok)):
                        continue
                if before and ((before[-1] in '=+-*/' and (before[:-1].rstrip()[-1:] or ' ') in '0123456789+-*/(') or (before[-1] == '(' and (before[:-1][-1:] or ' ') in '0123456789+-*/(')):
                    continue
                fix = f'{a}\u2013{b}'
                out.append(Suggestion('TYPO_RANGE_HYPHEN', 'style', 'warning', offset + m.start(), offset + m.end(), f'Lukujen rajakohtien ja osapuolten tulosten välissä käytetään ajatusviivaa ("{fix}"), ei yhdysmerkkiä.', [fix]))
        if '\u2013' in sent_text and ' \u2013 ' in sent_text:
            for m in _RE_RANGE_SP.finditer(sent_text):
                a, b = m.group(1), m.group(2)
                if _range_ok(a, b):
                    fix = f'{a}\u2013{b}'
                    out.append(Suggestion('TYPO_RANGE_HYPHEN', 'style', 'warning', offset + m.start(), offset + m.end(),
                                          f'Lukujen rajakohtien ajatusviivan ympärille ei tule välilyöntejä ("{fix}").', [fix]))
    if '%' in sent_text and 'yks' in low:
        for m in _RE_PCT_UNIT.finditer(sent_text):
            if _url_or_email(sent_text, m.start(), m.end()):
                continue
            tail = m.group(2)
            is_abbr = tail.lower().startswith('yks.') or tail.lower() == 'yks'
            lead = ' ' if m.start() > 0 and sent_text[m.start() - 1].isdigit() else ''
            repl = [] if is_abbr else [f'{lead}prosentti{tail.lower()}']
            msg = ('Prosenttiyksiköllä ei ole vakiintunutta lyhennettä tai tunnusta; kirjoita sana auki (esim. "prosenttiyksikkö").'
                   if is_abbr else
                   f'Yleiskielessä prosenttiyksikkö kirjoitetaan auki ("prosentti{tail.lower()}"), ei merkintänä "{m.group(0)}".')
            out.append(Suggestion('STYLE_PERCENT_UNIT', 'style', 'style', offset + m.start(), offset + m.end(), msg, repl))
    if '"' in sent_text:
        out += [Suggestion('TYPO_QUOTE_MARK', 'style', 'warning', offset + m.start(), offset + m.end(), 'Suomenkielisessä tekstissä käytetään kaarevia lainausmerkkejä (””), ei suoria lainausmerkkejä (").', ['\u201d']) for m in _RE_QUOTE.finditer(sent_text)]
    if '/' in sent_text:
        if ' / ' in sent_text:
            out += [Suggestion('TYPO_SLASH_SPACE', 'style', 'warning', offset + m.start(), offset + m.end(),
                               f'Yksisanaisten yksiköiden välistä vinoviivaa ei ympäröidä välilyönneillä ("{m.group(1)}/{m.group(2)}").',
                               [f'{m.group(1)}/{m.group(2)}'])
                    for m in _RE_SLASH_SP.finditer(sent_text)
                    if not _url_or_email(sent_text, m.start(), m.end())
                    and _RE_NUM_BEFORE.search(sent_text[:m.start()])]
        if 'ja' in low and 'tai' in low:
            out += [Suggestion('STYLE_JA_TAI', 'style', 'style', offset + m.start(), offset + m.end(),
                               'Neutraalissa asiatyylissä "ja/tai"-ilmauksen sijaan riittää yleensä pelkkä "tai".',
                               [_case_like(m.group(1), 'tai')])
                    for m in _RE_JA_TAI.finditer(sent_text) if not _url_or_email(sent_text, m.start(), m.end())]
    if ',' in sent_text:
        out += [Suggestion('PUNCT_COMMA_SPACE', 'style', 'warning', offset + m.start(1), offset + m.end(1), 'Pilkun jälkeen tulee välilyönti (", ").', [', '])
                for m in _RE_COMMA_SP.finditer(sent_text) if not _url_or_email(sent_text, m.start(), m.end())]
    if not _ABBR_SET.isdisjoint(_RE_WORD_LC.findall(low)):
        out += [Suggestion('TYPO_ABBR_DOT', 'spelling', 'warning', offset + m.start(), offset + m.end(), f'Lyhenteen perässä on piste ("{m.group(1).lower()}.").', [m.group(1) + '.']) for m in _RE_ABBR.finditer(sent_text)]
    if '.' in sent_text and ('ss.' in sent_text or 'vv.' in sent_text):
        out += [Suggestion('ABBR_SS_VV', 'style', 'style', offset + m.start(), offset + m.end(), f'Lyhenne "{m.group(1)}." on vanhentunut; nykyisin käytetään lyhennettä "{m.group(1)[0]}.".', [m.group(1)[0] + '.']) for m in _RE_SS_VV.finditer(sent_text)]
    if 'kts.' in low:
        out += [Suggestion('STYLE_ABBR_KTS', 'style', 'style', offset + m.start(), offset + m.end(),
                           'Sanan "katso" vakiintunut lyhenne on "ks." (lyhenne "kts." on vanhentunut).',
                           ['Ks.' if m.group(1)[:1].isupper() else 'ks.'])
                for m in _RE_ABBR_KTS.finditer(sent_text)]
    return out


# --- Pilkkusäännöt ---

def _is_koskei_conneg(c, idx):
    if idx >= len(c.words):
        return False
    an = c.an(idx)
    if any(a.get('NEGATIVE') in ('true', 'both', True) for a in an):
        return True
    if any(a.get('PARTICIPLE') in ('past_active', 'past_passive') and a.get('SIJAMUOTO') == 'nimento' for a in an):
        return idx + 1 >= len(c.words) or not any(a.get('CLASS') == 'nimisana' and a.get('SIJAMUOTO') == 'nimento' for a in c.an(idx + 1))
    return False


def _r_comma_subord(c):
    for i in range(2, len(c.words)):
        low = c.low[i]
        if low not in _SUBORD_CHECK or c.words[i].text[:1].isupper() or not c.empty[i - 1] or c.low[i - 1] in _SUBORD_SKIP:
            continue
        if (low == 'että' and 'sekä' in c.low[max(0, i - 6):i]) or (low == 'vaikka' and i + 1 < len(c.words) and c.low[i + 1] in _VAIKKA_SKIP):
            continue
        if low in _SUBORD_KOSKEI_AMB and (c.low[i - 1] in _KOSKEI_SUBJ or not _is_koskei_conneg(c, i + 1)):
            continue
        t = c.words[i].text
        c.add(c.gap_start(i), c.words[i].end, f'Alistuskonjunktiolla "{t}" alkava sivulause erotetaan päälauseesta pilkulla (", {t}").', [', ' + t], rule='PUNCT_COMMA_SUBORD')


def _r_comma_relative(c):
    for i in range(1, len(c.words)):
        low = c.low[i]
        if low not in _REL_ALL or c.words[i].text[:1].isupper() or not c.empty[i - 1] or c.low[i - 1] in _REL_SKIP:
            continue
        if low == 'missä' and c.low[i - 1] == 'siinä':
            continue
        if i + 1 < len(c.words):
            if c.low[i + 1] in _GEN_SKIP or (low == 'mitä' and any(a.get('COMPARISON') == 'superlative' for a in c.an(i + 1))):
                continue
            if low in _REL_QUANT and any(a.get('CLASS') in _REL_NOM and not a.get('PARTICIPLE') for a in c.an(i + 1)):
                continue
        t = c.words[i].text
        c.add(c.gap_start(i), c.words[i].end, f'Relatiivipronominilla "{t}" alkava relatiivilause erotetaan päälauseesta pilkulla (", {t}").', [', ' + t], rule='PUNCT_COMMA_RELATIVE')


def _r_comma_rinnastus(c):
    for i in range(1, len(c.words)):
        low = c.low[i]
        if low not in _RINN or c.words[i].text[:1].isupper() or not c.empty[i - 1] or c.low[i - 1] in _RINN_SKIP:
            continue
        if low in ('ja', 'tai'):
            if i < 3 or c.words[i - 1].text.endswith('-') or i + 2 >= len(c.words):
                continue
            pan = c.an(i - 1)
            if not pan or not _nom_subj(c.an(i + 1)):
                continue
            van = c.an(i + 2)
            if (c.low[i + 2] in ('eivät', 'eivätkö') or any(a.get('NUMBER') == 'plural' for a in van)) and _nom_subj(pan):
                continue
            if (_neg_base(c.low[i + 2]) in _KIELTO and c.low[i + 2] not in _NEG_3RD) or (_neg_base(c.low[i + 2]) not in _KIELTO and not _fin_pers(van, act3=True)):
                continue
        else:
            if i + 1 >= len(c.words):
                continue
            # Ilman edeltävää persoonamuotoa "sillä" on pronomini ("Lisäksi sillä oli...").
            if not any(_neg_base(c.low[j]) in _KIELTO or _fin_any(c.an(j)) for j in range(i)):
                continue
            if (_neg_base(c.low[i + 1]) in _KIELTO and c.low[i + 1] not in _NEG_3RD) or (_neg_base(c.low[i + 1]) not in _KIELTO and not _fin_pers(c.an(i + 1), act3=True)):
                continue
        t = c.words[i].text
        c.add(c.gap_start(i), c.words[i].end, f'Kokonaisia päälauseita yhdistävän konjunktion "{t}" edellä on pilkku (", {t}").', [', ' + t], rule='PUNCT_COMMA_RINNASTUS')


def _r_comma_mutta_vaan(c):
    for i in range(1, len(c.words) - 2):
        if c.low[i] not in ('mutta', 'vaan') or ',' in c.gaps[i - 1] or _neg_base(c.low[i + 1]) in _KIELTO or c.low[i + 1].startswith('älä'):
            continue
        san = c.an(i + 1)
        if not san or not _nom_subj(san) or (_neg_base(c.low[i + 2]) not in _KIELTO and not _fin_pers(c.an(i + 2))):
            continue
        t = c.words[i].text
        c.add(c.gap_start(i), c.words[i].end, f'Kokonaisia päälauseita erottavan konjunktion "{t}" edellä on pilkku (", {t}").', [', ' + t], rule='PUNCT_COMMA_MUTTA_VAAN')


def _r_comma_kuin(c):
    for i in range(1, len(c.words)):
        if c.low[i] != 'kuin' or c.gaps[i - 1].strip() != ',' or c.low[i - 1] in _KUIN_ALLOW:
            continue
        if not any(a.get('COMPARISON') == 'comparative' for a in c.an(i - 1)) and any(_fin_any(c.an(w.text)) for w in c.words[i + 1:i + 5]):
            continue
        c.add(c.words[i - 1].end, c.words[i].end, f'Vertailevan kuin-sanan edellä ei käytetä pilkkua ("{c.words[i - 1].text} kuin").', [' kuin'], rule='PUNCT_COMMA_KUIN')


def _r_comma_johtolause(c):
    for m in _RE_JOHTO.finditer(c.text):
        opener = max(c.text.rfind(q, 0, m.start() + 1) for q in '”"“')
        if m.group(1) in '!?….' or (opener > 0 and c.text[:opener].strip()):
            continue
        s, e = m.start() + 1, m.start(4)
        c.add(s, e, f'Väittämän muotoisen lainauksen ja johtolauseen väliin tulee pilkku ("…", {m.group(4)} …).', [c.text[s] + ',' + c.text[s + 1:e]], rule='PUNCT_COMMA_JOHTOLAUSE')


_LV_END = ('lla', 'llä', 'ni', 'si', 'nsa', 'nsä', 'mme', 'nne', 'an', 'än', 'en', 'in', 'on', 'ön', 'un', 'yn')


def _lv_marker(c, idx):
    # Bolt #2: skip morphological analysis for words lacking required endings,
    # stripping trailing clitics (-kin/-ko/-han/-pa/...) first.
    w = c.low[idx]
    if not w.endswith(_LV_END):
        sw = w
        for _ in range(2):
            for suf in _TU_CLITICS:
                if sw.endswith(suf) and len(sw) > len(suf) + 2:
                    sw = sw[:-len(suf)]
                    break
            else:
                break
        if not sw.endswith(_LV_END):
            return False
    return any((a.get('MOOD') in ('E-infinitive', 'A-infinitive') and a.get('POSSESSIVE')) or (a.get('MOOD') == 'MA-infinitive' and a.get('SIJAMUOTO') == 'ulkoolento' and a.get('CLASS') == 'teonsana') or (a.get('PARTICIPLE') == 'past_passive' and a.get('POSSESSIVE')) for a in c.an(idx))


def _lv_first_fin(c):
    for i in range(len(c.words)):
        an = c.an(i)
        if not any(a.get('INFINITIVE') or a.get('MOOD', '').endswith('-infinitive') or a.get('PARTICIPLE') for a in an) and _fin_any(an):
            return i
    return len(c.words)


def _r_comma_lauseenvastike(c):
    seen, n = set(), len(c.words)

    def flag(i, why):
        s = c.words[i].end
        if c.low[i + 1] not in _LV_CONJ and c.low[i + 1] not in _REL_ALL and c.gaps[i].strip() == ',' and s not in seen:
            seen.add(s)
            c.add(s, c.words[i + 1].start, f'Lauseenvastiketta ei eroteta pilkulla ({why}).', [' '], rule='PUNCT_COMMA_LAUSEENVASTIKE')

    if n >= 3:
        w0_lv = _lv_marker(c, 0)
        is_ilman = not w0_lv and c.low[0] == 'ilman' and any(a.get('CLASS') == 'suhdesana' for a in c.an(0))
        gen_pat, fin = False, None
        if not w0_lv and not is_ilman and any(a.get('SIJAMUOTO') == 'omanto' for a in c.an(0)):
            fin = _lv_first_fin(c)
            if not any(c.low[j] == 'lukien' and c.low[j - 1] in ('pois', 'mukaan') for j in range(1, min(fin, n))):
                gen_pat = any((a.get('CLASS') == 'teonsana' and a.get('MOOD') == 'E-infinitive') or (a.get('PARTICIPLE') == 'past_passive' and a.get('SIJAMUOTO') == 'osanto') for j in range(1, min(fin, n - 1)) for a in c.an(j))
        if w0_lv or gen_pat or (is_ilman and c.low[1] != 'muuta'):
            if fin is None:
                fin = _lv_first_fin(c)
            for i in range(min(fin, n - 1)):
                if c.gaps[i].strip() == ',':
                    if is_ilman and (c.low[1] == 'että' or any(c.low[k] in ('ja', 'tai', 'sekä', 'eli', 'vai') for k in range(i + 1, fin))):
                        break
                    flag(i, f'"{c.words[0].text} ..."')
                    break
    for i in range(n):
        if i > 0 and c.gaps[i - 1].strip() == ',':
            if _lv_marker(c, i):
                flag(i - 1, f'"{c.words[i].text}"-alkuinen vastike')
            elif c.low[i] == 'ilman' and any(a.get('CLASS') == 'suhdesana' for a in c.an(i)) and not (i + 1 < n and c.low[i + 1] in ('muuta', 'että')) and ',' not in c.text[:c.words[i - 1].end]:
                flag(i - 1, 'ilman-rakenne')
        if i + 1 < n and c.gaps[i].strip() == ',' and _lv_marker(c, i):
            flag(i, f'"{c.words[i].text}"-päätteinen vastike')


def _r_comma_list_ja(c):
    if c.text.count(',') < 2:
        return
    for i in range(2, len(c.words)):
        if c.low[i] not in _LJA_CONJ or c.gaps[i - 1].strip() != ',':
            continue
        j = i - 2
        while j >= 0 and c.gaps[j].strip() != ',':
            j -= 1
        if j < 0 or 'kuten' in c.low[j + 1:i] or any(_fin_any(c.an(k)) for k in range(j + 1, i)) or any(_fin_any(c.an(k)) for k in range(i + 1, len(c.words))):
            continue
        t = c.words[i].text
        c.add(c.words[i - 1].end, c.words[i].start, f'Luettelon viimeisen osan {t}-sanan edellä ei käytetä pilkkua.', [f' {t}'], rule='PUNCT_COMMA_LIST_JA')


def _is_iq_word(c, i):
    ql = c.low[i]
    return ql in _IQ_QWORDS or (len(ql) >= 4 and ql.endswith(('ko', 'kö')) and any(a.get('CLASS') == 'teonsana' for a in c.an(i)))


def _r_comma_indirect_q(c):
    for i in range(1, len(c.words) - 1):
        if _is_iq_word(c, i) and c.empty[i - 1] and c.low[i + 1] not in _GEN_SKIP and any(a.get('CLASS') == 'teonsana' and a.get('BASEFORM') in _IQ_MATRIX for a in c.an(i - 1)):
            c.add(c.words[i - 1].end, c.words[i].start, f'Epäsuora kysymyslause erotetaan päälauseesta pilkulla ("{c.words[i - 1].text}, {c.words[i].text}").', [', '], rule='PUNCT_COMMA_INDIRECT_QUESTION')


def _r_etta_question(c):
    for i in range(1, len(c.words) - 1):
        if c.low[i] != 'että' or c.gaps[i - 1].strip() != ',' or not c.empty[i]:
            continue
        if (i + 2 < len(c.words) and c.low[i + 2] in _GEN_SKIP) or not _is_iq_word(c, i + 1):
            continue
        if any(a.get('CLASS') == 'teonsana' and a.get('BASEFORM') in _IQ_MATRIX for a in c.an(i - 1)):
            c.add(c.words[i].start, c.words[i + 1].start,
                  'Neutraalissa asiatyylissä epäsuoran kysymyslauseen edeltä jätetään "että" pois.',
                  [''], rule='STYLE_ETTA_QUESTION', sev='style')


def _r_comma_titles(c):
    for i in range(len(c.words) - 2):
        if c.low[i] not in _TITLES or c.low[i + 1] not in _TITLES or not c.empty[i]:
            continue
        a, b, nxt = c.words[i], c.words[i + 1], c.words[i + 2]
        if not nxt.text[:1].isupper() or (b.text[:1].isupper() and not b.text.isupper()):
            continue
        if all(any(an.get('CLASS') in ('nimisana', 'lyhenne') and an.get('SIJAMUOTO') in ('nimento', None) for an in c.an(k)) for k in (i, i + 1)) and not (i > 0 and any(an.get('SIJAMUOTO') == 'omanto' or an.get('CLASS') == 'nimisana_laatusana' for an in c.an(i - 1))):
            c.add(a.end, b.start, f'Nimeä täsmentävien perusmuotoisten titteleiden välissä on pilkku ("{a.text}, {b.text}").', [', '], rule='PUNCT_COMMA_TITLES')


def _r_comma_kuten(c):
    for i in range(1, len(c.words)):
        if c.low[i] != 'kuten' or not c.empty[i - 1]:
            continue
        for k in range(i + 1, min(i + 6, len(c.words))):
            if not c.empty[k - 1] or c.low[k] in _KUTEN_BREAK:
                break
            if _fin_any(c.an(k)):
                c.add(c.words[i - 1].end, c.words[i].start, 'Kuten-jakso, joka sisältää verbin, erotetaan päälauseesta pilkulla (", kuten").', [', '], rule='PUNCT_COMMA_KUTEN')
                break


def _r_comma_mita_sita(c):
    if c.low and c.low[0] == 'mitä':
        for j in range(2, len(c.words)):
            if c.low[j] == 'sitä':
                if c.empty[j - 1] and any(a.get('COMPARISON') == 'comparative' for k in range(1, j) for a in c.an(k)):
                    c.add(c.words[j - 1].end, c.words[j].start, 'Tasapainoisen mitä–sitä-rakenteen jäsenet erotetaan toisistaan pilkulla (", sitä").', [', '], rule='PUNCT_COMMA_MITA_SITA')
                break
    for second, firsts in _PAIR_SECONDS:
        seen = False
        for i, low in enumerate(c.low):
            if not seen and low in firsts:
                seen = True
            elif seen and low == second:
                if c.empty[i - 1] and c.low[i - 1] not in _PAIR_SKIP:
                    c.add(c.words[i - 1].end, c.words[i].start, f'Tasapainoisen sanaparin jäsenet erotetaan toisistaan pilkulla (", {second}").', [', '], rule='PUNCT_COMMA_MITA_SITA')
                break


# --- Sanaparit, sananvalinta ja toisteisuus ---

def _r_sanapari(c):
    for i, low in enumerate(c.low):
        if fixed := _SANAPARI_APART_FULL.get(low):
            t = c.words[i]
            c.add(t.start, t.end, f'Kiteytynyt sanapari kirjoitetaan erilleen: "{fixed}".', [_case_like(t.text, fixed)], rule='TYPO_SANAPARI')
        elif i + 1 < len(c.words) and c.empty[i] and (fixed := _SANAPARI_JOIN.get((low, c.low[i + 1]))):
            a, b = c.words[i], c.words[i + 1]
            c.add(a.start, b.end, f'Kiteytynyt sana kirjoitetaan yhteen: "{fixed}".', [fixed.upper() if a.text.isupper() and b.text.isupper() else fixed.capitalize() if a.text[:1].isupper() else fixed], rule='TYPO_SANAPARI')


def _r_word_collocations(c):
    n = len(c.words)
    for i in range(n - 1):
        if not c.empty[i]:
            continue
        low, nlow = c.low[i], c.low[i + 1]
        if nlow == 'kun' and low in _TO_KUIN:
            c.add(c.words[i + 1].start, c.words[i + 1].end, f'Vertailun sanaliitossa käytetään yleiskielessä kuin-sanaa: "{low} kuin".', ['kuin'], rule='WORD_KUN_KUIN')
        elif nlow == 'kuin' and low in _TO_KUN:
            c.add(c.words[i + 1].start, c.words[i + 1].end, f'Aikaa ilmaisevassa sanaliitossa käytetään yleiskielessä kun-sanaa: "{low} kun".', ['kun'], rule='WORD_KUN_KUIN')
        elif low == 'sitä' and nlow == 'mukaan' and i + 2 < n and c.empty[i + 1] and c.low[i + 2] in ('kuin', 'kun'):
            t = c.words[i + 1]
            c.add(t.start, t.end, 'Vakiintunut sanaliitto on "sitä mukaa", ei "sitä mukaan".', ['mukaa'], rule='WORD_SITA_MUKAA')
        elif low == 'sitä' and nlow in ('huolimatta', 'riippumatta'):
            t = c.words[i]
            c.add(t.start, t.end, f'Vakiintunut sanaliitto on "siitä {nlow}", ei "sitä {nlow}".', [_case_like(t.text, 'siitä')], rule='WORD_SITA_HUOLIMATTA')
        elif low == 'enemmän':
            an = c.an(i + 1)
            if an and all(a.get('CLASS') == 'laatusana' and a.get('COMPARISON') == 'comparative' and a.get('SIJAMUOTO') == 'nimento' for a in an):
                a, b = c.words[i], c.words[i + 1]
                c.add(a.start, b.end, f'Kaksoiskomparatiivi: käytä pelkkää vertailumuotoa ("{b.text}").', [b.text], rule='WORD_DOUBLE_COMP')


def _r_pleonasm(c):
    n = len(c.words)
    for seq, msg in _PLEONASM:
        k = len(seq)
        for i in range(n - k + 1):
            if tuple(c.low[i:i + k]) == seq and all(c.empty[i:i + k - 1]):
                if seq[-1] == 'mm' and c.text[c.words[i + k - 1].end:][:1] != '.':
                    continue  # millimetri, ei "muun muassa"
                c.add(c.words[i].start, c.words[i + k - 1].end, msg, rule='STYLE_PLEONASM', sev='style')


def _r_postp_pron(c):
    for i in range(len(c.words) - 1):
        if not c.empty[i]:
            continue
        pair = (c.low[i], c.low[i + 1])
        is_gen = False
        fix = _POSTP_PRON.get(pair)
        if fix is None:
            fix = _POSTP_PRON_GEN.get(pair)
            is_gen = fix is not None
        if fix:
            if c.low[i + 1] == 'mukaan' and i + 2 < len(c.words) and c.low[i + 2] in ('lukien', 'luettuna'):
                continue
            a, b = c.words[i], c.words[i + 1]
            msg = (f'Postposition "{b.text}" kanssa tarvitaan omistusliite: "{fix}".'
                   if is_gen else
                   f'Postposition "{b.text}" kanssa pronomini on genetiivissä ja vaatii omistusliitteen: "{fix}".')
            c.add(a.start, b.end, msg, [_case_like(a.text, fix)], rule='POSTP_PRON_CASE', cat='grammar', sev='error')


def _r_adpos_pron_part(c):
    for i in range(len(c.words) - 1):
        if not c.empty[i]:
            continue
        l1, l2 = c.low[i], c.low[i + 1]
        if l1 in _ADPOS_PART_PRE and (part := _PRON_PART.get(l2)):
            a, b = c.words[i], c.words[i + 1]
            fix = f'{a.text} {part}'
            c.add(a.start, b.end, f'Adposition "{a.text}" kanssa persoonapronomini on partitiivissa: "{fix}".',
                  [fix], rule='ADPOS_PRON_PART', cat='grammar', sev='error')
        elif l2 in _ADPOS_PART_POST and (part := _PRON_PART.get(l1) or _PRON_GEN_TO_PART.get(l1)):
            a, b = c.words[i], c.words[i + 1]
            fix = f'{_case_like(a.text, part)} {b.text}'
            c.add(a.start, b.end, f'Adposition "{b.text}" kanssa persoonapronomini on partitiivissa: "{fix}".',
                  [fix], rule='ADPOS_PRON_PART', cat='grammar', sev='error')


_PRON_KEYS, _PERF_KEYS = frozenset(_PRON_VERB_REQ), frozenset(_OLLA_NON3) | _fs('ole')
_COLLOC_KEYS = _fs('kun kuin enemmän huolimatta riippumatta')


def run_rules(sent_text, offset, tokens, voikko, cache, before=''):
    """Ajaa kaikki lausetason säännöt yhdellä esilasketulla kontekstilla."""
    words = [t for t in tokens if t.is_word]
    out, n = check_typography(sent_text, offset), len(words)
    if n == 0:
        return out
    c = _Ctx(sent_text, offset, words, voikko, cache, before)
    w = c.wset
    if w & _SANAPARI_TRIG:
        _r_sanapari(c)
    if n < 2:
        return out + c.out
    _r_double_word(c)
    if w & _NEG_ALL:
        _r_negation(c)
    if 'on' in w or 'ovat' in w:
        _r_olla(c)
    if w & _PRON_KEYS:
        _r_pron_verb(c)
    _r_sg_subj_pl_verb(c)
    if (w & _NUM_NOM) or 'puolitoista' in w or not _DIGITS.isdisjoint(sent_text):
        _r_num_noun_case(c)
    _r_attr_agreement(c)
    if 'mutta' in w or 'vaan' in w:
        _r_comma_mutta_vaan(c)
    if n >= 3 and (w & _SUBORD_CHECK):
        _r_comma_subord(c)
    if w & _REL_ALL:
        _r_comma_relative(c)
    if w & _RINN:
        _r_comma_rinnastus(c)
    if ',' in sent_text:
        if 'kuin' in w:
            _r_comma_kuin(c)
        _r_comma_lauseenvastike(c)
        if n >= 3:
            _r_comma_list_ja(c)
    if '"' in sent_text or '\u201d' in sent_text:
        _r_comma_johtolause(c)
    if n >= 3:
        _r_comma_indirect_q(c)
        if 'että' in w and ',' in sent_text:
            _r_etta_question(c)
        if w & _TITLES:
            _r_comma_titles(c)
    if 'kuten' in w:
        _r_comma_kuten(c)
    if w & _PAIR_TRIG:
        _r_comma_mita_sita(c)
    if w & _COLLOC_KEYS:
        _r_word_collocations(c)
    if w & _PLEONASM_TRIG:
        _r_pleonasm(c)
    if w & _POSTP_KEYS:
        _r_postp_pron(c)
    if w & _ADPOS_PART_KEYS:
        _r_adpos_pron_part(c)
    _r_lowercase_names(c)
    out += c.out
    if w & _PERF_KEYS:
        out += check_active_perfect_passive_participle(sent_text, offset, words, voikko, cache)
    return out
