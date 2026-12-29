# -*- coding: utf-8 -*-
#
#    Copyright (C) 2026- Vertel Sverige AB (<https://vertel.se>).
#
#    This program is free software: you can redistribute it and/or modify
#    it under the terms of the GNU Affero General Public License as published
#    by the Free Software Foundation, either version 3 of the License, or
#    (at your option) any later version.
#
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

from .paxml_codes import LONEKODS, TIDKODS, is_lonekod, is_tidkod


class L10nSePaxmlSalaryRuleMap(models.Model):
    """Lönart → PAXml-lönkod.

    Bolagsscoped: samma lönart kan mappas olika i två bolag. Nyckeln i
    standarddatan är lönartens ``code`` (inte id) så att en kunds egna rader
    inte skrivs över av en uppgradering.
    """

    _name = 'l10n_se.paxml.salary.rule.map'
    _description = 'PAXml salary rule mapping'
    _order = 'sequence, id'

    salary_rule_id = fields.Many2one(
        'hr.salary.rule',
        string='Lönart',
        required=True,
        ondelete='cascade',
        domain="[('company_id', 'in', [False, company_id])]",
        help='Lönarten (hr.salary.rule) som ska skrivas som PAXml-lönetransaktion.',
    )
    code = fields.Char(
        string='Lönartskod',
        related='salary_rule_id.code',
        store=True,
        readonly=True,
    )
    company_id = fields.Many2one(
        'res.company',
        string='Bolag',
        required=True,
        default=lambda self: self.env.company,
        ondelete='cascade',
    )
    lonkod = fields.Selection(
        LONEKODS,
        string='PAXml-lönkod',
        required=True,
        help='Koden i lonetrans/lonkod. Värdena är PAXml 2.2:s '
             'lonekodTYPE (se static/xsd/paxml-2.2.xsd).',
    )
    benamning = fields.Char(
        string='Benämning',
        help='Text som skrivs i lonetrans/benamning. Tom = lönartens namn.',
    )
    sequence = fields.Integer(string='Sekvens', default=10)
    active = fields.Boolean(string='Aktiv', default=True)

    _sql_constraints = [
        ('salary_rule_company_uniq', 'unique(salary_rule_id, company_id)',
         'En lönart kan bara mappas en gång per bolag.'),
    ]

    @api.constrains('lonkod')
    def _check_lonkod(self):
        for rec in self:
            if rec.lonkod and not is_lonekod(rec.lonkod):
                raise ValidationError(_(
                    'Lönkoden %s finns inte i PAXml 2.2:s förteckning '
                    '(lonekodTYPE).', rec.lonkod))


class L10nSePaxmlWorkEntryTypeMap(models.Model):
    """Tid-/frånvarotyp → PAXml-tidkod.

    Antingen en ``hr.work.entry.type`` (tid) eller en ``hr.leave.type``
    (frånvaro) — aldrig båda. Två frånvarotyper kan peka på samma tidkod.
    """

    _name = 'l10n_se.paxml.work.entry.type.map'
    _description = 'PAXml work entry type mapping'
    _order = 'sequence, id'

    work_entry_type_id = fields.Many2one(
        'hr.work.entry.type',
        string='Tidtyp',
        ondelete='cascade',
        help='Tidstypen (hr.work.entry.type) som ska skrivas som '
             'tidtrans/tidkod.',
    )
    leave_type_id = fields.Many2one(
        'hr.leave.type',
        string='Frånvarotyp',
        ondelete='cascade',
        help='Frånvarotypen (hr.leave.type) som ska skrivas som '
             'tidtrans/tidkod.',
    )
    company_id = fields.Many2one(
        'res.company',
        string='Bolag',
        required=True,
        default=lambda self: self.env.company,
        ondelete='cascade',
    )
    tidkod = fields.Selection(
        TIDKODS,
        string='PAXml-tidkod',
        required=True,
        help='Koden i tidtrans/tidkod. Värdena är PAXml 2.2:s tidkodTYPE '
             '(se static/xsd/paxml-2.2.xsd).',
    )
    sequence = fields.Integer(string='Sekvens', default=10)
    active = fields.Boolean(string='Aktiv', default=True)

    _sql_constraints = [
        ('work_entry_type_company_uniq',
         'unique(work_entry_type_id, company_id)',
         'En tidtyp kan bara mappas en gång per bolag.'),
        ('leave_type_company_uniq', 'unique(leave_type_id, company_id)',
         'En frånvarotyp kan bara mappas en gång per bolag.'),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        # @api.constrains triggar bara på fält som finns i vals. Utan denna
        # kontroll går en rad utan både tidtyp och frånvarotyp förbi.
        for vals in vals_list:
            if bool(vals.get('work_entry_type_id')) == bool(
                    vals.get('leave_type_id')):
                raise ValidationError(_(
                    'Ange antingen en tidtyp eller en frånvarotyp, inte '
                    'båda (och inte ingen).'))
        return super().create(vals_list)

    @api.constrains('work_entry_type_id', 'leave_type_id')
    def _check_one_source(self):
        for rec in self:
            if bool(rec.work_entry_type_id) == bool(rec.leave_type_id):
                raise ValidationError(_(
                    'Ange antingen en tidtyp eller en frånvarotyp, inte '
                    'båda (och inte ingen).'))

    @api.constrains('tidkod')
    def _check_tidkod(self):
        for rec in self:
            if rec.tidkod and not is_tidkod(rec.tidkod):
                raise ValidationError(_(
                    'Tidkoden %s finns inte i PAXml 2.2:s förteckning '
                    '(tidkodTYPE).', rec.tidkod))
