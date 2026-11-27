"""Textos informativos editables: completar responsable y contacto antes de publicar."""
VERSION_AVISO = '2026-11-20 / borrador 1'

AVISO_PRIVACIDAD = '''
### Aviso de privacidad de HipotecaBot

**Estado del documento:** borrador para uso local y académico. **Antes de publicar el sitio** se debe identificar a la persona u organización responsable y facilitar un medio real de contacto. Este texto no acredita cumplimiento legal por sí solo.

**Responsable del tratamiento.** [PENDIENTE: nombre completo o razón social del responsable], con domicilio [PENDIENTE: domicilio del responsable] y contacto [PENDIENTE: correo de privacidad]. HipotecaBot es un proyecto independiente y **no es un portal oficial del INVI**.

**Datos utilizados.** Al crear una cuenta local se solicita un correo electrónico y una contraseña. El programa almacena el correo y una derivación criptográfica de la contraseña con sal (no la contraseña legible) en `datos/usuarios_locales.sqlite3` de la computadora que aloja el proyecto. El nombre mostrado en pantalla es ilustrativo. Durante una sesión puede procesar preguntas escritas, importes introducidos en la calculadora, historial de conversación y grabaciones de voz elegidas por el usuario.

**Finalidades.** Administrar el registro y acceso local, mostrar la información disponible, responder preguntas, efectuar cálculos orientativos de créditos y permitir que se pruebe el funcionamiento de la aplicación. **No** se verifica la identidad de titulares ni se ejecutan transacciones financieras reales.

**Servicios externos de voz.** Si utiliza reconocimiento por voz o voz sintética, el audio o texto necesario **puede enviarse** a los proveedores externos utilizados por las librerías configuradas (por ejemplo, reconocimiento de Google, gTTS o Fish Audio). Consulte sus avisos y condiciones antes de habilitar estas funciones. No se debe introducir información personal, contraseñas ni datos bancarios en las preguntas de voz o chat.

**Almacenamiento y conservación.** La cuenta se conserva en la base de datos local hasta que se elimine desde **Privacidad y ayuda** o el responsable la suprima. La conversación se mantiene durante la sesión de uso y puede finalizar al cerrar la visita. Las copias de seguridad, registros del equipo o datos tratados por servicios externos no se eliminan mediante el botón local.

**Derechos de acceso, rectificación, cancelación y oposición.** El usuario puede solicitar información y ejercer sus derechos ante el responsable identificado arriba, una vez se hayan completado sus datos. Para eliminar la cuenta de este equipo puede usar la sección **Privacidad y ayuda**. Para corregir un correo registrado en esta versión local, elimine la cuenta y regístrela nuevamente.

**Compartición y transferencias.** Esta aplicación no tiene una función de compartir cuentas con el INVI. Las funciones opcionales de voz implican el tratamiento por proveedores externos indicado anteriormente. Cualquier despliegue público requiere revisar alojamiento, registros, subencargados, transferencias y medidas de seguridad concretas.

**Cambios al aviso.** Las actualizaciones se comunicarán en esta misma sección de la aplicación, indicando la versión y fecha.

**Nota:** es necesario revisar este borrador conforme a la legislación aplicable en México y a la configuración real del sistema antes de utilizar datos de usuarios reales.
'''

TERMINOS = '''
### Términos y condiciones de uso

**Uso previsto.** HipotecaBot es una herramienta académica e informativa para consultar reportes agregados, explorar historiales de práctica y calcular mensualidades orientativas.

**Cuenta local.** El correo y la contraseña permiten acceder a una cuenta guardada en el equipo que ejecuta la aplicación; no constituyen verificación de identidad ante el INVI. Utilice una contraseña exclusiva, no reutilizada en otros servicios.

**Cifras y cálculos.** El Excel contiene información agregada y registros individuales de práctica. Los cálculos de crédito dependen de los parámetros introducidos y no constituyen una oferta, aprobación o tabla contractual del INVI.

**Pagos.** Los abonos registrados en la aplicación son ejercicios de prueba: no hay cobro, transferencia ni comprobantes oficiales.

**Uso adecuado.** No ingrese números de tarjeta, contraseñas de otras cuentas, documentos personales, números de expediente de personas reales ni información financiera confidencial.

**Privacidad.** Consulte el **Aviso de privacidad** disponible antes del ingreso y en la pestaña **Privacidad y ayuda**. El uso de micrófono y voz puede requerir proveedores de servicios externos.

**Disponibilidad.** Al ser un prototipo local, puede presentar interrupciones o cambios. Antes de publicarlo a terceros hacen falta mejoras de seguridad, políticas y revisión legal.
'''

PREGUNTAS_FRECUENTES = [
    ('¿HipotecaBot pertenece al INVI?', 'No. Es un proyecto independiente orientado al aprendizaje y la consulta de información.'),
    ('¿Mi correo me vincula con un crédito?', 'No. La cuenta local no acredita titularidad ni recupera el saldo real de una persona.'),
    ('¿Qué pasa con mi contraseña?', 'Se guarda un hash derivado con sal dentro de una base SQLite local. No utilice contraseñas que ya use en servicios reales.'),
    ('¿Se realizan pagos de verdad?', 'No. La sección de pagos registra ejercicios locales y no envía dinero.'),
    ('¿Puedo borrar mi cuenta?', 'Sí. Use «Eliminar mi cuenta local» en esta sección y confirme con su contraseña. Este proceso no elimina respaldos externos.'),
    ('¿Cómo se calcula la mensualidad?', 'La calculadora usa el monto, plazo, tasa y descuentos seleccionados. No incorpora costos o condiciones contractuales que no se hayan capturado.'),
    ('¿El asistente puede equivocarse?', 'Sí. Revise la hoja de datos, la tabla de pagos y cualquier condición contractual en fuentes verificadas.'),
]
