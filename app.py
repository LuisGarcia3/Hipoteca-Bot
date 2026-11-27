from __future__ import annotations
import io
import re
import hashlib
import secrets
import html
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from asistente_pagos import responder_pagos
from asistente_general import respuesta_general
from consulta_expediente import respuesta_expediente
from asistente_experto import respuesta_experta
from calculadora_creditos import Condiciones, calcular, responder_cotizacion
from acceso_local import registrar, verificar, eliminar_cuenta
from textos_legales import AVISO_PRIVACIDAD, TERMINOS, PREGUNTAS_FRECUENTES, VERSION_AVISO
from datetime import timezone

ROOT = Path(__file__).resolve().parent
EXCEL = ROOT / 'datos' / 'INVI_datos_2020_2021_2023.xlsx'
MESES = ['Enero','Febrero','Marzo','Abril','Mayo','Junio','Julio','Agosto','Septiembre','Octubre','Noviembre','Diciembre']

def mxn(n):
    return f'${float(n):,.2f} MXN'

def mxn_millones(n):
    return f'${float(n) / 1_000_000:,.2f} M'

@st.cache_data(show_spinner='Leyendo información mensual y cartera del Excel...')
def datos_excel(blob: bytes):
    sheets = {}
    for name, key in [('OFICIAL MESES','meses'),('OFICIAL CARTERAS','cartera'),('FUENTES','fuentes'),('CONSULTA CREDITOS','expedientes'),('SIM PAGOS','movimientos')]:
        df = pd.read_excel(io.BytesIO(blob), sheet_name=name, header=4).dropna(how='all')
        df.columns = df.columns.astype(str).str.strip()
        df['Año'] = pd.to_numeric(df['Año'], errors='coerce')
        df = df.dropna(subset=['Año']).copy()
        df['Año'] = df['Año'].astype(int)
        sheets[key] = df
    m,c = sheets['meses'],sheets['cartera']
    for col in ['Mes #','Recuperación MXN']:
        m[col] = pd.to_numeric(m[col],errors='coerce')
    for col in ['Monto cartera MXN','Acreditados']:
        c[col] = pd.to_numeric(c[col],errors='coerce')
    necessary = {'meses':['Año','Mes #','Mes','Recuperación MXN'], 'cartera':['Año','Programa','Acreditados','Monto cartera MXN']}
    for k, cols in necessary.items():
        missing = set(cols) - set(sheets[k].columns)
        if missing:
            raise ValueError(f'Faltan columnas en {k}: {sorted(missing)}')
    if m.duplicated(['Año','Mes #']).any():
        raise ValueError('Hay meses repetidos; se requiere verificar el Excel.')
    if (m['Recuperación MXN']<0).any() or m['Recuperación MXN'].isna().any():
        raise ValueError('Existen importes mensuales faltantes o negativos.')
    if (c['Acreditados']<=0).any() or (c['Monto cartera MXN']<0).any():
        raise ValueError('La cartera tiene acreditados no positivos o montos negativos.')
    # Expedientes y movimientos proceden exclusivamente de las hojas SIM del Excel.
    ex = sheets['expedientes']
    mv = sheets['movimientos']
    for col in ['Total programado 12m','Total pagado 12m','Cuota programada','Saldo inicial de ejemplo','Meses incompletos','Meses sin pago','Racha final en cero']:
        ex[col] = pd.to_numeric(ex[col],errors='raise')
    for col in ['Mes #','Esperado MXN','Pagado MXN']:
        mv[col] = pd.to_numeric(mv[col],errors='raise')
    if len(ex) != ex['ID de práctica'].nunique() or (ex['Tipo de dato'] != 'SINTÉTICO').any():
        raise ValueError('Identificadores duplicados o tipo de dato no válido en CONSULTA CREDITOS.')
    if not set(mv['ID ficticio'].astype(str)).issubset(set(ex['ID de práctica'].astype(str))):
        raise ValueError('Existen pagos que no coinciden con los IDs de los expedientes.')
    sheets['meses'] = m.sort_values(['Año','Mes #'])
    sheets['movimientos'] = mv.sort_values(['ID ficticio','Mes #'])
    return sheets

