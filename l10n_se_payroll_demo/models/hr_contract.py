# Copyright (C) 2026 Vertel Sverige AB
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).
"""Keep ``contract.benefit_value()`` working when the other model won.

Two modules claim the contract-benefit ground:

* ``l10n_se_hr_payroll_benefits`` -- model ``hr.contract.benefit``, fields
  ``name``/``desc``/``value``, and the method ``hr.contract.benefit_value()``
* ``hr_contract_compben`` (odoo-hr) -- model ``hr.benefit``, fields
  ``name``/``description``/``monthly_value``, no such method

Both are auto_install and they cannot coexist: they define the same
concept with different field names. When compben wins, the salary rule
``forman_carbru`` still calls ``contract.benefit_value(...)`` and every
payslip computation raises::

    Wrong python condition defined for salary rule Bilförmån ...
    AttributeError: 'hr.contract' object has no attribute 'benefit_value'

This adds the method for the compben case only. When
l10n_se_hr_payroll_benefits is installed it owns the method and this
definition is not reached.
"""
import logging

from odoo import api, models

_logger = logging.getLogger(__name__)


class HrContract(models.Model):
    _inherit = 'hr.contract'

    @api.model
    def _payroll_demo_has_benefit_value(self):
        """True when the benefits module provides the real implementation."""
        return any(
            'benefit_value' in cls.__dict__
            for cls in type(self).__mro__
            if cls.__module__ != __name__
        )

    def benefit_value(self, code, date_from=None, date_to=None):
        """Total benefit value for a code and period.

        Mirrors the signature of l10n_se_hr_payroll_benefits. Reads
        whatever the contract's benefits actually look like.
        """
        self.ensure_one()
        if not hasattr(self, 'benefit_ids'):
            return 0.0
        total = 0.0
        for benefit in self.benefit_ids:
            name = getattr(benefit, 'name', '') or ''
            desc = getattr(benefit, 'description', '') or ''
            # compben puts the label in name; the l10n module used an xmlid
            # in name and the text in desc. Match on both.
            if code not in str(name) and code not in str(desc):
                continue
            value = (getattr(benefit, 'monthly_value', None)
                     or getattr(benefit, 'value', None) or 0.0)
            start = getattr(benefit, 'date_start', None)
            end = getattr(benefit, 'date_end', None)
            if date_from and date_to:
                if start and start > date_to:
                    continue
                if end and end < date_from:
                    continue
            total += value
        return total
