# -*- coding: utf-8 -*-
#
#    Copyright (C) 2026- Vertel Sverige AB (<https://vertel.se>).
#
#    This program is free software: you can redistribute it and/or modify
#    it under the terms of the GNU Affero General Public License as published
#    by the Free Software Foundation, either version 3 of the License, or
#    (at your option) any later version.
#
"""PAXml 2.2-generator.

Ren funktion: tar en diktering med rader och returnerar dokumentet som bytes.
Ingen ORM här — läsningen från Odoo bor i ``l10n_se.paxml.export``. Det gör
generatorn testbar utan databas och gör att XSD-valideringen kan köras på en
fil som byggts av hand.

Elementnamn och typer är hämtade ur ``static/xsd/paxml-2.2.xsd``:

| Typ | Regel |
|---|---|
| ``personnummerTYPE`` | exakt 12 tecken |
| ``stringversionTYPE`` | endast ``2.2`` |
| ``nyexportTYPE`` | attributet ``datum`` krävs (xs:date) |
| ``procentTYPE`` | > 0, ≤ 100, högst 2 decimaler |
| ``decimalTYPE`` | xs:decimal → punkt, två decimaler i vår utskrift |
| ``personaltypTYPE`` | ``ARB`` eller ``TJM`` |
| ``lonformTYPE`` | ``TIM`` eller ``MÅN`` |
| ``datum``/``datumfrom``/``datumtom`` i ``header`` och ``lonetrans`` | `xs:dateTime` |
| ``datum``/``datumfrom``/``datumtom`` i ``tidtrans`` | `xs:date` |
"""
from datetime import date, datetime

from lxml import etree

from .paxml_codes import is_lonekod, is_tidkod

PAXML_VERSION = '2.2'
PAXML_NSMAP = {}  # schemat har inget targetNamespace


class PaxmlError(Exception):
    """Ett värde bryter mot PAXml 2.2 eller mot schemat."""


# ---------------------------------------------------------------- formatering


def fmt_decimal(value):
    """xs:decimal — punkt, två decimaler. None → None (utelämnas)."""
    if value is None:
        return None
    return '%.2f' % float(value)


def fmt_date(value):
    """xs:date — YYYY-MM-DD."""
    if not value:
        return None
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return date.fromisoformat(str(value)[:10]).isoformat()


def fmt_datetime(value):
    """xs:dateTime — YYYY-MM-DDTHH:MM:SS."""
    if not value:
        return None
    if isinstance(value, datetime):
        return value.replace(microsecond=0).isoformat()
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day).isoformat()
    return str(value)[:19].replace(' ', 'T')


def fmt_integer(value):
    """xs:integer / xs:int — heltal utan decimaler. None → None."""
    if value is None or value == '':
        return None
    return str(int(round(float(value))))


def fmt_percent(value):
    """procentTYPE — > 0, ≤ 100, två decimaler. 0/None → None."""
    if value is None:
        return None
    value = float(value)
    if value <= 0 or value > 100:
        return None
    return '%.2f' % value


def normalise_persnr(value):
    """Personnummer till exakt 12 siffror — eller None.

    Tar emot ``198001011234``, ``19800101-1234`` eller ``800101-1234`` och
    returnerar ``198001011234``. Får inte gissa: blir det inte 12 siffror
    returneras None och anroparen får rapportera felet.
    """
    if not value:
        return None
    digits = ''.join(ch for ch in str(value) if ch.isdigit())
    if len(digits) == 10:
        # YYMMDDNNNN — sena 1900-talet eller 2000-talet; vi kan inte veta.
        # PAXml kräver 12 siffror, så vi vägrar gissa (returnerar None).
        return None
    if len(digits) == 12:
        return digits
    return None


def require_persnr(value, who=''):
    """Returnerar 12 siffror eller kastar PaxmlError."""
    digits = normalise_persnr(value)
    if not digits:
        raise PaxmlError(
            'persnr måste vara 12 siffror (%s saknar giltigt personnummer: %r).'
            % (who or 'okänd', value))
    return digits


def split_name(full_name):
    """Dela ``hr.employee.name`` i (fornamn, efternamn).

    Namnet är ett fält i Odoo; vi klyver på sista blanktecknet. Ett enordigt
    namn blir efternamn.
    """
    parts = (full_name or '').strip().split()
    if not parts:
        return None, None
    if len(parts) == 1:
        return None, parts[0]
    return ' '.join(parts[:-1]), parts[-1]


# ------------------------------------------------------------------- byggaren


