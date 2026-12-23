"""Imposte sostitutive 2026 (L. 199/2025, art. 1): 5% sugli aumenti dei rinnovi CCNL e 15% su notturno, festivo e turni.

Regole usate (Circolari Agenzia delle Entrate 2/E e 3/E del 2026):
* 5%: reddito di lavoro dipendente 2025 fino a 33.000 €; vale per l'aumento del minimo dovuto a rinnovi firmati nel
  2024-2026 (mensilità e tredicesima), non per scatti, straordinari e TFR;
* 15%: reddito 2025 fino a 40.000 €; lo straordinario festivo o notturno è agevolato per intero, entro 1.500 € l'anno;
* la base è al netto dei contributi del dipendente; le somme escono dal reddito IRPEF, dalle detrazioni e dal cuneo,
  ma contano per la capienza del trattamento integrativo;
* si applicano da sole se i requisiti sono documentati, salvo rinuncia scritta del lavoratore.
Senza requisiti registrati il programma applica la tassazione ordinaria: non inventa un reddito che non conosce.
"""
from .models import RequisitoSostitutiva

ANNO = 2026
LIMITE_5, LIMITE_15, TETTO_15 = 33000.0, 40000.0, 1500.0


def requisito(ws_id, employee_id, anno=ANNO):
    return RequisitoSostitutiva.query.filter_by(workspace_id=ws_id, employee_id=employee_id, anno=anno).first()


def esito(r):
    """[(imposta, spetta, motivo)] in parole semplici."""
    if r is None:
        t = "Requisiti non registrati: tassazione ordinaria."
        return [("5%", False, t), ("15%", False, t)]
    def eur(x):
        return f"{x:,.0f}".replace(",", ".")
    out = []
    if r.rinuncia_5:
        out.append(("5%", False, "Rinuncia scritta del lavoratore: tassazione ordinaria."))
    elif r.reddito_precedente > LIMITE_5:
        out.append(("5%", False, f"Il reddito 2025 supera {eur(LIMITE_5)} €."))
    elif r.incremento <= 0:
        out.append(("5%", False, "Nessun aumento da rinnovo contrattuale indicato."))
    else:
        out.append(("5%", True, "Si applica all'aumento del rinnovo, al netto dei contributi."))
    if r.rinuncia_15:
        out.append(("15%", False, "Rinuncia scritta del lavoratore: tassazione ordinaria."))
    elif r.reddito_precedente > LIMITE_15:
        out.append(("15%", False, f"Il reddito 2025 supera {eur(LIMITE_15)} €."))
    else:
        out.append(("15%", True, f"Si applica allo straordinario festivo e notturno, entro {eur(TETTO_15)} € l'anno."))
    return out


def valori_regole(slip, contract, usato_15):
    """Valori ``payroll.sost_*`` per le regole: tutti zero se l'imposta sostitutiva non spetta."""
    nulla = dict(sost_quota=0.0, sost_aumento=0.0, sost_residuo_15=0.0)
    if slip.date_to.year != ANNO:
        return nulla
    r = requisito(slip.workspace_id, slip.employee_id)
    if r is None:
        return nulla
    cinque, quindici = (spetta for _, spetta, _ in esito(r))
    aumento = min(r.incremento, contract.wage or 0.0) if cinque else 0.0
    return dict(sost_quota=aumento / contract.wage if aumento else 0.0,
                sost_aumento=aumento * (contract.part_time or 100.0) / 100,
                sost_residuo_15=max(0.0, TETTO_15 - r.gia_agevolato_15 - usato_15) if quindici else 0.0)
