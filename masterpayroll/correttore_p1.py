from decimal import Decimal, InvalidOperation
from .genitorialita import pratiche_obbligatorie_periodo

def valuta_p1(slip, risposte):
    """Quattro indicatori da 25, calcolati sui dati effettivi del cedolino."""
    if slip.state != "done" or slip.credit_note or not slip.struct or slip.struct.code != "IT_ORD":
        raise ValueError("Seleziona un cedolino ordinario confermato.")
    if not slip.contract:
        raise ValueError("Contratto mancante.")
    pratiche = pratiche_obbligatorie_periodo(slip.employee, slip.contract, slip.date_from, slip.date_to)
    if not pratiche:
        raise ValueError("Nessuna pratica P1 nel cedolino.")
    esiti = []
    for campo, codice, segno in (("riduzione","P1_RID",-1),("integrazione","P1_DITTA",1),
                                 ("anticipo_inps","P1_INPS",1),("pagamento_diretto","P1_DIRETTO",1)):
        atteso = sum((p[campo] for p in pratiche), Decimal("0"))
        effettivo = Decimal(str(slip.get_salary_line_total(codice))) * segno
        try:
            risposta = Decimal(str(risposte.get(campo,"")).replace(",","."))
            corretto = risposta.is_finite() and risposta == atteso and abs(effettivo-atteso) <= Decimal("0.01")
        except (InvalidOperation, ValueError):
            corretto = False
        esiti.append(dict(campo=campo, atteso=str(atteso), effettivo=str(effettivo),
                          risposta=str(risposte.get(campo,""))[:40], punti=25 if corretto else 0))
    return dict(punti=sum(x["punti"] for x in esiti), esiti=esiti, cedolino_id=slip.id)