def _el(parent, tag, text=None, required=False, **attrib):
    """Lägg till ett element — eller ingenting.

    Ett element utan text och utan attribut skrivs aldrig: PAXml-schemat
    typad ``xs:date``, ``xs:decimal``, ``xs:dateTime`` m.fl. och ett tomt
    element (``<datum/>``) är därmed ogiltigt. "Finns inte" ska utelämnas,
    inte skrivas som tomt.
    """
    kept = {k: str(v) for k, v in attrib.items() if v is not None and v != ''}
    if not required and (text is None or text == '') and not kept:
        # Ett kastat element: barnen kan skrivas in i det och försvinner med
        # det. Anroparen behöver aldrig kontrollera om elementet blev något.
        return etree.Element('paxml_noop')
    node = etree.SubElement(parent, tag)
    for key, value in kept.items():
        node.set(key, value)
    if text is not None and text != '':
        node.text = str(text)
    return node


def build_header(root, header):
    """``header`` är obligatoriskt och ska skrivas först (xs:all, fri ordning)."""
    if not header:
        raise PaxmlError('header saknas')
    node = _el(root, 'header', required=True)
    _el(node, 'format', 'PAXml')
    _el(node, 'version', PAXML_VERSION)
    _el(node, 'datum', fmt_datetime(header.get('datum') or datetime.now()))
    nyexport = header.get('nyexport')
    if nyexport:
        if not nyexport.get('datum'):
            raise PaxmlError('nyexport/@datum är obligatoriskt')
        _el(node, 'nyexport',
            datum=fmt_date(nyexport['datum']),
            datumfrom=fmt_date(nyexport.get('datumfrom')),
            datumtom=fmt_date(nyexport.get('datumtom')))
    orgnr = header.get('foretagorgnr')
    if orgnr:
        digits = ''.join(ch for ch in str(orgnr) if ch.isdigit())
        # string12TYPE är xs:string med maxLength 12 (inget minimikrav).
        # Ett svenskt organisationsnummer är 10 siffror; med prefix blir det
        # 12. Längre än 12 är ogiltigt.
        if not digits or len(digits) > 12:
            raise PaxmlError(
                'foretagorgnr får vara högst 12 siffror (string12TYPE), '
                'fick %r' % orgnr)
        _el(node, 'foretagorgnr', digits)
    _el(node, 'foretagid', header.get('foretagid'))
    _el(node, 'foretagnamn', header.get('foretagnamn'))
    _el(node, 'extraadress', header.get('extraadress'))
    _el(node, 'postadress', header.get('postadress'))
    _el(node, 'postnr', header.get('postnr'))
    _el(node, 'ort', header.get('ort'))
    _el(node, 'land', header.get('land'))
    _el(node, 'epost', header.get('epost'))
    _el(node, 'hemsida', header.get('hemsida'))
    _el(node, 'kontaktperson', header.get('kontaktperson'))
    _el(node, 'personalansvarig', header.get('personalansvarig'))
    _el(node, 'attestansvarig', header.get('attestansvarig'))
    _el(node, 'telefon', header.get('telefon'))
    _el(node, 'telefax', header.get('telefax'))
    _el(node, 'programnamn', header.get('programnamn') or 'Odoo')
    _el(node, 'programlicens', header.get('programlicens') or 'AGPL-3')
    _el(node, 'info', header.get('info'))
    return node


def build_dimensioner(root, dimensioner):
    if not dimensioner:
        return None
    node = _el(root, 'dimensioner', required=True)
    for dim in dimensioner:
        _el(node, 'dimension',
            None,
            dim=str(dim['dim']),
            namn=dim.get('namn'))
    return node


def build_resultatenheter(root, enheter):
    if not enheter:
        return None
    node = _el(root, 'resultatenheter', required=True)
    for enhet in enheter:
        _el(node, 'resultatenhet', None,
            dim=str(enhet['dim']),
            id=str(enhet['id']),
            namn=enhet['namn'])
    return node


def build_koder(root, koder):
    if not koder:
        return None
    node = _el(root, 'koder', required=True)
    for kod in koder:
        _el(node, 'kod', None,
            id=kod['id'],
            namn=kod.get('namn') or kod['id'],
            info=kod.get('info'))
    return node


