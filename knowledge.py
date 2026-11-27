"""Local, extractive document search (not a generative LLM)."""
import re
import unicodedata
from io import BytesIO
from pypdf import PdfReader
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

BASE = [
    ('Conceptos / Cartera vencida', 'Cartera vencida es una categoría contable. No todos los créditos con algún atraso deben considerarse cartera vencida.'),
    ('Conceptos / UMA', 'La UMA cambia anualmente. No se debe asumir que todos los créditos del INVI se encuentran indexados a UMA: depende del contrato.'),
    ('Conceptos / FIDERE', 'FIDERE participa en la recuperación de determinados créditos del INVI. La cobranza y saldos deben verificarse con las fuentes originales.'),
    ('Conceptos / Simulación', 'Monte Carlo permite analizar miles de trayectorias hipotéticas con shocks económicos; no es una predicción real, ni una política de reestructuración.'),
    ('Conceptos / Datos', 'La cartera y los pagos individuales de esta aplicación son enteramente sintéticos. Los estados financieros agregados deben tratarse por separado.'),
]


def normalize(s):
    return ''.join(c for c in unicodedata.normalize('NFKD', s.lower()) if not unicodedata.combining(c))


def build_index(uploaded):
    pieces = list(BASE)
    for file in uploaded or []:
        if file.size > 10 * 1024 * 1024:
            continue
        try:
            pdf = PdfReader(BytesIO(file.getvalue()))
            for page_num, page in enumerate(pdf.pages[:80], start=1):
                words = (page.extract_text() or '').split()
                for start in range(0, len(words), 120):
                    chunk = ' '.join(words[start:start + 150])
                    if len(chunk) > 100:
                        pieces.append((f'{file.name}, p. {page_num}', chunk))
        except Exception:
            pass
    texts = [p[1] for p in pieces]
    vectorizer = TfidfVectorizer(strip_accents='unicode', ngram_range=(1, 2), min_df=1)
    matrix = vectorizer.fit_transform(texts)
    return pieces, vectorizer, matrix


def search(question, index, limit=2):
    pieces, vectorizer, matrix = index
    scores = cosine_similarity(vectorizer.transform([question]), matrix)[0]
    ranked = scores.argsort()[::-1][:limit]
    return [(pieces[i][0], pieces[i][1], float(scores[i])) for i in ranked if scores[i] >= .14]


def answer(question, role, row, payments, model, index, portfolio):
    from core import explain_case
    q = normalize(question)
    if re.search(r'\b(curp|domicilio|nombre completo|quien debe|identidad|datos personales)\b', q):
        return 'No presento datos personales de terceras personas. La demostración usa únicamente créditos ficticios.'
    if any(k in q for k in ['son reales', 'datos reales', 'sinteticos', 'fuentes de datos']):
        return 'Los créditos y pagos individuales son datos **sintéticos**. Los archivos PDF cargados se consultan por separado.'
    if any(k in q for k in ['monte carlo', 'simulacion', 'reestructuracion', 'escenario']):
        return 'Abre **Monte Carlo** para comparar escenarios. Los resultados son distribuciones hipotéticas, no propuestas contractuales autorizadas.'
    if any(k in q for k in ['pagado', 'pague', 'pagos del', 'historial mensual', 'cuanto pago', 'mes a mes']):
        return (f'Crédito simulado **{row["credito"]}**: pago programado ${row["mensualidad"]:,.0f} MXN por mes; '
                f'pagado en los 12 meses ${payments["pagado"].sum():,.0f} MXN. Consulta **Historial** para desglosarlo.')
    if any(k in q for k in ['modelo', 'riesgo', 'probabilidad', 'factores', 'prediccion']):
        if role != 'Analista':
            return 'No se muestran puntuaciones de riesgo de personas reales. Este modelo usa únicamente datos ficticios para fines académicos.'
        prob, impacts = explain_case(model, row)
        s = '; '.join(f'{name}: {value:+.2f}' for name, value in impacts[:3])
        return (f'Puntuación del **modelo sintético** para {row["credito"]}: {prob:.1%}. '
                f'Contribuciones aproximadas al log-odds: {s}. No implica causalidad ni confiabilidad para créditos reales.')
    if role == 'Analista' and any(k in q for k in ['cuantos creditos', 'total de creditos', 'saldo total', 'indicadores']):
        return f'Muestra de demostración: {len(portfolio):,} créditos y ${portfolio["saldo"].sum():,.0f} MXN en saldos ficticios.'
    found = search(question, index)
    if found:
        return '\n\n'.join(f'**{title}** (coincidencia textual {score:.2f}):\n> {text[:470]}{"…" if len(text)>470 else ""}' for title, text, score in found) + '\n\n*Fragmentos recuperados; revisa la fuente antes de concluir.*'
    return 'No encuentro información confiable en los documentos disponibles. Puedes cargar un PDF público o preguntar de otra manera.'