st.set_page_config(page_title='HipotecaBot | Atención de pagos',page_icon='🏠',layout='wide',initial_sidebar_state='expanded')
st.markdown("""<style>
/* Los fondos y textos nativos siguen el tema activo de Streamlit. */
.stApp {
    --hb-vino: #70243D;
    --hb-text: var(--text-color, inherit);
    --hb-surface: var(--secondary-background-color, transparent);
    --hb-border: rgba(128,128,128,.32);
}
.block-container{max-width:1180px;padding-top:1.25rem;padding-bottom:3rem}
[data-testid="stSidebar"]{border-right:1px solid var(--hb-border)}
h1,h2,h3{letter-spacing:-.02em}
p,li,label{font-size:1.06rem;line-height:1.65}
[data-testid="stMetric"]{
    padding:16px;border:1px solid var(--hb-border);border-radius:18px;
    background:var(--hb-surface);color:inherit;min-width:0;
}
[data-testid="stMetricValue"], [data-testid="stMetricValue"] > div{
    font-size:clamp(1.05rem,1.65vw,1.75rem)!important;
    white-space:normal!important;overflow-wrap:anywhere!important;
    overflow:visible!important;text-overflow:clip!important;
}
[data-testid="stMetricLabel"]{white-space:normal!important;}
.stButton>button[kind="primary"],button[data-testid="stBaseButton-primary"]{
    background:var(--hb-vino)!important;border-color:var(--hb-vino)!important;color:white!important;
}
.stButton button,.stDownloadButton button{min-height:3.1rem;border-radius:12px;font-size:1.05rem;font-weight:600}
[data-testid="stAlert"]{border-radius:14px}
input,textarea{font-size:1.06rem!important}
.hero{background:linear-gradient(125deg,#5b1d35,#862f4b);border-radius:22px;padding:28px;color:#fff!important;margin-bottom:18px}
.hero h1,.hero p{color:#fff!important;margin:0}
.hero p{margin-top:8px;font-size:1.1rem}
.help-card,.login-panel,.user-greeting{
    background:var(--hb-surface);border:1px solid var(--hb-border);color:inherit;
}
.help-card{padding:18px;border-radius:16px;margin-bottom:12px}
.help-card strong{color:inherit}
button[data-baseweb="tab"]{font-size:1.03rem!important;font-weight:650!important;min-height:3.2rem;padding:0.65rem 1.1rem!important}
[data-testid="stTextInput"] input{min-height:3.2rem}
.user-greeting{border-left:5px solid #A65E80;padding:13px 19px;border-radius:13px;margin:10px 0 16px}
.login-panel{padding:28px;border-radius:20px;margin-top:26px}
.chat-title{text-align:center;padding:1.3rem 0 .5rem}
.chat-title h2{margin:0;font-size:2rem}
.chat-title p{margin:.3rem 0 0}
[data-testid="stChatMessage"]{max-width:850px;margin-left:auto;margin-right:auto;border:none!important;background:transparent!important;padding:1rem .5rem!important;box-shadow:none!important}
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"]{font-size:1.04rem;line-height:1.7}
[data-testid="stChatMessage"] [data-testid="stChatMessageContent"]{padding:12px 16px;border-radius:18px;background:var(--hb-surface);border:1px solid var(--hb-border)}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stChatMessageContent"]{background:rgba(166,94,128,.13);border-color:rgba(166,94,128,.45)}
[data-testid="stChatInput"]{max-width:850px;margin-left:auto;margin-right:auto}
[data-testid="stChatInput"] textarea{border-radius:16px!important;font-size:1.06rem!important;min-height:48px}
</style>""",unsafe_allow_html=True)
# Acceso con cuenta LOCAL. No acredita titularidad ni permite acceder a cuentas oficiales.
if not st.session_state.get('entrada_activa', False):
    st.markdown('<div class="hero"><h1>🏠 Bienvenido a HipotecaBot</h1><p>Atención y orientación sobre pagos y créditos.</p></div>',unsafe_allow_html=True)
    izq, centro, der = st.columns([1, 2.3, 1])
    with centro:
        st.markdown('### Acceda a HipotecaBot')
        modo = st.radio('¿Qué desea hacer?', ['Crear cuenta', 'Iniciar sesión'], horizontal=True)
        st.markdown('#### 🔐 Aviso de privacidad')
        st.markdown('**Antes de ingresar:** su correo se guarda en este equipo para administrar la cuenta; la contraseña se protege mediante un hash. El chat y la calculadora no consultan cuentas personales oficiales. El uso de voz puede enviar audio o texto a proveedores externos.')
        with st.expander('Leer el aviso de privacidad completo', expanded=False):
            st.markdown(AVISO_PRIVACIDAD)
        with st.expander('📄 Términos y condiciones', expanded=False):
            st.markdown(TERMINOS)
        with st.form('formulario_entrada', clear_on_submit=False):
            correo = st.text_input('Correo electrónico', placeholder='ejemplo@correo.com', max_chars=254)
            clave = st.text_input('Contraseña', type='password', placeholder='Escriba una contraseña', max_chars=128,
                                  help='Use una contraseña exclusiva para esta aplicación local, de al menos 10 caracteres.')
            acepto = st.checkbox('He leído el aviso de privacidad y acepto los términos y condiciones')
            entrar = st.form_submit_button('Crear cuenta y entrar' if modo == 'Crear cuenta' else 'Iniciar sesión',
                                           type='primary', use_container_width=True)
        if entrar:
            if not acepto:
                st.warning('Lea el aviso de privacidad y acepte los términos y condiciones para continuar.')
            elif not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]{2,}", correo.strip()):
                st.error('Introduzca un correo electrónico válido.')
            elif not clave:
                st.error('Escriba una contraseña.')
            elif modo == 'Crear cuenta':
                exito, mensaje = registrar(correo, clave, datetime.now(timezone.utc).isoformat())
                if exito:
                    st.session_state['nombre_bienvenida'] = secrets.choice(
                        ['Alejandra','Mariana','Fernanda','Sofía','Daniel','Emiliano','Carlos','Valeria','Miguel','Andrea','Luis','Elena','Diego','Renata'])
                    st.session_state['correo_sesion'] = correo.strip().lower()
                    st.session_state['entrada_activa'] = True
                    st.rerun()
                else:
                    st.error(mensaje)
            else:
                fallos = st.session_state.get('intentos_fallidos', 0)
                if fallos >= 8:
                    st.error('Demasiados intentos en esta sesión. Reinicie la visita antes de volver a intentarlo.')
                elif verificar(correo, clave):
                    st.session_state['nombre_bienvenida'] = secrets.choice(
                        ['Alejandra','Mariana','Fernanda','Sofía','Daniel','Emiliano','Carlos','Valeria','Miguel','Andrea','Luis','Elena','Diego','Renata'])
                    st.session_state['correo_sesion'] = correo.strip().lower()
                    st.session_state['entrada_activa'] = True
                    st.session_state['intentos_fallidos'] = 0
                    st.rerun()
                else:
                    st.session_state['intentos_fallidos'] = fallos + 1
                    st.error('Correo o contraseña incorrectos.')
    st.stop()

