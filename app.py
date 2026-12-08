En la captura se ve por qué sigue ocurriendo: poner `st.pills` dentro de `st.columns` agrega márgenes laterales y el contenedor interno de `stPills` en esta versión de Streamlit usa `stButtonGroup`, por lo que necesita `justify-content: center` directo en su contenedor interno para quedar en el centro exacto. Además, la barra interna de `st.audio_input` mantiene un fondo claro por defecto, así que podemos oscurecerla con un filtro limpio sin tapar el micrófono ni el `00:00`.

Aquí tienes el **`app.py`** corregido:

```python
# -*- coding: utf-8 -*-
import os
import time
import streamlit as st
from google import genai

# Configuracion de la pagina, titulo y favicon oficial de Cuarto Espacio
st.set_page_config(
    page_title="Cuarto Espacio | Simulador de Oratoria",
    page_icon="https://cuartoespacio.co/wp-content/uploads/2021/04/cropped-favicon-1-32x32.png",
    layout="centered"
)

# Estilos CSS minimalistas en modo oscuro
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap');

    .stApp {
        background-color: #030712;
        color: #f3f4f6;
        font-family: 'Inter', sans-serif;
    }

    .block-container {
        padding-top: 1.5rem !important;
        padding-left: 1rem !important;
        padding-right: 1rem !important;
        max-width: 44rem !important;
    }

    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}

    h1, h2, h3 {
        color: #f9fafb !important;
        font-family: 'Inter', sans-serif;
        font-weight: 700;
    }

    /* Centrado horizontal exacto de Grabar Audio y Grabar Video */
    div[data-testid="stPills"],
    div[data-testid="stButtonGroup"] {
        display: flex !important;
        justify-content: center !important;
        align-items: center !important;
        width: 100% !important;
    }

    div[data-testid="stPills"] > div,
    div[data-testid="stButtonGroup"] > div {
        display: flex !important;
        justify-content: center !important;
        align-items: center !important;
        margin: 0 auto !important;
    }

    /* Marco oscuro para audio y camara */
    div[data-testid="stAudioInput"],
    div[data-testid="stCameraInput"] {
        background-color: #111827 !important;
        border: 1px solid #1f2937 !important;
        border-radius: 1rem !important;
        padding: 0.9rem !important;
    }

    /* Oscurecer barra interna de audio manteniendo visibilidad del microfono */
    div[data-testid="stAudioInput"] section {
        filter: invert(0.92) hue-rotate(180deg);
        border-radius: 0.65rem;
    }

    div.stButton > button {
        background-color: #1d4ed8 !important;
        color: #ffffff !important;
        border: none !important;
        border-radius: 0.65rem !important;
        font-weight: 600 !important;
        padding: 0.6rem 1.2rem !important;
        width: 100% !important;
        margin-top: 0.6rem !important;
    }

    div.stButton > button:hover {
        background-color: #1e40af !important;
    }
</style>
""", unsafe_allow_html=True)

# Carga segura de la API Key desde Streamlit Secrets
try:
    API_KEY = st.secrets["GEMINI_API_KEY"]
    client = genai.Client(api_key=API_KEY)
except Exception:
    client = None
    st.error("Error: Configura tu GEMINI_API_KEY en los Secrets de Streamlit Cloud.")

# Encabezado e instruccion
st.markdown("""
<div style="text-align: center; max-width: 42rem; margin: 0 auto 1.2rem auto;">
    <h2 style="font-size: 1.65rem; font-weight: 800; letter-spacing: -0.025em; margin-bottom: 0.5rem;">
        Evalua tu oratoria con precision de experto
    </h2>
    <p style="color: #d1d5db; font-size: 0.92rem; line-height: 1.5; margin: 0;">
        Haz click en grabar y preséntate como si iniciaras una exposición,<br>
        Te diremos que impacto logras y como mejorarlo
    </p>
</div>
""", unsafe_allow_html=True)

# Botones centrados para grabar audio o video
record_mode = st.pills(
    "Modo de grabacion",
    options=["Grabar Audio", "Grabar Video"],
    default="Grabar Audio",
    label_visibility="collapsed"
)

media_to_process = None
default_ext = "wav"

if record_mode == "Grabar Audio":
    recorded_audio = st.audio_input("Grabar audio", label_visibility="collapsed")
    if recorded_audio is not None:
        media_to_process = recorded_audio
        default_ext = "wav"

elif record_mode == "Grabar Video":
    recorded_cam = st.camera_input("Grabar video", label_visibility="collapsed")
    if recorded_cam is not None:
        media_to_process = recorded_cam
        default_ext = "jpg"

if media_to_process is not None and client is not None:
    if st.button("Analizar y ver que mejorar", key="btn_analizar"):
        with st.spinner("Analizando tu presentacion con Gemini..."):
            remote_file = None
            temp_path = None
            try:
                temp_path = os.path.join("/tmp", f"grabacion_oratoria.{default_ext}")
                with open(temp_path, "wb") as f:
                    f.write(media_to_process.getbuffer())

                remote_file = client.files.upload(file=temp_path)

                while remote_file.state.name == "PROCESSING":
                    time.sleep(2)
                    remote_file = client.files.get(name=remote_file.name)

                if remote_file.state.name != "ACTIVE":
                    raise Exception("El archivo no pudo ser procesado.")

                prompt = """
                Actua como coach de oratoria y comunicacion persuasiva de Cuarto Espacio.
                Responde en UN SOLO PARRAFO concreto, directo y sin listas ni viñetas (de entre 4 y 6 oraciones).
                Di que impacto logra en el arranque de su presentacion y que punto puntual debe mejorar de inmediato para generar mayor conviccion.
                """

                response = client.models.generate_content(
                    model="gemini-3.8-flash",
                    contents=[remote_file, prompt]
                )

                st.markdown("---")
                st.markdown("### Qué debes mejorar")
                st.write(response.text.strip())

            except Exception as e:
                clean_error = "".join(c if ord(c) < 128 else " " for c in str(e))
                st.error(f"Error al analizar: {clean_error}")

            finally:
                if remote_file:
                    try:
                        client.files.delete(name=remote_file.name)
                    except Exception:
                        pass
                if temp_path and os.path.exists(temp_path):
                    try:
                        os.remove(temp_path)
                    except Exception:
                        pass

```
