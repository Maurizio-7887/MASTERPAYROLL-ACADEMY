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


def pratiche_obbligatorie_periodo(employee, contract, d1, d2):
    """Legge solo fascicoli approvati dello stesso ambiente e dipendente."""
    from .models import Leave, PraticaGenitorialita
    from datetime import timedelta
    if contract.workspace_id != employee.workspace_id or contract.employee_id != employee.id:
        raise ValueError("Contratto estraneo al dipendente.")
    if d2 < d1:
        raise ValueError("Periodo non valido.")
    eventi = Leave.query.filter_by(workspace_id=employee.workspace_id,
                                   employee_id=employee.id, state="validate").filter(
        Leave.date_from <= d2, Leave.date_to >= d1).all()
    risultati = []
    occupati = set()
    for lv in eventi:
        codice = lv.holiday_status.code
        if codice not in ("MAT_OBB", "PAT_OBB"):
            continue
        if lv.request_unit_hours:
            raise ValueError("P1 richiede assenze a giornata intera.")
        a = max(lv.date_from, d1, contract.date_start)
        b = min(lv.date_to, d2, contract.date_end or d2)
        while a <= b:
            mese = a.replace(day=1)
            ultimo = mese.replace(day=monthrange(mese.year,mese.month)[1])
            fine = min(b,ultimo)
            if a != max(lv.date_from,mese) or fine != min(lv.date_to,ultimo):
                raise ValueError("Fascicolo P1 incompatibile con periodo parziale.")
            p = PraticaGenitorialita.query.filter_by(workspace_id=employee.workspace_id,
                                                    leave_id=lv.id,mese=mese).first()
            atteso = "maternita_obbligatoria" if codice=="MAT_OBB" else "paternita_obbligatoria"
            if p is None or p.evento != atteso:
                raise ValueError("Compilare il fascicolo P1 mensile coerente con l'assenza.")
            for i in range((fine-a).days+1):
                giorno = a+timedelta(days=i)
                if giorno in occupati or any(x.id != lv.id and x.date_from <= giorno <= x.date_to for x in eventi):
                    raise ValueError("Assenze sovrapposte: verificare il fascicolo P1.")
                occupati.add(giorno)
            r = calcola_obbligatorio(evento=p.evento, inizio=lv.date_from, fine=lv.date_to,
                mese=mese, mensile=contract.retribuzione_mensile, rmg=p.rmg,
                giorni_indennizzabili=p.giorni_indennizzabili, aliquota=p.aliquota,
                integrazione_pct=p.integrazione_pct, anticipato=p.anticipato,
                fonte_parametri=p.fonte_parametri)
            risultati.append(dict(r, leave_id=lv.id, mese=mese.isoformat()))
            a = fine+timedelta(days=1)
    return risultati
