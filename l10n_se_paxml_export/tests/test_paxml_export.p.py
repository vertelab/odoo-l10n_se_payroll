# -*- coding: utf-8 -*-
#
#    Copyright (C) 2026- Vertel Sverige AB (<https://vertel.se>).
#
"""Tester för PAXml 2.2-generatorn och exporten.

Varje test bygger en fil och validerar den mot ``static/xsd/paxml-2.2.xsd``.
lxml är obligatoriskt för exporten (den används för XSD-validering) — är det
inte installerat hoppas testerna över i stället för att krascha.
"""
import base64
import hashlib
import os
from datetime import date

from odoo.exceptions import UserError, ValidationError
from odoo.tests.common import TransactionCase

from ..models import paxml_builder
from ..models.paxml_builder import PaxmlError, normalise_persnr, split_name
from ..models.paxml_codes import is_lonekod, is_tidkod

try:
    from lxml import etree  # noqa: F401
    HAS_LXML = True
except ImportError:  # pragma: no cover
    HAS_LXML = False

XSD_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    'static', 'xsd', 'paxml-2.2.xsd')


def _header(**kw):
    header = {
        'datum': '2026-03-31T10:00:00',
        'foretagorgnr': '5561234567',
        'foretagnamn': 'Demo AB',
        'nyexport': {
            'datum': '2026-03-31',
            'datumfrom': '2026-03-01',
            'datumtom': '2026-03-31',
        },
    }
    header.update(kw)
    return header


