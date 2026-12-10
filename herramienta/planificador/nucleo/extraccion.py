"""Lectura de materiales (PDF, Word, TXT, PPTX, YouTube). Sin Streamlit: los avisos se devuelven como lista."""
import re
from io import BytesIO


def _paginas_pymupdf(datos):
    """Respaldo para PDF dañados o descargados a medias: PyMuPDF los repara al abrirlos. None si no está instalado."""
    try:
        import pymupdf
    except ImportError:
        try:
            import fitz as pymupdf
        except ImportError:
            return None
    try:
        pymupdf.TOOLS.mupdf_display_errors(False)
    except Exception:  # noqa: BLE001
        pass
    with pymupdf.open(stream=datos, filetype="pdf") as doc:
        paginas = []
        for pagina in doc:
            try:
                paginas.append(pagina.get_text() or "")
            except Exception:  # noqa: BLE001  (una página rota no bota las demás)
                paginas.append("")
        return paginas


def _paginas_pypdf(archivo):
    from pypdf import PdfReader          # se carga al leer un PDF, no al abrir el planificador
    return [pagina.extract_text() or "" for pagina in PdfReader(archivo).pages]


def texto_pdf(archivo, avisos=None, nombre=""):
    """archivo: ruta o file-like. Marca cada página con '--- Página N ---' (el prompt cita esas páginas).

    Si pypdf no puede abrirlo (PDF incompleto: «Stream has ended unexpectedly», «EOF marker not found»), prueba con
    PyMuPDF, que repara el archivo; si tampoco, lanza el error para que texto_archivo lo convierta en aviso."""
    if isinstance(archivo, str):
        with open(archivo, "rb") as f:
            datos = f.read()
    else:
        datos = archivo.read() if hasattr(archivo, "read") else archivo
    try:
        paginas = _paginas_pypdf(BytesIO(datos))
    except Exception as error:  # noqa: BLE001
        paginas = _paginas_pymupdf(datos)
        if paginas is None or not any(p.strip() for p in paginas):
            raise error
        if avisos is not None:
            avisos.append(f"El PDF '{nombre}' está dañado o incompleto (¿descarga cortada?). Se leyeron {len(paginas)} "
                          "páginas, pero puede faltar el final: si importa, vuelve a descargarlo.")
    texto, vacias = "", 0
    for num, contenido in enumerate(paginas):
        if not contenido.strip():
            vacias += 1
        texto += f"\n--- Página {num + 1} ---\n{contenido}"
    total = len(paginas)
    if avisos is not None and total and vacias > total / 2:
        avisos.append(f"El PDF '{nombre}' parece escaneado: no se pudo leer el texto de {vacias} de {total} páginas.")
    return texto


def texto_docx(archivo):
    from docx import Document
    doc = Document(archivo)
    partes = [p.text for p in doc.paragraphs if p.text.strip()]
    for tabla in doc.tables:
        for fila in tabla.rows:
            celdas = []
            for celda in fila.cells:
                t = celda.text.strip()
                # Las celdas combinadas se repiten en python-docx; se omiten duplicados contiguos
                if t and (not celdas or celdas[-1] != t):
                    celdas.append(t)
            if celdas:
                partes.append(" | ".join(celdas))
    return "\n".join(partes)


def texto_pptx(archivo):
    """Texto de cada diapositiva, marcado como '--- Diapositiva N ---' (el prompt cita esas páginas)."""
    from pptx import Presentation
    partes = []
    for n, lamina in enumerate(Presentation(archivo).slides, start=1):
        textos = [f.text_frame.text for f in lamina.shapes if getattr(f, "has_text_frame", False) and f.text_frame.text.strip()]
        partes.append(f"\n--- Página {n} ---\n" + "\n".join(textos))
    return "".join(partes)


def texto_archivo(nombre, contenido, avisos=None):
    """Texto de un archivo subido, rotulado para el prompt. contenido: bytes.
    Un archivo ilegible no bota la planificación: se avisa y se sigue con el resto del material."""
    try:
        return _texto_archivo(nombre, contenido, avisos)
    except Exception as e:  # noqa: BLE001
        if avisos is None:
            raise
        avisos.append(f"No se pudo leer '{nombre}' ({e}); la planificación se generó sin ese archivo. "
                      "Si es un PDF, probablemente se descargó incompleto: vuelve a descargarlo.")
        return ""


def _texto_archivo(nombre, contenido, avisos=None):
    bajo = nombre.lower()
    if bajo.endswith(".pdf"):
        return f"\n\n[DOCUMENTO PDF: {nombre}]\n" + texto_pdf(BytesIO(contenido), avisos, nombre)
    if bajo.endswith(".docx"):
        return f"\n\n[DOCUMENTO WORD: {nombre}]\n" + texto_docx(BytesIO(contenido))
    if bajo.endswith(".pptx"):
        return f"\n\n[PRESENTACIÓN: {nombre}]\n" + texto_pptx(BytesIO(contenido))
    if bajo.endswith(".txt"):
        return f"\n\n[ARCHIVO TXT: {nombre}]\n" + contenido.decode("utf-8", errors="ignore")
    return ""


def id_youtube(url):
    patron = r"(?:youtube\.com/(?:watch\?(?:.*&)?v=|shorts/|embed/|live/|v/)|youtu\.be/)([0-9A-Za-z_-]{11})"
    m = re.search(patron, url or "")
    return m.group(1) if m else None


def transcripcion_youtube(video_id):
    from youtube_transcript_api import YouTubeTranscriptApi
    try:  # youtube-transcript-api >= 1.0
        return " ".join(f.text for f in YouTubeTranscriptApi().fetch(video_id, languages=["es", "en"]))
    except Exception:
        pass
    try:  # versiones anteriores a 1.0
        return " ".join(f["text"] for f in YouTubeTranscriptApi.get_transcript(video_id, languages=["es", "en"]))
    except Exception:
        return None


def texto_video(url, avisos=None):
    """Bloque de texto para el prompt a partir de un enlace de YouTube ('' si no se reconoce)."""
    vid = id_youtube(url)
    if not vid:
        if avisos is not None:
            avisos.append("No se reconoció el enlace de YouTube; se omite el video.")
        return ""
    t = transcripcion_youtube(vid)
    if t:
        return f"\n\n[TRANSCRIPCIÓN DE VIDEO DE YOUTUBE]:\n{t[:6000]}"
    return f"\n\n[VIDEO INDICADO]: {url} (No se pudieron extraer subtítulos automáticos)."
