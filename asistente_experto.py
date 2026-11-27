"""Reglas complementarias contextualizadas, sin invención de estados de cuenta."""
import re
import unicodedata

def normalizar(s):
    s=unicodedata.normalize('NFKD',str(s).lower())
    return ' '.join(''.join(c for c in s if not unicodedata.combining(c)).split())

def dinero(x):
    return f'${float(x):,.2f} MXN'

def respuesta_experta(pregunta,expediente,pagos,contexto,anteriores=None):
    q=normalizar(pregunta)
    if not q:return None
    codigo=str(expediente['ID de práctica'])
    p=pagos.sort_values('Mes #').copy()
    cuota=p['Esperado MXN'].astype(float)
    pagado=p['Pagado MXN'].astype(float)
    faltante=(cuota-pagado).clip(lower=0)
    pendiente=float(faltante.sum())
    abonos=float(sum(float(a['importe']) for a in (anteriores or []) if a.get('id')==codigo))
    vigente=max(0.,pendiente-abonos)
    meses=['enero','febrero','marzo','abril','mayo','junio','julio','agosto','septiembre','octubre','noviembre','diciembre']
    mes=next((i+1 for i,x in enumerate(meses) if re.search(r'\b'+x+r'\b',q)),None)
    # Mes reconocido se conserva al hablar de otra operación en ese mismo mes.
    if mes: contexto['mes_experto']=mes
    if re.search(r'\b(ese mes|el mismo mes|y ese|y ahi)\b',q):
        mes=mes or contexto.get('mes_experto')
    info='Los registros pertenecen a un **expediente de práctica**, no a una cuenta oficial.'
    if any(x in q for x in ['cuanto queda despues de mis abonos','ya abone','ya registre un pago','abonos registrados','cuanto me queda ahora','nuevo pendiente']):
        return (f'En **{codigo}**, las cuotas no cubiertas del Excel suman **{dinero(pendiente)}**. '
                f'En esta visita hay **{dinero(abonos)}** de abonos de prueba, por lo que el pendiente hipotético es **{dinero(vigente)}**. '
                'Esos abonos no se aplicaron a ninguna institución. '+info)
    if any(x in q for x in ['tengo recargos','cuanto interes debo','debo intereses','multa por atraso','cuanto cobro por mora','tasa moratoria']):
        return ('El Excel no contiene una tasa moratoria contractual ni recargos verificados para ese expediente. '
                'No puedo calcular esos importes sin las condiciones del crédito. Puede revisar el documento contractual '
                'o solicitar un estado de cuenta en el canal oficial. '+info)
    if any(x in q for x in ['fecha limite','fecha de vencimiento','dia debo pagar','dia de pago','cuando vence','fecha de pago']):
        return ('El archivo tiene meses y montos, pero no incluye una **fecha exacta de vencimiento** '
                'para este expediente. No sería correcto inventarla. Consulte su estado de cuenta o contrato oficial. '+info)
    if any(x in q for x in ['comprobante oficial','pago no se refleja','no aparece mi pago','pague y no aparece','no reconocen mi pago','aclarar pago']):
        return ('Para aclarar un pago, conserve su comprobante, fecha, importe y referencia; '
                'verifique con el canal oficial de atención del INVI. No envíe datos bancarios ni contraseñas a este chat. '
                'Este sistema no puede verificar depósitos reales. '+info)
    if any(x in q for x in ['como evitar atrasos','que hago para ponerme al corriente','plan de pago','organizar mis pagos','ayudame a pagar','como me regularizo']):
        return (f'Como ejercicio, **{codigo}** registra **{dinero(pendiente)}** en cuotas no cubiertas. '
                'Puede revisar qué meses tienen diferencias en «Mi expediente», comparar su capacidad de pago '
                'y preguntar por opciones oficiales de regularización. Ninguna reestructura está garantizada. '+info)
    if any(x in q for x in ['comparar dos meses','cual fue mejor mes','mejor mes para pagar','en que mes pague mas']):
        mejor=p.loc[p['Pagado MXN'].astype(float).idxmax()]
        peor=p.loc[p['Pagado MXN'].astype(float).idxmin()]
        return (f'En **{codigo}**, el mayor pago registrado fue en **{mejor["Mes"]}** ({dinero(mejor["Pagado MXN"])}); '
                f'el menor fue en **{peor["Mes"]}** ({dinero(peor["Pagado MXN"])}). '+info)
    if any(x in q for x in ['cuantos meses seguidos','racha de atrasos','atrasos consecutivos','racha sin pagar']):
        r=0; maxr=0
        for v in p['Pagado MXN'].astype(float):
            r=r+1 if v<.005 else 0
            maxr=max(maxr,r)
        return f'En **{codigo}**, la racha más larga de meses sin pago fue de **{maxr}**. '+info
    if any(x in q for x in ['diferencia entre dos meses','variacion entre meses']):
        return ('Puedo comparar los pagos de dos meses. Escriba, por ejemplo: '
                '«Compara marzo y abril». '+info)
    pares=[(i+1,m) for i,m in enumerate(meses) if re.search(r'\b'+m+r'\b',q)]
    if len(pares)==2 and any(x in q for x in ['compara','comparar','diferencia','versus','contra']):
        r1=p[p['Mes #']==pares[0][0]].iloc[0]
        r2=p[p['Mes #']==pares[1][0]].iloc[0]
        delta=float(r2['Pagado MXN'])-float(r1['Pagado MXN'])
        return (f'En **{pares[0][1].title()}** pagó **{dinero(r1["Pagado MXN"])}** y en '
                f'**{pares[1][1].title()}** pagó **{dinero(r2["Pagado MXN"])}**. '
                f'La diferencia del segundo respecto al primero es **{dinero(delta)}**. '+info)
    if mes and any(x in q for x in ['cobertura','porcentaje','cuanto cubri','y cuanto','y ese mes']):
        fila=p[p['Mes #']==mes]
        if not fila.empty:
            row=fila.iloc[0]
            cob=100*float(row['Pagado MXN'])/max(float(row['Esperado MXN']),.01)
            return (f'En **{row["Mes"]}** se cubrió el **{cob:.1f}%** de la cuota: '
                    f'{dinero(row["Pagado MXN"])} de {dinero(row["Esperado MXN"])}. '+info)
    return None
