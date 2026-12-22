"""Calcolatore formativo: pratiche documentate, non riconoscimento automatico del diritto.

Assunzioni: dipendenti mensilizzati, assenze intere continuative, INAIL paga
direttamente; INPS parentale anticipato dal datore. Base giornaliera comunicata
nel fascicolo (non inventata dal cedolino). Il docente configura le integrazioni.
"""
from calendar import monthrange
from datetime import timedelta
from math import isfinite

from .models import Leave, LeaveType, PraticaIndennita


def aliquote_apprendista(contratto, periodo, parametri):
    """Caso professionalizzante ordinario; addetti all'assunzione e costi extra parametrizzati."""
    if contratto.contract_type != "apprendistato":
        return None
    mesi = (periodo.year - contratto.date_start.year) * 12 + periodo.month - contratto.date_start.month
    mesi -= periodo.day < contratto.date_start.day
    addetti = parametri.get("APP_ADDETTI", 8)
    base = 10.0 if addetti > 9 or mesi >= 24 else 1.5 if mesi < 12 else 3.0
    return (parametri.get("APP_DIP", 5.84) + parametri.get("APP_DIP_EXTRA", 0.0),
            base + 1.61 + parametri.get("APP_DITTA_EXTRA", 0.0))


def pratiche_periodo(employee, contract, d1, d2):
    """Calcola la quota non dovuta, quella datoriale e le indennità per pratica/mese.

    La riduzione usa i giorni di calendario del mese (convenzione didattica per
    mensilizzati); i giorni INPS indennizzabili provengono dalla pratica approvata.
    """
    from .payroll import UserError
    out = dict(inf_rid=0., inf_ditta=0., inf_inail=0., cong_rid=0., cong_ditta=0., cong_inps=0.)
    eventi = (Leave.query.join(LeaveType, Leave.holiday_status_id == LeaveType.id)
              .filter(Leave.workspace_id == employee.workspace_id, Leave.employee_id == employee.id,
                      Leave.state == "validate", Leave.date_from <= d2, Leave.date_to >= d1,
                      LeaveType.code.in_(("INF", "CONG"))).order_by(Leave.date_from).all())
    giorni_gia_calcolati = set()
    altre = (Leave.query.join(LeaveType, Leave.holiday_status_id == LeaveType.id)
             .filter(Leave.workspace_id == employee.workspace_id, Leave.employee_id == employee.id,
                     Leave.state == "validate", Leave.date_from <= d2, Leave.date_to >= d1,
                     ~LeaveType.code.in_(("INF", "CONG"))).all())
    for lv in eventi:
        if lv.request_unit_hours:
            raise UserError("Pratica infortunio/congedo a ore: laboratorio limitato alle assenze di giornata intera.")
        a, b = max(lv.date_from, d1, contract.date_start), min(lv.date_to, d2, contract.date_end or d2)
        while a <= b:
            mese = a.replace(day=1)
            fine = min(b, a.replace(day=monthrange(a.year, a.month)[1]))
            pratica = PraticaIndennita.query.filter_by(workspace_id=employee.workspace_id, leave_id=lv.id, mese=mese).first()
            if not pratica:
                raise UserError(f"Compila la pratica indennità dell'assenza {lv.id} per {mese:%m/%Y} in Assenze.")
            # La pratica vale per l'intersezione esatta dell'assenza e mese: evita applicare un importo
            # di mese intero a un cedolino parziale.
            if a != max(lv.date_from, mese) or fine != min(lv.date_to, a.replace(day=monthrange(a.year, a.month)[1])):
                raise UserError("La pratica copre un periodo diverso dal cedolino: suddividi il periodo con il docente.")
            n = (fine-a).days+1
            base = contract.retribuzione_mensile / monthrange(a.year, a.month)[1]
            if pratica.rmg <= 0 or not isfinite(pratica.rmg):
                raise UserError("Retribuzione media giornaliera della pratica non valida.")
            for i in range(n):
                giorno = a + timedelta(days=i)
                if giorno in giorni_gia_calcolati or any(x.date_from <= giorno <= x.date_to for x in altre):
                    raise UserError("Due pratiche di indennità sovrapposte: separa gli eventi.")
                giorni_gia_calcolati.add(giorno)
            if lv.holiday_status.code == "INF":
                if not 60 <= pratica.carenza_pct <= 100 or not 0 <= pratica.integrazione_pct <= 100:
                    raise UserError("Percentuali infortunio non valide.")
                out["inf_rid"] += n * base
                for i in range(n):
                    indice = (a + timedelta(days=i) - lv.date_from).days
                    if indice == 0:
                        out["inf_ditta"] += base
                    elif indice <= 3:
                        out["inf_ditta"] += base * pratica.carenza_pct/100
                    else:
                        ind = pratica.rmg * (0.60 if indice <= 90 else 0.75)
                        out["inf_inail"] += ind
                        out["inf_ditta"] += max(0., base*pratica.integrazione_pct/100 - ind)
            else:
                if pratica.aliquota not in (0., 30., 80.) or not 0 <= pratica.giorni_indennizzabili <= n or not 0 <= pratica.integrazione_pct <= 100:
                    raise UserError("Aliquota o giorni parentale non validi: verifica il fascicolo.")
                if pratica.aliquota > 0 and pratica.giorni_indennizzabili == 0:
                    raise UserError("Indica i giorni indennizzabili oppure seleziona 0% per il periodo non indennizzato.")
                out["cong_rid"] += n * base
                ind = pratica.rmg * pratica.giorni_indennizzabili * pratica.aliquota/100
                out["cong_inps"] += ind
                out["cong_ditta"] += max(0., n*base*pratica.integrazione_pct/100-ind)
            a = fine + timedelta(days=1)
    # La paga figurativa da ripristinare per la maturazione del TFR esclude già l'integrazione datoriale.
    out["tfr_assenze"] = max(0., out["inf_rid"]+out["cong_rid"]-out["inf_ditta"]-out["cong_ditta"])
    return {k: round(v, 2) for k,v in out.items()}