nombre = html.escape(st.session_state.get('nombre_bienvenida', 'Visitante'))
st.markdown('<div class="hero"><h1>🏠 HipotecaBot · Atención de pagos</h1><p>Una forma sencilla de preguntar, consultar información y recibir orientación.</p></div>',unsafe_allow_html=True)
st.markdown(f'<div class="user-greeting"><strong>¡Bienvenido/a, {nombre}!</strong> </div>', unsafe_allow_html=True)
with st.sidebar:
    st.caption(f'Sesión: {nombre}')
    if st.button('Cerrar esta visita', use_container_width=True):
        for k in list(st.session_state.keys()):
            if k not in ('_do_not_clear',):
                del st.session_state[k]
        st.rerun()
st.caption('Consulta de pagos, seguimiento y cálculo de mensualidades en un solo lugar.')
blob=EXCEL.read_bytes() if EXCEL.exists() else None
if blob is None:
    file=st.file_uploader('Carga el Excel con las hojas OFICIAL MESES y OFICIAL CARTERAS',type='xlsx')
    if file: blob=file.getvalue()
if blob is None:
    st.stop()
try:
    L=datos_excel(blob)
except Exception as e:
    st.error(f'No se pudo procesar el Excel: {e}')
    st.stop()

m,c=L['meses'],L['cartera']
expedientes=L['expedientes']
movimientos=L['movimientos']
years=sorted(m['Año'].unique().tolist())
st.sidebar.header('¿Qué desea hacer?')
st.sidebar.write('Elija una opción. Puede regresar cuando lo necesite.')
year=st.sidebar.selectbox('Año para consultar',years,index=len(years)-1)
st.sidebar.caption('Periodos disponibles: '+', '.join(map(str,years)))
st.sidebar.markdown('---')
st.sidebar.subheader('Consultar historial de pagos')
ids_disponibles = expedientes['ID de práctica'].astype(str).tolist()
selected_id = st.sidebar.selectbox(
    'Elegir historial', ids_disponibles,
    format_func=lambda x: 'Historial ' + str(x).split('-')[-1] + ' · ' + str(x).split('-')[1]
)
expediente = expedientes.set_index('ID de práctica').loc[selected_id].to_dict()
expediente['ID de práctica'] = selected_id
pagos_id = movimientos[movimientos['ID ficticio'].astype(str) == selected_id].copy().sort_values('Mes #')
if st.session_state.get('expediente_activo') != selected_id:
    st.session_state['expediente_activo'] = selected_id
    st.session_state['chat_invi'] = []
    st.session_state['contexto_chat'] = {}
    st.session_state['audio_hash'] = None
st.sidebar.caption('No introduzca información bancaria o personal en esta aplicación.')
pg=st.tabs(['🏠 Inicio','🪪 Mi expediente','💬 Preguntar','💳 Pagos','📆 Seguimiento','📊 Resumen','🧠 Análisis','🏦 Calculadora de crédito','📚 Fuentes','🔐 Privacidad y ayuda'])
with pg[0]:
    st.subheader(f'¡Hola, {nombre}! ¿En qué podemos orientarle?')
    st.write('Seleccione una pestaña en la parte superior. Puede usar el asistente escribiendo como si hablara con otra persona.')
    col1,col2,col3=st.columns(3)
    with col1:
        st.markdown('<div class="help-card"><strong>💬 Preguntar</strong><p>Consulte pagos, adeudos, comprobantes y fechas de vencimiento.</p></div>',unsafe_allow_html=True)
    with col2:
        st.markdown('<div class="help-card"><strong>💳 Pagos</strong><p>Revise cómo funciona el cálculo orientativo y qué necesita para un pago real.</p></div>',unsafe_allow_html=True)
    with col3:
        st.markdown('<div class="help-card"><strong>📆 Seguimiento</strong><p>Vea cuánto se reportó en cada mes de los años disponibles.</p></div>',unsafe_allow_html=True)
    st.info('Los historiales de ejemplo permiten explorar pagos y atrasos. Para consultar una deuda personal se necesita un estado de cuenta verificado.')
    st.markdown('### Preguntas que puede hacer al asistente')
    st.write('«¿Cuánto debo?» · «¿Cuánto he pagado?» · «¿Cuántos meses de atraso tengo?» · «¿Cómo voy?» · «Quiero abonar»')
