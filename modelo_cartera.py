"""Evaluación académica de pagos futuros; NO modelo de solvencia ni scoring oficial."""
from __future__ import annotations
import numpy as np
import pandas as pd
import streamlit as st
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (accuracy_score, precision_score, recall_score, f1_score,
                             roc_auc_score, average_precision_score, brier_score_loss,
                             confusion_matrix, precision_recall_curve)
import plotly.express as px
import plotly.graph_objects as go

FEATURES_NUM = ['Mes #', 'Esperado MXN', 'cobertura_actual', 'cobertura_media_hasta_hoy',
                'faltante_acumulado_relativo', 'incompletos_hasta_hoy',
                'sin_pago_hasta_hoy', 'racha_sin_pago_hasta_hoy']
FEATURES_CAT = ['Programa']

def construir_ejemplos(movimientos):
    """Cada fila de mes t usa SOLO información conocida hasta t y etiqueta el mes t+1."""
    df=movimientos.copy().sort_values(['ID ficticio','Mes #'])
    for col in ('Pagado MXN','Esperado MXN','Mes #','Año'):
        df[col]=pd.to_numeric(df[col], errors='raise')
    if (df['Esperado MXN'] <= 0).any():
        raise ValueError('El importe esperado mensual debe ser positivo.')
    grupos=df.groupby('ID ficticio',sort=False)
    df['cobertura_actual']=(df['Pagado MXN']/df['Esperado MXN']).clip(lower=0)
    df['no_cubierta']=(df['Pagado MXN']+0.005 < df['Esperado MXN']).astype(int)
    df['sin_pago']=(df['Pagado MXN']<0.005).astype(int)
    df['esperado_acum']=grupos['Esperado MXN'].cumsum()
    df['pagado_acum']=grupos['Pagado MXN'].cumsum()
    df['cobertura_media_hasta_hoy']=df['pagado_acum']/df['esperado_acum']
    df['faltante_acumulado_relativo']=((df['esperado_acum']-df['pagado_acum']).clip(lower=0)/df['esperado_acum'])
    df['incompletos_hasta_hoy']=df.groupby('ID ficticio')['no_cubierta'].cumsum()
    df['sin_pago_hasta_hoy']=df.groupby('ID ficticio')['sin_pago'].cumsum()
    def racha(v):
        r=0; resultado=[]
        for x in v:
            r=r+1 if x else 0
            resultado.append(r)
        return pd.Series(resultado,index=v.index)
    df['racha_sin_pago_hasta_hoy']=df.groupby('ID ficticio',group_keys=False)['sin_pago'].apply(racha)
    df['objetivo_mes_siguiente']=df.groupby('ID ficticio')['no_cubierta'].shift(-1)
    df=df.dropna(subset=['objetivo_mes_siguiente']).copy()
    df['objetivo_mes_siguiente']=df['objetivo_mes_siguiente'].astype(int)
    return df

def nuevo_modelo(nombre):
    prep=ColumnTransformer([
        ('num',Pipeline([('fill',SimpleImputer(strategy='median')),('scale',StandardScaler())]),FEATURES_NUM),
        ('cat',OneHotEncoder(handle_unknown='ignore'),FEATURES_CAT)
    ])
    if nombre == 'Regresión logística':
        clf=LogisticRegression(max_iter=1500,random_state=42)
    else:
        clf=RandomForestClassifier(n_estimators=110,min_samples_leaf=12,max_depth=6,
                                   random_state=42,n_jobs=-1)
    return Pipeline([('prep',prep),('clf',clf)])

def medir(y, proba, umbral=0.5):
    pred=(np.asarray(proba)>=umbral).astype(int)
    y=np.asarray(y).astype(int)
    metrics={'Exactitud':accuracy_score(y,pred),
             'Precisión':precision_score(y,pred,zero_division=0),
             'Recall':recall_score(y,pred,zero_division=0),
             'F1':f1_score(y,pred,zero_division=0),
             'Brier (menor mejor)':brier_score_loss(y,proba)}
    if len(set(y))>1:
        metrics['ROC-AUC']=roc_auc_score(y,proba)
        metrics['PR-AUC']=average_precision_score(y,proba)
    return metrics, confusion_matrix(y,pred,labels=[0,1])

