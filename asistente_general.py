"""Respuestas informativas generales sin atribuir conocimiento inventado al INVI."""
import re
import math
import unicodedata

def clean(s):
    s=unicodedata.normalize('NFKD',str(s).lower())
    return ' '.join(''.join(c for c in s if not unicodedata.combining(c)).split())

def respuesta_general(pregunta, contexto=None):
    q=clean(pregunta).strip(' ?!.,')
    if not q: return None
    greetings={'hola':'¡Hola! ¿Cómo puedo ayudarle hoy?', 'buenos dias':'¡Buenos días! ¿En qué le puedo ayudar?', 'buenas tardes':'¡Buenas tardes! ¿Qué le gustaría consultar?', 'buenas noches':'¡Buenas noches! Estoy aquí para ayudarle.'}
    if q in greetings: return greetings[q]
    if q in ('como estas','hola como estas','como te encuentras','que tal estas'):
        return '¡Todo bien, gracias por preguntar! ¿En qué le puedo ayudar hoy?'
    if q in ('gracias','muchas gracias','te agradezco'):
        return '¡Con mucho gusto! Espero que la información le sea útil.'
    if q in ('adios','hasta luego','nos vemos','bye'):
        return 'Gracias por su visita. ¡Que tenga un excelente día!'
    if 'quien eres' in q or 'como te llamas' in q:
        return 'Soy **HipotecaBot**, un asistente de orientación sobre pagos y cálculos de créditos. También puedo explicar conceptos generales.'
    if any(x in q for x in ('cuentame un chiste','dime un chiste','hazme reir')):
        return '¿Por qué el calendario pidió ayuda? ¡Porque tenía todos los días contados! 😄'
    if any(x in q for x in ('que es una hipoteca','explica una hipoteca')):
        return 'Una **hipoteca** es una garantía sobre un inmueble para respaldar un préstamo. El contrato establece las condiciones, pagos y consecuencias del incumplimiento.'
    if any(x in q for x in ('que es un credito','que significa credito','como funciona un credito')):
        return 'Un **crédito** permite recibir una cantidad de dinero que se devuelve conforme a un contrato. La cuota depende del monto, plazo, tasa y cargos aplicables.'
    if any(x in q for x in ('que es una mensualidad','que significa mensualidad')):
        return 'Una **mensualidad** es el pago programado para un mes. Según el crédito, puede incluir capital, intereses y otros conceptos previstos en el contrato.'
    if any(x in q for x in ('que es la amortizacion','que es amortizacion')):
        return 'La **amortización** es la devolución gradual de un préstamo. En una tabla de amortización puede ver cada mensualidad, intereses, capital amortizado y saldo pendiente.'
    if any(x in q for x in ('que es un interes','que son intereses','interes simple','interes compuesto')):
        return 'El **interés** es el costo de utilizar dinero prestado. En interés simple se calcula sobre el capital inicial; en interés compuesto también pueden generar intereses los intereses acumulados.'
    if any(x in q for x in ('que es el enganche','que significa enganche')):
        return 'El **enganche** es la cantidad que aporta al principio de una compra. Un enganche mayor suele reducir el importe que necesita financiar.'
    if any(x in q for x in ('que es el cat','que significa cat')):
        return 'El **CAT** es el Costo Anual Total: un indicador para comparar el costo de financiamientos que considera tasa y determinados cargos. Consulte el CAT vigente de cada oferta.'
    if any(x in q for x in ('que es la inflacion','explica la inflacion')):
        return 'La **inflación** es el aumento general de los precios a lo largo del tiempo, por lo que con la misma cantidad de dinero suelen comprarse menos bienes y servicios.'
    if any(x in q for x in ('que es el ahorro','como puedo ahorrar','consejo para ahorrar')):
        return 'Una estrategia sencilla es separar sus gastos esenciales, fijar una cantidad de ahorro que no comprometa necesidades básicas y revisar periódicamente sus ingresos y pagos.'
    if any(x in q for x in ('que hago si pierdo mi trabajo','no tengo empleo')):
        return 'Conviene revisar gastos prioritarios y su contrato, y pedir orientación sobre opciones disponibles antes de acumular atrasos. No puedo garantizar prórrogas o descuentos.'
    if any(x in q for x in ('cuanto es 2 mas 2','cuanto es dos mas dos')): return '2 + 2 = **4**.'
    mat=re.fullmatch(r'(?:cuanto es|calcula|resuelve)?\s*(-?\d+(?:[.,]\d+)?)\s*(\+|\-|\*|x|/|entre|por|mas|menos)\s*(-?\d+(?:[.,]\d+)?)',q)
    if mat:
        a=float(mat[1].replace(',','.')); b=float(mat[3].replace(',','.')); op=mat[2]
        if op in ('+','mas'): r=a+b
        elif op in ('-','menos'):r=a-b
        elif op in ('*','x','por'):r=a*b
        else:
            if b==0:return 'No se puede dividir entre cero.'
            r=a/b
        return f'El resultado es **{r:,.6g}**.'
    if any(x in q for x in ('que hora es','clima de hoy','tiempo hoy','precio del dolar hoy','noticias de hoy')):
        return 'Para darte una respuesta actual necesitaría una fuente en tiempo real. Esta versión del asistente no consulta información en vivo.'
    if any(x in q for x in ('ayuda con una tarea','ayudame a estudiar')):
        return '¡Claro! Escriba la pregunta o el tema que quiere entender y le explicaré lo que pueda con ejemplos.'
    # Evitar un rechazo mecánico del tipo «No tengo datos del Excel» en preguntas fuera de dominio.
    # La aplicación no incorpora un LLM general ni inventa respuestas sobre hechos desconocidos.
    no_financiero=not any(t in q for t in ('pago','pague','pagado','pagar','debo','deuda','saldo','credito','credit','mes','atras','cuota','cobranza','cartera','recuper','interes','prestamo','monto','solicito','solicitar','invi','hipoteca','amortiz'))
    if no_financiero and ('?' in pregunta or q.startswith(('que ','como ','por que ','quien ','donde ','cuando ','cual '))):
        return 'Puedo ayudarle con varias preguntas generales y con temas financieros. Para contestar esa pregunta con precisión, ¿podría darme un poco más de contexto?'
    return None
