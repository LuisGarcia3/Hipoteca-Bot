"""Panel complementario para HipotecaBot INVI.

Información institucional agregada y simulación individual SIEMPRE separadas.
Los datos clasificados como oficiales en el Excel requieren cotejo con los informes fuente.
"""
from __future__ import annotations
import io
import re
from pathlib import Path
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, precision_score, recall_score, f1_score,
                             roc_auc_score, confusion_matrix, roc_curve)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ARCHIVO = Path(__file__).resolve().parent / 'datos' / 'INVI_datos_2020_2021_2023.xlsx'
MESES = ['Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo', 'Junio',
         'Julio', 'Agosto', 'Septiembre', 'Octubre', 'Noviembre', 'Diciembre']


@st.cache_data(show_spinner=False)
def leer_libro(contenido: bytes) -> dict:
    resultado = {}
    mapas = {'meses':'OFICIAL MESES', 'carteras':'OFICIAL CARTERAS',
             'pagos':'SIM PAGOS', 'creditos':'SIM CREDITOS', 'fuentes':'FUENTES'}
    for clave, hoja in mapas.items():
        resultado[clave] = pd.read_excel(io.BytesIO(contenido), sheet_name=hoja, header=4)
        resultado[clave].columns = resultado[clave].columns.astype(str).str.strip()
        resultado[clave] = resultado[clave].dropna(how='all')
    for clave in ('meses', 'carteras', 'pagos', 'creditos', 'fuentes'):
        resultado[clave]['Año'] = pd.to_numeric(resultado[clave]['Año'], errors='coerce')
        resultado[clave] = resultado[clave].dropna(subset=['Año']).copy()
        resultado[clave]['Año'] = resultado[clave]['Año'].astype(int)
    for campo in ['Recuperación MXN', 'Mes #']:
        resultado['meses'][campo] = pd.to_numeric(resultado['meses'][campo], errors='coerce')
    for campo in ['Monto cartera MXN', 'Acreditados']:
        resultado['carteras'][campo] = pd.to_numeric(resultado['carteras'][campo], errors='coerce')
    for campo in ['Mes #', 'Esperado MXN', 'Pagado MXN', 'Meses seguidos $0']:
        resultado['pagos'][campo] = pd.to_numeric(resultado['pagos'][campo], errors='coerce')
    for campo in ['Ingreso mensual MXN', 'Pago esperado MXN', 'Saldo inicial ficticio', 'Carga de pago']:
        resultado['creditos'][campo] = pd.to_numeric(resultado['creditos'][campo], errors='coerce')
    return resultado


def dinero(v):
    return f'${float(v):,.2f} MXN'


def comprobar(libro):
    esperado = {'meses':['Año','Mes #','Mes','Recuperación MXN'],
                'carteras':['Año','Programa','Monto cartera MXN','Acreditados'],
                'pagos':['Año','Mes #','ID ficticio','Esperado MXN','Pagado MXN'],
                'creditos':['Año','ID FICTICIO','Ingreso mensual MXN','Pago esperado MXN']}
    for clave, columnas in esperado.items():
        ausentes = sorted(set(columnas)-set(libro[clave].columns))
        if ausentes:
            raise ValueError(f'La hoja {clave} necesita las columnas: {", ".join(ausentes)}')
    if libro['meses'].duplicated(['Año','Mes #']).any():
        raise ValueError('Hay meses duplicados en OFICIAL MESES; revisar el Excel.')
    if libro['pagos'].duplicated(['Año','ID ficticio','Mes #']).any():
        raise ValueError('Hay pagos simulados duplicados por expediente/mes.')


