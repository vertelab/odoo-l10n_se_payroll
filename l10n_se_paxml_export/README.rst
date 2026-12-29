========================
PAXml 2.2 export (SE)
========================

Exports the Swedish payroll basis to an external payroll system (or a
consolidating party) in the **PAXml 2.2** format:

* ``header`` — version ``2.2``, employer org number, name, ``nyexport`` with
  the period
* ``personal`` — one ``person`` per employee: name, address, phone/e-mail,
  ``personaltyp`` (ARB), ``anstform``, ``sysgrad``, ``anstdatum``/``avgdatum``,
  bank (clearing/account or IBAN/BIC), ``skattetabell``/``skattekolumn``,
  ``anstid`` and ``persnr`` (12 digits)
* ``lonetransaktioner`` — one ``lonetrans`` per payslip line whose salary rule
  is mapped to a PAXml ``lonkod``
* ``tidtransaktioner`` — time and leave for the period, mapped to ``tidkod``
* ``loneutbetalning`` — one ``lonebesked`` per employee and period
* ``saldon`` — accumulated balances at the export
* ``koder`` / ``resultatenheter`` / ``dimensioner`` — when configured

The file is validated against the PAXml 2.2 XSD (``static/xsd/paxml-2.2.xsd``,
source https://www.paxml.se/2.2/paxml.xsd, fetched 2026-12-22) before it is
stored. It is saved as an attachment with sha256 and can be downloaded again
byte-identical.

Mapping tables
==============

Two models, per company:

``l10n_se.paxml.salary.rule.map``
    Salary rule → ``lonkod``. Preloaded with standard rows for the Swedish
    salary rules (``gl`` → TID, ``enkel_otid`` → ÖT1, ``mertid`` → MER, ...).
    Sum and system rules (``bl``, ``nl``, ``total_skatt``, ``sa``, ``*_grp``)
    are deliberately **not** mapped — they are aggregates, not salary types,
    and ``lonkod`` is a closed enumeration in the XSD.

``l10n_se.paxml.work.entry.type.map``
    Work entry type / leave type → ``tidkod`` (``sjk`` → SJK, ``vab`` → VAB,
    ``f_led`` → FPE, ``tjl`` → TJL, attendance → NÄR, ...).

The standard rows are ``noupdate="1"``: they belong to the company after
installation and a customer's change to a row is never overwritten by an
upgrade. Both fields are ``fields.Selection`` built from the XSD
enumerations (``lonekodTYPE`` 121 values, ``tidkodTYPE`` 118 values), so a
code outside the schema cannot be selected.

Where to find it: *Payroll → Configuration → PAXml* (Lönkoder, Tidkoder).

Exporting
=========

* **From a payslip run** — the *Exportera PAXml* button on the payslip batch
  form (all employees in the run; the run's period is used).
* **From the employee list** — the *Exportera PAXml* action on selected
  employees.

The wizard shows the number of employees and the warnings before the file is
created: unmapped salary rules, unmapped work entry types, unmapped leave
types, employees without a personal identity number, and a missing employer
org number.

Each export is logged in ``l10n_se.paxml.export`` (company, payslip run,
period, filename, sha256, attachment, unmapped rules, employees without a
personal identity number, warnings).

Not changed
===========

AGI and KU are the reports to government agencies. PAXml is system-to-system
(payroll system → payroll program) and does not replace them. Nothing in
those modules is touched, and no existing field is changed.

Dependencies
============

* ``l10n_se_hr_payroll`` — Swedish payroll (payslip amounts, salary rules)
* ``hr_work_entry`` — time and leave entries

Optional: ``hr_attendance``, ``hr_holidays``, ``hr_expense``.
``lxml`` is used for the XSD validation if installed (it is part of the
Ubuntu/Debian ``python3-lxml`` package); if it is missing the validation is
skipped with a log warning and the export still works.

Credits
=======

* Vertel Sverige AB — https://vertel.se
* PAXml 2.2 — https://www.paxml.se (Crona Software AB)
