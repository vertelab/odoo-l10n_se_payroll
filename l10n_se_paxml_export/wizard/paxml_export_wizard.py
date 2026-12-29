# -*- coding: utf-8 -*-
#
#    Copyright (C) 2026- Vertel Sverige AB (<https://vertel.se>).
#
#    This program is free software: you can redistribute it and/or modify
#    it under the terms of the GNU Affero General Public License as published
#    by the Free Software Foundation, either version 3 of the License, or
#    (at your option) any later version.
#
"""Wizard: Exportera PAXml.

Två vägar in:
- från en lönekörning (``hr.payslip.run``) — alla anställda i körningen
- från anställda-listan — valda anställda

Wizarden visar antal anställda och varningar (ej mappade lönearter, saknade
personnummer) *innan* filen skapas, och skapar sedan exportloggposten med
bilagan.
"""
from odoo import _, api, fields, models
from odoo.exceptions import UserError


class L10nSePaxmlExportWizard(models.TransientModel):
    _name = 'l10n_se.paxml.export.wizard'
    _description = 'PAXml export wizard'

    company_id = fields.Many2one(
        'res.company', string='Bolag', required=True,
        default=lambda self: self.env.company)
    payslip_run_id = fields.Many2one(
        'hr.payslip.run', string='Lönekörning',
        domain="[('company_id', '=', company_id)]")
    employee_ids = fields.Many2many(
        'hr.employee', string='Anställda',
        help='Lämna tomt för alla anställda i bolaget.')
    date_from = fields.Date(
        string='Period från',
        default=lambda self: self._default_date_from())
    date_to = fields.Date(
        string='Period till',
        default=lambda self: self._default_date_to())
    employee_count = fields.Integer(
        string='Anställda i urvalet', compute='_compute_warnings')
    warning_text = fields.Text(
        string='Varningar', compute='_compute_warnings')
    has_warnings = fields.Boolean(compute='_compute_warnings')

    @api.model
    def _default_date_from(self):
        return self.env.context.get('default_date_from')

    @api.model
    def _default_date_to(self):
        return self.env.context.get('default_date_to')

    @api.onchange('payslip_run_id')
    def _onchange_payslip_run(self):
        if self.payslip_run_id:
            self.date_from = self.payslip_run_id.date_start
            self.date_to = self.payslip_run_id.date_end

    def _paxml_preview_export(self):
        """En osparad exportpost som används för att räkna fram varningarna."""
        self.ensure_one()
        return self.env['l10n_se.paxml.export'].new({
            'company_id': self.company_id.id,
            'payslip_run_id': self.payslip_run_id.id if self.payslip_run_id else False,
            'employee_ids': [(6, 0, self.employee_ids.ids)],
            'date_from': self.date_from,
            'date_to': self.date_to,
        })

    @api.depends('payslip_run_id', 'employee_ids', 'date_from', 'date_to',
                 'company_id')
    def _compute_warnings(self):
        for wizard in self:
            export = wizard._paxml_preview_export()
            payload, warnings = export._paxml_payload()
            wizard.employee_count = len(payload['personal'])
            lines = []
            if warnings['unmapped']:
                lines.append(_('Lönearter utan mappning: %s')
                             % ', '.join(sorted(warnings['unmapped'])))
            if warnings['unmapped_work']:
                lines.append(_('Tidtyper utan mappning: %s')
                             % ', '.join(sorted(warnings['unmapped_work'])))
            if warnings['unmapped_leave']:
                lines.append(_('Frånvarotyper utan mappning: %s')
                             % ', '.join(sorted(warnings['unmapped_leave'])))
            if warnings['missing_persnr']:
                lines.append(_('Anställda utan personnummer (12 siffror): %s')
                             % ', '.join(warnings['missing_persnr'].mapped('name')))
            if not export._paxml_orgnr():
                lines.append(_('Bolagets organisationsnummer saknas '
                               '(Inställningar → företag → organisationsnummer).'))
            wizard.warning_text = '\n'.join(lines)
            wizard.has_warnings = bool(lines)

    def _paxml_missing_data(self, payload):
        """Kritiska fel — de som gör att filen inte kan byggas."""
        problems = []
        if not payload['personal']:
            problems.append(_('Inga anställda i urvalet.'))
        for person in payload['personal']:
            if not person.get('persnr'):
                problems.append(_(
                    'Anställd %s saknar personnummer i 12-siffersformat.')
                    % (person.get('fornamn') or person.get('efternamn')
                       or person.get('anstid')))
        return problems

    def action_export(self):
        """Skapa exportloggposten och filen."""
        self.ensure_one()
        if not self.company_id:
            raise UserError(_('Välj bolag.'))
        export = self.env['l10n_se.paxml.export'].create({
            'name': self.payslip_run_id.name if self.payslip_run_id
            else _('PAXml export'),
            'company_id': self.company_id.id,
            'payslip_run_id': self.payslip_run_id.id or False,
            'employee_ids': [(6, 0, self.employee_ids.ids)],
            'date_from': self.date_from,
            'date_to': self.date_to,
        })
        if export.payslip_run_id:
            export.write({
                'date_from': export.payslip_run_id.date_start,
                'date_to': export.payslip_run_id.date_end,
            })
        payload, _warnings = export._paxml_payload()
        problems = self._paxml_missing_data(payload)
        if problems:
            export.unlink()
            raise UserError('\n'.join(problems))
        export.action_generate()
        return {
            'type': 'ir.actions.act_window',
            'name': _('PAXml-export'),
            'res_model': 'l10n_se.paxml.export',
            'res_id': export.id,
            'view_mode': 'form',
            'target': 'current',
        }