with pg[1]:
    st.subheader('🪪 Estado del historial de pagos')
    st.caption('Importes del historial seleccionado. Los registros individuales son de práctica y no sustituyen un estado de cuenta oficial.')
    a,b,c1 = st.columns(3)
    a.metric('Cuota mensual programada', mxn(expediente['Cuota programada']))
    b.metric('Total pagado en 12 meses', mxn(expediente['Total pagado 12m']))
    c1.metric('Cuotas no cubiertas del periodo', mxn(expediente['Pendiente en cuotas 12m']))
    d,e,f = st.columns(3)
    d.metric('Meses con cuota incompleta', int(expediente['Meses incompletos']))
    e.metric('Meses sin pagar', int(expediente['Meses sin pago']))
    f.metric('Racha final sin pagar', int(expediente['Racha final en cero']))
    st.markdown(f'**Seguimiento:** {expediente["Estado de seguimiento"]} · **Programa:** {expediente["Programa"]} · **Año del historial:** {int(expediente["Año"])}')
    st.caption('«Pendiente» = cuotas programadas menos pagos registrados del año; no equivale al saldo total de una hipoteca. El saldo inicial de ejemplo se muestra por separado.')
    # Gráficos de cumplimiento: respetan los importes del Excel, sin añadir
    # variaciones artificiales a las cuotas fijas programadas.
    graf = pagos_id.copy().sort_values('Mes #')
    graf['Cobertura %'] = np.where(graf['Esperado MXN'] > 0,
        np.minimum(100, 100 * graf['Pagado MXN'] / graf['Esperado MXN']), 0)
    graf['Faltante MXN'] = np.maximum(0, graf['Esperado MXN'] - graf['Pagado MXN'])
    graf['Clasificación'] = np.select(
        [graf['Pagado MXN'] < .005, graf['Faltante MXN'] > .005],
        ['Sin pago', 'Parcial'], default='Completo')
    pal = {'Completo':'#287A62', 'Parcial':'#B17D35', 'Sin pago':'#8C2747'}
    graf['Color'] = graf['Clasificación'].map(pal)
    completos = int((graf['Clasificación'] == 'Completo').sum())
    parciales = int((graf['Clasificación'] == 'Parcial').sum())
    sin_pago = int((graf['Clasificación'] == 'Sin pago').sum())
    st.markdown('### Así se cubrieron las mensualidades')
    q1, q2, q3 = st.columns(3)
    q1.metric('✅ Meses cubiertos', completos)
    q2.metric('🟡 Pagos parciales', parciales)
    q3.metric('🔴 Meses sin pago', sin_pago)
    vista1, vista2 = st.tabs(['📊 Cumplimiento de cada mes', '💰 Importe que faltó por mes'])
    with vista1:
        fig = go.Figure()
        fig.add_trace(go.Bar(
            x=graf['Mes'], y=graf['Cobertura %'], marker_color=graf['Color'],
            text=graf['Cobertura %'].map(lambda x: f'{x:.0f}%'),
            textposition='outside', cliponaxis=False,
            customdata=np.column_stack((graf['Esperado MXN'], graf['Pagado MXN'], graf['Clasificación'])),
            hovertemplate='<b>%{x}</b><br>Cubierto: %{y:.1f}%<br>Cuota: $%{customdata[0]:,.2f}<br>Pagado: $%{customdata[1]:,.2f}<br>Estado: %{customdata[2]}<extra></extra>'
        ))
        fig.update_layout(title='Porcentaje de la mensualidad cubierto',
            yaxis=dict(title='Porcentaje cubierto',range=[0,112],ticksuffix='%'),
            xaxis=dict(title=None,categoryorder='array',categoryarray=MESES),
            showlegend=False, height=415, margin=dict(l=25,r=15,t=60,b=30),
            font=dict(size=13))
        fig.update_yaxes(showgrid=True)
        st.plotly_chart(fig, theme="streamlit",use_container_width=True,config={'displayModeBar':False})
        st.caption('Verde: cuota completa · Dorado: pago parcial · Vino: sin pago. Un 100 % significa que la cuota del mes quedó cubierta.')
    with vista2:
        faltantes = graf[graf['Faltante MXN'] > .005]
        if faltantes.empty:
            st.success('No hay cuotas pendientes en los meses de este historial.')
        else:
            fig2=go.Figure(go.Bar(
                x=faltantes['Mes'], y=faltantes['Faltante MXN'],
                marker_color=faltantes['Color'],
                text=faltantes['Faltante MXN'].map(lambda x:f'${x:,.0f}'),
                textposition='outside', cliponaxis=False,
                hovertemplate='<b>%{x}</b><br>Faltante: $%{y:,.2f} MXN<extra></extra>'))
            fig2.update_layout(title='Importe no cubierto en cada mes',
                xaxis=dict(title=None,categoryorder='array',categoryarray=MESES),
                yaxis=dict(title='MXN',range=[0,max(faltantes['Faltante MXN'])*1.25],tickprefix='$'),
                height=400,showlegend=False,margin=dict(l=20,r=15,t=60,b=25),
                font=dict(size=13))
            fig2.update_yaxes(showgrid=True)
            st.plotly_chart(fig2, theme="streamlit",use_container_width=True,config={'displayModeBar':False})
            st.caption('Solo aparecen los meses con una diferencia pendiente. No se modifica el Excel.')
    st.markdown('### Detalle de los pagos registrados')
    st.dataframe(pagos_id[['Mes','Esperado MXN','Pagado MXN','Diferencia MXN','Estado']],hide_index=True,use_container_width=True)

    st.download_button('Descargar movimientos (CSV)', pagos_id.to_csv(index=False).encode('utf-8-sig'), f'movimientos_{selected_id}.csv','text/csv')

