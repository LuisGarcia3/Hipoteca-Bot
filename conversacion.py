import re
import random
import unicodedata
from datetime import datetime

def normalizar(texto):
    texto = unicodedata.normalize('NFKD', texto.lower())
    texto = ''.join(c for c in texto if not unicodedata.combining(c))
    return re.sub(r'[^a-z0-9\s]', ' ', texto).strip()

PATRONES = [
    (r'\b(hola|buenas|buenos dias|buenas tardes|buenas noches|que tal)\b', [
        '¡Hola! Soy HipotecaBot. ¿Cómo estás? ¿Te gustaría revisar tus pagos ficticios, consultar un concepto o explorar una simulación?',
        '¡Qué gusto saludarte! ¿En qué puedo ayudarte hoy: pagos, créditos, documentos o simulaciones?']),
    (r'\b(como estas|como te va|todo bien)\b', [
        '¡Gracias por preguntar! Estoy listo para ayudarte. ¿Cómo estás tú?',
        'Estoy funcionando correctamente y preparado para conversar. ¿Qué te gustaría hacer?']),
    (r'\b(que puedes hacer|en que me puedes ayudar|que haces|opciones|menu|ayuda)\b', [
        'Puedo explicar conceptos de crédito y UMA, consultar el expediente ficticio seleccionado, ayudarte con documentos públicos y orientarte para usar el simulador Monte Carlo. También puedo conversar por texto o voz.']),
    (r'\b(gracias|muchas gracias|te agradezco)\b', [
        '¡Con gusto! ¿Te gustaría consultar algo más sobre HipotecaBot?']),
    (r'\b(adios|hasta luego|nos vemos|bye|chao)\b', [
        '¡Hasta luego! Gracias por usar HipotecaBot.']),
    (r'\b(como te llamas|quien eres|tu nombre)\b', [
        'Soy HipotecaBot, un asistente académico para explorar una cartera hipotecaria sintética.']),
    (r'\b(estoy bien|muy bien|todo excelente)\b', [
        '¡Qué bien! ¿Prefieres consultar tus pagos ficticios o aprender sobre créditos?']),
    (r'\b(estoy mal|estoy triste|estoy cansado)\b', [
        'Lamento que estés pasando un momento difícil. Si quieres, podemos conversar un poco o revisar lo que necesitas de HipotecaBot.']),
]

def responder_social(pregunta):
    t = normalizar(pregunta)
    if not t:
        return None
    # Preguntas financieras conservan prioridad, incluso si contienen saludos.
    palabras_dominio = ('credito', 'pago', 'saldo', 'uma', 'morosidad', 'retraso', 'simulacion', 'reestructura', 'invi', 'tasa', 'mensualidad', 'documento', 'modelo', 'riesgo', 'cartera')
    if any(re.search(r'\b'+p+r'\b', t) for p in palabras_dominio):
        return None
    for patron, respuestas in PATRONES:
        if re.search(patron, t):
            return random.choice(respuestas)
    return None

def responder(pregunta, role, record, selected_payments, model, index, portfolio, respuesta_original):
    social = responder_social(pregunta)
    if social is not None:
        return social
    return respuesta_original(pregunta, role, record, selected_payments, model, index, portfolio)
