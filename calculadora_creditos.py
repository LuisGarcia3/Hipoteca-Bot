"""Amortización de cuota fija para explorar solicitudes de crédito.

No representa condiciones contractuales ni ofrece una evaluación crediticia.
"""
from __future__ import annotations
from dataclasses import dataclass
import re
import unicodedata
import pandas as pd

@dataclass(frozen=True)
class Condiciones:
    monto: float
    plazo_anios: int
    tasa_anual_pct: float
    descuento_capital_pct: float = 0.0
    descuento_tasa_pp: float = 0.0
    enganche_pct: float = 0.0
    costo_mensual_adicional: float = 0.0


def calcular(cond: Condiciones):
    if not 1_000 <= cond.monto <= 50_000_000:
        raise ValueError('El monto debe estar entre $1,000 y $50,000,000.')
    if not 1 <= cond.plazo_anios <= 40:
        raise ValueError('El plazo debe estar entre 1 y 40 años.')
    if not 0 <= cond.tasa_anual_pct <= 40:
        raise ValueError('La tasa anual debe estar entre 0 % y 40 %.')
    if not 0 <= cond.enganche_pct < 100 or not 0 <= cond.descuento_capital_pct < 100:
        raise ValueError('El enganche y el descuento deben ser porcentajes entre 0 y 99 %.')
    if not 0 <= cond.descuento_tasa_pp <= cond.tasa_anual_pct:
        raise ValueError('La reducción de tasa no puede superar la tasa original.')
    if cond.costo_mensual_adicional < 0:
        raise ValueError('Los costos adicionales no pueden ser negativos.')

    enganche = cond.monto * cond.enganche_pct / 100
    despues_enganche = cond.monto - enganche
    rebaja = despues_enganche * cond.descuento_capital_pct / 100
    capital = despues_enganche - rebaja
    tasa_efectiva = cond.tasa_anual_pct - cond.descuento_tasa_pp
    i = tasa_efectiva / 1200
    n = cond.plazo_anios * 12
    if i == 0:
        cuota = capital / n
    else:
        cuota = capital * i / (1 - (1 + i) ** (-n))
    cuota_total = cuota + cond.costo_mensual_adicional

    registros = []
    saldo = capital
    intereses = 0.0
    for periodo in range(1, n + 1):
        interes = saldo * i
        amortizacion = min(saldo, max(0.0, cuota - interes))
        if periodo == n:
            amortizacion = saldo
        pago_credito = amortizacion + interes
        saldo = max(0.0, saldo - amortizacion)
        intereses += interes
        registros.append({
            'Mes': periodo,
            'Pago crédito MXN': round(pago_credito, 2),
            'Interés MXN': round(interes, 2),
            'Abono a capital MXN': round(amortizacion, 2),
            'Costo adicional MXN': round(cond.costo_mensual_adicional, 2),
            'Pago total MXN': round(pago_credito + cond.costo_mensual_adicional, 2),
            'Saldo pendiente MXN': round(saldo, 2),
        })
    tabla = pd.DataFrame(registros)
    resumen = {
        'monto_solicitado': cond.monto,
        'enganche': enganche,
        'descuento_capital': rebaja,
        'capital_financiado': capital,
        'tasa_aplicada': tasa_efectiva,
        'mensualidad_credito': cuota,
        'mensualidad_total': cuota_total,
        'intereses_totales': intereses,
        'costos_adicionales_totales': cond.costo_mensual_adicional * n,
        'total_financiado_pagado': capital + intereses + cond.costo_mensual_adicional * n,
        'desembolso_incluido_enganche': cond.monto - rebaja + intereses + cond.costo_mensual_adicional * n,
        'numero_pagos': n,
    }
    return resumen, tabla


def normalizar(t):
    t = unicodedata.normalize('NFD', t.lower())
    return ''.join(x for x in t if unicodedata.category(x) != 'Mn')


def responder_cotizacion(pregunta, contexto):
    """Reconoce peticiones de cotización; no inventa una tasa cuando no se indica."""
    q = normalizar(pregunta)
    indicadores = ['si pido', 'si solicito', 'prestamo de', 'credito de', 'cuanto pagaria',
                   'cuanto pagare', 'cotiza', 'cotizacion', 'calcula mi credito',
                   'cuanto seria la mensualidad', 'quiero pedir', 'quiero solicitar']
    if not any(t in q for t in indicadores):
        return None

    numeros = re.findall(r'(?:\$\s*)?(\d[\d,.]*)(?:\s*(mil|millones?))?', q)
    monto = None
    for numero, escala in numeros:
        try:
            s = numero.replace(',', '')
            val = float(s)
            if escala.startswith('millon'):
                val *= 1_000_000
            elif escala == 'mil':
                val *= 1_000
            if val >= 1000:
                monto = val
                break
        except ValueError:
            pass
    anos_match = re.search(r'\b(?:a|en|durante|plazo de)\s*(\d{1,2})\s*anos\b', q)
    tasa_match = re.search(r'(\d{1,2}(?:[.,]\d+)?)\s*\%\s*(?:de\s*)?(?:interes|tasa|anual)', q)
    if not tasa_match:
        tasa_match = re.search(r'(?:tasa|interes)\s*(?:de\s*)?(\d{1,2}(?:[.,]\d+)?)\s*\%', q)
    plazo = int(anos_match.group(1)) if anos_match else contexto.get('plazo_cotizacion')
    tasa = float(tasa_match.group(1).replace(',', '.')) if tasa_match else contexto.get('tasa_cotizacion')
    if monto is not None:
        contexto['monto_cotizacion'] = monto
    monto = monto or contexto.get('monto_cotizacion')
    if plazo:
        contexto['plazo_cotizacion'] = plazo
    if tasa is not None:
        contexto['tasa_cotizacion'] = tasa
    if monto is None:
        return '¡Con gusto! ¿Qué cantidad quiere solicitar? Por ejemplo: «Quiero pedir $300,000 a 15 años con tasa del 8 % anual».'
    if plazo is None or tasa is None:
        faltan = []
        if plazo is None:
            faltan.append('el plazo en años')
        if tasa is None:
            faltan.append('la tasa de interés anual')
        return f'Puedo calcular una mensualidad para **${monto:,.0f} MXN**. Necesito conocer ' + ' y '.join(faltan) + '. También puede ir a la pestaña **Calculadora de crédito** y elegir valores de ejemplo.'
    try:
        res, _ = calcular(Condiciones(monto=monto, plazo_anios=plazo, tasa_anual_pct=tasa))
    except ValueError as exc:
        return str(exc)
    return (f'Para un crédito de **${monto:,.0f} MXN**, a **{plazo} años** y con una tasa fija de ejemplo de **{tasa:g} % anual**, '
            f'la mensualidad aproximada sería **${res["mensualidad_credito"]:,.2f} MXN**. '
            f'En {res["numero_pagos"]} pagos, los intereses sumarían aproximadamente **${res["intereses_totales"]:,.2f} MXN**. '
            'No incluye seguros ni comisiones. Es un cálculo orientativo, no una oferta ni una condición oficial del INVI.')
