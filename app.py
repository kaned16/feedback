# -*- coding: utf-8 -*-
import os
import time
import streamlit as st
import streamlit.components.v1 as components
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

    /* Centrar pills de modo de grabacion */
    div[data-testid="stPills"] {
        display: flex !important;
        justify-content: center !important;
        width: 100% !important;
    }

    div[data-testid="stPills"] > div {
        justify-content: center !important;
    }

    /* Estilo oscuro para audio_input y camera_input */
    div[data-testid="stAudioInput"], div[data-testid="stCameraInput"] {
        background-color: #111827 !important;
        border: 1px solid #1f2937 !important;
        border-radius: 1rem !important;
        padding: 0.9rem !important;
    }

    div[data-testid="stAudioInput"] section, div[data-testid="stCameraInput"] section {
        background-color: #0b0f19 !important;
        border: 1px dashed #374151 !important;
        border-radius: 0.75rem !important;
    }

    div[data-testid="stAudioInput"] *, div[data-testid="stCameraInput"] * {
        color: #f3f4f6 !important;
    }

    div.stButton > button {
        background-color: #1d4ed8 !important;
        color: #ffffff !important;
        border: none !important;
        border-radius: 0.65rem !important;
        font-weight: 600 !important;
        padding: 0.55rem 1.2rem !important;
        width: 100% !important;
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

# Encabezado e instruccion principal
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

# Cronometro visual de maximo 60 segundos
components.html("""
<div style="
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    background: #111827;
    border: 1px solid #1f2937;
    border-radius: 0.85rem;
    padding: 0.75rem 1rem;
    margin: 0 auto 0.5rem auto;
    max-width: 340px;
    font-family: 'Inter', sans-serif;
    color: #f9fafb;
">
    <div style="font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.08em; color: #9ca3af; margin-bottom: 0.25rem;">
        Tiempo maximo: 60 segundos
    </div>
    <div id="timer-display" style="font-size: 1.75rem; font-weight: 800; font-variant-numeric: tabular-nums; color: #60a5fa; margin-bottom: 0.5rem;">
        00:60
    </div>
    <div style="display: flex; gap: 8px;">
        <button onclick="startTimer()" style="
            background: #1d4ed8; color: #fff; border: none; border-radius: 0.5rem;
            padding: 0.35rem 0.75rem; font-size: 0.78rem; font-weight: 600; cursor: pointer;
        ">Iniciar cronometro</button>
        <button onclick="resetTimer()" style="
            background: #1f2937; color: #e5e7eb; border: 1px solid #374151; border-radius: 0.5rem;
            padding: 0.35rem 0.75rem; font-size: 0.78rem; font-weight: 600; cursor: pointer;
        ">Reiniciar</button>
    </div>
</div>
<script>
    let remaining = 60;
    let intervalId = null;

    function renderTime() {
        const el = document.getElementById("timer-display");
        const sec = String(remaining).padStart(2, "0");
        el.textContent = "00:" + sec;
        if (remaining <= 10) {
            el.style.color = "#f87171";
        } else if (remaining <= 20) {
            el.style.color = "#fbbf24";
        } else {
            el.style.color = "#60a5fa";
        }
    }

    function startTimer() {
        if (intervalId) return;
        if (remaining <= 0) remaining = 60;
        intervalId = setInterval(() => {
            if (remaining > 0) {
                remaining--;
                renderTime();
            } else {
                clearInterval(intervalId);
                intervalId = null;
            }
        }, 1000);
    }

    function resetTimer() {
        clearInterval(intervalId);
        intervalId = null;
        remaining = 60;
        renderTime();
    }
</script>
""", height=135)

# Selector exclusivo entre grabar audio o grabar/capturar con camara
record_mode = st.pills(
    "Modo de grabacion",
    options=["Grabar Audio", "Grabar Video"],
    default="Grabar Audio",
    label_visibility="collapsed"
)

media_to_process = None
default_filename = "grabacion_oratoria.wav"

if record_mode == "Grabar Audio":
    recorded_audio = st.audio_input("Grabar tu presentacion (maximo 60 segundos)", label_visibility="collapsed")
    if recorded_audio is not None:
        media_to_process = recorded_audio
        default_filename = "presentacion_audio.wav"

elif record_mode == "Grabar Video":
    recorded_camera = st.camera_input("Grabar tu presentacion con camara (maximo 60 segundos)", label_visibility="collapsed")
    if recorded_camera is not None:
        media_to_process = recorded_camera
        default_filename = "presentacion_camara.jpg"

if media_to_process is not None and client is not None:
    st.markdown("<div style='margin-top: 0.8rem;'></div>", unsafe_allow_html=True)
    if st.button("Analizar mi presentacion", key="btn_analizar"):
        with st.spinner("Analizando tu intervencion con Gemini..."):
            remote_file = None
            temp_path = None
            try:
                raw_name = getattr(media_to_process, "name", default_filename)
                safe_filename = "".join(c for c in raw_name if ord(c) < 128 and c not in '/\\?%*:|"<>')
                if not safe_filename:
                    safe_filename = default_filename

                temp_path = os.path.join("/tmp", safe_filename)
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
                Evalua esta presentacion inicial (de maximo 60 segundos) como si el orador estuviera arrancando una exposicion.
                Explica de forma clara, directa y accionable:
                1. Que impacto logra en los primeros segundos y en el conjunto de la intervencion.
                2. Como puede mejorarlo de inmediato (en voz, ritmo, pausas, claridad del gancho, seguridad o presencia).
                """

                response = client.models.generate_content(
                    model="gemini-3.8-flash",
                    contents=[remote_file, prompt]
                )

                st.markdown("### Diagnostico y como mejorarlo")
                st.markdown(response.text)

            except Exception as e:
                clean_error = "".join(c if ord(c) < 128 else " " for c in str(e))
                st.error(f"Error de procesamiento: {clean_error}")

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
