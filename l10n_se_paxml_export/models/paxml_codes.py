# -*- coding: utf-8 -*-
"""PAXml 2.2-koder.

Enumerationsvärdena är utskrivna ordagrant från ``static/xsd/paxml-2.2.xsd``
(``lonekodTYPE`` 121 värden, ``tidkodTYPE`` 118 värden). Ändra aldrig här utan
att ändra XSD:n — ett värde som inte finns i enumerationen avvisas av
mottagaren.
"""

LONEKODS = [
    ("TID", "TID"), ("ARB", "ARB"), ("MER", "MER"), ("ÖT1", "ÖT1"), ("ÖT2", "ÖT2"), ("ÖT3", "ÖT3"),
    ("ÖT4", "ÖT4"), ("ÖT5", "ÖT5"), ("ÖK1", "ÖK1"), ("ÖK2", "ÖK2"), ("ÖK3", "ÖK3"), ("ÖK4", "ÖK4"),
    ("ÖK5", "ÖK5"), ("JR1", "JR1"), ("JR2", "JR2"), ("JR3", "JR3"), ("JR4", "JR4"), ("JR5", "JR5"),
    ("BE1", "BE1"), ("BE2", "BE2"), ("BE3", "BE3"), ("BE4", "BE4"), ("BE5", "BE5"), ("RE1", "RE1"),
    ("RE2", "RE2"), ("RE3", "RE3"), ("RE4", "RE4"), ("RE5", "RE5"), ("NV1", "NV1"), ("NV2", "NV2"),
    ("NV3", "NV3"), ("NV4", "NV4"), ("NV5", "NV5"), ("NV6", "NV6"), ("NV7", "NV7"), ("NV8", "NV8"),
    ("NV9", "NV9"), ("OB1", "OB1"), ("OB2", "OB2"), ("OB3", "OB3"), ("OB4", "OB4"), ("OB5", "OB5"),
    ("OS1", "OS1"), ("OS2", "OS2"), ("OS3", "OS3"), ("OS4", "OS4"), ("OS5", "OS5"), ("HLG", "HLG"),
    ("SKI", "SKI"), ("LT1", "LT1"), ("LT2", "LT2"), ("LT3", "LT3"), ("LT4", "LT4"), ("LT5", "LT5"),
    ("LT6", "LT6"), ("LT7", "LT7"), ("LT8", "LT8"), ("LT9", "LT9"), ("MÅNLÖN", "MÅNLÖN"),
    ("TIMLÖN", "TIMLÖN"), ("BONUS", "BONUS"), ("PROVISION", "PROVISION"), ("FÖRSKOTT", "FÖRSKOTT"),
    ("UTLÄGG", "UTLÄGG"), ("RESERS", "RESERS"), ("INR_FRI", "INR_FRI"), ("INR_RED", "INR_RED"),
    ("INR_SKT", "INR_SKT"), ("INRHEL_FRI", "INRHEL_FRI"), ("INRHEL_RED", "INRHEL_RED"),
    ("INRHEL_SKT", "INRHEL_SKT"), ("INRHLV_FRI", "INRHLV_FRI"), ("INRHLV_RED", "INRHLV_RED"),
    ("INRHLV_SKT", "INRHLV_SKT"), ("INRDAG_SKT", "INRDAG_SKT"), ("INRNAT_FRI", "INRNAT_FRI"),
    ("INRNAT_SKT", "INRNAT_SKT"), ("UTR_FRI", "UTR_FRI"), ("UTR_RED", "UTR_RED"),
    ("UTR_SKT", "UTR_SKT"), ("UTRHEL_FRI", "UTRHEL_FRI"), ("UTRHEL_RED", "UTRHEL_RED"),
    ("UTRHEL_SKT", "UTRHEL_SKT"), ("UTRHLV_FRI", "UTRHLV_FRI"), ("UTRHLV_RED", "UTRHLV_RED"),
    ("UTRHLV_SKT", "UTRHLV_SKT"), ("UTRDAG_SKT", "UTRDAG_SKT"), ("UTRNAT_FRI", "UTRNAT_FRI"),
    ("UTRNAT_SKT", "UTRNAT_SKT"), ("MIL_FRI", "MIL_FRI"), ("MIL_SKT", "MIL_SKT"),
    ("MILPRI_FRI", "MILPRI_FRI"), ("MILPRI_SKT", "MILPRI_SKT"), ("MILFTG_FRI", "MILFTG_FRI"),
    ("MILFTG_SKT", "MILFTG_SKT"), ("MILDIS_FRI", "MILDIS_FRI"), ("MILDIS_SKT", "MILDIS_SKT"),
    ("MILEL_FRI", "MILEL_FRI"), ("MILEL_SKT", "MILEL_SKT"), ("MATFRM", "MATFRM"),
    ("MATFRM_FRU", "MATFRM_FRU"), ("MATFRM_LCH", "MATFRM_LCH"), ("MATFRM_MID", "MATFRM_MID"),
    ("UTRFRM", "UTRFRM"), ("UTRFRM_FRU", "UTRFRM_FRU"), ("UTRFRM_LCH", "UTRFRM_LCH"),
    ("UTRFRM_MID", "UTRFRM_MID"), ("MATRED", "MATRED"), ("MATRED_FRU", "MATRED_FRU"),
    ("MATRED_LCH", "MATRED_LCH"), ("MATRED_MID", "MATRED_MID"), ("UTRRED", "UTRRED"),
    ("UTRRED_FRU", "UTRRED_FRU"), ("UTRRED_LCH", "UTRRED_LCH"), ("UTRRED_MID", "UTRRED_MID"),
    ("REPEXT", "REPEXT"), ("REPEXT_FRI", "REPEXT_FRI"), ("REPEXT_SKT", "REPEXT_SKT"),
    ("REPINT", "REPINT"), ("REPINT_FRI", "REPINT_FRI"), ("REPINT_SKT", "REPINT_SKT"),
]