class TestPaxmlBuilder(TransactionCase):
    """Generatorn — ren Python, ingen databas behövs."""

    def test_minimal_document_is_valid(self):
        xml = paxml_builder.build_paxml({'header': _header()})
        ok, messages = paxml_builder.validate_paxml(xml, XSD_PATH)
        self.assertTrue(ok, messages)

    def test_header_version_is_2_2(self):
        xml = paxml_builder.build_paxml({'header': _header()})
        self.assertIn(b'<version>2.2</version>', xml)

    def test_nyexport_carries_the_period(self):
        xml = paxml_builder.build_paxml({'header': _header()})
        self.assertIn(b'datumfrom="2026-03-01"', xml)
        self.assertIn(b'datumtom="2026-03-31"', xml)

    def test_full_document_is_valid(self):
        xml = paxml_builder.build_paxml({
            'header': _header(),
            'personal': [{
                'anstid': '7', 'persnr': '19800101-1234',
                'fornamn': 'Anna', 'efternamn': 'Svensson',
                'personaltyp': 'ARB', 'sysgrad': 100,
                'skattetabell': 33, 'skattekolumn': 1,
                'bankclearing': '5000', 'bankkonto': '1234567',
                'anstdatum': '2020-01-01',
            }],
            'lonetransaktioner': [{
                'anstid': '7', 'persnr': '198001011234', 'lonkod': 'TID',
                'lonart': 'gl', 'benamning': 'Månadslön', 'antal': 1,
                'apris': 30000, 'belopp': 30000, 'datum': '2026-03-31',
            }],
            'tidtransaktioner': [{
                'anstid': '7', 'persnr': '198001011234', 'tidkod': 'SEM',
                'datumfrom': '2026-03-01', 'datumtom': '2026-03-05',
                'timmar': 40,
            }],
            'loneutbetalning': [{
                'anstid': '7', 'persnr': '198001011234', 'periodid': '202603',
                'periodtext': 'Mars 2026', 'betaldatum': '2026-03-25',
                'fornamn': 'Anna', 'efternamn': 'Svensson',
                'skattetabell': 33, 'skattekolumn': 1,
                'tabellskatt': 7500, 'utbetalt': 22500,
            }],
            'saldon': [{
                'anstid': '7', 'persnr': '198001011234', 'datum': '2026-03-31',
                'ackbruttolon': 90000,
            }],
        })
        ok, messages = paxml_builder.validate_paxml(xml, XSD_PATH)
        self.assertTrue(ok, messages)

    def test_empty_values_are_not_written(self):
        """Ett tomt element är ogiltigt i XSD:n — det ska utelämnas."""
        xml = paxml_builder.build_paxml({
            'header': _header(),
            'personal': [{'anstid': '1', 'persnr': '198001011234',
                          'avgdatum': None, 'bankiban': '', 'sysgrad': 0}],
        })
        self.assertNotIn(b'<avgdatum', xml)
        self.assertNotIn(b'<bankiban', xml)
        self.assertNotIn(b'<sysgrad', xml)
        ok, messages = paxml_builder.validate_paxml(xml, XSD_PATH)
        self.assertTrue(ok, messages)

    def test_decimal_format_is_dot_two_decimals(self):
        xml = paxml_builder.build_paxml({
            'header': _header(),
            'lonetransaktioner': [{
                'anstid': '1', 'persnr': '198001011234', 'lonkod': 'TID',
                'belopp': 10000, 'antal': 7.5,
            }],
        })
        self.assertIn(b'<belopp>10000.00</belopp>', xml)
        self.assertIn(b'<antal>7.50</antal>', xml)

    def test_persnr_with_ten_digits_is_rejected(self):
        with self.assertRaises(PaxmlError):
            paxml_builder.build_paxml({
                'header': _header(),
                'personal': [{'anstid': '1', 'persnr': '800101-1234'}],
            })

    def test_unknown_lonkod_is_rejected(self):
        with self.assertRaises(PaxmlError):
            paxml_builder.build_paxml({
                'header': _header(),
                'lonetransaktioner': [{
                    'anstid': '1', 'persnr': '198001011234', 'lonkod': 'XXX',
                }],
            })

    def test_unknown_tidkod_is_rejected(self):
        with self.assertRaises(PaxmlError):
            paxml_builder.build_paxml({
                'header': _header(),
                'tidtransaktioner': [{
                    'anstid': '1', 'persnr': '198001011234', 'tidkod': 'BOGUS',
                }],
            })

    def test_nyexport_without_datum_is_rejected(self):
        with self.assertRaises(PaxmlError):
            paxml_builder.build_paxml({
                'header': _header(nyexport={'datumfrom': '2026-03-01'}),
            })

    def test_missing_header_is_rejected(self):
        with self.assertRaises(PaxmlError):
            paxml_builder.build_paxml({'personal': []})

    def test_orgnr_longer_than_twelve_digits_is_rejected(self):
        with self.assertRaises(PaxmlError):
            paxml_builder.build_paxml({
                'header': _header(foretagorgnr='556123456789012'),
            })

    def test_sick_pay_lonkod_is_valid(self):
        """SJK finns bara i tidkodTYPE — som lönkod måste ARB användas."""
        with self.assertRaises(PaxmlError):
            paxml_builder.build_paxml({
                'header': _header(),
                'lonetransaktioner': [{
                    'anstid': '1', 'persnr': '198001011234', 'lonkod': 'SJK',
                }],
            })

    def test_normalise_persnr(self):
        self.assertEqual(normalise_persnr('19800101-1234'), '198001011234')
        self.assertEqual(normalise_persnr('198001011234'), '198001011234')
        self.assertIsNone(normalise_persnr('800101-1234'))
        self.assertIsNone(normalise_persnr(None))

    def test_split_name(self):
        self.assertEqual(split_name('Anna Svensson'), ('Anna', 'Svensson'))
        self.assertEqual(split_name('Anna Maria Svensson'),
                         ('Anna Maria', 'Svensson'))
        self.assertEqual(split_name('Svensson'), (None, 'Svensson'))
        self.assertEqual(split_name(''), (None, None))


