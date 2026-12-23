"""Prospetto incrementale didattico, senza registrazioni automatiche."""
from decimal import Decimal
from .assistenza730 import denaro

def riconcilia(*,saldo_iniziale,maturato,liquidato,contributi,imposta):
    saldo,maturato,liquidato,contributi,imposta=map(denaro,(saldo_iniziale,maturato,liquidato,contributi,imposta))
    disponibile=saldo+maturato
    if liquidato>disponibile:
        raise ValueError("Liquidazione superiore al debito maturato.")
    if contributi+imposta>liquidato:
        raise ValueError("Trattenute superiori al lordo liquidato.")
    netto=liquidato-contributi-imposta
    righe=[]
    def r(conto,dare=0,avere=0):
        if dare or avere:
            righe.append(dict(conto=conto,dare=dare,avere=avere))
    r("Costo quattordicesima",dare=maturato)
    r("Debiti per quattordicesima maturata",avere=maturato)
    r("Debiti per quattordicesima maturata",dare=liquidato)
    r("Debiti previdenziali",avere=contributi)
    r("Debiti tributari",avere=imposta)
    r("Dipendenti c/retribuzioni",avere=netto)
    dare=sum((x["dare"] for x in righe),Decimal(0))
    avere=sum((x["avere"] for x in righe),Decimal(0))
    return dict(saldo_iniziale=saldo,maturato=maturato,disponibile=disponibile,liquidato=liquidato,residuo=disponibile-liquidato,netto=netto,righe=righe,dare=dare,avere=avere,avviso="Prospetto alternativo alla contabilizzazione per cassa della competenza P8: non sommare le due scritture.")
