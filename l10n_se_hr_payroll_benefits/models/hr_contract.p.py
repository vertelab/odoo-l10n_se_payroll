import logging

from odoo import models, fields, api, _

_logger = logging.getLogger(__name__)


class HrContract(models.Model):
    # #if VERSION >= "19.0"
    # hr.contract is replaced by hr.version in 19.0.
    _inherit = 'hr.version'
    # #else
    _inherit = 'hr.contract'
    # #endif

    contract_benefit_ids = fields.One2many(
        comodel_name="hr.contract.benefit",
        inverse_name='contract_id',
        string="Förmåner")

    benefit_summary = fields.Text(
        string="Förmånssammanställning",
        compute='_compute_benefit_summary')

    @api.depends('contract_benefit_ids', 'contract_benefit_ids.value', 'contract_benefit_ids.date_start', 'contract_benefit_ids.date_end')
    def _compute_benefit_summary(self):
        for contract in self:
            if not contract.contract_benefit_ids:
                contract.benefit_summary = ''
                continue
            lines = []
            for b in contract.contract_benefit_ids:
                period = ''
                if b.date_start or b.date_end:
                    period = f" ({b.date_start or '∞'} – {b.date_end or '∞'})"
                lines.append(f"{b.name.name}: {b.value:,.0f} kr/mån{period}")
            contract.benefit_summary = '\n'.join(lines)

    def benefit_value(self, code, date_from=None, date_to=None):
        """Return total benefit value for given code and date range."""
        self.ensure_one()
        benefits = self.contract_benefit_ids.filtered(lambda b: 
            b.name.name == code or 
            (b.name.code_id and b.name.code_id.code == code)
        )
        if date_from and date_to:
            benefits = benefits.filtered(lambda b: (
                (not b.date_start or b.date_start <= date_to) and
                (not b.date_end or b.date_end >= date_from)
            ))
        return sum(benefits.mapped('value'))

    def benefit_sum(self, date_from=None, date_to=None):
        """Return total value of all benefits for date range."""
        self.ensure_one()
        total = 0.0
        for benefit in self.contract_benefit_ids:
            if date_from and date_to:
                if (benefit.date_start and benefit.date_start > date_to):
                    continue
                if (benefit.date_end and benefit.date_end < date_from):
                    continue
            total += benefit.value
        return total


class HrContractBenefit(models.Model):
    _name = 'hr.contract.benefit'
    _description = 'Kontraktsförmån'

    # #if VERSION >= "19.0"
    contract_id = fields.Many2one(
        comodel_name="hr.version",
        string="Kontrakt",
        required=True,
        ondelete='cascade')
    # #else
    contract_id = fields.Many2one(
        comodel_name="hr.contract",
        string="Kontrakt",
        required=True,
        ondelete='cascade')
    # #endif

    currency_id = fields.Many2one(
        'res.currency',
        related='contract_id.company_id.currency_id',
        string="Valuta")

    name = fields.Many2one(
        comodel_name='hr.benefit',
        string="Förmånstyp",
        required=True)

    desc = fields.Text(
        string="Beskrivning",
        related='name.desc',
        readonly=False)

    value = fields.Float(
        string="Värde/mån",
        required=True,
        help="Förmånsvärde per månad (beskattningsvärde)")

    # hr_contract_compben computes total_benefit_value from
    # benefit_ids.monthly_value. That module declares monthly_value on
    # hr.benefit, not on hr.contract.benefit — and this module owns
    # hr.contract.benefit. Without this alias the compute raises
    # KeyError: 'monthly_value' when both modules are installed.
    monthly_value = fields.Float(
        string="Value/month",
        related='value',
        readonly=False)

    date_start = fields.Date(
        string="Gäller fr.o.m.",
        help="Från vilket datum förmånen gäller. Tomt = från kontraktsstart.")

    date_end = fields.Date(
        string="Gäller t.o.m.",
        help="Sista dag förmånen gäller. Tomt = tillsvidare.")

    note = fields.Text(string="Notering")


class HrBenefit(models.Model):
    _inherit = 'hr.benefit'
    _description = 'Förmånstyp'

    # hr_contract_compben (odoo-hr) owns hr.benefit and declares name,
    # description, monthly_value and benefit_type. This module extends it
    # with the Swedish payroll fields. Declaring _name here made two
    # modules define the same model with different field names, and the
    # registry fell with:
    #   ValueError: Wrong @depends on '_compute_total_benefit_value'
    #   Dependency field 'monthly_value' not found in model hr.contract.benefit
    # and
    #   KeyError: 'Field desc referenced in related field definition
    #   hr.contract.benefit.desc does not exist.'
    #
    # 'desc' is kept for the l10n views and data (hr_benefit_carbru etc.);
    # it mirrors compben's 'description' — same type (Text), or Odoo raises
    # TypeError: Type of related field hr.benefit.desc is inconsistent with
    # hr.benefit.description.
    desc = fields.Text(
        string="Benämning",
        related='description',
        readonly=False,
        help="Läsbar beskrivning, t.ex. 'Bilförmån brutto'")

    # compben declares contract_id required=True on hr.benefit (a benefit
    # row on a contract). This module uses hr.benefit as a BENEFIT TYPE
    # (hr_benefit_carbru etc., no contract) — so contract_id must be
    # optional here or the l10n data fails with:
    #   null value in column "contract_id" of relation "hr_benefit"
    #   violates not-null constraint
    contract_id = fields.Many2one(
        'hr.contract',
        string="Contract",
        required=False,
        ondelete='cascade')

    # compben declares monthly_value required=True on hr.benefit. A benefit
    # TYPE has no amount of its own (the amount is on the contract line,
    # hr.contract.benefit.value), so it must be optional here or the l10n
    # data fails with:
    #   null value in column "monthly_value" of relation "hr_benefit"
    #   violates not-null constraint
    monthly_value = fields.Monetary(
        string="Value/month",
        required=False,
        default=0.0)

    code_id = fields.Many2one(
        comodel_name='hr.salary.rule',
        string="Kopplad löneregel",
        help="Löneregeln som beräknar förmånsvärdet på lönespecen")

    category = fields.Selection([
        ('vehicle', 'Bil / Motorfordon'),
        ('housing', 'Bostad'),
        ('meal', 'Måltider / Lunchkuponger'),
        ('travel', 'Resor / Traktamente'),
        ('other', 'Övrigt'),
    ], string="Kategori", default='other')

    note = fields.Text(string="Notering")

    active = fields.Boolean(string="Aktiv", default=True)