def vista_resumen(L):
    st.subheader('Cartera y recuperación reportadas en el archivo')
    st.caption('Fuente: hojas OFICIAL MESES y OFICIAL CARTERAS. Son valores agregados, no pagos individuales. Cotejar con informes del INVI antes de publicar conclusiones.')
    anios = sorted(set(L['meses']['Año']).intersection(L['carteras']['Año']))
    seleccion = st.selectbox('Ejercicio', anios, index=len(anios)-1, key='invi_ejercicio')
    m = L['meses'].query('Año == @seleccion').sort_values('Mes #')
    c = L['carteras'].query('Año == @seleccion')
    cols = st.columns(3)
    cols[0].metric('Recuperación anual', dinero(m['Recuperación MXN'].sum()))
    cols[1].metric('Acreditados reportados', f'{int(c["Acreditados"].sum()):,}')
    cols[2].metric('Monto de cartera', dinero(c['Monto cartera MXN'].sum()))
    fig = px.bar(m, x='Mes', y='Recuperación MXN', title=f'Recuperación mensual reportada · {seleccion}',
                 category_orders={'Mes': MESES}, labels={'Recuperación MXN':'Recuperación (MXN)'})
    fig.update_layout(xaxis_tickangle=-40)
    st.plotly_chart(fig, use_container_width=True)
    prog = px.bar(c, x='Programa', y='Monto cartera MXN', title='Monto de cartera por programa',
                  labels={'Monto cartera MXN':'Monto de cartera (MXN)'})
    st.plotly_chart(prog, use_container_width=True)
    st.dataframe(c[['Programa','Acreditados','Monto cartera MXN']], use_container_width=True, hide_index=True)
    st.download_button('Descargar recuperación agregada CSV', m.to_csv(index=False).encode('utf-8-sig'),
                       f'invi_recuperacion_{seleccion}.csv', 'text/csv')


def vista_seguimiento(L):
    st.subheader('Seguimiento mensual')
    modo = st.radio('¿Qué información quieres analizar?', ['Recuperación agregada reportada', 'Pagos individuales de demostración'],
                    horizontal=True, key='invi_modo_seg')
    if modo.startswith('Recuperación'):
        m = L['meses'].copy().sort_values(['Año','Mes #'])
        anios = st.multiselect('Comparar años', sorted(m['Año'].unique()), default=sorted(m['Año'].unique()), key='invi_anios_seg')
        m = m[m['Año'].isin(anios)]
        if m.empty:
            st.info('Selecciona al menos un año.'); return
        m['Año gráfico'] = m['Año'].astype(str)
        fig = px.line(m, x='Mes #', y='Recuperación MXN', color='Año gráfico', markers=True,
                      title='Evolución mensual de recuperación', labels={'Mes #':'Mes', 'Recuperación MXN':'Recuperación (MXN)', 'Año gráfico':'Año'})
        fig.update_xaxes(tickvals=list(range(1,13)), ticktext=MESES)
        st.plotly_chart(fig, use_container_width=True)
        piv = m.pivot_table(index='Mes #', columns='Año', values='Recuperación MXN', aggfunc='sum').reindex(range(1,13))
        piv.index = MESES
        st.dataframe(piv.style.format('${:,.2f}', na_rep='—'), use_container_width=True)
        st.caption('No es posible deducir de estos importes cuántos acreditados pagaron, dejaron de pagar o reanudaron pagos.')
    else:
        st.warning('Vista de DEMOSTRACIÓN: los estados de pago son simulados. No corresponden a acreditados reales.')
        df = L['pagos'].copy()
        anio = st.selectbox('Año de simulación', sorted(df['Año'].unique()), key='invi_segui_anio')
        df = df[df['Año']==anio]
        estado = df.groupby(['Mes #','Estado']).size().reset_index(name='Registros')
        fig = px.bar(estado,x='Mes #',y='Registros',color='Estado',barmode='stack',
                     title=f'Estado de los pagos ficticios · {anio}')
        fig.update_xaxes(tickvals=list(range(1,13)),ticktext=MESES)
        st.plotly_chart(fig,use_container_width=True)
        ids = sorted(df['ID ficticio'].dropna().unique())
        if ids:
            ident = st.selectbox('Expediente ficticio',ids,key='invi_exp_id')
            dfi = df[df['ID ficticio']==ident].sort_values('Mes #')
            st.dataframe(dfi[['Mes','Esperado MXN','Pagado MXN','Estado','Meses seguidos $0']],
                         use_container_width=True,hide_index=True)


