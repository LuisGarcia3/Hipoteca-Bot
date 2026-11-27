# HipotecaBot INVI Pro — VS Code / Windows

Prototipo **académico**: cartera y pagos individuales 100% sintéticos, no equivalen a resultados del INVI. El dashboard, clasificación, PLN documental y Monte Carlo son demostraciones de métodos. Sin API externa.

## Ejecutar en Visual Studio Code
1. Instala Python 3.11 o 3.12 y abre esta carpeta en VS Code (Archivo → Abrir carpeta).
2. En la terminal integrada (PowerShell), ejecuta:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Si `python` no se reconoce en Windows y tienes Python instalado por pyenv-win, reemplaza `python` en la primera línea por la ruta absoluta a `python.exe`.
Si tu PowerShell restringe activar scripts, **no hace falta activarlos**: los comandos apuntan directamente a `.venv\Scripts\python.exe`.
Después abre http://localhost:8501

## Archivo por archivo
- `app.py`: interfaz con pestañas y visualización Plotly.
- `core.py`: cartera sintética, 12 pagos mensuales por crédito, SQLite, regresión logística y evaluación.
- `knowledge.py`: PLN con TF-IDF, PDF y asistente documental extractivo.
- `simulation.py`: Monte Carlo mensual vectorizado con shocks de ingreso, pagos, saldos y dos escenarios.
- `tests/test_modules.py`: pruebas de lógica reproducibles.
- `requirements.txt`: paquetes necesarios.

## Interpretación
Monte Carlo genera **escenarios hipotéticos**: no extrapolar porcentajes a personas reales. Se compara una cuota base con indexación simplificada y una reestructura hipotética sin indexación; **no implementa la fórmula contractual de UMA, reglas del INVI, intereses moratorios ni aprobaciones**. Un incumplimiento Monte Carlo significa 3 meses consecutivos sin pagar en algún momento, diferente del target del clasificador, que es una etiqueta sintética futura.

El bot es un recuperador de fragmentos de documentos (PLN), con respuestas guiadas para ciertos temas, no una IA generativa. El selector de perfiles es demostrativo, **no autenticación real**. No cargar información privada ni exponer la app públicamente.

## Recomendación para la evaluación universitaria
Presentar metodología, etiquetas sintéticas, matriz de confusión, precisión/sensibilidad/F1/ROC-AUC, fuentes documentales, preguntas que el bot no puede responder, análisis de sensibilidad y límites del simulador. Medir también tiempos de ejecución con volúmenes distintos para Cómputo de Alto Rendimiento.
