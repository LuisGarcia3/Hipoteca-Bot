"""Consultas de expedientes ficticios del Excel aportado.

No expone identidades ni se conecta con cuentas oficiales. La diferencia
entre pagos previstos y pagados NO es el saldo vigente de la hipoteca.
"""
from __future__ import annotations
import re
import unicodedata

MESES = ['Enero','Febrero','Marzo','Abril','Mayo','Junio','Julio','Agosto','Septiembre','Octubre','Noviembre','Diciembre']

def norm(texto):
    value = unicodedata.normalize('NFKD', str(texto).lower())
    return ' '.join(''.join(c for c in value if not unicodedata.combining(c)).split())

def mxn(n):
    return f'${float(n):,.2f} MXN'

def _incluye(q, *frases):
    return any(p in q for p in frases)

def respuesta_expediente(pregunta, expediente, movimientos, contexto):
    """Devuelve respuesta o None cuando debe atender la consulta agregada.

    expediente: dict obtenido por ID de la tabla CONSULTA CREDITOS.
    movimientos: DataFrame de SIM PAGOS filtrado por ID ficticio.
    contexto: dict de Streamlit para seguimiento de mes e intención.
    """
    q = norm(pregunta)
    if not q: return None
    codigo = str(expediente['ID de práctica'])
    cuota = float(expediente['Cuota programada'])
    esperado = float(expediente['Total programado 12m'])
    pagado = float(expediente['Total pagado 12m'])
    pendiente = max(0.0, esperado-pagado)
    faltas = int(expediente['Meses incompletos'])
    ceros = int(expediente['Meses sin pago'])
    racha = int(expediente['Racha final en cero'])
    estado = str(expediente['Estado de seguimiento'])
    mes_encontrado = next((i for i,n in enumerate(MESES,1) if norm(n) in q), None)
    if mes_encontrado: contexto['mes_expediente'] = mes_encontrado
    referencia = 'Este es un **expediente de práctica**, no una cuenta personal real.'
    # Estadísticas calculadas a partir del historial, sin modificar los pagos.
    pagos_serie = movimientos.copy()
    pagos_serie['diferencia_calculada'] = (pagos_serie['Esperado MXN'] - pagos_serie['Pagado MXN']).clip(lower=0)
    cobertura = 100 * pagado / esperado if esperado > 0 else 0.0
    if _incluye(q, 'que porcentaje he pagado','porcentaje pagado','que porcentaje llevo','cuanto he cubierto','porcentaje cubierto','nivel de cumplimiento','que porcentaje debo'):
        return (f'En **{codigo}** se ha cubierto el **{cobertura:.1f}%** de las cuotas programadas del periodo. '
                f'Se registran **{mxn(pagado)}** pagados de **{mxn(esperado)}**, con **{mxn(pendiente)}** aún no cubiertos. {referencia}')
    if _incluye(q, 'mes con mas atraso','mes de mayor atraso','peor mes','mes donde mas debo','en que mes debo mas','cual mes debo mas','mes mas pendiente'):
        max_falta = pagos_serie['diferencia_calculada'].max()
        if max_falta <= .005:
            return f'En **{codigo}** no hay cuotas pendientes en los meses registrados. {referencia}'
        peores = pagos_serie[pagos_serie['diferencia_calculada'] >= max_falta-.005]['Mes'].astype(str).tolist()
        return f'El mayor faltante mensual en **{codigo}** es **{mxn(max_falta)}** en **{", ".join(peores)}**. {referencia}'
    if _incluye(q, 'cuanto me falta en','cuanto debo de','cuanto debo en','pendiente de','faltante de','que falta de') and mes_encontrado:
        fila = pagos_serie[pagos_serie['Mes #'] == mes_encontrado]
        if len(fila):
            r=fila.iloc[0]
            return (f'En **{r["Mes"]}**, hay **{mxn(r["diferencia_calculada"])}** de cuota no cubierta. '
                    f'Se programaron **{mxn(r["Esperado MXN"])}** y se registraron **{mxn(r["Pagado MXN"])}**. {referencia}')
    if _incluye(q, 'resumen de mis pagos','resumen de pagos','dame un resumen','resumeme mis pagos','como esta mi historial'):
        return (f'Resumen del expediente **{codigo}**: cuotas previstas **{mxn(esperado)}**; pagadas **{mxn(pagado)}**; '
                f'pendientes del periodo **{mxn(pendiente)}**; cobertura **{cobertura:.1f}%**; '
                f'**{faltas}** meses incompletos y **{ceros}** sin pago. {referencia}')
    if _incluye(q, 'por que tengo atraso','porque estoy atrasado','por que debo','por que aparece pendiente','como calculas mi deuda','como calculan mi adeudo'):
        return (f'Para **{codigo}**, se suman las cuotas previstas del historial (**{mxn(esperado)}**) y se restan los pagos registrados '
                f'(**{mxn(pagado)}**). La diferencia es **{mxn(pendiente)}**. '
                'Este cálculo no incluye intereses, cargos ni amortización del crédito completo. ' + referencia)
    if _incluye(q, 'si pago todo','si cubro todo','si liquido las cuotas'):
        return (f'Para cubrir todas las cuotas que faltan en el historial de **{codigo}**, el importe ilustrativo es **{mxn(pendiente)}**. '
                'Un abono de práctica puede registrarse en «Pagos», pero no liquida ninguna deuda real. ' + referencia)
    if _incluye(q, 'como estas','como te va','estas bien') and len(q)<65:
        return ('¡Muy bien, gracias por preguntar! Estoy aquí para ayudarle con sus mensualidades, pagos y atrasos. '
                '¿Qué le gustaría revisar?')

    # Detectar cifras de recuperación institucional antes de responder sobre el expediente.
    if _incluye(q,'recuperacion','recaudacion','recaudo','cobranza','recupero el invi','pago el invi','cartera total','acreditados reportados'):
        return None
    # Etiquetas de saludo: se atienden en el módulo general.
    if _incluye(q,'buenos dias','buenas tardes','buenas noches','hola','que tal','gracias','adios') and len(q)<40:
        return None
    # Preguntas sobre pagos de prueba y proyecciones aritméticas, sin modificar el archivo.
    abonando = re.search(r'(?:si\s+(?:pago|abono)|si\s+deposito|abonar|pagar)\s+\$?\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)', q)
    if abonando:
        monto=float(abonando.group(1).replace(',',''))
        if monto <= 0 or monto > 10_000_000:
            return 'Escriba un importe positivo razonable para calcular un abono de práctica.'
        return (f'Si en el expediente de práctica **{codigo}** se registrara un abono hipotético de **{mxn(monto)}**, '
                f'la diferencia de cuotas cambiaría de **{mxn(pendiente)}** a **{mxn(max(0,pendiente-monto))}**. '
                '**No representa un pago efectuado**, ni calcula el saldo hipotecario actual.')
    if _incluye(q,'que meses no pague','cuales meses no pague','meses que no pague','en que meses no pague','que meses debo','que meses quedaron pendientes'):
        sin=movimientos[movimientos['Pagado MXN']<.005]['Mes'].astype(str).tolist()
        parc=movimientos[(movimientos['Pagado MXN']>=.005)&(movimientos['Pagado MXN']+.005<movimientos['Esperado MXN'])]['Mes'].astype(str).tolist()
        return (f'En **{codigo}**, los meses con pago cero fueron: **{", ".join(sin) if sin else "ninguno"}**. '
                f'Los meses con pago parcial fueron: **{", ".join(parc) if parc else "ninguno"}**. {referencia}')
    if _incluye(q,'cuantos pagos completos','cuantos pagos hice completos','cuantos meses pague completo','cuantas mensualidades cubri'):
        completos=len(movimientos)-faltas
        return f'El expediente **{codigo}** registra **{completos} mensualidades cubiertas de 12** y **{faltas} incompletas**. {referencia}'
    if _incluye(q,'cuantos meses sin pagar','meses sin pago','cuantos meses no pague','meses en cero','cuantas veces no pague'):
        contexto['ultima_consulta_expediente']='meses'
        return f'En el historial de **{codigo}** hay **{ceros} meses sin pago** y **{faltas} meses con cuota incompleta**. La racha final de meses sin pago es **{racha}**. {referencia}'
    if _incluye(q,'cuantos meses','cuanto atraso','cuantos atrasos','meses de atraso','voy atrasado','estoy atrasado','tengo atrasos','que tanto me atrase','me va bien o mal','voy bien','voy mal','como voy','estado de mis pagos','como esta mi credito','estoy al corriente','al dia','moroso'):
        contexto['ultima_consulta_expediente']='estado'
        frase = ('No queda importe pendiente de las cuotas de este año.' if pendiente <=.005 else f'Hay **{mxn(pendiente)} pendientes** en las cuotas del periodo.')
        return f'**Estado de {codigo}: {estado}.** {frase} Registró **{faltas} meses con pagos incompletos** y **{ceros} meses sin pago**. {referencia}'
    if _incluye(q,'ultimo pago','ultima mensualidad','ultimo mes','como fue diciembre','pague el ultimo'):
        ult=movimientos.sort_values('Mes #').iloc[-1]
        return f'En **{ult["Mes"]} de {int(ult["Año"])}**, el pago programado fue **{mxn(ult["Esperado MXN"])}**, el registrado **{mxn(ult["Pagado MXN"])}** y el estado fue **{ult["Estado"]}**. {referencia}'
    if _incluye(q,'cuanto pague','cuanto he pagado','cuanto llevo pagado','pagos realizados','total pagado','cuanto se pago de mi cuenta','he pagado','ya pague algo') and not _incluye(q,'cuando pague','hice un pago'):
        if mes_encontrado is None and contexto.get('ultima_consulta_expediente')=='pago_mes' and _incluye(q,'y en ese mes','y en el mismo mes'):
            mes_encontrado=contexto.get('mes_expediente')
        if mes_encontrado:
            mov=movimientos[movimientos['Mes #']==mes_encontrado]
            if len(mov):
                r=mov.iloc[0]
                contexto['ultima_consulta_expediente']='pago_mes'
                return f'En **{r["Mes"]} de {int(r["Año"])}**, el expediente **{codigo}** registra **{mxn(r["Pagado MXN"])} pagados** de **{mxn(r["Esperado MXN"])} programados**. {referencia}'
        contexto['ultima_consulta_expediente']='pagado'
        return f'El expediente **{codigo}** registra **{mxn(pagado)} pagados** de **{mxn(esperado)} programados** durante sus 12 meses disponibles. {referencia}'
    if mes_encontrado and (_incluye(q,'pago','pague','debia','debi','me toco','me tocaba','y en ','en el mes','mensualidad','ese mes') or contexto.get('ultima_consulta_expediente') in ('pago_mes','pagado')):
        mov=movimientos[movimientos['Mes #']==mes_encontrado]
        if len(mov):
            r=mov.iloc[0]
            contexto['ultima_consulta_expediente']='pago_mes'
            return (f'En **{r["Mes"]} de {int(r["Año"])}**: cuota **{mxn(r["Esperado MXN"])}**, '
                    f'pago registrado **{mxn(r["Pagado MXN"])}**, diferencia **{mxn(max(0,float(r["Esperado MXN"])-float(r["Pagado MXN"])))}**. '
                    f'Estado del mes: **{r["Estado"]}**. {referencia}')
    if _incluye(q,'cuanto debo','cuanto me falta','mi deuda','mi adeudo','saldo pendiente','que debo','deuda pendiente','lo que debo','tengo pendiente','cuanto resta','debo mucho','cuanto es mi saldo','cuanto tendria que pagar') and not _incluye(q,'al mes','mensualidad'):
        contexto['ultima_consulta_expediente']='pendiente'
        return (f'En el expediente **{codigo}** quedan **{mxn(pendiente)} de cuotas programadas no cubiertas** en el año **{int(expediente["Año"])}**. '
                f'Se programaron {mxn(esperado)} y se registraron {mxn(pagado)}. '
                '**No es el saldo total del crédito ni una deuda real.** '
                'Puede revisar el desglose en **«Mi expediente»**.')
    if _incluye(q,'mi mensualidad','cuanto es la mensualidad','cuanto debo al mes','cuanto pago al mes','pago mensual','cuota mensual','cuanto seria un abono','mensualidad','cuanto toca pagar','cuanto pago cada mes','cuanto debo al mes'):
        contexto['ultima_consulta_expediente']='cuota'
        return f'La mensualidad programada de **{codigo}** es **{mxn(cuota)}** en el historial de práctica. {referencia}'
    if _incluye(q,'quiero abonar','quiero pagar','realizar un pago','hacer un pago','registrar un pago','pagar lo pendiente','liquidar lo pendiente','pagar mi deuda','hacer un abono','pagar cuota'):
        contexto['solicito_pagos']=True
        return (f'Le ayudo con el expediente **{codigo}**. Sus cuotas pendientes de práctica suman **{mxn(pendiente)}**. '
                'Abra **«Pagos»** y elija «Cuota mensual» o «Cubrir pendiente». '
                '**Es un registro de prueba: no transfiere dinero ni reduce una deuda real.**')
    if _incluye(q,'estado de cuenta','historial de pagos','mostrar mis pagos','ver mis pagos','que meses pague','ver pagos','revisar movimientos','comprobante de mis pagos','cuantos pagos llevo','cuantos pagos llevo registrados'):
        contexto['ultima_consulta_expediente']='historial'
        return (f'En **«Mi expediente»** puede ver los **12 movimientos** de {codigo} y revisar meses completos, parciales o sin pago. '
                f'Son {faltas} meses incompletos y {ceros} sin pago. {referencia}')
    if _incluye(q,'saldo original','saldo inicial','cuanto era el credito','monto del credito','cuanto me prestaron','saldo hipotecario'):
        return (f'El archivo contiene un **saldo inicial de ejemplo de {mxn(expediente["Saldo inicial de ejemplo"])}** para {codigo}. '
                'No se dispone de amortización, intereses, ajustes ni cargos necesarios para calcular el saldo hipotecario actual. '
                f'{referencia}')
    if _incluye(q,'de cuanto fue el atraso','cuanto quedo pendiente','diferencia de pagos','de cuanto es la diferencia','cuanto me falto de pago'):
        return f'La diferencia acumulada de cuotas de **{codigo}** es **{mxn(pendiente)}** durante el año consultado. {referencia}'
    return None