def dataset_evaluacion(L):
    """X se deriva solo de meses 1–6; y se deriva solo de meses 7–12.
    Cada ID se conserva como una sola fila (sin contaminación entre períodos).
    """
    pagos = L['pagos'].copy()
    creditos = L['creditos'].copy()
    obs = []
    for (anio, cid), g in pagos.groupby(['Año', 'ID ficticio'], sort=False):
        g = g.sort_values('Mes #')
        primero = g[g['Mes #'].between(1,6)]
        futuro = g[g['Mes #'].between(7,12)]
        if len(primero)!=6 or len(futuro)!=6:
            continue
        cero = (primero['Pagado MXN'].fillna(0)<=0).to_numpy()
        cero_futuro = (futuro['Pagado MXN'].fillna(0)<=0).to_numpy()
        racha = 0; maxima = 0
        for z in cero:
            racha = racha+1 if z else 0
            maxima = max(maxima, racha)
        total_esperado = primero['Esperado MXN'].sum()
        cobertura = primero['Pagado MXN'].sum()/total_esperado if total_esperado>0 else 0
        obs.append({'Año':int(anio),'ID FICTICIO':cid,
                    'meses_sin_pago_iniciales':int(cero.sum()),
                    'racha_sin_pago_inicial':int(maxima),
                    'cobertura_inicial':float(cobertura),
                    'incumplimiento_futuro_simulado':int(cero_futuro.sum()>=2)})
    objetivo = pd.DataFrame(obs)
    if objetivo.empty:
        return objetivo
    todo = objetivo.merge(creditos,on=['Año','ID FICTICIO'],how='inner',validate='one_to_one')
    return todo


@st.cache_data(show_spinner=False)
def evaluar_modelo(dataset: pd.DataFrame):
    Xcols = ['Ingreso mensual MXN','Pago esperado MXN','Saldo inicial ficticio','Programa ficticio',
             'meses_sin_pago_iniciales','racha_sin_pago_inicial','cobertura_inicial']
    num = [x for x in Xcols if x!='Programa ficticio']
    cat = ['Programa ficticio']
    if len(dataset)<30:
        raise ValueError('Hay menos de 30 expedientes aptos para evaluar.')
    train = dataset[dataset['Año'].isin([2020,2021])]
    test = dataset[dataset['Año']==2023]
    if len(train)<25 or len(test)<20 or train['incumplimiento_futuro_simulado'].nunique()<2:
        raise ValueError('No hay suficientes registros/clases para una prueba temporal 2020–2021 vs 2023.')
    Xtr=train[Xcols]; ytr=train['incumplimiento_futuro_simulado']
    Xte=test[Xcols]; yte=test['incumplimiento_futuro_simulado']
    pre=ColumnTransformer([
        ('n',Pipeline([('imputer',SimpleImputer(strategy='median')),('scale',StandardScaler())]),num),
        ('c',Pipeline([('imputer',SimpleImputer(strategy='most_frequent')),
                      ('ohe',OneHotEncoder(handle_unknown='ignore'))]),cat)])
    modelo=Pipeline([('pre',pre),('clf',LogisticRegression(max_iter=2000,class_weight='balanced',random_state=42))])
    modelo.fit(Xtr,ytr)
    pred=modelo.predict(Xte)
    prob=modelo.predict_proba(Xte)[:,1]
    met={'accuracy':accuracy_score(yte,pred),'precision':precision_score(yte,pred,zero_division=0),
         'recall':recall_score(yte,pred,zero_division=0),'f1':f1_score(yte,pred,zero_division=0),
         'auc':roc_auc_score(yte,prob) if yte.nunique()==2 else None,
         'n_train':len(train),'n_test':len(test),'positivos_test':int(yte.sum()),
         'matriz':confusion_matrix(yte,pred,labels=[0,1]).tolist(),
         'y_test':yte.tolist(),'prob':prob.tolist()}
    return met


