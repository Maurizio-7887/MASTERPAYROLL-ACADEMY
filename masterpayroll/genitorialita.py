"""P1: calcolo didattico, non accertamento del diritto previdenziale."""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from calendar import monthrange
from datetime import date

def _dec(v):
    try:
        d = Decimal(str(v))
    except (InvalidOperation, ValueError):
        raise ValueError("Valore numerico non valido.")
    if not d.is_finite() or d < 0:
        raise ValueError("Valore numerico negativo o non finito.")
    return d

def _euro(v):
    return v.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

def calcola_obbligatorio(*, evento, inizio, fine, mese, mensile, rmg,
                         giorni_indennizzabili, aliquota, integrazione_pct,
                         anticipato, fonte_parametri):
    """Pratica approvata: giorni e aliquote forniti dal fascicolo docente.
    Nessun valore normativo implicito. Riduzione mensilizzati su calendario.
    """
    if evento not in ("maternita_obbligatoria", "paternita_obbligatoria"):
        raise ValueError("Evento obbligatorio non riconosciuto.")
    if not all(type(x) is date for x in (inizio, fine, mese)) or mese.day != 1 or fine < inizio:
        raise ValueError("Date della pratica non valide.")
    ultimo = mese.replace(day=monthrange(mese.year, mese.month)[1])
    a, b = max(inizio,mese), min(fine,ultimo)
    n = (b-a).days+1
    if n <= 0 or type(giorni_indennizzabili) is not int or not 1 <= giorni_indennizzabili <= n:
        raise ValueError("Giorni indennizzabili incompatibili con il mese.")
    mensile, rmg, aliquota, integrazione_pct = map(_dec,(mensile,rmg,aliquota,integrazione_pct))
    if mensile <= 0 or rmg <= 0 or not 0 < aliquota <= 100 or integrazione_pct > 100:
        raise ValueError("Retribuzione o percentuali non valide.")
    if type(anticipato) is not bool or not isinstance(fonte_parametri,str) or not fonte_parametri.strip():
        raise ValueError("Indicare modalità di pagamento e fonte dei parametri.")
    riduzione = _euro(mensile*n/ultimo.day)
    indennita = _euro(rmg*giorni_indennizzabili*aliquota/100)
    integrazione = _euro(max(Decimal(0),riduzione*integrazione_pct/100-indennita))
    zero = Decimal("0.00")
    return dict(evento=evento, giorni_calendario=n, giorni_indennizzabili=giorni_indennizzabili,
                riduzione=riduzione, indennita=indennita, integrazione=integrazione,
                anticipo_inps=indennita if anticipato else zero,
                pagamento_diretto=zero if anticipato else indennita,
                credito_inps=indennita if anticipato else zero,
                fonte_parametri=fonte_parametri,
                avviso="SIMULAZIONE DIDATTICA - NON INVIARE")


def voci_cedolino(risultato):
    """Adattatore P1: il pagamento diretto non aumenta il netto aziendale.
    Importi positivi in ingresso; la riduzione è esposta con segno negativo.
    Il credito INPS è informativo e non è una seconda competenza.
    """
    r = risultato
    return [
        dict(codice="P1_RID", descrizione="Riduzione retribuzione ordinaria",
             importo=-r["riduzione"], competenza=True),
        dict(codice="P1_DITTA", descrizione="Integrazione aziendale",
             importo=r["integrazione"], competenza=True),
        dict(codice="P1_INPS", descrizione="Indennità INPS anticipata",
             importo=r["anticipo_inps"], competenza=True),
        dict(codice="P1_DIRETTO", descrizione="Indennità INPS diretta",
             importo=r["pagamento_diretto"], competenza=False),
        dict(codice="P1_RECUPERO", descrizione="Credito per anticipo INPS",
             importo=r["credito_inps"], competenza=False),
    ]


def riconcilia_cedolino(risultato):
    """Controllo pre-fiscale; non sostituisce il calcolo contributivo e IRPEF."""
    voci = voci_cedolino(risultato)
    variazione = sum((v["importo"] for v in voci if v["competenza"]), Decimal("0"))
    r = risultato
    if r["anticipo_inps"] + r["pagamento_diretto"] != r["indennita"]:
        raise ValueError("Indennità non riconciliata.")
    if r["credito_inps"] != r["anticipo_inps"]:
        raise ValueError("Credito INPS non riconciliato.")
    return dict(variazione_lordo_aziendale=_euro(variazione),
                variazione_lordo_complessivo=_euro(variazione+r["pagamento_diretto"]),
                credito_inps=r["credito_inps"], voci=voci)
