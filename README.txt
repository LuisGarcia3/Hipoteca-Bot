HIPOTECABOT INVI · MEJORA DE DATOS Y MODELOS

CONTENIDO
 - invi_panel.py: panel integrable en la aplicación principal
 - app_invi_datos.py: interfaz independiente, sin tocar app.py
 - datos/INVI_datos_2020_2021_2023.xlsx: Excel proporcionado por usuario
 - requirements_invi.txt

INICIO (PowerShell)
 cd "C:\Users\Win10\Desktop\CHATBOT2\hipotecabot_voz"
 python -m pip install -r requirements_invi.txt
 python -m streamlit run app_invi_datos.py

INTEGRACION CON app.py (SIN REEMPLAZAR LO EXISTENTE)
 Copia invi_panel.py y la carpeta datos/ a tu carpeta hipotecabot_voz.
 Agrega cerca de los importaciones en app.py:
    from invi_panel import mostrar_panel_invi
 Añade una pestaña a la lista actual de st.tabs; por ejemplo:
    tab_datos = st.tabs(["...", "INVI datos"])[-1]
 NOTA: no sustituyas la declaración de tabs original por este ejemplo.
 En la pestaña real que agregues, añade:
    with tab_datos:
        mostrar_panel_invi()
 El nuevo archivo también permite ejecutar de forma independiente la mejora.

METODOLOGIA
 - OFICIAL MESES y OFICIAL CARTERAS: datos agregados clasificados como OFICIAL en el Excel; revisar documentos enlazados.
 - SIM CREDITOS y SIM PAGOS: datos simulados, no registros individuales del INVI.
 - Clasificación: primeros 6 meses como características; 6 meses finales como etiqueta de evento >=2 meses sin pago.
 - Train años 2020+2021, test año 2023, sin filtración temporal futura.
 - Monte Carlo: usa variación ingresos, shocks de 30%, tope de pago 30% del ingreso y tasa editable; NO está calibrado con experiencia real del INVI.
 - No es sistema de originación, otorgamiento ni decisión crediticia.