def vista_modelo(L):
    st.subheader('Evaluación del modelo de clasificación · demostración')
    st.warning('La evaluación utiliza exclusivamente créditos y pagos SIMULADOS. Los montos oficiales agregados no permiten validar predicciones individuales.')
    st.markdown('**Pregunta del modelo:** usando los meses 1 a 6, ¿habrá dos o más meses sin pago durante los meses 7 a 12?')
    st.caption('Entrenamiento: expedientes sintéticos 2020 y 2021. Prueba temporal separada: expedientes sintéticos 2023. No se usan como predictores los pagos del futuro.')
    d=dataset_evaluacion(L)
    try:
        r=evaluar_modelo(d)
    except ValueError as e:
        st.error(str(e)); return
    a,b,c,d1,e=st.columns(5)
    a.metric('Exactitud',f'{r["accuracy"]:.1%}')
    b.metric('Precisión',f'{r["precision"]:.1%}')
    c.metric('Sensibilidad',f'{r["recall"]:.1%}')
    d1.metric('F1',f'{r["f1"]:.1%}')
    e.metric('ROC-AUC',f'{r["auc"]:.3f}' if r['auc'] is not None else 'No disponible')
    st.caption(f'Train: {r["n_train"]} casos · Test: {r["n_test"]} casos · Positivos en test: {r["positivos_test"]}.')
    iz,de=st.columns(2)
    with iz:
        mat=np.array(r['matriz'])
        fig=px.imshow(mat,text_auto=True,x=['Predice 0','Predice 1'],y=['Real 0','Real 1'],
                      title='Matriz de confusión',labels={'color':'Casos'},color_continuous_scale='Blues')
        st.plotly_chart(fig,use_container_width=True)
    with de:
        if r['auc'] is not None:
            fpr,tpr,_=roc_curve(r['y_test'],r['prob'])
            fig=go.Figure()
            fig.add_trace(go.Scatter(x=fpr,y=tpr,mode='lines',name='Clasificador'))
            fig.add_trace(go.Scatter(x=[0,1],y=[0,1],mode='lines',name='Azar',line=dict(dash='dash')))
            fig.update_layout(title='Curva ROC',xaxis_title='Falsos positivos',yaxis_title='Verdaderos positivos')
            st.plotly_chart(fig,use_container_width=True)
    st.info('Interpretación: accuracy mide aciertos totales; precision, qué parte de las alertas es correcta; recall, qué parte de los casos positivos se detecta. F1 equilibra precision y recall. Estos resultados no estiman riesgo real.')


def simular_mc(saldo, ingreso, cuota, tasa_anual, vol, shock_prob, descuento, n=1500, seed=48, horizonte=12):
    """Escenarios comparables con exactamente las mismas perturbaciones aleatorias.
    'Tres mensualidades insuficientes' es un indicador hipotético, no una mora observada.
    """
    rng=np.random.default_rng(seed)
    variaciones=np.maximum(0.25,rng.normal(1,vol,size=(n,horizonte)))
    shocks=rng.random((n,horizonte))<shock_prob
    ingresos=ingreso*variaciones*np.where(shocks,0.70,1.0)
    resultados=[]
    for nombre,reduccion in [('Cuota actual',0),('Cuota 15% menor',0.15),('Cuota 25% menor',0.25)]:
        pago_obj=cuota*(1-reduccion)
        deuda=np.full(n,float(saldo))
        atrasos=np.zeros(n,dtype=int)
        cobros=np.zeros(n)
        saldo_tray=[]
        for t in range(horizonte):
            capacidad=0.30*ingresos[:,t]
            deuda=deuda*(1+tasa_anual/1200)
            pagado=np.minimum(deuda,np.minimum(pago_obj,capacidad))
            insuf=(pagado+0.01<pago_obj)&(deuda>pagado+0.01)
            atrasos+=insuf.astype(int)
            deuda=np.maximum(0,deuda-pagado)
            cobros+=pagado
            saldo_tray.append(deuda.copy())
        resultados.append({'escenario':nombre,'cuota':pago_obj,
                           'pct_3_meses_insuficientes':float(np.mean(atrasos>=3)),
                           'cobranza_media':float(cobros.mean()),
                           'saldo_final_medio':float(deuda.mean()),
                           'saldo_final_p90':float(np.quantile(deuda,.9)),
                           'serie_p50':np.median(np.array(saldo_tray),axis=1).tolist()})
    return resultados


