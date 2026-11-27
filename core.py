"""Synthetic demo portfolio and interpretable baseline, never real underwriting."""
from pathlib import Path
import sqlite3
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, roc_auc_score, confusion_matrix

FEATURES_NUM = ['ingreso', 'saldo', 'mensualidad', 'atrasos_12m', 'antiguedad_meses', 'carga']
FEATURES_CAT = ['programa', 'denominacion']
FEATURES = FEATURES_NUM + FEATURES_CAT


def generate_portfolio(n=1000, seed=2026):
    rng = np.random.default_rng(seed)
    ingreso = rng.integers(5500, 36000, n)
    saldo = rng.integers(50000, 650000, n)
    mensualidad = np.maximum(300, (saldo / rng.integers(100, 300, n)).round()).astype(int)
    carga = mensualidad / ingreso
    programa = rng.choice(['Mejoramiento', 'Vivienda en Conjunto', 'Otro (demo)'], n, p=[.56, .34, .10])
    denominacion = rng.choice(['Pesos', 'UMA hipotética', 'Por verificar'], n, p=[.65, .25, .10])
    antiguedad = rng.integers(6, 240, n)
    # Past monthly-payment observations are generated BEFORE the future outcome.
    past_p = np.clip(.04 + .19 * np.maximum(carga - .20, 0) + .025 * (ingreso < 11000), .01, .60)
    paid = rng.random((n, 12)) >= past_p[:, None]
    partial = (rng.random((n, 12)) < .11) & paid
    amount = np.where(paid, mensualidad[:, None] * np.where(partial, .5, 1.), 0).round(2)
    atrasos = (amount < mensualidad[:, None]).sum(axis=1).astype(int)
    # Future six-month delinquency is an independent generated label, correlated with observed history.
    logits = -3.7 + .25 * atrasos + 2.4 * np.maximum(carga - .20, 0) + .32 * (ingreso < 11000)
    future_p = 1 / (1 + np.exp(-logits))
    target = rng.binomial(1, future_p)
    datos = pd.DataFrame({
        'credito': [f'DEMO-{i:05d}' for i in range(1, n + 1)],
        'ingreso': ingreso, 'saldo': saldo, 'mensualidad': mensualidad,
        'atrasos_12m': atrasos, 'antiguedad_meses': antiguedad,
        'carga': carga, 'programa': programa, 'denominacion': denominacion,
        'incumplimiento_futuro_demo': target
    })
    months = pd.period_range('2025-01', periods=12, freq='M').astype(str)
    historial = pd.DataFrame({
        'credito': np.repeat(datos['credito'].to_numpy(), 12),
        'mes': np.tile(months, n),
        'programado': np.repeat(mensualidad, 12),
        'pagado': amount.reshape(-1)
    })
    historial['diferencia'] = (historial['programado'] - historial['pagado']).round(2)
    return datos, historial


def fit_model(datos):
    y = datos['incumplimiento_futuro_demo']
    if y.nunique() < 2:
        raise ValueError('La variable objetivo necesita dos clases; aumenta el tamaño de la muestra.')
    indices = np.arange(len(datos))
    train, test = train_test_split(indices, test_size=.25, random_state=42, stratify=y)
    transformer = ColumnTransformer([
        ('num', StandardScaler(), FEATURES_NUM),
        ('cat', OneHotEncoder(handle_unknown='ignore'), FEATURES_CAT)
    ])
    model = Pipeline([('pre', transformer), ('clf', LogisticRegression(max_iter=2500, class_weight='balanced'))])
    model.fit(datos.iloc[train][FEATURES], y.iloc[train])
    prediction = model.predict(datos.iloc[test][FEATURES])
    score = model.predict_proba(datos.iloc[test][FEATURES])[:, 1]
    actual = y.iloc[test]
    metrics = dict(accuracy=accuracy_score(actual, prediction), precision=precision_score(actual, prediction, zero_division=0),
                   recall=recall_score(actual, prediction, zero_division=0), f1=f1_score(actual, prediction, zero_division=0),
                   auc=roc_auc_score(actual, score), n_test=len(test), events=int(actual.sum()))
    cm = confusion_matrix(actual, prediction, labels=[0, 1])
    return model, metrics, cm


def explain_case(model, row):
    X = pd.DataFrame([row[FEATURES].to_dict()])
    transformed = model.named_steps['pre'].transform(X)
    vec = transformed.toarray()[0] if hasattr(transformed, 'toarray') else np.asarray(transformed)[0]
    names = model.named_steps['pre'].get_feature_names_out()
    coefficients = model.named_steps['clf'].coef_[0]
    effects = sorted(zip(names, vec * coefficients), key=lambda z: abs(z[1]), reverse=True)
    return float(model.predict_proba(X)[0, 1]), [(str(k).split('__')[-1], float(v)) for k, v in effects[:5]]


def save_sqlite(datos, historial, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as con:
        datos.to_sql('creditos_demo', con, index=False, if_exists='replace')
        historial.to_sql('pagos_demo', con, index=False, if_exists='replace')
    return path
