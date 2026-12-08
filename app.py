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

    div[data-testid="stPills"] {
        display: flex !important;
        justify-content: center !important;
        width: 100% !important;
    }

    div[data-testid="stPills"] > div {
        justify-content: center !important;
    }

    div.stButton > button {
        background-color: #1d4ed8 !important;
        color: #ffffff !important;
        border: none !important;
        border-radius: 0.65rem !important;
        font-weight: 600 !important;
        padding: 0.6rem 1.2rem !important;
        width: 100% !important;
        margin-top: 0.5rem !important;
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

# Solo dos modos: Grabar Video o Grabar Audio
record_mode = st.pills(
    "Modo de grabacion",
    options=["Grabar Video", "Grabar Audio"],
    default="Grabar Video",
    label_visibility="collapsed"
)

is_video = record_mode == "Grabar Video"
media_kind = "video" if is_video else "audio"

# Componente HTML5 con botones de Grabar y Detener (sin cronometro)
recorder_html = f"""
<div style="
    background: #111827;
    border: 1px solid #1f2937;
    border-radius: 1rem;
    padding: 1.1rem;
    color: #f3f4f6;
    font-family: 'Inter', sans-serif;
">
    <div style="display: flex; gap: 10px; justify-content: center; margin-bottom: 0.85rem;">
        <button id="btn-start" onclick="startRecording()" style="
            background: #dc2626;
            color: #ffffff;
            border: none;
            border-radius: 0.6rem;
            padding: 0.55rem 1.2rem;
            font-size: 0.88rem;
            font-weight: 600;
            cursor: pointer;
        ">Grabar { "video" if is_video else "audio" }</button>
        <button id="btn-stop" onclick="stopRecording()" disabled style="
            background: #374151;
            color: #9ca3af;
            border: none;
            border-radius: 0.6rem;
            padding: 0.55rem 1.2rem;
            font-size: 0.88rem;
            font-weight: 600;
            cursor: not-allowed;
        ">Detener</button>
    </div>

    <div id="status-text" style="text-align: center; font-size: 0.8rem; color: #9ca3af; margin-bottom: 0.75rem;">
        Listo para grabar (max. 60s).
    </div>

    <div style="display: flex; justify-content: center;">
        {"<video id='preview' autoplay muted playsinline style='display:none; width:100%; max-width:340px; border-radius:0.75rem; border:1px solid #1f2937;'></video>" if is_video else ""}
        <audio id="audio-playback" controls style="display:none; width:100%; max-width:360px;"></audio>
    </div>
</div>

<script>
    const mode = "{media_kind}";
    let mediaRecorder = null;
    let chunks = [];
    let streamRef = null;
    let autoStopTimeout = null;

    function sendToStreamlit(payload) {{
        window.parent.postMessage({{
            isStreamlitMessage: true,
            type: "streamlit:setComponentValue",
            value: payload
        }}, "*");
    }}

    window.addEventListener("load", () => {{
        window.parent.postMessage({{
            isStreamlitMessage: true,
            type: "streamlit:componentReady",
            apiVersion: 1
        }}, "*");
    }});

    async function startRecording() {{
        const btnStart = document.getElementById("btn-start");
        const btnStop = document.getElementById("btn-stop");
        const statusEl = document.getElementById("status-text");
        const audioEl = document.getElementById("audio-playback");
        const videoEl = document.getElementById("preview");

        chunks = [];
        if (audioEl) audioEl.style.display = "none";

        try {{
            const constraints = mode === "video"
                ? {{ video: {{ facingMode: "user" }}, audio: true }}
                : {{ audio: true }};

            streamRef = await navigator.mediaDevices.getUserMedia(constraints);

            if (mode === "video" && videoEl) {{
                videoEl.srcObject = streamRef;
                videoEl.muted = true;
                videoEl.style.display = "block";
            }}

            mediaRecorder = new MediaRecorder(streamRef);
            mediaRecorder.ondataavailable = (e) => {{
                if (e.data && e.data.size > 0) chunks.push(e.data);
            }};

            mediaRecorder.onstop = () => {{
                const mimeType = mediaRecorder.mimeType || (mode === "video" ? "video/webm" : "audio/webm");
                const blob = new Blob(chunks, {{ type: mimeType }});
                const url = URL.createObjectURL(blob);

                if (streamRef) {{
                    streamRef.getTracks().forEach(t => t.stop());
                }}

                if (mode === "video" && videoEl) {{
                    videoEl.srcObject = null;
                    videoEl.muted = false;
                    videoEl.controls = true;
                    videoEl.src = url;
                }} else if (audioEl) {{
                    audioEl.src = url;
                    audioEl.style.display = "block";
                }}

                const reader = new FileReader();
                reader.onloadend = () => {{
                    const base64Data = reader.result.split(",")[1];
                    statusEl.textContent = "Grabacion lista.";
                    sendToStreamlit({{
                        kind: mode,
                        mimeType: mimeType,
                        base64: base64Data
                    }});
                }};
                reader.readAsDataURL(blob);
            }};

            mediaRecorder.start();
            btnStart.disabled = true;
            btnStart.style.background = "#7f1d1d";
            btnStart.style.cursor = "not-allowed";

            btnStop.disabled = false;
            btnStop.style.background = "#1d4ed8";
            btnStop.style.color = "#ffffff";
            btnStop.style.cursor = "pointer";

            statusEl.textContent = "Grabando... haz clic en Detener cuando termines.";
            statusEl.style.color = "#f87171";

            autoStopTimeout = setTimeout(() => {{
                if (mediaRecorder && mediaRecorder.state === "recording") {{
                    stopRecording();
                }}
            }}, 60000);

        }} catch (err) {{
            statusEl.textContent = "No se pudo acceder al microfono o camara: " + err.message;
            statusEl.style.color = "#f87171";
        }}
    }}

    function stopRecording() {{
        if (autoStopTimeout) clearTimeout(autoStopTimeout);
        const btnStart = document.getElementById("btn-start");
        const btnStop = document.getElementById("btn-stop");
        const statusEl = document.getElementById("status-text");

        if (mediaRecorder && mediaRecorder.state === "recording") {{
            mediaRecorder.stop();
        }}

        btnStart.disabled = false;
        btnStart.style.background = "#dc2626";
        btnStart.style.cursor = "pointer";

        btnStop.disabled = true;
        btnStop.style.background = "#374151";
        btnStop.style.color = "#9ca3af";
        btnStop.style.cursor = "not-allowed";

        statusEl.textContent = "Procesando grabacion...";
        statusEl.style.color = "#9ca3af";
    }}
</script>
"""

recorded_data = components.html(recorder_html, height=290 if is_video else 155)

if isinstance(recorded_data, dict) and recorded_data.get("base64"):
    st.session_state["last_recording"] = recorded_data

recording = st.session_state.get("last_recording")

if recording and client is not None:
    if st.button("Analizar y ver que mejorar", key="btn_analizar_grabacion"):
        with st.spinner("Analizando tu grabacion con Gemini..."):
            remote_file = None
            temp_path = None
            try:
                ext = "mp4" if recording.get("kind") == "video" else "webm"
                temp_path = os.path.join("/tmp", f"grabacion_oratoria.{ext}")
                raw_bytes = base64.b64decode(recording["base64"])

                with open(temp_path, "wb") as f:
                    f.write(raw_bytes)

                remote_file = client.files.upload(file=temp_path)

                while remote_file.state.name == "PROCESSING":
                    time.sleep(2)
                    remote_file = client.files.get(name=remote_file.name)

                if remote_file.state.name != "ACTIVE":
                    raise Exception("El archivo no pudo ser procesado.")

                prompt = """
                Actua como coach de oratoria y comunicacion persuasiva de Cuarto Espacio.
                El usuario acaba de grabar su presentacion inicial como si arrancara una exposicion.
                Entrega abajo un feedback claro, directo y accionable enfocado en QUE MEJORAR:
                - Que impacto logra en los primeros segundos y en el mensaje.
                - Que puntos concretos debe mejorar de inmediato (apertura/gancho, tono y ritmo de voz, pausas, claridad, seguridad o presencia).
                - Un ejemplo corto de como reformular su inicio para que tenga mayor impacto.
                """

                response = client.models.generate_content(
                    model="gemini-3.8-flash",
                    contents=[remote_file, prompt]
                )

                st.markdown("---")
                st.markdown("### Qué debes mejorar")
                st.markdown(response.text)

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