with pg[2]:
    # Interfaz conversacional: sin accesos rápidos que saturen la pantalla.
    st.markdown('<div class="chat-title"><h2>HipotecaBot</h2><p>Pregunte con sus propias palabras. Estoy para orientarle sobre sus pagos.</p></div>', unsafe_allow_html=True)
    st.caption('📋 Historial seleccionado en el menú lateral. Los importes personales mostrados en este proyecto corresponden a registros de ejemplo; no a cuentas verificadas.')
    if 'chat_invi' not in st.session_state:
        st.session_state.chat_invi = []
    if 'contexto_chat' not in st.session_state:
        st.session_state.contexto_chat = {}
    if 'ir_pago' not in st.session_state:
        st.session_state.ir_pago = False

    # Los ajustes secundarios se ocultan para dejar protagonista a la conversación.
    with st.expander('🎙️ Hablar y escuchar respuestas (opcional)', expanded=False):
        opciones_voz, audio_col = st.columns([1, 2])
        with opciones_voz:
            voz = st.toggle('Escuchar las respuestas', key='chat_hablar', value=False)
            engine = st.selectbox('Tipo de voz', ['Fish Audio', 'gTTS'], key='chat_engine')
        with audio_col:
            audio = st.audio_input('Grabar una pregunta', key='chat_audio')

    text_audio = None
    if audio is not None:
        payload = audio.getvalue()
        dig = hashlib.sha256(payload).hexdigest()
        if st.session_state.get('audio_hash') != dig:
            st.session_state.audio_hash = dig
            try:
                import speech_recognition as sr
                recognizer = sr.Recognizer()
                with sr.AudioFile(io.BytesIO(payload)) as source:
                    text_audio = recognizer.recognize_google(recognizer.record(source), language='es-MX')
                st.caption('🎙️ Escuché: ' + text_audio)
            except Exception:
                st.warning('No pude entender la grabación. Intente de nuevo o escriba su pregunta.')

    # Mensaje introductorio sin enviar preguntas prefabricadas ni añadir botones.
    if not st.session_state.chat_invi:
        with st.chat_message('assistant', avatar='🏠'):
            st.markdown(f'¡Hola, {nombre}! Soy **HipotecaBot**. Puedo explicarle pagos, mensualidades, atrasos y ayudarle a calcular un crédito. ¿En qué le ayudo hoy?')

    for msg in st.session_state.chat_invi:
        with st.chat_message(msg['role'], avatar='🏠' if msg['role']=='assistant' else '👤'):
            st.markdown(msg['content'])

    typed = st.chat_input('Escriba su pregunta sobre pagos...', key='chat_pregunta')
    question = typed or text_audio
    if question and question.strip():
        question = question.strip()[:1200]
        reply = (responder_cotizacion(question, st.session_state.contexto_chat)
                 or respuesta_experta(question, expediente, pagos_id, st.session_state.contexto_chat, st.session_state.get('abonos_prueba', []))
                 or respuesta_expediente(question, expediente, pagos_id, st.session_state.contexto_chat)
                 or respuesta_general(question, st.session_state.contexto_chat)
                 or responder_pagos(question, L, st.session_state.contexto_chat))
        st.session_state.chat_invi.extend([
            {'role': 'user', 'content': question},
            {'role': 'assistant', 'content': reply}
        ])
        with st.chat_message('user', avatar='👤'):
            st.markdown(question)
        with st.chat_message('assistant', avatar='🏠'):
            st.markdown(reply)
            if voz:
                try:
                    texto_voz = re.sub(r'[`*_#>\[\]]', '', reply)[:2500]
                    if engine == 'Fish Audio':
                        from fish_voice import generar_voz_fish
                        mp3 = generar_voz_fish(texto_voz)
                    else:
                        from gtts import gTTS
                        buffer = io.BytesIO()
                        gTTS(text=texto_voz, lang='es', tld='com.mx').write_to_fp(buffer)
                        mp3 = buffer.getvalue()
                    st.audio(mp3, format='audio/mp3')
                except Exception as exc:
                    st.warning(f'La respuesta está disponible en texto, pero el audio no se pudo crear: {exc}')
    if st.session_state.contexto_chat.get('solicito_pagos'):
        st.caption('Puede abrir la pestaña «Pagos» para explorar un abono de ejemplo.')

    with st.popover('⚙️ Opciones de la conversación'):
        st.caption('El asistente combina consultas de historial, cálculo de créditos y respuestas informativas. No accede a cuentas bancarias reales.')
        if st.button('🗑️ Borrar conversación', key='chat_borrar'):
            st.session_state.chat_invi = []
            st.session_state.contexto_chat = {}
            st.rerun()