def build_personal(root, personal):
    if not personal:
        return None
    node = _el(root, 'personal', required=True)
    for person in personal:
        persnr = require_persnr(person.get('persnr'),
                                who=person.get('namn') or person.get('anstid'))
        p = _el(node, 'person', None,
                anstid=person.get('anstid'), persnr=persnr)
        _el(p, 'fornamn', person.get('fornamn'))
        _el(p, 'efternamn', person.get('efternamn'))
        _el(p, 'extraadress', person.get('extraadress'))
        _el(p, 'postadress', person.get('postadress'))
        _el(p, 'postnr', person.get('postnr'))
        _el(p, 'ort', person.get('ort'))
        _el(p, 'land', person.get('land'))
        _el(p, 'mobiltelefon', person.get('mobiltelefon'))
        _el(p, 'hemtelefon', person.get('hemtelefon'))
        _el(p, 'arbetstelefon', person.get('arbetstelefon'))
        _el(p, 'epostarb', person.get('epostarb'))
        _el(p, 'eposthem', person.get('eposthem'))
        personaltyp = person.get('personaltyp') or 'ARB'
        if personaltyp not in ('ARB', 'TJM'):
            personaltyp = 'ARB'
        _el(p, 'personaltyp', personaltyp)
        _el(p, 'befattning', person.get('befattning'))
        _el(p, 'anstform', person.get('anstform'))
        _el(p, 'bankclearing', person.get('bankclearing'))
        _el(p, 'bankkonto', person.get('bankkonto'))
        _el(p, 'bankiban', person.get('bankiban'))
        _el(p, 'bankbic', person.get('bankbic'))
        _el(p, 'anstdatum', fmt_date(person.get('anstdatum')))
        _el(p, 'avgdatum', fmt_date(person.get('avgdatum')))
        lonform = person.get('lonform')
        if lonform not in ('TIM', 'MÅN'):
            lonform = None  # lonformTYPE: endast TIM eller MÅN
        _el(p, 'lonform', lonform)
        _el(p, 'sysgrad', fmt_percent(person.get('sysgrad')))
        _el(p, 'semesterdagar', fmt_decimal(person.get('semesterdagar')))
        _el(p, 'skattetabell', fmt_decimal(person.get('skattetabell')))
        _el(p, 'skattekolumn', fmt_integer(person.get('skattekolumn')))
        _el(p, 'info', person.get('info'))
    return node


def build_lonetransaktioner(root, transaktioner):
    """``lonetrans`` — ett per lönebeslagsrad med mappad lönkod.

    ``lonkod`` är skyldig enligt vår spec (schemat tillåter utelämnad). Koden
    måste finnas i ``lonekodTYPE``.
    """
    if not transaktioner:
        return None
    node = _el(root, 'lonetransaktioner', required=True)
    for index, trans in enumerate(transaktioner, start=1):
        lonkod = trans.get('lonkod')
        if not is_lonekod(lonkod):
            raise PaxmlError(
                'lonkod %r finns inte i PAXml 2.2 lonekodTYPE' % lonkod)
        persnr = require_persnr(trans.get('persnr'),
                                who=trans.get('anstid') or '')
        node_trans = _el(
            node, 'lonetrans', None,
            postid=trans.get('postid') or index,
            anstid=trans.get('anstid'),
            persnr=persnr)
        _el(node_trans, 'lonkod', lonkod)
        _el(node_trans, 'lonart', trans.get('lonart'))
        _el(node_trans, 'benamning', trans.get('benamning'))
        _el(node_trans, 'kommentar', trans.get('kommentar'))
        _el(node_trans, 'datum', fmt_date(trans.get('datum')))
        _el(node_trans, 'datumfrom', fmt_datetime(trans.get('datumfrom')))
        _el(node_trans, 'datumtom', fmt_datetime(trans.get('datumtom')))
        _el(node_trans, 'antal', fmt_decimal(trans.get('antal')))
        _el(node_trans, 'apris', fmt_decimal(trans.get('apris')))
        _el(node_trans, 'belopp', fmt_decimal(trans.get('belopp')))
    return node


def build_tidtransaktioner(root, transaktioner):
    if not transaktioner:
        return None
    node = _el(root, 'tidtransaktioner', required=True)
    for index, trans in enumerate(transaktioner, start=1):
        tidkod = trans.get('tidkod')
        if not is_tidkod(tidkod):
            raise PaxmlError(
                'tidkod %r finns inte i PAXml 2.2 tidkodTYPE' % tidkod)
        persnr = require_persnr(trans.get('persnr'),
                                who=trans.get('anstid') or '')
        node_trans = _el(
            node, 'tidtrans', None,
            postid=trans.get('postid') or index,
            anstid=trans.get('anstid'),
            persnr=persnr)
        _el(node_trans, 'tidkod', tidkod)
        _el(node_trans, 'datum', fmt_date(trans.get('datum')))
        _el(node_trans, 'datumfrom', fmt_date(trans.get('datumfrom')))
        _el(node_trans, 'datumtom', fmt_date(trans.get('datumtom')))
        _el(node_trans, 'timmar', fmt_decimal(trans.get('timmar')))
        _el(node_trans, 'omfattning', fmt_percent(trans.get('omfattning')))
        _el(node_trans, 'info', trans.get('info'))
    return node


