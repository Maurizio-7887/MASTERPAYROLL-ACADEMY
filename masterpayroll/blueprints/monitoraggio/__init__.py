"""Blueprint «monitoraggio» — avanzamento degli allievi per il pannello docente centrale (MASTERSAPSTYLE).

Sola lettura, protetto dalla chiave MONITOR_API_KEY (header X-Api-Key). Non modifica nessun dato dell'allievo.
GET /api/monitoraggio-docente               tutti gli allievi, in sintesi
GET /api/monitoraggio-docente?allievo=<id>  un allievo, con le fasi e le ultime azioni
"""
import hmac
import os
import threading

from flask import Blueprint, abort, jsonify, request

from ...models import Attivita, EsercizioSpunta, User, db
from .. import esercizio as guida
from ..docente import ore_allievo

bp = Blueprint("monitoraggio", __name__)


class _PerThread(threading.local):
    """Ambiente sotto controllo, separato per ogni richiesta: leggere l'avanzamento di un allievo
    non deve cambiare l'ambiente che un altro allievo sta controllando nello stesso istante."""

    def __init__(self):
        self.valori = {"ws": None}

    def __getitem__(self, k):
        return self.valori[k]

    def __setitem__(self, k, v):
        self.valori[k] = v


if isinstance(guida._W, dict):
    guida._W = _PerThread()

_CACHE = {}      # id allievo -> (ultima attività, ultima spunta, sintesi): chi non ha lavorato non si ricalcola


def _chiave_valida():
    attesa = os.environ.get("MONITOR_API_KEY", "").strip()
    return len(attesa) >= 24 and hmac.compare_digest(request.headers.get("X-Api-Key", "").encode(), attesa.encode())


def _iso(d):
    return d.isoformat(timespec="seconds") if d else None


def _percorsi(ws):
    """Un elemento per esercizio iniziato, dal più recente; se non ha iniziato, solo quello principale."""
    recente = dict(db.session.query(EsercizioSpunta.esercizio, db.func.max(EsercizioSpunta.created_at))
                   .filter(EsercizioSpunta.workspace_id == ws.id).group_by(EsercizioSpunta.esercizio))
    codici = sorted(recente, key=lambda c: recente[c], reverse=True) or [guida.DEFAULT]
    out = []
    for codice in codici:
        if codice not in guida.ESERCIZI:
            continue
        passi, stati = guida.ESERCIZI[codice]["passi"], guida.stato_passi(ws, codice)
        pos = next((i for i, s in enumerate(stati) if not s), len(passi) - 1)
        out.append({"codice": codice, "titolo": guida.ESERCIZI[codice]["titolo"], "posizione": pos, "totale": len(passi),
                    "fatti": sum(1 for s in stati if s), "passo": passi[pos]["titolo"], "aggiornato": _iso(recente.get(codice)),
                    "fasi": [{"titolo": p["titolo"], "gruppo": str(p.get("cap") or p.get("capitolo") or ""), "stato": s or ""}
                             for p, s in zip(passi, stati)]})
    return out


def _allievo(u):
    ultima = db.session.query(db.func.max(Attivita.id)).filter(Attivita.user_id == u.id).scalar()
    spunta = (db.session.query(db.func.max(EsercizioSpunta.id)).filter(EsercizioSpunta.workspace_id == u.workspace.id).scalar()
              if u.workspace else None)
    segno = (ultima, spunta, u.workspace.reset_at if u.workspace else None)
    noto = _CACHE.get(u.id)
    if noto is None or noto[0] != segno:
        ore, _, sessioni = ore_allievo(u.id)
        noto = _CACHE[u.id] = (segno, {"secondi": int(ore * 3600), "sessioni": sessioni,
                                       "percorsi": _percorsi(u.workspace) if u.workspace else []})
    return {"chiave": str(u.id), "nome": u.display_name, "username": u.username, "email": "", "classe": u.classe or "",
            "attivo": bool(u.active_flag), "ultima_attivita": _iso(u.last_seen),
            "apri": f"/docente/allievo/{u.id}", **noto[1]}


@bp.get("/api/monitoraggio-docente")
def elenco():
    if not _chiave_valida():
        abort(403)
    uno = request.args.get("allievo")
    q = User.query.filter_by(role="allievo")
    if uno:
        q = q.filter_by(id=int(uno) if uno.isdigit() else 0)
    allievi = []
    for u in q.order_by(User.display_name).all():
        a = _allievo(u)
        if uno:
            righe = Attivita.query.filter_by(user_id=u.id).order_by(Attivita.id.desc()).limit(60).all()
            a = {**a, "azioni": [{"quando": _iso(r.ts), "testo": ("Ha salvato in " if r.metodo == "POST" else "Ha aperto ") + (r.path or "")}
                                 for r in righe]}
        else:
            a = {**a, "percorsi": [{k: v for k, v in p.items() if k != "fasi"} for p in a["percorsi"]]}
        allievi.append(a)
    if uno and not allievi:
        abort(404)
    r = jsonify(formato="monitoraggio-1", programma="payroll", allievi=allievi)
    r.headers["Cache-Control"] = "no-store"
    return r