with pg[3]:
    st.subheader('💳 Registrar un abono de ejemplo')
    st.info('Este apartado permite ensayar abonos sobre el historial elegido. No recibe dinero ni confirma pagos oficiales.')
    base=float(expediente['Pendiente en cuotas 12m'])
    anteriores=[r for r in st.session_state.get('abonos_prueba',[]) if r['id']==selected_id]
    aplicado=sum(r['importe'] for r in anteriores)
    resto=max(0.0,round(base-aplicado,2))
    u,v,w=st.columns(3)
    u.metric('Cuotas pendientes en el Excel',mxn(base))
    v.metric('Abonos de ejemplo en esta sesión',mxn(aplicado))
    w.metric('Pendiente hipotético tras abonos',mxn(resto))
    st.caption('No se calcula saldo hipotecario, intereses, multas, cuotas posteriores al año disponible ni pagos reales.')
    if resto > 0.005:
        tipo=st.radio('¿Qué quiere registrar?', ['Una cuota mensual','Cubrir todo lo pendiente','Otra cantidad'],horizontal=True)
        sugerido=(min(resto,float(expediente['Cuota programada'])) if tipo=='Una cuota mensual'
                  else resto if tipo=='Cubrir todo lo pendiente' else min(resto,500.0))
        importe=st.number_input('Importe del abono (MXN)', min_value=0.01,max_value=float(resto),value=max(0.01,round(sugerido,2)),step=50.0,format='%.2f')
        if st.button('Registrar abono de ejemplo',type='primary'):
            st.session_state.setdefault('abonos_prueba',[]).append({
                'id':selected_id, 'fecha':datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'importe':round(float(importe),2)})
            st.rerun()
    else:
        st.success('Ya no queda importe pendiente en el ejercicio de este expediente.')
    if anteriores:
        st.markdown('#### Movimientos registrados durante esta sesión')
        st.dataframe(pd.DataFrame(anteriores).rename(columns={'id':'ID de práctica','fecha':'Fecha de prueba','importe':'Importe MXN'}),hide_index=True,use_container_width=True)
        recibo='COMPROBANTE DE PRÁCTICA — NO ES UN PAGO REAL\n'
        recibo+=f'Expediente de ejemplo: {selected_id}\n'
        recibo+=f'Total de abonos de práctica: {mxn(aplicado)}\n'
        recibo+=f'Pendiente hipotético: {mxn(resto)}\n'
        recibo+='No acredita pagos ni adeudos ante el INVI.\n'
        st.download_button('Descargar registro de práctica',recibo,f'registro_practica_{selected_id}.txt','text/plain')
        if st.button('Borrar abonos de ejemplo'):
            st.session_state['abonos_prueba']=[r for r in st.session_state['abonos_prueba'] if r['id'] !=selected_id]
            st.rerun()

with pg[4]:
    st.subheader('Seguimiento mensual de pagos recuperados')
    selected=st.multiselect('Selecciona ejercicios',years,default=years)
    mf=m[m['Año'].isin(selected)].copy()
    if not mf.empty:
        mf['Ejercicio']=mf['Año'].astype(str)
        fig=px.line(mf,x='Mes #',y='Recuperación MXN',color='Ejercicio',markers=True)
        fig.update_xaxes(tickvals=list(range(1,13)),ticktext=MESES)
        st.plotly_chart(fig, theme="streamlit",use_container_width=True)
        st.dataframe(mf[['Año','Mes','Recuperación MXN']],hide_index=True,use_container_width=True)
        st.download_button('Descargar recuperación CSV',mf.to_csv(index=False).encode('utf-8-sig'),'recuperacion_invi.csv','text/csv')
    st.caption('La recuperación agregada institucional está disponible para 2020, 2021 y 2023. Los otros años corresponden a movimientos de práctica, que se muestran por separado.')
    st.markdown('### Comparar cumplimiento de mensualidades por año')
    st.caption('Indicadores calculados con los historiales de ejemplo. No representan estadísticas oficiales del INVI.')
    pm=movimientos.copy()
    pm['Cubierto %']=np.where(pm['Esperado MXN']>0,100*pm['Pagado MXN']/pm['Esperado MXN'],0)
    resumen_pm=pm.groupby(['Año','Mes #'],as_index=False).agg(Programado=('Esperado MXN','sum'),Pagado=('Pagado MXN','sum'))
    resumen_pm['Cobertura %']=np.where(resumen_pm['Programado']>0,100*resumen_pm['Pagado']/resumen_pm['Programado'],0)
    resumen_pm['Ejercicio']=resumen_pm['Año'].astype(str)
    years_pm=sorted(resumen_pm['Año'].unique().tolist())
    years_view=st.multiselect('Años de los historiales de ejemplo',years_pm,default=years_pm,key='years_practica')
    subset_pm=resumen_pm[resumen_pm['Año'].isin(years_view)]
    if not subset_pm.empty:
        fm=px.line(subset_pm,x='Mes #',y='Cobertura %',color='Ejercicio',markers=True,
                   color_discrete_sequence=['#B05A7B','#B17D35','#287A62','#A65E80','#417A9C'])
        fm.update_xaxes(tickvals=list(range(1,13)),ticktext=MESES)
        fm.update_layout(yaxis_title='Cuotas cubiertas (%)',xaxis_title=None,legend_title='Año')
        st.plotly_chart(fm, theme="streamlit",use_container_width=True)
        st.dataframe(subset_pm[['Año','Mes #','Programado','Pagado','Cobertura %']],hide_index=True,use_container_width=True)

