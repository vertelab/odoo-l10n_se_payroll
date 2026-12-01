# Copyright (C) 2026 Vertel Sverige AB
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).
{
    'name': 'l10n_se: Payroll identification validation',
    'summary': 'Validate Swedish employee identification numbers as '
               'personnummer instead of VAT numbers.',
    'description': '''
Swedish identification validation for payroll
=============================================

OCA's ``hr_payroll_document`` validates ``hr.employee.identification_id``
with ``res.partner.simple_vat_check()``. For Sweden that resolves to
``stdnum.se.vat.is_valid()``, which expects a **VAT number**: twelve digits
ending in ``01``.

A Swedish *personnummer* is ten digits and does not end in ``01``, so every
real personnummer is rejected. Any module that creates an employee with an
identification number — including ``l10n_se_demo_company`` — fails with::

    ValidationError: The field identification ID is not valid

This module overrides ``_validate_payroll_identification`` so a Swedish
company validates the number with ``stdnum.se.personnummer`` instead, and
keeps the OCA behaviour for every other country.

The override is deliberately narrow: it only changes which validator runs.
The constraint, the field and the error message are unchanged.
''',
    'category': 'Human Resources/Payroll',
    'version': '18.0.1.0.0',
    'depends': ['hr_payroll_document'],
    'author': 'Vertel Sverige AB',
    'website': 'https://vertel.se/apps/odoo-l10n_se_payroll/l10n_se_hr_payroll_document',
    'license': 'AGPL-3',
    'installable': True,
    'auto_install': False,
    'application': False,
}