def build_loneutbetalning(root, besked):
    if not besked:
        return None
    node = _el(root, 'loneutbetalning', required=True)
    for item in besked:
        persnr = require_persnr(item.get('persnr'), who=item.get('anstid') or '')
        b = _el(node, 'lonebesked', None,
                anstid=item.get('anstid'), persnr=persnr)
        _el(b, 'periodid', item.get('periodid'))
        _el(b, 'periodtext', item.get('periodtext'))
        _el(b, 'betaldatum', fmt_date(item.get('betaldatum')))
        _el(b, 'fornamn', item.get('fornamn'))
        _el(b, 'efternamn', item.get('efternamn'))
        _el(b, 'postadress', item.get('postadress'))
        _el(b, 'postnr', item.get('postnr'))
        _el(b, 'ort', item.get('ort'))
        _el(b, 'land', item.get('land'))
        _el(b, 'clearingnr', item.get('clearingnr'))
        _el(b, 'bankkonto', item.get('bankkonto'))
        _el(b, 'bankiban', item.get('bankiban'))
        _el(b, 'bankbic', item.get('bankbic'))
        # lonebeskedTYPE.skattetabell är integerTYPE (personTYPE är decimal).
        _el(b, 'skattetabell', fmt_integer(item.get('skattetabell')))
        _el(b, 'skattekolumn', fmt_integer(item.get('skattekolumn')))
        _el(b, 'tabellskatt', fmt_decimal(item.get('tabellskatt')))
        _el(b, 'engangsskatt', fmt_decimal(item.get('engangsskatt')))
        _el(b, 'utbetalt', fmt_decimal(item.get('utbetalt')))
        _el(b, 'arbavgiftbel', fmt_decimal(item.get('arbavgiftbel')))
        _el(b, 'ackbruttolon', fmt_decimal(item.get('ackbruttolon')))
        _el(b, 'ackprelskatt', fmt_decimal(item.get('ackprelskatt')))
        _el(b, 'acknettolon', fmt_decimal(item.get('acknettolon')))
    return node


def build_saldon(root, saldon):
    if not saldon:
        return None
    node = _el(root, 'saldon', required=True)
    for item in saldon:
        persnr = require_persnr(item.get('persnr'), who=item.get('anstid') or '')
        s = _el(node, 'saldo', None,
                anstid=item.get('anstid'), persnr=persnr)
        _el(s, 'datum', fmt_date(item.get('datum')))
        _el(s, 'ackbruttolon', fmt_decimal(item.get('ackbruttolon')))
        _el(s, 'ackprelskatt', fmt_decimal(item.get('ackprelskatt')))
        _el(s, 'acknettolon', fmt_decimal(item.get('acknettolon')))
        _el(s, 'flexsaldo', fmt_decimal(item.get('flexsaldo')))
        _el(s, 'kompsaldo', fmt_decimal(item.get('kompsaldo')))
        _el(s, 'tidbanktim', fmt_decimal(item.get('tidbanktim')))
        _el(s, 'tidbankbel', fmt_decimal(item.get('tidbankbel')))
        _el(s, 'sembettot', fmt_decimal(item.get('sembettot')))
        _el(s, 'sembetutb', fmt_decimal(item.get('sembetutb')))
    return node


def build_paxml(payload):
    """Bygg hela PAXml-dokumentet och returnera bytes (UTF-8)."""
    root = etree.Element('paxml')
    build_header(root, payload.get('header'))
    build_dimensioner(root, payload.get('dimensioner'))
    build_resultatenheter(root, payload.get('resultatenheter'))
    build_koder(root, payload.get('koder'))
    build_tidtransaktioner(root, payload.get('tidtransaktioner'))
    build_lonetransaktioner(root, payload.get('lonetransaktioner'))
    build_personal(root, payload.get('personal'))
    build_loneutbetalning(root, payload.get('loneutbetalning'))
    build_saldon(root, payload.get('saldon'))
    return etree.tostring(
        root,
        encoding='UTF-8',
        xml_declaration=True,
        pretty_print=True,
    )


# --------------------------------------------------------------- XSD-validering


def load_schema(xsd_path):
    """Ladda PAXml 2.2-XSD:n. Höjer PaxmlError om den inte kan läsas."""
    try:
        return etree.XMLSchema(etree.parse(xsd_path))
    except Exception as exc:  # lxml.etree.XMLSchemaParseError m.fl.
        raise PaxmlError('Kunde inte läsa XSD %s: %s' % (xsd_path, exc))


def validate_paxml(xml_bytes, xsd_path):
    """Validera mot XSD:n. Returnerar (ok, meddelanden).

    Returnerar aldrig ett undantag för ogiltigt dokument — anroparen avgör vad
    som ska hända (wizardens varning, exportloggens fel).
    """
    schema = load_schema(xsd_path)
    try:
        document = etree.fromstring(xml_bytes)
    except etree.XMLSyntaxError as exc:
        return False, ['XML-syntaxfel: %s' % exc]
    if schema.validate(document):
        return True, []
    messages = []
    for error in schema.error_log:
        messages.append('rad %s: %s' % (error.line, error.message))
    return False, messages