with pg[5]:
    st.subheader(f'Indicadores de cartera · {year}')
    d=m[m['Año']==year]; k=c[c['Año']==year]
    a,b,z=st.columns(3)
    a.metric('Recuperación anual (millones MXN)',mxn_millones(d['Recuperación MXN'].sum()), help=mxn(d['Recuperación MXN'].sum()))
    b.metric('Acreditados reportados',f'{int(k["Acreditados"].sum()):,}')
    z.metric('Monto de cartera (millones MXN)',mxn_millones(k['Monto cartera MXN'].sum()), help=mxn(k['Monto cartera MXN'].sum()))
    st.plotly_chart(px.bar(d,x='Mes',y='Recuperación MXN',title='Recuperación mensual registrada en el Excel',category_orders={'Mes':MESES}), theme="streamlit",use_container_width=True)
    st.plotly_chart(px.bar(k,x='Programa',y='Monto cartera MXN',title='Monto por programa'), theme="streamlit",use_container_width=True)
    st.dataframe(k[['Programa','Acreditados','Monto cartera MXN']],hide_index=True,use_container_width=True)
with pg[6]:
    st.subheader('Análisis de recuperación institucional')
    st.write('Revise las cifras mensuales del Excel y compare el comportamiento de recuperación entre años.')
    d = m.copy().sort_values(['Año', 'Mes #'])
    d['Año visual'] = d['Año'].astype(str)
    fig = px.line(d, x='Mes #', y='Recuperación MXN', color='Año visual', markers=True,
                  color_discrete_sequence=['#B05A7B', '#B17D35', '#287A62'])
    fig.update_xaxes(tickvals=list(range(1, 13)), ticktext=MESES)
    fig.update_layout(title='Recuperación mensual por ejercicio', xaxis_title=None,
                      yaxis_title='MXN', legend_title='Año', height=410)
    st.plotly_chart(fig, theme="streamlit", use_container_width=True)
    st.caption('Los totales institucionales agregados no permiten determinar el comportamiento de pago de un acreditado individual.')

with pg[7]:
    st.subheader('🏦 Calculadora de crédito')
    st.write('Indique cuánto le gustaría solicitar y revise cuánto pagaría por mes con las condiciones que elija.')
    st.caption('Las tasas y descuentos que introduzca son supuestos para comparar opciones. No representan una oferta ni requisitos oficiales del INVI.')

    with st.form('form_credito'):
        a, b, c = st.columns(3)
        monto = a.number_input('¿Cuánto quiere solicitar? (MXN)', min_value=1000.0, max_value=50000000.0, value=300000.0, step=10000.0, format='%.2f')
        plazo = b.slider('¿En cuántos años quiere pagarlo?', 1, 40, 15)
        tasa = c.number_input('Tasa de interés anual (%)', min_value=0.0, max_value=40.0, value=8.0, step=0.5)
        st.markdown('#### Ajustes opcionales')
        d, e, f = st.columns(3)
        enganche = d.slider('Enganche (%)', 0, 90, 0, 5, help='Parte del monto que se paga inicialmente.')
        descuento = e.slider('Descuento sobre capital después del enganche (%)', 0, 90, 0, 5, help='Reduce el monto que se financia; solo si existe una condición que lo permita.')
        reduccion = f.number_input('Reducción de tasa (puntos porcentuales)', min_value=0.0, max_value=float(tasa), value=0.0, step=0.5, help='Por ejemplo, una tasa del 8 % menos 1 punto resulta en 7 %.')
        otros = st.number_input('Otros costos mensuales (MXN) · opcional', min_value=0.0, max_value=100000.0, value=0.0, step=50.0)
        enviado = st.form_submit_button('Calcular mi mensualidad', type='primary', use_container_width=True)

    parametros = (monto, plazo, tasa, enganche, descuento, reduccion, otros)
    if enviado:
        try:
            resumen, amortizacion = calcular(Condiciones(
                monto=monto, plazo_anios=int(plazo), tasa_anual_pct=tasa,
                enganche_pct=enganche, descuento_capital_pct=descuento,
                descuento_tasa_pp=reduccion, costo_mensual_adicional=otros,
            ))
            st.session_state['cotizacion_credito'] = (parametros, resumen, amortizacion)
        except ValueError as exc:
            st.error(str(exc))

    if 'cotizacion_credito' in st.session_state:
        usados, r, detalle = st.session_state['cotizacion_credito']
        if usados != parametros:
            st.info('Cambió las condiciones. Pulse «Calcular mi mensualidad» para actualizar.')
        else:
            st.markdown('### Resultado de su cálculo')
            k1, k2, k3, k4 = st.columns(4)
            k1.metric('Pago mensual aproximado', mxn(r['mensualidad_total']))
            k2.metric('Monto financiado', mxn(r['capital_financiado']))
            k3.metric('Intereses del plazo', mxn(r['intereses_totales']))
            k4.metric('Total de pagos del crédito', mxn(r['total_financiado_pagado']))
            st.caption(f'Enganche: {mxn(r["enganche"])} · Descuento al capital: {mxn(r["descuento_capital"])} · Tasa usada: {r["tasa_aplicada"]:.2f} % anual · {r["numero_pagos"]} cuotas.')
            st.write('El monto total de pagos del crédito incluye los costos mensuales indicados, pero no el enganche inicial.')
            annual = detalle.assign(Año=((detalle['Mes'] - 1) // 12) + 1).groupby('Año', as_index=False).agg({
                'Abono a capital MXN': 'sum', 'Interés MXN': 'sum', 'Saldo pendiente MXN': 'last'
            })
            graf = px.bar(annual, x='Año', y=['Abono a capital MXN', 'Interés MXN'],
                          title='Cómo se distribuyen sus pagos a lo largo del crédito', barmode='stack',
                          color_discrete_sequence=['#B05A7B', '#C29A63'])
            graf.update_layout(legend_title='Concepto', yaxis_title='MXN', height=370)
            st.plotly_chart(graf, theme="streamlit", use_container_width=True)
            saldofig = px.line(annual, x='Año', y='Saldo pendiente MXN', markers=True,
                               title='Cómo disminuiría el saldo financiado')
            saldofig.update_traces(line_color='#B05A7B')
            saldofig.update_layout(yaxis_title='MXN', height=325)
            st.plotly_chart(saldofig, theme="streamlit", use_container_width=True)
            with st.expander('Ver calendario completo de pagos'):
                st.dataframe(detalle, use_container_width=True, hide_index=True)
                st.download_button('Descargar tabla de pagos (CSV)',
                                   detalle.to_csv(index=False).encode('utf-8-sig'),
                                   'hipotecabot_calculo_credito.csv', 'text/csv')
            st.markdown('### ¿Qué pasa si cambia el plazo?')
            plazos = sorted(set([max(1, plazo - 5), plazo, min(40, plazo + 5)]))
            comparacion = []
            for aa in plazos:
                rr, _ = calcular(Condiciones(monto, aa, tasa, descuento, reduccion, enganche, otros))
                comparacion.append({'Plazo (años)': aa,
                                    'Pago mensual MXN': round(rr['mensualidad_total'], 2),
                                    'Intereses MXN': round(rr['intereses_totales'], 2),
                                    'Total pagos MXN': round(rr['total_financiado_pagado'], 2)})
            st.dataframe(pd.DataFrame(comparacion), use_container_width=True, hide_index=True)
            st.info('Cálculo de cuota fija con tasa nominal anual constante. No se consideran ajustes por UMA, inflación, impuestos, cargos no ingresados ni condiciones particulares de contratación. Los valores no constituyen una autorización crediticia.')

