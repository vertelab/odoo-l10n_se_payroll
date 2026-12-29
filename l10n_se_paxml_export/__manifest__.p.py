# -*- coding: utf-8 -*-
##############################################################################
#
#    Odoo SA, Open Source Management Solution, third party addon
#    Copyright (C) 2026- Vertel Sverige AB (<https://vertel.se>).
#
#    This program is free software: you can redistribute it and/or modify
#    it under the terms of the GNU Affero General Public License as
#    published by the Free Software Foundation, either version 3 of the
#    License, or (at your option) any later version.
#
#    This program is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU Affero General Public License for more details.
#
#    You should have received a copy of the GNU Affero General Public License
#    along with this program. If not, see <http://www.gnu.org/licenses/>.
#
##############################################################################

{
    'name': 'l10n_se_paxml_export: PAXml 2.2 export',
    'version': '1.0',
    'summary': 'Export payroll data (salary lines, time, leave, employees, '
               'payslips) to the Swedish PAXml 2.2 format.',
    'category': 'Payroll Localization',
    'author': 'Vertel Sverige AB',
    'website': 'https://vertel.se/apps/odoo-l10n_se_payroll/l10n_se_paxml_export',
    'license': 'AGPL-3',
    'maintainer': 'Vertel Sverige AB',
    'repository': 'https://github.com/vertelab/odoo-l10n_se_payroll',
    'description': '''
PAXml 2.2 export
================

    Exports the payroll basis to an external payroll system (or a consolidating
    party) in the Swedish PAXml 2.2 format: employer header, employees,
    salary transactions, time/leave transactions and payslips, validated
    against the PAXml 2.2 XSD (static/xsd/paxml-2.2.xsd).

    * Mapping tables per company: salary rule -> PAXml lonkod, work entry /
      leave type -> PAXml tidkod. Preloaded standard rows, editable.
    * Export wizard from a payslip run (all employees) or from the employee
      list (selected), with warnings for unmapped salary rules and missing
      personal identity numbers before the file is created.
    * The file is validated against the XSD and stored as an attachment with
      sha256; a download button returns the same bytes.

    AGI and KU reports are unchanged — PAXml is system-to-system, not a
    declaration to a government agency.

    Dependencies: l10n_se_hr_payroll (Swedish payroll), hr_work_entry.
    ''',
    'depends': [
        'l10n_se_hr_payroll',
        'hr_work_entry',
    ],
    'auto_install': False,
    'data': [
        # #if VERSION >= "20.0"
        'security/ir.access.csv',
        # #else
        'security/ir.model.access.csv',
        # #endif
        'data/l10n_se_paxml_mapping_data.xml',
        'views/l10n_se_paxml_mapping_views.xml',
        # wizardens vy före exportvyerna: lönekörningens knapp refererar
        # wizardens action, som måste finnas inläst först.
        'wizard/l10n_se_paxml_export_wizard_views.xml',
        'views/l10n_se_paxml_export_views.xml',
    ],
    'installable': True,
    'application': False,
}
