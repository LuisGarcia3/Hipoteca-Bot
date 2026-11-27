"""Asistente conversacional orientado a pagos y consulta agregada.
No autentica créditos, ni conoce saldos o vencimientos individuales.
"""
import re
import unicodedata
from datetime import datetime

MESES = ['Enero','Febrero','Marzo','Abril','Mayo','Junio','Julio','Agosto','Septiembre','Octubre','Noviembre','Diciembre']


def normalizar(s):
    s = unicodedata.normalize('NFKD', str(s).lower())
    s = ''.join(ch for ch in s if not unicodedata.combining(ch))
    return re.sub(r'\s+', ' ', s).strip()


def moneda(n):
    return f'${float(n):,.2f} MXN'


def coincide(q, *frases):
    return any(normalizar(x) in q for x in frases)


def responder_pagos(texto, hojas, contexto):
    """Recibe texto, hojas Excel y un dict de contexto; devuelve una respuesta fundamentada."""
    q = normalizar(texto)
    meses = hojas['meses']
    cartera = hojas['cartera']
    anios = sorted(int(x) for x in meses['Año'].unique().tolist())
    encontrados = re.findall(r'\b20\d{2}\b', q)
    anio_explicito = int(encontrados[-1]) if encontrados else None
    mes_explicito = next((i for i,n in enumerate(MESES,1) if normalizar(n) in q), None)
    if anio_explicito:
        contexto['anio'] = anio_explicito
    if mes_explicito:
        contexto['mes'] = mes_explicito
    anio = anio_explicito if anio_explicito else contexto.get('anio')
    mes = mes_explicito if mes_explicito else (contexto.get('mes') if coincide(q,'y ese mes','y el mes','en el mismo mes','y en ese') else None)
    # Responder según el saludo que escriba la persona, evitando asumir su huso horario.
    saludo = ('Buenos días' if coincide(q, 'buenos dias','buen dia') else
              'Buenas tardes' if coincide(q, 'buenas tardes') else
              'Buenas noches' if coincide(q, 'buenas noches') else 'Hola')

    if coincide(q,'ayuda','que puedes hacer','que haces','para que sirves','opciones','menu','no se usar','no entiendo'):
        return ('Puedo ayudarte a consultar los **pagos recuperados por mes y año**, explicar qué muestran los montos de cartera, '
                'orientarte sobre **cómo consultar tu saldo real** y explicarte el proceso de la sección Pagos. '
                'No tengo acceso a cuentas individuales. Puedes escribir algo sencillo, por ejemplo: «¿Cuánto se recuperó en marzo de 2023?»')
    if coincide(q,'buenos dias','buen dia','buenas tardes','buenas noches','hola','que tal','saludos','hey') and len(q) < 55:
        return (f'¡{saludo}! Bienvenido a HipotecaBot. ¿Necesita **consultar un pago**, '
                '**revisar información mensual** o **conocer cómo pagar su crédito**? '
                'Puede escribir su pregunta con sus propias palabras.')
    if coincide(q,'gracias','muchas gracias','te agradezco'):
        return '¡Con mucho gusto! Si tiene otra duda sobre pagos o saldos, puede preguntarme.'
    if coincide(q,'adios','hasta luego','nos vemos','hasta pronto'):
        return 'Gracias por utilizar HipotecaBot. ¡Que tenga un excelente día!'

    if coincide(q,'fraude','seguridad','es seguro','datos bancarios','numero de tarjeta','contraseña','contrasena','nip'):
        return ('Por seguridad, **no comparta contraseñas, NIP, números de tarjeta ni datos personales en este chat**. '
                'Esta aplicación no procesa pagos. Para conocer las opciones reales utilice únicamente los canales oficiales de la institución.')
    if coincide(q,'comprobante','recibo','ficha de pago','constancia de pago','acuse'):
        return ('Para obtener un **comprobante de un pago real**, consulte el canal oficial donde realizó la operación. '
                'La sección Pagos de esta aplicación permite revisar un ejercicio ilustrativo, pero no emite recibos con validez institucional.')
    if coincide(q,'ya pague','pague ayer','hice un pago','mi pago no aparece','no se refleja','pago pendiente','se aplico mi pago','se registro mi pago'):
        return ('No puedo verificar si un pago se registró en su cuenta, porque el Excel no contiene movimientos personales. '
                'Conserve su comprobante y confirme la aplicación del pago a través del canal oficial donde lo realizó. '
                'No es necesario compartir aquí sus datos bancarios.')
    if coincide(q,'cuanto debo','cuanto me falta','mi adeudo','mi deuda','debo pagar','saldo pendiente','mi saldo','cuanto resta','cuanto tengo que pagar','cuanto pagar','cuanto es mi mensualidad','cuanto es la mensualidad'):
        return ('Para decirle **cuánto debe realmente** necesito un saldo individual verificado, y el Excel solo tiene '
                '**cifras totales por programa y por año**. Por eso no sería correcto asignarle una deuda inventada. '
                'Puede revisar un cálculo orientativo en «Pagos» y confirmar su saldo en los canales oficiales del INVI.')
    if coincide(q,'quiero pagar','hacer un pago','realizar un pago','donde pago','donde puedo pagar','como pago','metodo de pago','formas de pago','pagar en linea','pago en linea','hacer mi pago','puedo pagar','ir a pagar','pagar mi credito'):
        contexto['solicito_pagos'] = True
        return ('Con gusto le oriento. Abra la sección **«Pagos»** y seleccione un programa para consultar '
                'un importe orientativo. **Aquí no se recibe dinero ni se procesan transacciones.** '
                'Para completar un pago auténtico, utilice únicamente los medios oficiales que indique la institución.')
    if coincide(q,'cuando pago','fecha de pago','fecha limite','vencimiento','proximo pago','cuando vence','dia de pago','cada cuando debo pagar'):
        return ('La **fecha de vencimiento de su crédito** depende de su contrato y no aparece en este Excel. '
                'Revise su estado de cuenta o consulte directamente al INVI para obtener una fecha correcta.')
    if coincide(q,'atraso','atrasado','atrasada','pago tarde','no puedo pagar','no alcance a pagar','me retrase','me atrase','estoy atrasado','atraso en mi pago','mora','recargo','intereses por atraso','penalizacion','dejaron de pagar'):
        return ('Entiendo su preocupación. Los **recargos y alternativas ante un atraso** dependen del contrato y de las reglas vigentes. '
                'Esta plataforma no puede calcularlos para una persona concreta. Lo recomendable es solicitar el estado de cuenta '
                'y consultar las opciones oficiales antes de aceptar una reestructura.')
    if coincide(q,'reestructur','prorroga','convenio de pago','descuento','condonacion','facilidades de pago','abonar menos','no tengo dinero'):
        return ('Puede solicitar información institucional acerca de **convenios o reestructuración**. '
                'No puedo prometer descuentos ni autorizar cambios. Reúna la información de su crédito y consulte '
                'los requisitos vigentes directamente con el INVI.')
    if coincide(q,'historial de pagos','mis pagos','cuantos pagos llevo','pago anterior','estado de cuenta','movimientos de mi cuenta'):
        return ('El Excel no incluye el **historial de pagos de una cuenta particular**. '
                'Para conocer sus movimientos reales se requiere un estado de cuenta autorizado. '
                'En «Seguimiento mensual» sí puede consultar los importes agregados de recuperación reportados.')
    if coincide(q,'que es recuperacion','que significa recuperacion','recuperacion de cartera'):
        return ('En este reporte, **recuperación mensual** es el importe agregado que figura para un mes. '
                'No equivale al saldo individual de ninguna persona ni permite identificar quién pagó.')
    if coincide(q,'fuente','de donde salen','documento','datos reales','oficial','son reales'):
        return ('Los importes se leen de las hojas «OFICIAL MESES» y «OFICIAL CARTERAS» del Excel proporcionado. '
                'La pestaña «Fuentes» muestra las referencias incluidas en el archivo; conviene contrastarlas con los documentos originales. '
                'Las cifras son **agregadas**, no expedientes individuales.')
    if coincide(q,'pronostico','evaluacion','modelo','prediccion','ia','monte carlo','escenarios'):
        return ('En «Análisis» se comparan importes agregados y se muestra una evaluación experimental de pronóstico. '
                'En «Escenarios» se exploran posibles variaciones. Ninguno de estos resultados determina una deuda personal.')

    # Prioridad a preguntas sobre importes mensuales y anuales; admite «¿y en 2021?» tras un turno de recuperación.
    es_recuperacion = coincide(q,'recuper','recaud','cobran','se pago','pagaron','pago el invi','ingreso por pagos','total recibido')
    es_seguimiento = coincide(q,'en enero','en febrero','en marzo','en abril','en mayo','en junio','en julio','en agosto','en septiembre','en octubre','en noviembre','en diciembre','y en ','y ese mes','ese ano','ese año')
    if es_recuperacion or (es_seguimiento and contexto.get('ultima_consulta') == 'recuperacion'):
        contexto['ultima_consulta']='recuperacion'
        if anio is None:
            return f'¿De cuál año desea consultar la recuperación? Tengo información de {", ".join(map(str,anios))}.'
        sel=meses[meses['Año']==anio]
        if mes:
            sel=sel[sel['Mes #']==mes]
        if sel.empty:
            return f'No encontré un valor para ese periodo. Los años disponibles son {", ".join(map(str,anios))}.'
        etiqueta=f'{MESES[mes-1]} de {anio}' if mes else str(anio)
        return (f'En **{etiqueta}**, el Excel reporta una recuperación agregada de **{moneda(sel["Recuperación MXN"].sum())}**. '
                'Es el monto total registrado para ese periodo; no representa el pago de una persona.')

    if coincide(q,'comparar','diferencia entre anos','diferencia entre años','cual ano','cual año','mayor recuperacion','menor recuperacion','totales por ano','totales por año'):
        vals=meses.groupby('Año')['Recuperación MXN'].sum()
        return ('En el Excel aparecen estos totales anuales de recuperación: '
                + '; '.join(f'**{int(y)}: {moneda(v)}**' for y,v in vals.items())
                + '. No se incluye 2022, por lo que no es una serie anual continua.')

    if coincide(q,'acreditados','beneficiarios','cartera','programa','monto otorgado','creditos','créditos'):
        contexto['ultima_consulta']='cartera'
        if anio is None:
            return f'¿De qué año quiere la información de cartera? Tengo {", ".join(map(str,anios))}.'
        sel=cartera[cartera['Año']==anio]
        if sel.empty:
            return f'No hay datos de cartera para {anio} en el Excel.'
        programas=', '.join(sel['Programa'].astype(str).unique().tolist())
        return (f'Para **{anio}**, el archivo registra **{int(sel["Acreditados"].sum()):,} acreditados** '
                f'y **{moneda(sel["Monto cartera MXN"].sum())}** de monto agregado. '
                f'Los programas incluidos son: {programas}. Son totales, no saldos personales.')

    return ('Puedo orientarle con pagos, fechas de vencimiento, retrasos, comprobantes, opciones de pago y las cifras mensuales del Excel. '
            'Por ejemplo, pregunte: **«¿Cuánto debo?»**, **«¿Cómo puedo pagar?»** o '
            '**«¿Cuánto se recuperó en marzo de 2023?»**.')