TIDKODS = [
    ("SJK", "SJK"), ("SJK_KAR", "SJK_KAR"), ("SJK_LÖN", "SJK_LÖN"), ("SJK_ERS", "SJK_ERS"),
    ("SJK_PEN", "SJK_PEN"), ("ASK", "ASK"), ("HAV", "HAV"), ("FPE", "FPE"), ("VAB", "VAB"),
    ("SMB", "SMB"), ("UTB", "UTB"), ("MIL", "MIL"), ("SVE", "SVE"), ("NÄR", "NÄR"), ("TJL", "TJL"),
    ("SEM", "SEM"), ("SEM_BET", "SEM_BET"), ("SEM_SPA", "SEM_SPA"), ("SEM_OBE", "SEM_OBE"),
    ("SEM_FÖR", "SEM_FÖR"), ("KOM", "KOM"), ("PEM", "PEM"), ("PER", "PER"), ("FAC", "FAC"),
    ("ATK", "ATK"), ("KON", "KON"), ("PAP", "PAP"), ("ATF", "ATF"), ("FR1", "FR1"), ("FR2", "FR2"),
    ("FR3", "FR3"), ("FR4", "FR4"), ("FR5", "FR5"), ("FR6", "FR6"), ("FR7", "FR7"), ("FR8", "FR8"),
    ("FR9", "FR9"), ("SCH", "SCH"), ("FLX", "FLX"), ("FRX", "FRX"), ("NVX", "NVX"), ("TS1", "TS1"),
    ("TS2", "TS2"), ("TS3", "TS3"), ("TS4", "TS4"), ("TS5", "TS5"), ("TS6", "TS6"), ("TS7", "TS7"),
    ("TS8", "TS8"), ("TS9", "TS9"), ("TID", "TID"), ("ARB", "ARB"), ("MER", "MER"), ("ÖT1", "ÖT1"),
    ("ÖT2", "ÖT2"), ("ÖT3", "ÖT3"), ("ÖT4", "ÖT4"), ("ÖT5", "ÖT5"), ("ÖK1", "ÖK1"), ("ÖK2", "ÖK2"),
    ("ÖK3", "ÖK3"), ("ÖK4", "ÖK4"), ("ÖK5", "ÖK5"), ("OB1", "OB1"), ("OB2", "OB2"), ("OB3", "OB3"),
    ("OB4", "OB4"), ("OB5", "OB5"), ("OS1", "OS1"), ("OS2", "OS2"), ("OS3", "OS3"), ("OS4", "OS4"),
    ("OS5", "OS5"), ("JR1", "JR1"), ("JR2", "JR2"), ("JR3", "JR3"), ("JR4", "JR4"), ("JR5", "JR5"),
    ("JS1", "JS1"), ("JS2", "JS2"), ("JS3", "JS3"), ("JS4", "JS4"), ("JS5", "JS5"), ("BE1", "BE1"),
    ("BE2", "BE2"), ("BE3", "BE3"), ("BE4", "BE4"), ("BE5", "BE5"), ("BS1", "BS1"), ("BS2", "BS2"),
    ("BS3", "BS3"), ("BS4", "BS4"), ("BS5", "BS5"), ("RE1", "RE1"), ("RE2", "RE2"), ("RE3", "RE3"),
    ("RE4", "RE4"), ("RE5", "RE5"), ("HLG", "HLG"), ("SKI", "SKI"), ("LT1", "LT1"), ("LT2", "LT2"),
    ("LT3", "LT3"), ("LT4", "LT4"), ("LT5", "LT5"), ("LT6", "LT6"), ("LT7", "LT7"), ("LT8", "LT8"),
    ("LT9", "LT9"), ("NV1", "NV1"), ("NV2", "NV2"), ("NV3", "NV3"), ("NV4", "NV4"), ("NV5", "NV5"),
    ("NV6", "NV6"), ("NV7", "NV7"), ("NV8", "NV8"), ("NV9", "NV9"),
]


LONEKODS_SET = frozenset(code for code, _label in LONEKODS)
TIDKODS_SET = frozenset(code for code, _label in TIDKODS)


def is_lonekod(code):
    """Sant om koden finns i PAXml 2.2:s lonekodTYPE."""
    return bool(code) and code in LONEKODS_SET


def is_tidkod(code):
    """Sant om koden finns i PAXml 2.2:s tidkodTYPE."""
    return bool(code) and code in TIDKODS_SET