def vista_montecarlo(L):
    st.subheader('Simulación Monte Carlo, paso a paso')
    st.caption('Prueba de sensibilidad totalmente hipotética. La cuota reducida no implica una oferta, política ni aprobación del INVI.')
    st.markdown('**1. Selecciona un ejemplo ficticio o introduce tus cantidades**')
    base=L['creditos'].iloc[0]
    sugerido=st.checkbox('Usar como punto de partida el primer expediente SIMULADO',value=True,key='invi_usar_ejemplo')
    c1,c2,c3=st.columns(3)
    ingreso=c1.number_input('Ingreso mensual (MXN)',min_value=1000.,max_value=1000000.,
                            value=float(base['Ingreso mensual MXN']) if sugerido else 15000.,step=500.,key='invi_mc_ingreso')
    saldo=c2.number_input('Saldo inicial (MXN)',min_value=1000.,max_value=100000000.,
                          value=float(base['Saldo inicial ficticio']) if sugerido else 250000.,step=1000.,key='invi_mc_saldo')
    cuota=c3.number_input('Mensualidad (MXN)',min_value=100.,max_value=1000000.,
                          value=float(base['Pago esperado MXN']) if sugerido else 2500.,step=100.,key='invi_mc_cuota')
    with st.expander('2. Opciones avanzadas (supuestos editables)',expanded=False):
        tasa=st.slider('Tasa nominal anual supuesta (%)',0.0,25.0,0.0,0.5,key='invi_mc_tasa')
        vol=st.slider('Variación mensual del ingreso (%)',0,50,10,1,key='invi_mc_vol')/100
        shock=st.slider('Probabilidad mensual de reducción extraordinaria del ingreso (%)',0,50,5,1,key='invi_mc_shock')/100
        n=st.select_slider('Número de trayectorias',options=[500,1000,1500,3000,5000],value=1500,key='invi_mc_n')
    st.markdown('**3. Compara las alternativas**')
    resultados=simular_mc(saldo,ingreso,cuota,tasa,vol,shock,0,n=n)
    resumen=pd.DataFrame([{k:v for k,v in r.items() if k!='serie_p50'} for r in resultados])
    nombres={'escenario':'Escenario','cuota':'Cuota objetivo (MXN)',
             'pct_3_meses_insuficientes':'Frecuencia ≥3 meses insuficientes',
             'cobranza_media':'Pago acumulado medio (MXN)',
             'saldo_final_medio':'Saldo final medio (MXN)',
             'saldo_final_p90':'Saldo final P90 (MXN)'}
    st.dataframe(resumen.rename(columns=nombres).style.format({
        'Cuota objetivo (MXN)':'${:,.2f}','Frecuencia ≥3 meses insuficientes':'{:.1%}',
        'Pago acumulado medio (MXN)':'${:,.2f}','Saldo final medio (MXN)':'${:,.2f}',
        'Saldo final P90 (MXN)':'${:,.2f}'}),use_container_width=True,hide_index=True)
    figura=go.Figure()
    for r in resultados:
        figura.add_trace(go.Scatter(x=list(range(1,13)),y=r['serie_p50'],
                                    name=r['escenario'],mode='lines+markers'))
    figura.update_layout(title='Saldo mediano proyectado · 12 meses',
                          xaxis_title='Mes',yaxis_title='Saldo (MXN)')
    st.plotly_chart(figura,use_container_width=True)
    st.info('Lectura sencilla: bajar la mensualidad facilita cubrirla bajo estos supuestos, pero normalmente deja más saldo pendiente. Se supone que como máximo 30% del ingreso puede destinarse al pago; los shocks reducen el ingreso 30%. No se han calibrado contra datos de mora del INVI.')