with pg[8]:
    st.subheader('Referencias y alcance del archivo')
    st.dataframe(L['fuentes'],hide_index=True,use_container_width=True)
    st.info('Procedencia: las hojas «OFICIAL MESES» y «OFICIAL CARTERAS» contienen cifras institucionales agregadas que deben contrastarse con sus fuentes; los historiales individuales proceden de registros generados para práctica («SIM PAGOS» y «SIM CREDITOS») y no son cuentas reales. La calculadora no representa una oferta crediticia ni procesa pagos.')


with pg[9]:
    st.subheader('🔐 Privacidad y ayuda')
    st.write('Aquí puede conocer qué datos utiliza HipotecaBot y cómo gestionar su cuenta local.')
    with st.expander('Aviso de privacidad', expanded=True):
        st.markdown(AVISO_PRIVACIDAD)
    with st.expander('Términos y condiciones'):
        st.markdown(TERMINOS)
    st.markdown('### Preguntas frecuentes')
    for pregunta, respuesta in PREGUNTAS_FRECUENTES:
        with st.expander(pregunta):
            st.write(respuesta)
    st.markdown('### Eliminar mi cuenta local')
    st.caption('Elimina únicamente el correo y los datos de autenticación guardados en el archivo SQLite de esta instalación. No elimina datos enviados previamente a servicios externos ni copias de seguridad.')
    with st.form('eliminar_cuenta_local'):
        clave_borrado = st.text_input('Confirme su contraseña', type='password', key='password_eliminar')
        confirmar_borrado = st.checkbox('Confirmo que quiero eliminar esta cuenta de este equipo')
        borrar = st.form_submit_button('Eliminar cuenta local')
    if borrar:
        if not confirmar_borrado:
            st.warning('Debe confirmar que desea eliminar la cuenta.')
        elif not st.session_state.get('correo_sesion'):
            st.error('No encontramos el correo de esta sesión. Cierre sesión y vuelva a ingresar.')
        elif eliminar_cuenta(st.session_state['correo_sesion'], clave_borrado):
            for k in list(st.session_state.keys()):
                del st.session_state[k]
            st.success('Cuenta local eliminada. Se cerrará la sesión.')
            st.rerun()
        else:
            st.error('No se pudo eliminar la cuenta. Revise la contraseña.')
    st.caption(f'Versión del aviso: {VERSION_AVISO}. Este texto es un borrador de proyecto y debe revisarse antes de ofrecer el servicio al público.')
