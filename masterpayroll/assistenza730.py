"""SIMULAZIONE DIDATTICA - NON INVIARE. Parametri fiscali da validare."""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

def denaro(v):
    try:
        n=Decimal(str(v))
        if not n.is_finite() or n<0 or n>Decimal("100000000"):
            raise ValueError("Importo fuori limite.")
        q=n.quantize(Decimal(".01"),rounding=ROUND_HALF_UP)
        if q!=n:
            raise ValueError("Importo con più di due decimali.")
        return q
    except InvalidOperation as exc:
        raise ValueError("Importo non valido.") from exc

def rate(importo,n):
    if type(n) is not int or not 1<=n<=12:
        raise ValueError("Numero rate didattico non valido.")
    cent=int(denaro(importo)*100)
    q,r=divmod(cent,n)
    return [Decimal(q+(i<r))/100 for i in range(n)]

def piano_mese(*,credito_residuo,debito_residuo,rata,arretrato,secondo_acconto,capienza_netto,capienza_rimborso,interessi=0):
    cr,de,ra,ar,ac,cn,cf,it=map(denaro,(credito_residuo,debito_residuo,rata,arretrato,secondo_acconto,capienza_netto,capienza_rimborso,interessi))
    if ra+ar>de:
        raise ValueError("Rate e arretrati superano il debito residuo.")
    rimborso=min(cr,cf)
    # Priorità didattica esplicita, non regola normativa.
    trattenuta=min(ra+ar,cn)
    cap=cn-trattenuta
    acconto=min(ac,cap)
    interesse=min(it,cap-acconto)
    return dict(rimborso=rimborso,trattenuta=trattenuta,secondo_acconto=acconto,interessi=interesse,
        credito_residuo=cr-rimborso,debito_residuo=de-trattenuta,arretrato=ra+ar-trattenuta,
        acconto_residuo=ac-acconto,interessi_residui=it-interesse,
        variazione_netto=rimborso-trattenuta-acconto-interesse,
        avviso="Priorità e capienze didattiche; termini, interessi e codici tributo DA VERIFICARE.")

def giornale(r):
    righe=[]
    for importo,dare,avere in [(r["rimborso"],"Crediti erario assistenza fiscale","Dipendenti c/retribuzioni"),
        (r["trattenuta"]+r["secondo_acconto"]+r["interessi"],"Dipendenti c/retribuzioni","Erario c/assistenza fiscale")]:
        if importo:
            righe.extend([dict(conto=dare,dare=importo,avere=Decimal(0)),dict(conto=avere,dare=Decimal(0),avere=importo)])
    return righe
