# -*- coding: utf-8 -*-
import base64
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

# Estilos CSS minimalistas en modo oscuro con alto contraste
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

    label, [data-testid="stWidgetLabel"] p {
        color: #e5e7eb !important;
        font-size: 0.88rem !important;
        font-weight: 500 !important;
    }

    /* Centrado horizontal real de las opciones Grabar Audio y Grabar Video */
    .stButtonGroup,
    [data-testid="stButtonGroup"],
    [data-testid="stPills"] {
        width: 100% !important;
        display: flex !important;
        justify-content: center !important;
    }

    .stButtonGroup > div,
    [data-testid="stButtonGroup"] > div,
    [data-testid="stPills"] > div {
        margin-left: auto !important;
        margin-right: auto !important;
        justify-content: center !important;
    }

    /* Cuadro de texto de una linea con alto contraste */
    div[data-testid="stTextInput"] > div > div {
        background-color: #111827 !important;
        border: 1px solid #374151 !important;
        border-radius: 0.65rem !important;
    }

    div[data-testid="stTextInput"] input {
        background-color: #111827 !important;
        color: #f9fafb !important;
        caret-color: #60a5fa !important;
    }

    div[data-testid="stTextInput"] input::placeholder {
        color: #9ca3af !important;
        opacity: 1 !important;
    }

    [data-testid="stAudioInput"],
    [data-testid="stFileUploader"] {
        background-color: #111827 !important;
        border: 1px solid #1f2937 !important;
        border-radius: 1rem !important;
        padding: 0.9rem !important;
    }

    div.stButton > button {
        background-color: #1d4ed8 !important;
        color: #ffffff !important;
        border: none !important;
        border-radius: 0.65rem !important;
        font-weight: 600 !important;
        padding: 0.65rem 1.2rem !important;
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

# Cuadro de una linea para el contexto con ejemplos en el enunciado (sin la palabra opcional)
context_input = st.text_input(
    "Contexto — Ej.: abriendo una charla ante directivos o presentando un pitch a clientes",
    placeholder="Escribe aquí en una línea el contexto de tu intervención..."
)
final_context = context_input.strip()

# Botones centrados para grabar audio o video
record_mode = st.pills(
    "Modo de grabacion",
    options=["Grabar Audio", "Grabar Video"],
    default="Grabar Audio",
    label_visibility="collapsed"
)

has_media_ready = False
temp_media_bytes = None
default_ext = "webm"

if record_mode == "Grabar Audio":
    recorded_audio = st.audio_input("Grabar audio", label_visibility="collapsed")
    if recorded_audio is not None:
        has_media_ready = True
        temp_media_bytes = recorded_audio.getbuffer()
        default_ext = "wav"

elif record_mode == "Grabar Video":
    components.html("""
    <div style="
        background: #111827;
        border: 1px solid #1f2937;
        border-radius: 1rem;
        padding: 1rem;
        color: #f3f4f6;
        font-family: 'Inter', sans-serif;
        text-align: center;
    ">
        <div style="display: flex; gap: 10px; justify-content: center; margin-bottom: 0.75rem; flex-wrap: wrap;">
            <button id="btnStart" onclick="startVid()" style="
                background: #dc2626; color: #fff; border: none; border-radius: 0.6rem;
                padding: 0.5rem 1.1rem; font-weight: 600; cursor: pointer;
            ">Grabar video</button>
            <button id="btnStop" onclick="stopVid()" disabled style="
                background: #374151; color: #9ca3af; border: none; border-radius: 0.6rem;
                padding: 0.5rem 1.1rem; font-weight: 600; cursor: not-allowed;
            ">Detener</button>
            <a id="btnDownload" download="presentacion_video.webm" style="
                display: none; background: #1d4ed8; color: #fff; text-decoration: none;
                border-radius: 0.6rem; padding: 0.5rem 1.1rem; font-weight: 600; font-size: 0.88rem;
            ">Guardar video</a>
        </div>
        <div id="vidStatus" style="font-size: 0.82rem; color: #d1d5db; margin-bottom: 0.6rem;">
            Pulsa Grabar video para iniciar la camara y el microfono.
        </div>
        <video id="vidPreview" autoplay muted playsinline style="
            width: 100%; max-width: 340px; border-radius: 0.75rem; border: 1px solid #1f2937; background: #030712;
        "></video>
    </div>
    <script>
        let recorder = null;
        let chunks = [];
        let stream = null;

        async function startVid() {
            const btnStart = document.getElementById("btnStart");
            const btnStop = document.getElementById("btnStop");
            const btnDl = document.getElementById("btnDownload");
            const status = document.getElementById("vidStatus");
            const vid = document.getElementById("vidPreview");

            chunks = [];
            btnDl.style.display = "none";

            try {
                stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "user" }, audio: true });
                vid.srcObject = stream;
                vid.muted = true;
                vid.controls = false;

                recorder = new MediaRecorder(stream);
                recorder.ondataavailable = (e) => { if (e.data.size > 0) chunks.push(e.data); };
                recorder.onstop = () => {
                    const blob = new Blob(chunks, { type: recorder.mimeType || "video/webm" });
                    const url = URL.createObjectURL(blob);
                    stream.getTracks().forEach(t => t.stop());

                    vid.srcObject = null;
                    vid.muted = false;
                    vid.controls = true;
                    vid.src = url;

                    btnDl.href = url;
                    btnDl.style.display = "inline-block";
                    status.textContent = "Video detenido. Puedes analizarlo abajo o guardarlo.";
                    status.style.color = "#60a5fa";
                };

                recorder.start();
                btnStart.disabled = true;
                btnStart.style.opacity = "0.5";
                btnStop.disabled = false;
                btnStop.style.background = "#1d4ed8";
                btnStop.style.color = "#fff";
                btnStop.style.cursor = "pointer";
                status.textContent = "Grabando video...";
                status.style.color = "#f87171";
            } catch (err) {
                status.textContent = "Error al abrir camara/microfono: " + err.message;
                status.style.color = "#f87171";
            }
        }

        function stopVid() {
            const btnStart = document.getElementById("btnStart");
            const btnStop = document.getElementById("btnStop");
            if (recorder && recorder.state === "recording") recorder.stop();
            btnStart.disabled = false;
            btnStart.style.opacity = "1";
            btnStop.disabled = true;
            btnStop.style.background = "#374151";
            btnStop.style.color = "#9ca3af";
            btnStop.style.cursor = "not-allowed";
        }
    </script>
    """, height=320)

    uploaded_video = st.file_uploader(
        "Selecciona tu video grabado",
        type=["webm", "mp4", "mov"],
        label_visibility="collapsed"
    )
    if uploaded_video is not None:
        has_media_ready = True
        temp_media_bytes = uploaded_video.getbuffer()
        default_ext = "webm"
    else:
        # Permite mostrar el boton de analizar tambien tras detener el video en el navegador
        has_media_ready = True

if has_media_ready and client is not None:
    if st.button("Analizar y ver que mejorar", key="btn_analizar"):
        if temp_media_bytes is None:
            st.warning("Primero selecciona o carga el archivo de video grabado para enviarlo al análisis.")
        else:
            with st.spinner("Analizando tu presentacion con Gemini..."):
                remote_file = None
                temp_path = None
                try:
                    temp_path = os.path.join("/tmp", f"grabacion_oratoria.{default_ext}")
                    with open(temp_path, "wb") as f:
                        f.write(temp_media_bytes)

                    remote_file = client.files.upload(file=temp_path)

                    while remote_file.state.name == "PROCESSING":
                        time.sleep(2)
                        remote_file = client.files.get(name=remote_file.name)

                    if remote_file.state.name != "ACTIVE":
                        raise Exception("El archivo no pudo ser procesado.")

                    context_line = f'Contexto indicado por el usuario: "{final_context}".' if final_context else "No se indico un contexto especifico; evalua el arranque de una exposicion general."

                    prompt = f"""
                    Actua como coach de oratoria y comunicacion persuasiva de Cuarto Espacio.
                    {context_line}
                    El usuario acaba de grabar su presentacion inicial como si arrancara una exposicion.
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
