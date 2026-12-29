# -*- coding: utf-8 -*-
#
#    Copyright (C) 2026- Vertel Sverige AB (<https://vertel.se>).
#
#    This program is free software: you can redistribute it and/or modify
#    it under the terms of the GNU Affero General Public License as published
#    by the Free Software Foundation, either version 3 of the License, or
#    (at your option) any later version.
#
"""PAXml-exporten: en loggpost + filen.

Exporten läser Odoo och bygger en payload till ``paxml_builder``. Modellen
``l10n_se.paxml.export`` är loggposten (en rad per körning) med bilagan,
sha256 och vilka lönearter som inte kunde mappas.
"""
import base64
import hashlib
import logging
import os
from datetime import date, datetime

from odoo import _, fields, models
from odoo.exceptions import UserError

from . import paxml_builder
from .paxml_builder import PaxmlError, normalise_persnr, split_name

_logger = logging.getLogger(__name__)


def _digits(value):
    return ''.join(ch for ch in str(value or '') if ch.isdigit())


class L10nSePaxmlExport(models.Model):
    """En PAXml-exportkörning.

    Sparar filen (bilaga), sha256, vilka anställda och vilka lönearter som
    inte kunde mappas. Raden är både revisionsspår och nedladdningskälla.
    """

    _name = 'l10n_se.paxml.export'
    _description = 'PAXml export'
    _order = 'create_date desc, id desc'

    name = fields.Char(string='Namn', required=True, readonly=True)
    company_id = fields.Many2one(
        'res.company', string='Bolag', required=True, readonly=True,
        default=lambda self: self.env.company)
    payslip_run_id = fields.Many2one(
        'hr.payslip.run', string='Lönekörning', readonly=True)
    employee_ids = fields.Many2many(
        'hr.employee', 'l10n_se_paxml_export_employee_rel',
        'export_id', 'employee_id',
        string='Anställda', readonly=True)
    date_from = fields.Date(string='Period från', readonly=True)
    date_to = fields.Date(string='Period till', readonly=True)
    filename = fields.Char(string='Filnamn', readonly=True)
    sha256 = fields.Char(string='SHA256', readonly=True)
    attachment_id = fields.Many2one(
        'ir.attachment', string='Fil', readonly=True, ondelete='set null')
    state = fields.Selection(
        [('draft', 'Utkast'), ('done', 'Klar'), ('error', 'Fel')],
        string='Status', default='draft', readonly=True)
    unmapped_rule_codes = fields.Text(
        string='Ej mappade lönearter', readonly=True,
        help='Koder för lönearter som saknade PAXml-mappning och därför inte '
             'skrevs till filen.')
    missing_persnr_ids = fields.Many2many(
        'hr.employee', 'l10n_se_paxml_export_missing_persnr_rel',
        'export_id', 'employee_id',
        string='Anställda utan personnummer', readonly=True)
    warning_text = fields.Text(string='Varningar', readonly=True)
    create_uid = fields.Many2one('res.users', string='Skapad av', readonly=True)

    # ------------------------------------------------------------ läsning

    def _paxml_orgnr(self):
        """Bolagets organisationsnummer (10 eller 12 siffror).

        ``company_registry`` är det svenska orgnumret. Faller tillbaka på
        ``rotrut_orgnr`` om den finns (l10n_se_rotrut) och på ``vat`` utan
        landsprefix. Vi accepterar 10 siffror — string12TYPE är bara
        maxLength 12.
        """
        company = self.company_id
        candidates = [getattr(company, 'company_registry', False)]
        if hasattr(company, 'rotrut_orgnr'):
            candidates.append(company.rotrut_orgnr)
        candidates.append(company.vat)
        for candidate in candidates:
            digits = _digits(candidate)
            if len(digits) == 12:
                return digits
            if len(digits) == 10:
                return digits
            if len(digits) == 14:  # SE556123456701 => vat med check
                return digits[2:12]
        return None

    def _paxml_period(self):
        """(date_from, date_to) för exporten."""
        if self.payslip_run_id:
            return self.payslip_run_id.date_start, self.payslip_run_id.date_end
        return self.date_from, self.date_to

    def _paxml_payslips(self):
        if self.payslip_run_id:
            return self.env['hr.payslip'].search([
                ('payslip_run_id', '=', self.payslip_run_id.id),
                ('state', '!=', 'cancel'),
            ])
        date_from, date_to = self._paxml_period()
        domain = [('state', '!=', 'cancel'), ('company_id', '=', self.company_id.id)]
        if self.employee_ids:
            domain.append(('employee_id', 'in', self.employee_ids.ids))
        if date_from:
            domain.append(('date_from', '>=', date_from))
        if date_to:
            domain.append(('date_to', '<=', date_to))
        return self.env['hr.payslip'].search(domain)

    def _paxml_employees(self):
        """Anställda som ingår i exporten (ur lönebeskeden)."""
        return self._paxml_payslips().mapped('employee_id')

    def _paxml_employees_for_period(self):
        """Anställda som ingår, utifrån urval eller lönekörning."""
        employees = self._paxml_employees()
        if self.employee_ids:
            employees |= self.employee_ids
        return employees

    def _paxml_anzid(self, employee):
        """Anstid = hr.employee.id som sträng (design D7).

        Stabilt och unikt. ``barcode`` är frivilligt och kan saknas.
        """
        return str(employee.id)

    def _paxml_persnr(self, employee):
        """12 siffror ur hr.employee.ssnid, annars partner.social_sec_nr."""
        value = getattr(employee, 'ssnid', False)
        if not value and hasattr(employee, 'social_sec_nr'):
            value = employee.social_sec_nr
        if not value:
            partner = getattr(employee, 'work_contact_id', None)
            if partner and hasattr(partner, 'social_sec_nr'):
                value = partner.social_sec_nr
        return normalise_persnr(value)

    def _paxml_bank(self, employee):
        """(clearing, konto, iban, bic) ur bank_account_id → res.partner.bank.

        Svenskt kontonummer lagras i acc_number. ``clearing`` är de fyra
        första siffrorna endast när kontot ser ut som svenskt (7 siffror konto
        + 4 siffror clearing).
        """
        account = getattr(employee, 'bank_account_id', None)
        if not account:
            return None, None, None, None
        number = (account.acc_number or '').replace(' ', '').upper()
        bic = account.bank_id.bic if account.bank_id else None
        if number.startswith('SE') and len(number) >= 20:
            return None, None, number, bic
        digits = _digits(number)
        if len(digits) == 11:  # clearing 4 + konto 7
            return digits[:4], digits[4:], None, bic
        return None, number or None, None, bic

    def _paxml_employee_contract(self, employee, date_from=None):
        """Anställningsavtalet under perioden."""
        contract = getattr(employee, 'contract_id', False)
        if contract:
            return contract
        date_to = self._paxml_period()[1] or date.today()
        date_from = date_from or date.today()
        Contract = self.env['hr.version'] if hasattr(self.env, 'hr.version') \
            and 'hr.version' in self.env else self.env['hr.contract']
        return Contract.search([
            ('employee_id', '=', employee.id),
            ('date_start', '<=', date_to),
            '|', ('date_end', '=', False), ('date_end', '>=', date_from),
        ], limit=1)

    def _paxml_tax(self, contract):
        """(skattetabell, skattekolumn) ur avtalet."""
        table = column = None
        if hasattr(contract, 'table_number') and contract.table_number:
            table = int(contract.table_number)
        if hasattr(contract, 'column_number') and contract.column_number:
            column = int(str(contract.column_number).replace('column', ''))
        return table, column

    def _paxml_contract_name(self, contract):
        """Anställningsform — hr.contract.type.name."""
        type_id = getattr(contract, 'type_id', None)
        return type_id.name if type_id else None

    def _paxml_contract_field(self, contract, name, default=None):
        return getattr(contract, name, default)

    def _vacation_days(self, contract):
        """Semesterdagar ur avtalet (l10n_se_hr_payroll) — None om saknas."""
        if not contract:
            return None
        return self._paxml_contract_field(contract, 'vacation_days')

    def _paxml_employee_payload(self, employee, period_from, period_to):
        contract = self._paxml_employee_contract(employee, period_from)
        name = employee.name or ''
        first, last = split_name(name)
        address_id = employee.work_contact_id
        partner = address_id or None
        street = employee.private_street or (partner.street if partner else None)
        street2 = employee.private_street2 or (partner.street2 if partner else None)
        postzip = employee.private_zip or (partner.zip if partner else None)
        city = employee.private_city or (partner.city if partner else None)
        country = (employee.private_country_id or (partner.country_id if partner else None))
        clearing, konto, iban, bic = self._paxml_bank(employee)
        table, column = self._paxml_tax(contract) if contract else (None, None)
        sysgrad = None
        if contract:
            hours = getattr(contract, 'hours_per_week', None)
            if hours:
                sysgrad = round(hours / 40.0 * 100, 2)
        anstform = self._paxml_contract_name(contract) if contract else None
        return {
            'anstid': self._paxml_anzid(employee),
            'persnr': self._paxml_persnr(employee),
            'fornamn': first,
            'efternamn': last,
            'extraadress': street2,
            'postadress': street,
            'postnr': postzip,
            'ort': city,
            'land': country.name if country else None,
            'mobiltelefon': employee.mobile_phone,
            'arbetstelefon': employee.work_phone,
            'epostarb': employee.work_email,
            'personaltyp': 'ARB',
            'befattning': employee.job_title or (employee.job_id.name if employee.job_id else None),
            'anstform': anstform,
            'bankclearing': clearing,
            'bankkonto': konto,
            'bankiban': iban,
            'bankbic': bic,
            'anstdatum': getattr(employee, 'first_contract_date', None)
            or (contract.date_start if contract else None),
            'avgdatum': getattr(employee, 'departure_date', None),
            'sysgrad': sysgrad,
            'semesterdagar': self._vacation_days(contract),
            'skattetabell': table,
            'skattekolumn': column,
        }

    # ------------------------------------------------------- lönearter / lönetyper

    def _paxml_salary_rule_map(self):
        """{hr.salary.rule.id: mappning} för bolaget."""
        maps = self.env['l10n_se.paxml.salary.rule.map'].with_company(
            self.company_id).search([
                ('company_id', '=', self.company_id.id),
                ('active', '=', True),
            ])
        return {m.salary_rule_id.id: m for m in maps}

    def _paxml_tidkod_map(self):
        """{work_entry_type.id: tidkod} och {leave_type.id: tidkod}."""
        maps = self.env['l10n_se.paxml.work.entry.type.map'].with_company(
            self.company_id).search([
                ('company_id', '=', self.company_id.id),
                ('active', '=', True),
            ])
        werk = {m.work_entry_type_id.id: m.tidkod for m in maps if m.work_entry_type_id}
        leave = {m.leave_type_id.id: m.tidkod for m in maps if m.leave_type_id}
        return werk, leave

    def _paxml_lonetrans(self, payslips, rule_map, warnings):
        """En lonetrans per lönebeslagsrad med mappad lönkod."""
        result = []
        for slip in payslips:
            employee = slip.employee_id
            anstid = self._paxml_anzid(employee)
            persnr = self._paxml_persnr(employee)
            for line in slip.line_ids:
                rule = line.salary_rule_id
                mapping = rule_map.get(rule.id) if rule else None
                if not mapping:
                    if rule and rule.code:
                        warnings['unmapped'].add(rule.code)
                    continue
                result.append({
                    'anstid': anstid,
                    'persnr': persnr,
                    'lonkod': mapping.lonkod,
                    'lonart': rule.code,
                    'benamning': mapping.benamning or rule.name,
                    'datum': slip.date_to,
                    'antal': line.quantity,
                    'apris': line.amount / line.quantity if line.quantity else None,
                    'belopp': line.amount,
                })
        return result

    def _paxml_tidtrans(self, employees, period_from, period_to, tid_map, warnings):
        """Tid och frånvaro under perioden som tidtrans-rader."""
        result = []
        werk_map, leave_map = tid_map
        period_from = period_from or date.today()
        period_to = period_to or date.today()

        # 1. hr.work.entry — tid och frånvaro med typ
        entries = self.env['hr.work.entry'].search([
            ('employee_id', 'in', employees.ids),
            ('date_start', '>=', datetime.combine(period_from, datetime.min.time())),
            ('date_stop', '<=', datetime.combine(period_to, datetime.max.time())),
        ])
        for entry in entries:
            anstid = self._paxml_anzid(entry.employee_id)
            persnr = self._paxml_persnr(entry.employee_id)
            wtype = entry.work_entry_type_id
            tidkod = werk_map.get(wtype.id) if wtype else None
            if not tidkod and entry.leave_id:
                tidkod = leave_map.get(entry.leave_id.holiday_status_id.id)
            if not tidkod:
                if wtype:
                    warnings['unmapped_work'].add(wtype.code or wtype.name)
                continue
            result.append({
                'anstid': anstid,
                'persnr': persnr,
                'tidkod': tidkod,
                'datum': entry.date_stop,
                'datumfrom': entry.date_start.date() if entry.date_start else None,
                'datumtom': entry.date_stop.date() if entry.date_stop else None,
                'timmar': entry.duration,
            })

        # 2. hr.leave — godkända frånvaroposter (kan sakna work entry)
        leaves = self.env['hr.leave'].search([
            ('employee_id', 'in', employees.ids),
            ('state', '=', 'validate'),
            ('date_from', '<=', datetime.combine(period_to, datetime.max.time())),
            ('date_to', '>=', datetime.combine(period_from, datetime.min.time())),
        ])
        seen_entries = {(line['anstid'], line['datumfrom'], line['datumtom'])
                        for line in result}
        for leave in leaves:
            anstid = self._paxml_anzid(leave.employee_id)
            persnr = self._paxml_persnr(leave.employee_id)
            tidkod = leave_map.get(leave.holiday_status_id.id)
            if not tidkod:
                warnings['unmapped_leave'].add(leave.holiday_status_id.name)
                continue
            key = (anstid, leave.date_from.date(), leave.date_to.date())
            if key in seen_entries:
                continue
            hours = leave.number_of_hours or (leave.number_of_days * 8)
            result.append({
                'anstid': anstid,
                'persnr': persnr,
                'tidkod': tidkod,
                'datum': leave.date_to.date(),
                'datumfrom': leave.date_from.date(),
                'datumtom': leave.date_to.date(),
                'timmar': hours,
            })
        return result

    def _paxml_lonebesked(self, payslips):
        """Ett lonebesked per anställd och period."""
        result = []
        for slip in payslips:
            employee = slip.employee_id
            contract = slip.contract_id or self._paxml_employee_contract(
                employee, slip.date_from)
            table, column = self._paxml_tax(contract) if contract else (None, None)
            betaldatum = None
            if contract and getattr(contract, 'day_of_pay', None) and slip.date_to:
                day = min(int(contract.day_of_pay), 28)
                betaldatum = slip.date_to.replace(day=day)
            first, last = split_name(employee.name or '')
            clearing, konto, iban, bic = self._paxml_bank(employee)
            result.append({
                'anstid': self._paxml_anzid(employee),
                'persnr': self._paxml_persnr(employee),
                'periodid': slip.date_to.strftime('%Y%m') if slip.date_to else None,
                'periodtext': slip.payslip_run_id.name if slip.payslip_run_id else slip.name,
                'betaldatum': betaldatum,
                'fornamn': first,
                'efternamn': last,
                'postadress': employee.private_street or None,
                'postnr': employee.private_zip or None,
                'ort': employee.private_city or None,
                'clearingnr': clearing,
                'bankkonto': konto,
                'bankiban': iban,
                'bankbic': bic,
                'skattetabell': table,
                'skattekolumn': column,
                'tabellskatt': getattr(slip, 'total_skatt_amount', None),
                'utbetalt': getattr(slip, 'nl_amount', None),
                'arbavgiftbel': getattr(slip, 'sa_amount', None),
                'ackbruttolon': getattr(slip, 'bl_amount', None),
            })
        return result

    def _paxml_saldon(self, payslips):
        """Saldon vid nyexport — ackumulerat per anställd."""
        result = []
        seen = set()
        for slip in payslips:
            employee = slip.employee_id
            if employee.id in seen:
                continue
            seen.add(employee.id)
            contract = slip.contract_id or self._paxml_employee_contract(
                employee, slip.date_from)
            result.append({
                'anstid': self._paxml_anzid(employee),
                'persnr': self._paxml_persnr(employee),
                'datum': slip.date_to,
                'ackbruttolon': getattr(slip, 'bl_amount', None),
                'ackprelskatt': getattr(slip, 'total_skatt_amount', None),
                'acknettolon': getattr(slip, 'nl_amount', None),
                'sembettot': self._vacation_days(contract),
            })
        return result

    def _paxml_header(self, period_from, period_to):
        company = self.company_id
        nyexport = {'datum': date.today()}
        if period_from:
            nyexport['datumfrom'] = period_from
        if period_to:
            nyexport['datumtom'] = period_to
        return {
            'datum': datetime.now().replace(microsecond=0),
            'nyexport': nyexport,
            'foretagorgnr': self._paxml_orgnr(),
            'foretagnamn': company.name,
            'postadress': company.street,
            'postnr': company.zip,
            'ort': company.city,
            'epost': company.email,
            'telefon': company.phone,
            'programnamn': 'Odoo',
            'programlicens': 'AGPL-3',
        }

    # ------------------------------------------------------------- payload

    def _paxml_payload(self):
        """Hela payloaden till generatorn + varningssammanhang."""
        period_from, period_to = self._paxml_period()
        payslips = self._paxml_payslips()
        employees = self._paxml_employees_for_period()
        warnings = {
            'unmapped': set(),
            'unmapped_work': set(),
            'unmapped_leave': set(),
            'missing_persnr': self.env['hr.employee'],
        }
        rule_map = self._paxml_salary_rule_map()
        tid_map = self._paxml_tidkod_map()

        personal = []
        for employee in employees:
            if not self._paxml_persnr(employee):
                warnings['missing_persnr'] |= employee
            personal.append(self._paxml_employee_payload(
                employee, period_from, period_to))

        payload = {
            'header': self._paxml_header(period_from, period_to),
            'personal': personal,
            'lonetransaktioner': self._paxml_lonetrans(payslips, rule_map, warnings),
            'tidtransaktioner': self._paxml_tidtrans(
                employees, period_from, period_to, tid_map, warnings),
            'loneutbetalning': self._paxml_lonebesked(payslips),
            'saldon': self._paxml_saldon(payslips),
        }
        return payload, warnings

    # -------------------------------------------------------------- körningen

    def _paxml_xsd_path(self):
        return os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            'static', 'xsd', 'paxml-2.2.xsd')

    def action_generate(self):
        """Bygg filen, validera och spara bilagan."""
        self.ensure_one()
        payload, warnings = self._paxml_payload()
        try:
            xml_bytes = paxml_builder.build_paxml(payload)
        except PaxmlError as exc:
            raise UserError(str(exc)) from exc

        xsd = self._paxml_xsd_path()
        ok, messages = False, []
        if os.path.exists(xsd):
            ok, messages = paxml_builder.validate_paxml(xml_bytes, xsd)
        if not ok:
            raise UserError(_(
                'PAXml-filen validerar inte mot XSD 2.2:\n%s')
                % '\n'.join(messages[:10]))

        digest = hashlib.sha256(xml_bytes).hexdigest()
        orgnr = self._paxml_orgnr() or 'orgnr'
        period = (self.date_to or (self.payslip_run_id.date_end
                                   if self.payslip_run_id else date.today()))
        filename = 'paxml_%s_%s.xml' % (orgnr, period.strftime('%Y%m'))
        attachment = self.env['ir.attachment'].create({
            'name': filename,
            'datas': base64.b64encode(xml_bytes),
            'res_model': 'l10n_se.paxml.export',
            'res_id': self.id,
            'mimetype': 'application/xml',
        })
        self.write({
            'name': filename,
            'filename': filename,
            'sha256': digest,
            'attachment_id': attachment.id,
            'state': 'done',
            'unmapped_rule_codes': ', '.join(sorted(warnings['unmapped'])),
            'missing_persnr_ids': [(6, 0, warnings['missing_persnr'].ids)],
            'warning_text': _(
                'Ej mappade lönearter: %s\nEj mappade tidtyper: %s\n'
                'Ej mappade frånvarotyper: %s\nSaknar personnummer: %s')
                % (', '.join(sorted(warnings['unmapped'])) or '-',
                   ', '.join(sorted(warnings['unmapped_work'])) or '-',
                   ', '.join(sorted(warnings['unmapped_leave'])) or '-',
                   len(warnings['missing_persnr'])),
        })
        return True

    def action_download(self):
        """Öppna bilagan (samma byte som skapades)."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_url',
            'url': '/web/content/%s?download=true' % self.attachment_id.id
            if self.attachment_id else False,
            'target': 'self',
        }
