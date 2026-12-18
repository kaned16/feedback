# -*- coding: utf-8 -*-
import hashlib
import os
import random
import time
import streamlit as st
from google import genai
from google.genai import types

st.set_page_config(
    page_title="Cuarto Espacio | Simulador de Oratoria",
    page_icon="https://cuartoespacio.co/wp-content/uploads/2021/04/cropped-favicon-1-32x32.png",
    layout="centered"
)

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

try:
    API_KEY = st.secrets["GEMINI_API_KEY"]
    client = genai.Client(
        api_key=API_KEY,
        http_options=types.HttpOptions(timeout=120000),
    )
except Exception:
    client = None
    st.error("Error: Configura tu GEMINI_API_KEY en los Secrets de Streamlit Cloud.")

MODEL_CANDIDATES = [
    "gemini-3.8-flash",
    "gemini-2.5-flash",
]


def _file_hash(raw_bytes: bytes, context_text: str, scope: str) -> str:
    h = hashlib.sha256()
    h.update(raw_bytes)
    h.update(f"|{context_text}|{scope}".encode("utf-8"))
    return h.hexdigest()


def _build_prompt(context_text: str, scope: str) -> str:
    context_line = (
        f'Contexto: "{context_text}".'
        if context_text
        else "Contexto: arranque de una exposicion general."
    )
    scope_line = (
        "Enfocate principalmente en los primeros 20 segundos (arranque y gancho). "
        if scope == "hook_20s"
        else "Evalua el clip completo poniendo enfasis en el arranque. "
    )
    return (
        f"{context_line} {scope_line}"
        "Eres un coach de oratoria y comunicacion persuasiva de Cuarto Espacio. "
        "Responde SIEMPRE en español, en UN SOLO PARRAFO claro, completo y directo (de 3 a 5 oraciones), "
        "sin listas, viñetas ni encabezados: explica que impacto logra en el arranque de su intervencion "
        "y que punto puntual debe mejorar de inmediato para generar mayor conviccion."
    )


def _generate_with_retry(contents, context_text: str, scope: str) -> str:
    prompt = _build_prompt(context_text, scope)
    last_error = None
    retryable = ("503", "UNAVAILABLE", "429", "504", "DEADLINE_EXCEEDED", "timeout")

    for model_name in MODEL_CANDIDATES:
        for attempt in range(2):
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=[*contents, prompt],
                    config=types.GenerateContentConfig(
                        max_output_tokens=600,
                        temperature=0.4,
                    ),
                )
                text = (response.text or "").strip()
                if len(text) > 25:
                    return text
            except Exception as e:
                last_error = e
                err_str = str(e).lower()
                if any(tok.lower() in err_str for tok in retryable):
                    time.sleep(1.5 + attempt + random.uniform(0, 0.6))
                    continue
                raise

    raise last_error if last_error else RuntimeError("No se obtuvo respuesta del modelo.")


def analyze_media(raw_bytes: bytes, mime_type: str, ext: str, context_text: str, scope: str) -> str:
    cache = st.session_state.setdefault("analysis_cache", {})
    key = _file_hash(raw_bytes, context_text, scope)
    if key in cache:
        return cache[key]

    is_video = mime_type.startswith("video/")
    if not is_video and len(raw_bytes) < 3 * 1024 * 1024:
        part = types.Part.from_bytes(data=raw_bytes, mime_type=mime_type)
        result = _generate_with_retry([part], context_text, scope)
        cache[key] = result
        return result

    remote_file = None
    temp_path = None
    try:
        temp_path = os.path.join("/tmp", f"oratoria_{int(time.time())}.{ext}")
        with open(temp_path, "wb") as f:
            f.write(raw_bytes)

        remote_file = client.files.upload(file=temp_path)
        while remote_file.state.name == "PROCESSING":
            time.sleep(2)
            remote_file = client.files.get(name=remote_file.name)

        if remote_file.state.name != "ACTIVE":
            raise RuntimeError("El archivo no pudo ser procesado.")

        result = _generate_with_retry([remote_file], context_text, scope)
        cache[key] = result
        return result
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


st.markdown("""
<div style="text-align: center; max-width: 42rem; margin: 0 auto 1.2rem auto;">
    <h2 style="font-size: 1.65rem; font-weight: 800; letter-spacing: -0.025em; margin-bottom: 0.5rem;">
        Evalua tu oratoria con precision de experto
    </h2>
    <p style="color: #d1d5db; font-size: 0.92rem; line-height: 1.5; margin: 0;">
        Haz click en grabar o sube tu clip como si iniciaras una exposición,<br>
        Te diremos que impacto logras y como mejorarlo
    </p>
</div>
""", unsafe_allow_html=True)

context_input = st.text_input(
    "Contexto — Ej.: abriendo una charla ante directivos o presentando un pitch a clientes",
    placeholder="Escribe aquí en una línea el contexto de tu intervención..."
)
final_context = context_input.strip()

record_mode = st.pills(
    "Modo de entrada",
    options=["Grabar Audio", "Cargar Video"],
    default="Grabar Audio",
    label_visibility="collapsed"
)

if record_mode == "Grabar Audio":
    recorded_audio = st.audio_input("Grabar audio", label_visibility="collapsed")
    if recorded_audio is not None and client is not None:
        if st.button("Analizar", key="btn_analizar_audio"):
            with st.spinner("Analizando..."):
                try:
                    feedback = analyze_media(
                        bytes(recorded_audio.getbuffer()),
                        "audio/wav",
                        "wav",
                        final_context,
                        "full",
                    )
                    st.session_state["last_feedback"] = feedback
                    st.session_state["last_error"] = None
                except Exception as e:
                    clean_error = "".join(c if ord(c) < 128 else " " for c in str(e))
                    st.session_state["last_error"] = f"Error al analizar: {clean_error}"

elif record_mode == "Cargar Video":
    uploaded_video = st.file_uploader(
        "Sube tu video",
        type=["mp4", "mov", "webm", "m4v"],
        label_visibility="collapsed"
    )
    if uploaded_video is not None:
        st.video(uploaded_video)
        scope_choice = st.radio(
            "Alcance del análisis",
            options=["hook_20s", "full"],
            format_func=lambda x: "Primeros 20 s (más rápido)" if x == "hook_20s" else "Video completo",
            horizontal=True,
            label_visibility="collapsed",
        )
        if client is not None and st.button("Analizar", key="btn_analizar_video"):
            ext = (uploaded_video.name.split(".")[-1] or "mp4").lower()
            mime_map = {
                "mp4": "video/mp4",
                "mov": "video/quicktime",
                "webm": "video/webm",
                "m4v": "video/mp4",
            }
            mime_type = uploaded_video.type or mime_map.get(ext, "video/mp4")
            with st.spinner("Analizando..."):
                try:
                    feedback = analyze_media(
                        bytes(uploaded_video.getbuffer()),
                        mime_type,
                        ext,
                        final_context,
                        scope_choice,
                    )
                    st.session_state["last_feedback"] = feedback
                    st.session_state["last_error"] = None
                except Exception as e:
                    clean_error = "".join(c if ord(c) < 128 else " " for c in str(e))
                    st.session_state["last_error"] = f"Error al analizar: {clean_error}"

if st.session_state.get("last_error"):
    st.error(st.session_state["last_error"])

if st.session_state.get("last_feedback"):
    st.markdown("---")
    st.markdown("### Qué debes mejorar")
    st.write(st.session_state["last_feedback"])