@st.cache_resource(show_spinner='Evaluando comportamiento de pagos con separación temporal...')
def entrenar(hash_de_datos, _movimientos):
    d=construir_ejemplos(_movimientos)
    tr20=d[d['Año']==2020]; val21=d[d['Año']==2021]; train=d[d['Año'].isin([2020,2021])]; test=d[d['Año']==2023]
    if min(map(len,[tr20,val21,test]))<50:
        raise ValueError('Faltan registros suficientes de 2020, 2021 y 2023.')
    usados=FEATURES_NUM+FEATURES_CAT
    candidatos={}
    for name in ('Regresión logística','Bosque aleatorio'):
        modelo=nuevo_modelo(name)
        modelo.fit(tr20[usados],tr20['objetivo_mes_siguiente'])
        p=modelo.predict_proba(val21[usados])[:,1]
        candidatos[name]=brier_score_loss(val21['objetivo_mes_siguiente'],p)
    nombre=min(candidatos,key=candidatos.get)
    definitivo=nuevo_modelo(nombre)
    definitivo.fit(train[usados],train['objetivo_mes_siguiente'])
    prob=definitivo.predict_proba(test[usados])[:,1]
    base=test['no_cubierta'].astype(float).values  # repetir estado actual para mes siguiente
    metricas,cm=medir(test['objetivo_mes_siguiente'],prob)
    referencia,_=medir(test['objetivo_mes_siguiente'],base)
    predictions=test[['Año','Mes #','ID ficticio','objetivo_mes_siguiente','no_cubierta']].copy()
    predictions['Probabilidad modelo']=prob
    predictions['Resultado predicho']=(prob>=0.5).astype(int)
    return {'seleccion':nombre,'seleccion_brier':candidatos,'metrics':metricas,'baseline':referencia,
            'confusion':cm,'pred':predictions,'n_entrenamiento':len(train),
            'n_prueba':len(test),'tasa_positivos':float(test['objetivo_mes_siguiente'].mean())}

def mostrar_analitica(movimientos, fingerprint):
    st.subheader('🏦 Laboratorio de comportamiento de pagos')
    st.info('Este apartado utiliza **únicamente expedientes sintéticos**. Predice si la cuota del **mes siguiente** '
            'quedará incompleta en los datos de práctica, no el impago de un crédito real ni la aprobación de un préstamo.')
    result=entrenar(fingerprint,movimientos)
    st.caption('Entrenamiento: 2020 y 2021 · Elección de algoritmo con validación 2021 entrenando en 2020 · '
               'Evaluación final exclusivamente en 2023 · Sin utilizar información de meses futuros como variables.')
    c1,c2,c3,c4=st.columns(4)
    c1.metric('ROC-AUC',f"{result['metrics'].get('ROC-AUC',float('nan')):.3f}")
    c2.metric('Recall',f"{result['metrics']['Recall']:.1%}")
    c3.metric('Precisión',f"{result['metrics']['Precisión']:.1%}")
    c4.metric('Brier (menor mejor)',f"{result['metrics']['Brier (menor mejor)']:.3f}")
    st.write(f"**Algoritmo elegido con validación previa:** {result['seleccion']}. "
             f"Se evaluaron **{result['n_prueba']}** mensualidades en 2023; "
             f"{result['tasa_positivos']:.1%} tuvieron la mensualidad siguiente incompleta.")
    a,b=st.columns([1,1])
    with a:
        fig=px.imshow(result['confusion'],x=['Predicha completa','Predicha incompleta'],
                      y=['Real completa','Real incompleta'],text_auto=True,aspect='auto',
                      color_continuous_scale='RdPu',title='Matriz de confusión (umbral 50%)')
        st.plotly_chart(fig,use_container_width=True)
    with b:
        tabla=pd.DataFrame({'Indicador':list(result['metrics'].keys()),
            'Modelo':[result['metrics'][k] for k in result['metrics']],
            'Referencia simple':[result['baseline'].get(k,float('nan')) for k in result['metrics']]})
        st.dataframe(tabla.style.format({'Modelo':'{:.3f}','Referencia simple':'{:.3f}'}),
                     use_container_width=True,hide_index=True)
    pred=result['pred'].copy()
    pred['Rango']=pd.cut(pred['Probabilidad modelo'],bins=[-0.01,.2,.4,.6,.8,1.01],
                         labels=['0–20%','20–40%','40–60%','60–80%','80–100%'])
    agr=pred.groupby('Rango',observed=True).agg(Ejemplos=('objetivo_mes_siguiente','size'),
        Frecuencia_observada=('objetivo_mes_siguiente','mean'),
        Probabilidad_media=('Probabilidad modelo','mean')).reset_index()
    fig=go.Figure()
    fig.add_trace(go.Scatter(x=[0,1],y=[0,1],mode='lines',name='Referencia ideal',line=dict(dash='dash')))
    fig.add_trace(go.Scatter(x=agr['Probabilidad_media'],y=agr['Frecuencia_observada'],
                             mode='markers+lines',marker=dict(size=12),name='Datos de prueba'))
    fig.update_layout(title='Calibración: predicción frente a frecuencia observada',
        xaxis_title='Probabilidad estimada',yaxis_title='Frecuencia de cuotas incompletas',
        xaxis_range=[0,1],yaxis_range=[0,1],height=380)
    st.plotly_chart(fig,use_container_width=True)
    with st.expander('Interpretación, límites y controles'):
        st.write('**Recall:** de las cuotas que terminaron incompletas, cuántas anticipó el modelo. '
                 '**Precisión:** de las alertas generadas, cuántas terminaron incompletas. '
                 '**Brier:** compara las probabilidades con los resultados. '
                 '**La referencia simple** supone que el próximo mes tendrá el mismo estado que el actual.')
        st.write('Los registros son generados para prácticas, y 2022 no está en el archivo. '
                 'No hay información sobre situación real, empleo, solvencia, amortizaciones ni condiciones contractuales. '
                 'Este sistema NO debe utilizarse para decidir créditos, cobros, penalizaciones o tratamiento de personas.')
