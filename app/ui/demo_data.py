"""Demo seed data for the FP&A UI.

This is *demo* state only — it lets the screens render and be driven without a
database or the real report attachments. It will be replaced by ingested data
(docs/reference/) and persistence once those exist.
"""

from app.semantic.models import ContCanonic, ContSursa

PLAN_CANONIC_DEMO: list[ContCanonic] = [
    ContCanonic(cod="611", denumire="Venituri din vânzări", categorie="VENITURI"),
    ContCanonic(cod="612", denumire="Alte venituri operaționale", categorie="VENITURI"),
    ContCanonic(cod="711", denumire="Costul vânzărilor", categorie="CHELTUIELI"),
    ContCanonic(cod="713", denumire="Cheltuieli administrative", categorie="CHELTUIELI"),
    ContCanonic(cod="714", denumire="Cheltuieli de distribuire", categorie="CHELTUIELI"),
    ContCanonic(cod="531", denumire="Datorii salariale", categorie="DATORII"),
    ContCanonic(cod="241", denumire="Numerar în casierie și conturi", categorie="ACTIVE"),
]

# Source accounts as a foreign report might label them (EN/RO mix on purpose).
SURSE_DEMO: list[ContSursa] = [
    ContSursa(cod_extern="4000", denumire="Sales revenue", raport="P&L"),
    ContSursa(cod_extern="4100", denumire="Other operating income", raport="P&L"),
    ContSursa(cod_extern="5000", denumire="Cost of goods sold", raport="P&L"),
    ContSursa(cod_extern="6100", denumire="Cheltuieli generale administrative", raport="P&L"),
    ContSursa(cod_extern="6000", denumire="Payroll liabilities", raport="BS"),
    ContSursa(cod_extern="9999", denumire="Mango import licensing fees", raport="P&L"),
]

SURSE_DEMO_TEXT: str = "\n".join(f"{s.cod_extern} | {s.denumire} | {s.raport}" for s in SURSE_DEMO)

# metric | base | procent_calculat | procent_manual(optional)
ASSUMPTIONS_DEMO_TEXT: str = "\n".join(
    [
        "venituri | 100000 | 8 | 10",
        "cheltuieli | 60000 | 5 |",
        "salarii | 25000 | 4 | 0",
    ]
)
