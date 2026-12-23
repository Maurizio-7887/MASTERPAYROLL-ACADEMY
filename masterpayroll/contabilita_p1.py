"""Prospetto incrementale P1, non registrazione definitiva del cedolino."""
from decimal import Decimal
from .genitorialita import riconcilia_cedolino

def prospetto_contabile(risultato):
    riconcilia_cedolino(risultato)
    zero = Decimal("0.00")
    righe = []
    def movimento(conto, dare=zero, avere=zero):
        if dare or avere:
            righe.append(dict(conto=conto, dare=dare, avere=avere))
    rid = risultato["riduzione"]
    integ = risultato["integrazione"]
    anticipo = risultato["anticipo_inps"]
    movimento("Dipendenti c/retribuzioni", dare=rid)
    movimento("Salari e stipendi", avere=rid)
    movimento("Integrazioni aziendali", dare=integ)
    movimento("Dipendenti c/retribuzioni", avere=integ)
    movimento("INPS c/anticipazioni", dare=anticipo)
    movimento("Dipendenti c/retribuzioni", avere=anticipo)
    dare = sum((r["dare"] for r in righe), zero)
    avere = sum((r["avere"] for r in righe), zero)
    if dare != avere:
        raise ValueError("Prospetto P1 non quadrato.")
    return dict(righe=righe, dare=dare, avere=avere,
                credito_inps=anticipo, pagamento_diretto=risultato["pagamento_diretto"],
                avviso="SIMULAZIONE DIDATTICA - NON INVIARE",
                natura="Variazioni rispetto al lordo ordinario; esclusi contributi e ritenute.")