def responder_consulta(pregunta,L):
    txt=pregunta.lower().strip()
    # No inventar consultas sobre expedientes reales individuales.
    if any(x in txt for x in ['quién dejó de pagar','quien dejo de pagar','cuántos no pagaron','cuantos no pagaron','morosos reales','nombres de deudores']):
        return 'Los informes públicos agregados del archivo no contienen pagos individuales ni identifican quién dejó de pagar. La hoja SIM PAGOS sí tiene estados, pero son simulados.'
    detect=re.search(r'\b(2020|2021|2023)\b',txt)
    y=int(detect.group(0)) if detect else None
    if any(w in txt for w in ('recuper','cobranza','recaud','pagaron en total')):
        m=L['meses']; m=m[m['Año']==y] if y else m
        ms=next((i for i,nombre in enumerate(MESES,1) if nombre.lower() in txt),None)
        m=m[m['Mes #']==ms] if ms else m
        if m.empty:return 'No tengo un registro oficial para ese periodo dentro del archivo cargado.'
        if y and ms:return f'La recuperación agregada reportada para {MESES[ms-1]} de {y} es {dinero(m["Recuperación MXN"].sum())}. No identifica pagadores individuales.'
        if y:return f'La suma de recuperación mensual reportada para {y} es {dinero(m["Recuperación MXN"].sum())}.'
        return 'Los ejercicios disponibles son 2020, 2021 y 2023. Especifica un año para consultar su recuperación mensual o anual.'
    if any(w in txt for w in ('acreditad','cartera','programa')):
        c=L['carteras']; c=c[c['Año']==y] if y else c
        if y:return f'Para {y}, los programas de la hoja OFICIAL CARTERAS suman {int(c["Acreditados"].sum()):,} acreditados y {dinero(c["Monto cartera MXN"].sum())} de monto de cartera reportado. Son cifras agregadas.'
        return 'Puedo consultar acreditados y montos de cartera de los años 2020, 2021 y 2023. ¿Cuál quieres revisar?'
    if any(w in txt for w in ('monte carlo','simulaci','reestructur')):
        return 'El simulador compara la cuota actual con reducciones hipotéticas de 15% y 25% durante 12 meses, bajo variaciones aleatorias del ingreso. No representa condiciones oficiales de reestructuración.'
    if any(w in txt for w in ('modelo','accuracy','precision','recall','evaluaci','clasificaci')):
        return 'La clasificación se evalúa solamente en expedientes simulados: se usan los pagos de enero-junio para anticipar dos o más meses sin pago en julio-diciembre. Entrenamos con 2020–2021 y probamos con 2023.'
    return ('Puedo responder consultas de recuperación, cartera o acreditados reportados para 2020, 2021 y 2023; también explicar la evaluación sintética y Monte Carlo. '
            'Ejemplo: «¿Cuál fue la recuperación de marzo de 2020?»')


def vista_chat(L):
    st.subheader('Asistente de consultas documentadas')
    st.caption('Respuestas calculadas a partir del archivo cargado. Este módulo no sustituye al chatbot conversacional de HipotecaBot.')
    pregunta=st.text_input('Haz una pregunta sobre los datos disponibles',placeholder='¿Cuánto se recuperó en marzo de 2020?',key='invi_pregunta')
    if st.button('Consultar',key='invi_enviar'):
        if pregunta.strip():
            st.success(responder_consulta(pregunta,L))
        else:
            st.info('Escribe una pregunta para consultar el Excel.')
    with st.expander('Fuentes declaradas en el Excel'):
        st.dataframe(L['fuentes'][['Año','Documento','Página','Enlace','Limitación']],use_container_width=True,hide_index=True)


def mostrar_panel_invi():
    st.title('INVI · Datos agregados y laboratorio de simulación')
    st.caption('Complemento para HipotecaBot INVI Pro · Información institucional y simulación mostradas por separado')
    if ARCHIVO.exists():
        contenido=ARCHIVO.read_bytes()
    else:
        cargado=st.file_uploader('Carga el Excel de recuperación y simulación INVI',type=['xlsx'],key='invi_cargar')
        if cargado is None:
            st.info('Coloca el Excel en datos/INVI_datos_2020_2021_2023.xlsx o cárgalo aquí.');return
        contenido=cargado.getvalue()
    try:
        L=leer_libro(contenido)
        comprobar(L)
    except Exception as e:
        st.error(f'No se pudo leer o validar el archivo: {e}');return
    st.info('Años disponibles en este archivo: 2020, 2021 y 2023. Sin información mensual verificada aquí para 2018, 2019, 2022 ni 2024.')
    tab1,tab2,tab3,tab4,tab5=st.tabs(['📊 Resumen oficial','📅 Seguimiento mensual','🧪 Clasificación','🎲 Monte Carlo sencillo','💬 Consultar datos'])
    with tab1:vista_resumen(L)
    with tab2:vista_seguimiento(L)
    with tab3:vista_modelo(L)
    with tab4:vista_montecarlo(L)
    with tab5:vista_chat(L)