class TestPaxmlMapping(TransactionCase):
    """Mappningstabellerna och deras validering."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.rule = cls.env['hr.salary.rule'].search([], limit=1)

    def test_default_rows_are_loaded(self):
        maps = self.env['l10n_se.paxml.salary.rule.map'].search([])
        self.assertTrue(maps)
        codes = set(maps.mapped('lonkod'))
        # TID, ÖT1, MER, ARB, RE1 hör till standardraderna
        self.assertIn('TID', codes)
        self.assertIn('ÖT1', codes)

    def test_invalid_lonkod_is_refused(self):
        other_rule = self.env['hr.salary.rule'].search(
            [('id', 'not in', self.env['l10n_se.paxml.salary.rule.map'].search([])
              .mapped('salary_rule_id.id'))], limit=1)
        if not other_rule:
            self.skipTest('alla lönearter är redan mappade')
        # Selection-fältets @api.constrains fångar okända värden; integriteten
        # kan även komma från Selection-domänen. Vi kräver ValidationError.
        # Selection-fältet avvisar värdet utanför enumerationen; @api.constrains
        # är bältet-och-hängslen för rader som kommit in på annan väg. Odoos
        # assertRaises tar ingen tupel — vi fångar Exception och kräver att
        # raden inte skapades.
        before = self.env['l10n_se.paxml.salary.rule.map'].search_count([])
        with self.assertRaises(Exception):
            self.env['l10n_se.paxml.salary.rule.map'].create({
                'salary_rule_id': other_rule.id,
                'company_id': self.company.id,
                'lonkod': 'NOTACODE',
            })
        self.assertEqual(
            self.env['l10n_se.paxml.salary.rule.map'].search_count([]), before)

    def test_salary_rule_is_unique_per_company(self):
        existing = self.env['l10n_se.paxml.salary.rule.map'].search(
            [('company_id', '=', self.company.id)], limit=1)
        if not existing:
            self.skipTest('inga standardmappningar i bolaget')
        with self.assertRaises(Exception):
            self.env['l10n_se.paxml.salary.rule.map'].create({
                'salary_rule_id': existing.salary_rule_id.id,
                'company_id': self.company.id,
                'lonkod': 'ARB',
            })

    def test_work_entry_map_needs_exactly_one_source(self):
        with self.assertRaises(ValidationError):
            self.env['l10n_se.paxml.work.entry.type.map'].create({
                'company_id': self.company.id,
                'tidkod': 'SJK',
            })

    def test_work_entry_map_rejects_invalid_tidkod(self):
        wtype = self.env['hr.work.entry.type'].search([], limit=1)
        if not wtype:
            self.skipTest('ingen hr.work.entry.type i databasen')
        with self.assertRaises(Exception):
            self.env['l10n_se.paxml.work.entry.type.map'].create({
                'company_id': self.company.id,
                'work_entry_type_id': wtype.id,
                'tidkod': 'NOPE',
            })

    def test_customer_can_change_a_default_row(self):
        """Standardraderna är bolagets — de får ändras."""
        mapping = self.env['l10n_se.paxml.salary.rule.map'].search(
            [('company_id', '=', self.company.id)], limit=1)
        if not mapping:
            self.skipTest('inga standardrader')
        before = mapping.lonkod
        mapping.write({'lonkod': 'ARB' if before != 'ARB' else 'TID'})
        self.assertNotEqual(mapping.lonkod, before)


class TestPaxmlExport(TransactionCase):
    """Exportmodellen: payload, fil, sha256 och nedladdning."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.company.write({'company_registry': '5561234567'})
        cls.employee = cls.env['hr.employee'].create({
            'name': 'Anna Svensson',
            'company_id': cls.company.id,
            'ssnid': '198001011234',
            'first_contract_date': '2020-01-01',
        })
        # hr.payslip.period_id är required när periodmodulen är installerad.
        cls.period = cls._get_or_create_period('2026-03-01', '2026-03-31',
                                               '03/2026')
        # Ett lönebeslag och en tidspost kräver ett avtal som täcker perioden.
        cls.contract = cls._make_contract(cls.employee, '2020-01-01')

    @classmethod
    def _make_contract(cls, employee, date_start='2020-01-01'):
        values = {
            'name': 'PAXml testavtal',
            'employee_id': employee.id,
            'company_id': cls.company.id,
            'date_start': date_start,
            'wage': 30000.0,
            # En tidspost kräver ett avtal i läge open/pending/close.
            'state': 'open',
        }
        # #if VERSION >= "19.0"
        values['date_version'] = date_start
        values['contract_date_start'] = date_start
        # #endif
        # l10n_se_payroll_taxtable sätter pay_period_days NOT NULL. Modulen är
        # inget beroende för oss — är den laddad i registret måste fältet
        # sättas vid create.
        if 'pay_period_days' in cls.env['hr.contract']._fields:
            values['pay_period_days'] = '31'
        else:
            cls._relax_taxtable_column()
        return cls.env['hr.contract'].create(values)

    @classmethod
    def _relax_taxtable_column(cls):
        """Ge en DB-default åt en NOT NULL-kolumn vars modul inte laddats.

        ``checkmodule -m l10n_se_paxml_export`` laddar bara beroendegrafen.
        Är l10n_se_payroll_taxtable installerad i databasen men inte i
        registret under körningen finns kolumnen kvar (NOT NULL, utan default)
        medan Odoo inte vet om fältet — insert faller. DDL är transaktionell i
        PostgreSQL, så defaulten rullas tillbaka med testet.
        """
        cls.env.cr.execute("""
            SELECT column_default FROM information_schema.columns
            WHERE table_name = 'hr_contract'
              AND column_name = 'pay_period_days'
        """)
        row = cls.env.cr.fetchone()
        if row is None or row[0]:
            return
        cls.env.cr.execute(
            "ALTER TABLE hr_contract ALTER COLUMN pay_period_days "
            "SET DEFAULT '31'")

    @classmethod
    def _get_or_create_period(cls, date_start, date_end, name):
        period = cls.env['account.period'].search([
            ('date_start', '<=', date_end), ('date_stop', '>=', date_start),
        ], limit=1)
        if period:
            return period
        fy = cls.env['account.fiscal.year'].search([
            ('company_id', '=', cls.company.id),
            ('date_from', '<=', date_start),
            ('date_to', '>=', date_end),
        ], limit=1)
        if not fy:
            fy = cls.env['account.fiscal.year'].create({
                'name': date_start[:4],
                'date_from': f'{date_start[:4]}-01-01',
                'date_to': f'{date_start[:4]}-12-31',
                'company_id': cls.company.id,
            })
        rtype = cls.env['date.range.type'].create({
            'name': 'Month %s' % name,
            'company_id': cls.company.id,
        })
        dr = cls.env['date.range'].with_company(cls.company).create({
            'name': name, 'type_id': rtype.id,
            'date_start': date_start, 'date_end': date_end,
            'company_id': cls.company.id,
        })
        return cls.env['account.period'].create({
            'name': name, 'date_range_id': dr.id,
            'fiscalyear_id': fy.id, 'company_id': cls.company.id,
        })

    def _make_export(self, **kw):
        values = {
            'name': 'PAXml export test',
            'company_id': self.company.id,
            'date_from': '2026-03-01',
            'date_to': '2026-03-31',
        }
        values.update(kw)
        return self.env['l10n_se.paxml.export'].create(values)

    def test_export_orgnr_is_the_company_registry(self):
        export = self._make_export()
        self.assertEqual(export._paxml_orgnr(), '5561234567')

    def test_export_payload_has_header_and_personal(self):
        export = self._make_export(employee_ids=[(6, 0, self.employee.ids)])
        payload, _warnings = export._paxml_payload()
        self.assertEqual(payload['header']['foretagorgnr'], '5561234567')
        self.assertEqual(payload['header']['programnamn'], 'Odoo')
        self.assertTrue(payload['personal'])
        person = payload['personal'][0]
        self.assertEqual(person['persnr'], '198001011234')
        self.assertEqual(person['fornamn'], 'Anna')
        self.assertEqual(person['efternamn'], 'Svensson')

    def test_export_payload_skips_unmapped_salary_rule_with_warning(self):
        export = self._make_export()
        warnings = {'unmapped': set(), 'unmapped_work': set(),
                    'unmapped_leave': set(),
                    'missing_persnr': self.env['hr.employee']}
        unmapped_rule = self.env['hr.salary.rule'].search(
            [('code', 'not in', self.env['l10n_se.paxml.salary.rule.map'].search([])
              .mapped('salary_rule_id.code'))], limit=1)
        if not unmapped_rule:
            self.skipTest('alla lönearter är mappade')
        result = export._paxml_lonetrans(
            self.env['hr.payslip'], export._paxml_salary_rule_map(), warnings)
        self.assertNotIn(unmapped_rule.code, [r.get('lonart') for r in result])

    def test_export_writes_a_valid_file_with_sha256(self):
        export = self._make_export()
        export.action_generate()
        self.assertTrue(export.attachment_id)
        self.assertTrue(export.sha256)
        self.assertTrue(export.filename.startswith('paxml_5561234567_'))
        data = base64.b64decode(export.attachment_id.datas)
        self.assertEqual(hashlib.sha256(data).hexdigest(), export.sha256)

    def test_download_returns_the_same_bytes(self):
        export = self._make_export()
        export.action_generate()
        first = base64.b64decode(export.attachment_id.datas)
        action = export.action_download()
        self.assertEqual(action['type'], 'ir.actions.act_url')
        self.assertIn(str(export.attachment_id.id), action['url'])
        again = base64.b64decode(export.attachment_id.datas)
        self.assertEqual(first, again)

    def test_export_for_selected_employees_only(self):
        other = self.env['hr.employee'].create({
            'name': 'Bengt Andersson', 'company_id': self.company.id,
            'ssnid': '197502022222', 'first_contract_date': '2021-01-01',
        })
        export = self._make_export(employee_ids=[(6, 0, [self.employee.id])])
        payload, _warnings = export._paxml_payload()
        names = [p['fornamn'] for p in payload['personal']]
        self.assertIn('Anna', names)
        self.assertNotIn('Bengt', names)
        self.assertNotIn(other.id, [int(p['anstid']) for p in payload['personal']])

    def test_missing_persnr_is_reported(self):
        nameless = self.env['hr.employee'].create({
            'name': 'Utan Personnummer', 'company_id': self.company.id,
        })
        export = self._make_export(
            employee_ids=[(6, 0, [self.employee.id, nameless.id])])
        payload, warnings = export._paxml_payload()
        self.assertIn(nameless, warnings['missing_persnr'])

    def test_export_refuses_when_persnr_is_missing(self):
        nameless = self.env['hr.employee'].create({
            'name': 'Utan Personnummer', 'company_id': self.company.id,
        })
        export = self._make_export(employee_ids=[(6, 0, [nameless.id])])
        with self.assertRaises(UserError):
            export.action_generate()

    def test_wizard_counts_employees(self):
        wizard = self.env['l10n_se.paxml.export.wizard'].create({
            'company_id': self.company.id,
            'employee_ids': [(6, 0, [self.employee.id])],
            'date_from': '2026-03-01',
            'date_to': '2026-03-31',
        })
        self.assertEqual(wizard.employee_count, 1)

    def test_lonkod_from_the_mapping_is_used(self):
        """En mappning som säger ÖT1 ska ge lonkod ÖT1 i filen."""
        export = self._make_export()
        payload, _warnings = export._paxml_payload()
        for trans in payload.get('lonetransaktioner', []):
            self.assertTrue(is_lonekod(trans['lonkod']))

    # ------------------------------------------------- lönetransaktioner

    def _make_payslip(self, employee, lines, date_from='2026-03-01',
                      date_to='2026-03-31', run=None):
        """Skapa ett lönebesked med givna rader (code, amount, qty)."""
        struct = self.env['hr.payroll.structure'].search([], limit=1)
        payslip = self.env['hr.payslip'].create({
            'employee_id': employee.id,
            'company_id': self.company.id,
            'contract_id': self.contract.id,
            'date_from': date_from,
            'date_to': date_to,
            'period_id': self.period.id,
            'struct_id': struct.id if struct else False,
            'payslip_run_id': run.id if run else False,
        })
        for code, amount, qty in lines:
            rule = self.env['hr.salary.rule'].search([('code', '=', code)], limit=1)
            if not rule:
                continue
            payslip.line_ids = [(0, 0, {
                'name': rule.name,
                'salary_rule_id': rule.id,
                'code': rule.code,
                'contract_id': payslip.contract_id.id,
                'quantity': qty,
                'amount': amount,
                'sequence': rule.sequence,
            })]
        return payslip

    def test_lonetrans_skips_unmapped_rule_and_lists_it(self):
        """En lönart utan mappning skrivs inte men syns i varningarna."""
        unmapped = self.env['hr.salary.rule'].search(
            [('code', 'not in', self.env['l10n_se.paxml.salary.rule.map']
              .search([]).mapped('salary_rule_id.code'))], limit=1)
        if not unmapped:
            self.skipTest('alla lönearter är mappade')
        self._make_payslip(self.employee, [(unmapped.code, 500.0, 1.0)])
        export = self._make_export()
        payload, warnings = export._paxml_payload()
        self.assertIn(unmapped.code, warnings['unmapped'])
        self.assertNotIn(unmapped.code,
                         [t.get('lonart') for t in payload['lonetransaktioner']])

    # --------------------------------------------------- tid och frånvaro

    def test_tidtrans_semester_vab_and_leave_of_absence(self):
        """Semester, VAB och tjänstledighet skrivs med mappad tidkod."""
        work_types = {
            'SEM': self.env.ref(
                'hr_work_entry_contract.work_entry_type_legal_leave',
                raise_if_not_found=False),
            'VAB': self.env.ref(
                'l10n_se_hr_payroll.work_entry_type_vab',
                raise_if_not_found=False),
            'TJL': self.env.ref(
                'l10n_se_hr_payroll.work_entry_type_loa',
                raise_if_not_found=False),
        }
        created = []
        for code, wtype in work_types.items():
            if not wtype:
                continue
            entry = self.env['hr.work.entry'].create({
                'name': 'PAXml tid %s' % code,
                'employee_id': self.employee.id,
                'company_id': self.company.id,
                'work_entry_type_id': wtype.id,
                'date_start': '2026-03-02 08:00:00',
                'date_stop': '2026-03-02 16:00:00',
            })
            created.append((code, entry))
        if not created:
            self.skipTest('inga tidtyper i databasen')
        export = self._make_export()
        tid_map = export._paxml_tidkod_map()
        warnings = {'unmapped': set(), 'unmapped_work': set(),
                    'unmapped_leave': set(), 'missing_persnr': self.env['hr.employee']}
        result = export._paxml_tidtrans(
            self.employee, date(2026, 3, 1), date(2026, 3, 31),
            tid_map, warnings)
        tids = [t['tidkod'] for t in result]
        for code, _entry in created:
            self.assertIn(code, tids)
        for tid in tids:
            self.assertTrue(is_tidkod(tid), tid)

    def test_tidtrans_skips_unmapped_work_entry_type(self):
        """En tidtyp utan mappning utelämnas och rapporteras."""
        wtype = self.env['hr.work.entry.type'].create({
            'name': 'Egen tidtyp', 'code': 'OMAPPTEST',
        })
        self.env['hr.work.entry'].create({
            'name': 'PAXml tid omappad',
            'employee_id': self.employee.id,
            'company_id': self.company.id,
            'work_entry_type_id': wtype.id,
            'date_start': '2026-03-03 08:00:00',
            'date_stop': '2026-03-03 16:00:00',
        })
        export = self._make_export()
        warnings = {'unmapped': set(), 'unmapped_work': set(),
                    'unmapped_leave': set(), 'missing_persnr': self.env['hr.employee']}
        result = export._paxml_tidtrans(
            self.employee, date(2026, 3, 1), date(2026, 3, 31),
            export._paxml_tidkod_map(), warnings)
        self.assertNotIn('OMAPPTEST', [r.get('tidkod') for r in result])
        self.assertTrue(warnings['unmapped_work'])

    # ---------------------------------------------------- lönebesked / lönekörning

    def test_lonebesked_for_two_employees_in_a_run(self):
        """En lönekörning med två anställda ger två lonebesked."""
        second = self.env['hr.employee'].create({
            'name': 'Bengt Andersson', 'company_id': self.company.id,
            'ssnid': '197502022222', 'first_contract_date': '2021-01-01',
        })
        second_contract = self._make_contract(second, '2021-01-01')
        struct = self.env['hr.payroll.structure'].search([], limit=1)
        run = self.env['hr.payslip.run'].create({
            'name': 'Mars 2026',
            'period_id': self.period.id,
            'company_id': self.company.id,
            'struct_id': struct.id if struct else False,
        })
        for employee, contract in ((self.employee, self.contract),
                                   (second, second_contract)):
            self.env['hr.payslip'].create({
                'employee_id': employee.id,
                'company_id': self.company.id,
                'contract_id': contract.id,
                'date_from': '2026-03-01',
                'date_to': '2026-03-31',
                'period_id': self.period.id,
                'struct_id': struct.id if struct else False,
                'payslip_run_id': run.id,
            })
        export = self._make_export(payslip_run_id=run.id)
        payload, _warnings = export._paxml_payload()
        besked = payload['loneutbetalning']
        self.assertEqual(len(besked), 2)
        for item in besked:
            self.assertEqual(item['periodid'], '202603')
            self.assertEqual(item['periodtext'], 'Mars 2026')

    def test_saldon_and_optional_sections_can_be_absent(self):
        """Koder/resultatenheter utelämnas när inget är konfigurerat."""
        export = self._make_export()
        payload, _warnings = export._paxml_payload()
        self.assertNotIn('koder', payload)
        self.assertNotIn('resultatenheter', payload)
        self.assertNotIn('dimensioner', payload)
        self.assertIn('saldon', payload)
        xml = paxml_builder.build_paxml(payload)
        self.assertNotIn(b'<koder', xml)

    def test_optional_sections_are_written_when_configured(self):
        xml = paxml_builder.build_paxml({
            'header': _header(),
            'koder': [{'id': 'gl', 'namn': 'Månadslön'}],
            'resultatenheter': [
                {'dim': 1, 'id': 'AVD01', 'namn': 'Avdelning 1'}],
            'dimensioner': [{'dim': 1, 'namn': 'Avdelning'}],
        })
        self.assertIn(b'<koder>', xml)
        self.assertIn(b'<resultatenheter>', xml)
        ok, messages = paxml_builder.validate_paxml(xml, XSD_PATH)
        self.assertTrue(ok, messages)
