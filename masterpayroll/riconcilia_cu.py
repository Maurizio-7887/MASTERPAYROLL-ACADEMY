from datetime import date
from decimal import Decimal
from .models import Employee,Payslip,ProgressivoAnnuo
from .riepiloghi import dati_cu
from .riconcilia_adempimenti import confronta
from .controllo_mensile import cent
from .fiscale import irpef_dovuta_annua

def verifica(ws,employee_id,anno):
    e=Employee.query.filter_by(workspace_id=ws,id=employee_id).first()
    if not e or not 2000<=anno<=2100:
        raise ValueError("Dipendente o anno non valido.")
    slips=Payslip.query.filter(Payslip.workspace_id==ws,Payslip.employee_id==employee_id,Payslip.state=="done",Payslip.date_from>=date(anno,1,1),Payslip.date_to<=date(anno,12,31)).all()
    prec=ProgressivoAnnuo.query.filter_by(workspace_id=ws,employee_id=employee_id,anno=anno).all()
    def voce(*codici):
        return sum((cent(l.total)*(-1 if s.credit_note else 1) for s in slips for l in s.line_ids if l.code in codici),Decimal(0))
    def precedente(k):
        return sum((cent(getattr(p,k) or 0) for p in prec),Decimal(0))
    cu=dati_cu(e,anno,ws)
    campi=[("IMP_FISC",precedente("imponibile_fiscale")+voce("IMP_FISC")),("IMP_PREV",precedente("imponibile_previdenziale")+voce("IMP_PREV")),("INPS",precedente("inps_dipendente")-voce("INPS_DIP","INPS_AGG")),("IRPEF",precedente("irpef_trattenuta")-voce("IRPEF","IRPEF13","IRPEF_CESS","CONG_IRPEF"))]
    righe=[confronta(k,v,cu.get(k,0)) for k,v in campi]
    mesi=sorted({s.date_from.month for s in slips if not s.credit_note})
    avvisi=[]
    if sum(p.mesi or 0 for p in prec)+len(mesi)>12:
        avvisi.append("Possibile sovrapposizione progressivi importati e cedolini.")
    if any(l.code and l.code.startswith("P8_") for s in slips for l in s.line_ids):
        avvisi.append("Competenze P8 da raccordare agli imponibili ufficiali.")
    if not slips and not prec:
        avvisi.append("Nessun dato annuale disponibile.")
    imponibile_integrato=campi[0][1]+cent(cu.get("P8_IMPONIBILE_ORDINARIO",0))
    ritenute_integrate=campi[3][1]+cent(cu.get("P8_RITENUTE_ORDINARIE",0))
    return dict(anomalie_p8=cu.get("P8_ANOMALIE",0),imponibile_integrato=imponibile_integrato,ritenute_integrate=ritenute_integrate,imponibile_separato=cent(cu.get("P8_IMPONIBILE_SEPARATO",0)),ritenute_separate=cent(cu.get("P8_RITENUTE_SEPARATE",0)),nome=e.name,anno=anno,righe=righe,mesi=mesi,avvisi=avvisi,imponibile=campi[0][1],ritenute=campi[3][1],conguaglio=-voce("CONG_IRPEF"),idoneo=all(r["quadrato"] for r in righe) and not avvisi)

def simulazione_conguaglio(imponibile,ritenute,giorni,determinato=False):
    if type(giorni) is not int or not 1<=giorni<=365 or cent(imponibile)<0 or cent(ritenute)<0:
        raise ValueError("Imponibile, ritenute o giorni non validi.")
    dovuta=cent(irpef_dovuta_annua(float(imponibile),giorni=giorni,determinato=determinato))
    saldo=dovuta-cent(ritenute)
    return dict(dovuta=dovuta,ritenute=cent(ritenute),saldo=saldo,debito=max(saldo,Decimal(0)),credito=max(-saldo,Decimal(0)),avviso="Simulazione con parametri del motore esistente, senza familiari o altre detrazioni individuali. Non modifica il cedolino; normativa dell'anno da verificare.")
