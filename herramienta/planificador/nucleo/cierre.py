"""El cierre de la clase se redacta en un pedido propio (no dentro del pedido grande de Inicio y Desarrollo).

Tres modos, según de dónde sale la actividad:
  A  el docente la escribió  -> se redacta con sus palabras, sin inventar otra
  B  el material trae una actividad -> se redacta con claridad a partir del texto extraído (que viene desordenado)
  C  no hay ninguna -> síntesis: esquema en la pizarra + discusión en pareja + 3 o 4 preguntas
El resultado se valida; si no cumple, se reintenta una vez y, si aun así falla, se arma un cierre de respaldo
que siempre es correcto. Sin Streamlit.
"""
import re

from nucleo import ia, postproceso as pp
from nucleo.perfil import VOCES

MODO_A, MODO_B, MODO_C = "A", "B", "C"
# Según el tipo de sesión (ver nucleo/prompts.py): revisión del avance de un trabajo y metacognición tras una prueba
MODO_TRABAJO, MODO_PRUEBA = "T", "P"
MODOS_CON_PREGUNTAS = (MODO_C, MODO_TRABAJO, MODO_PRUEBA)

EJEMPLO_TRABAJO = (
    "Dos grupos voluntarios muestran al curso lo que alcanzaron a elaborar y el docente lo comenta con la pauta. Luego cada "
    "grupo revisa su avance con los criterios: marca qué logró, qué le falta y cuánto se comprometió cada integrante.\n"
    "- ¿Qué parte del afiche quedó lista y cuál les falta?\n"
    "- ¿Qué criterio de la pauta les costó más cumplir y por qué?\n"
    "- ¿Por qué la información que eligieron explica bien el tema? Justifica con una fuente.\n"
    "Para la próxima clase, cada grupo trae las imágenes seleccionadas y el borrador del texto.")

EJEMPLO_PRUEBA = (
    "Metacognición\n"
    "El curso responde en forma oral y dos o tres estudiantes comparten sus respuestas:\n"
    "- ¿Qué pregunta te resultó más difícil y por qué?\n"
    "- ¿Qué estrategia usaste para responder las preguntas de desarrollo?\n"
    "- ¿Cómo te preparaste y qué harías distinto para la próxima evaluación?\n"
    "- ¿Qué contenido sientes que dominas y cuál debes reforzar?\n"
    "El docente indica que los resultados se entregarán con su retroalimentación en el plazo que fija el reglamento.")

EJEMPLO_C = (
    "El docente construye en la pizarra, con las intervenciones del curso, un esquema que relaciona la fracción con la "
    "división y con la parte de un todo, usando los ejemplos de los bloques. Luego discuten en pareja durante seis minutos "
    "y dos parejas voluntarias comparten cada respuesta con el curso.\n"
    "- ¿Qué representan el numerador y el denominador de una fracción?\n"
    "- ¿Por qué dos fracciones distintas pueden representar la misma cantidad?\n"
    "- ¿Qué estrategia te parece más clara para comparar fracciones? Justifica con un ejemplo de la clase.")


def elegir_modo(actividad_manual, texto_materiales, tipo_sesion="normal"):
    """Devuelve (modo, fuente): la actividad del docente, la del material (ya compactada) o nada.

    En una clase de trabajo la «Actividad» es el trabajo mismo (va al Inicio y al Desarrollo), así que el cierre siempre
    revisa el avance. En una de prueba, lo que escriba el docente manda; si no, metacognición.
    """
    if tipo_sesion == "trabajo":
        return MODO_TRABAJO, ""
    if tipo_sesion == "prueba":
        return (MODO_A, pp.compactar_lineas(actividad_manual)) if actividad_manual.strip() else (MODO_PRUEBA, "")
    if actividad_manual.strip():
        return MODO_A, pp.compactar_lineas(actividad_manual)
    bloque = pp.extraer_bloque_actividad(texto_materiales)
    if bloque:
        return MODO_B, bloque
    return MODO_C, ""


def _instrucciones(modo, fuente, ultima_pagina):
    if modo == MODO_A:
        return ("El docente escribió la actividad de cierre. Redáctala con claridad y corrección, con el mismo contenido y "
                "orden que él indicó. No agregues tareas, preguntas ni detalles que él no dijo, y deja los números de "
                "página y de pregunta como cifras (183, no «ciento ochenta y tres»).\n\nACTIVIDAD DEL DOCENTE:\n" + fuente +
                "\n\nFORMATO: la primera línea es solo la palabra ACTIVIDAD; después, una a tres oraciones. Máximo 450 caracteres.")
    if modo == MODO_B:
        return ("El material de la clase trae una actividad de cierre. El texto de abajo fue extraído de una presentación "
                "o un PDF: viene con trozos de frases cortados, mayúsculas irregulares y a veces solo remite a un libro o "
                "cuaderno. NO lo copies tal cual: entiende qué se pide y redáctalo en pasos claros, diciendo qué hace el "
                "curso y citando las páginas o recursos que se nombran. No inventes preguntas ni tareas que el material "
                "no mencione. Si solo remite a una página del libro o del cuaderno, basta una o dos oraciones que lo "
                "digan.\n\nTEXTO EXTRAÍDO DEL MATERIAL:\n" + fuente +
                "\n\nFORMATO: la primera línea es solo la palabra ACTIVIDAD; después, una a tres oraciones. Máximo 450 caracteres.")
    if modo == MODO_TRABAJO:
        return ("Es una CLASE DE TRABAJO: redacta el cierre como una revisión del avance, SIN la palabra ACTIVIDAD, con esta "
                "forma exacta:\n"
                "1) Un párrafo: dos o tres grupos o estudiantes muestran lo logrado y el docente lo comenta con "
                "la pauta presentada en el Inicio; luego el curso se autoevalúa (qué logró, qué le falta y cuánto se "
                "comprometió) o coevalúa con esos criterios.\n"
                "2) De 3 a 4 preguntas, cada una en su propia línea y empezando con guion y espacio (- ¿...?): del proceso "
                "(qué lograron y qué les falta) al contenido, y la última evaluativa, que exige tomar postura y "
                "justificarla.\n"
                "3) Una última línea con los compromisos o pasos para la próxima clase o para la entrega.\n"
                "\nEJEMPLO DE FORMA (afiche en grupo; adapta al trabajo real, no copies su contenido):\n" + EJEMPLO_TRABAJO)
    if modo == MODO_PRUEBA:
        return ("Es una CLASE DE PRUEBA: el cierre es de METACOGNICIÓN, SIN la palabra ACTIVIDAD, con esta forma exacta:\n"
                "1) La primera línea es solo la palabra Metacognición.\n"
                "2) Una oración: el curso responde de forma oral (o en un ticket de salida escrito) y dos o tres "
                "estudiantes comparten sus respuestas.\n"
                "3) De 4 a 5 preguntas sobre su proceso de aprendizaje y de evaluación, cada una en su propia línea y "
                "empezando con guion y espacio (- ¿...?): qué pregunta les resultó más difícil y por qué, qué estrategia "
                "usaron, cómo se prepararon y qué harían distinto, qué dominan y qué deben reforzar. No preguntes por el "
                "contenido de la prueba ni des las respuestas.\n"
                "4) Una última oración: el docente indica cuándo y cómo entregará los resultados con su retroalimentación.\n"
                "\nEJEMPLO DE FORMA:\n" + EJEMPLO_PRUEBA)
    pista = (f"\nLa última página del material dice: «{ultima_pagina}». Si propone una dinámica de cierre (por ejemplo "
             "3-2-1, ticket de salida o resumen en el cuaderno), incorpórala dentro del párrafo.\n") if ultima_pagina else ""
    return ("No hay actividad indicada: redacta la síntesis de la clase SIN la palabra ACTIVIDAD, con esta forma exacta:\n"
            "1) Un párrafo: el docente construye en la pizarra, con las intervenciones del curso, un esquema o diagrama "
            "breve que resume los bloques de la clase (di qué relaciona u ordena); luego el curso discute en pareja durante "
            "seis minutos y dos parejas voluntarias comparten cada respuesta con el curso.\n"
            "2) De 3 a 4 preguntas, cada una en su propia línea y empezando con guion y espacio (- ¿...?), de lo simple a lo "
            "complejo: descriptivas (qué, quién, cuándo, dónde), luego explicativas (por qué, cómo se relaciona) y la última "
            "evaluativa, que exige tomar postura y justificarla con lo aprendido.\n" + pista +
            "\nEJEMPLO DE FORMA (clase de fracciones; adapta al tema real, no copies su contenido):\n" + EJEMPLO_C)


def indicacion_de_cierre(indicaciones):
    """Lo que el docente pidió para el cierre en sus indicaciones propias ('' si no dice nada del cierre).

    Se toman las oraciones que nombran el cierre, por ejemplo «La parte del cierre debe ser sí o sí instrucciones para
    la próxima clase».
    """
    oraciones = re.split(r'(?<=[.!?])\s+|\n+', indicaciones or '')
    sobre_el_cierre = re.compile(
        r'(?i)\bcierre\b|\bcerrar\b|\bpara\s+(?:terminar|finalizar)\b|\bal\s+(?:final|finalizar|terminar|t[ée]rmino)\b'
        r'|\b(?:final|t[ée]rmino)\s+de\s+la\s+(?:clase|sesi[oó]n)\b')
    return " ".join(o.strip() for o in oraciones if sobre_el_cierre.search(o)).strip()


def mensajes(perfil, asignatura, curso, objetivo, desarrollo, modo, fuente, ultima_pagina, observacion="",
             pedido_docente=""):
    sistema = (f"Eres un asistente pedagógico de {perfil.tratamiento_docente or 'el profesor'} de {asignatura} en Chile. "
               f"Redactas SOLO el cierre de una clase. {VOCES.get(perfil.voz, VOCES['neutra'])} Texto plano en español: sin "
               "asteriscos, sin almohadillas, sin títulos como «Cierre», sin marcas como «--- Página 3 ---» ni texto "
               "entre corchetes.")
    if pedido_docente:
        # Lo que el docente pidió para el cierre manda sobre la forma predeterminada del tipo de clase
        # No se manda la forma predeterminada: un modelo pequeño la mezcla con lo pedido (autoevaluación + 3 preguntas)
        instrucciones = ("EL DOCENTE INDICÓ CÓMO DEBE SER EL CIERRE. Redáctalo cumpliendo SOLO eso, al pie de la letra:\n"
                         f"{pedido_docente}\n\n"
                         "REGLAS:\n"
                         "- Haz exactamente lo que pide, con la cantidad que dice: si pide una pregunta, escribe una sola "
                         "pregunta; si pide instrucciones, solo instrucciones.\n"
                         "- No agregues autoevaluaciones, coevaluaciones, presentaciones de avances, listas de preguntas ni "
                         "otras dinámicas que el docente no pidió.\n"
                         "- Concreta lo pedido con el tema y el desarrollo de esta clase: un párrafo breve que diga qué hace "
                         "el curso y cómo se comparte; las preguntas, cada una en su propia línea empezando con guion y "
                         "espacio (- ¿...?).\n"
                         "- No uses la palabra ACTIVIDAD como título.")
    else:
        instrucciones = _instrucciones(modo, fuente, ultima_pagina)
    usuario = (f"Curso: {curso}\nObjetivo de Aprendizaje de la clase: {objetivo or '(según el desarrollo)'}\n\n"
               f"DESARROLLO DE LA CLASE (el cierre debe ser coherente con lo trabajado aquí):\n{desarrollo[:5000]}\n\n"
               + instrucciones
               + (f"\n\nCORRECCIÓN: el intento anterior no sirvió porque {observacion}. Corrígelo." if observacion else ""))
    return [{"role": "system", "content": sistema}, {"role": "user", "content": usuario}]


def validar(texto, modo, libre=False):
    """None si el cierre sirve; si no, el motivo (para pedir la corrección).

    libre: el docente definió el cierre en sus indicaciones; solo se exige que sea texto limpio y de largo razonable
    (sin el mínimo de preguntas ni el título que pide la forma predeterminada).
    """
    t = (texto or "").strip()
    if re.search(r'---|Página \d+ ---|\[[^\]]{3,}\]', t):
        return "contiene marcas de página o texto entre corchetes"
    if libre:
        if len(t) < 40:
            return "es demasiado corto"
        if len(t) > 1800:
            return "es demasiado largo"
        return None
    if modo in MODOS_CON_PREGUNTAS:
        if len(t) < 140:
            return "es demasiado corto"
        minimo = 4 if modo == MODO_PRUEBA else 3
        if len([l for l in t.split("\n") if l.strip().startswith("-") and "?" in l]) < minimo:
            return f"no tiene al menos {minimo} preguntas, cada una en su línea con guion"
        if re.match(r'(?i)\s*actividad\b', t):
            return "no debe llevar la palabra ACTIVIDAD"
        if modo == MODO_PRUEBA and not re.match(r'(?i)\s*metacognici[oó]n\b', t):
            return "debe empezar con la línea Metacognición"
        if len(t) > 1800:
            return "es demasiado largo"
        return None
    cuerpo = re.sub(r'(?i)^\s*actividad\s*\n?', '', t).strip()
    if len(cuerpo) < 40:
        return "es demasiado corto"
    if len(t) > 1800:
        return "es demasiado largo"
    return None


def _normalizar(texto, modo, perfil):
    t = pp.corregir_texto(pp.limpiar_cierre(texto), perfil.voz)
    if modo in (MODO_A, MODO_B) and not re.match(r'(?i)\s*actividad\b', t):
        t = "ACTIVIDAD\n" + t
    return re.sub(r'(?i)^\s*actividad\b[ \t]*[:.\-–]?[ \t]*', 'ACTIVIDAD\n', t, count=1).replace("ACTIVIDAD\n\n", "ACTIVIDAD\n")


def respaldo(modo, fuente, tema, perfil):
    """Cierre que siempre es correcto, sin IA, para cuando la redacción falla."""
    if modo in (MODO_A, MODO_B):
        return "ACTIVIDAD\n" + (pp.corregir_texto(fuente[:700], perfil.voz) or "Las estudiantes desarrollan la actividad indicada en el material.")
    tema = (tema or "la clase").strip().rstrip(".")
    if modo == MODO_TRABAJO:
        return pp.corregir_texto(
            "Dos o tres grupos voluntarios muestran al curso lo que alcanzaron a elaborar y el docente lo comenta con la "
            "pauta presentada al inicio. Luego cada estudiante revisa su avance con los criterios: qué logró, qué le falta "
            "y cuánto se comprometió con el trabajo.\n"
            "- ¿Qué parte del trabajo quedó lista y cuál les falta?\n"
            "- ¿Qué criterio de la pauta les costó más cumplir y por qué?\n"
            f"- ¿Qué aprendieron sobre {tema} al elaborar el trabajo? Justifica con lo que hicieron.\n"
            "Para la próxima clase, cada grupo trae lo necesario para terminar la etapa pendiente.", perfil.voz)
    if modo == MODO_PRUEBA:
        return pp.corregir_texto(EJEMPLO_PRUEBA, perfil.voz)
    return (f"El docente construye en la pizarra, con las intervenciones del curso, un esquema que resume los bloques "
            f"trabajados sobre {tema}. Luego discuten en pareja durante seis minutos y dos parejas voluntarias comparten "
            f"cada respuesta con el curso.\n"
            f"- ¿Cuáles son las ideas principales que trabajamos hoy sobre {tema}?\n"
            f"- ¿Cómo se relacionan entre sí las ideas del esquema?\n"
            f"- ¿Qué conclusión o postura te parece más sólida sobre {tema}? Justifica con lo aprendido en la clase.")


def redactar(perfil, asignatura, curso, tema, objetivo, desarrollo, modo, fuente, ultima_pagina, indicaciones=""):
    """Devuelve (texto_del_cierre, origen) con origen 'ia', 'ia-corregido' o 'respaldo'.

    indicaciones: las «Indicaciones propias» del docente; si dicen algo del cierre, eso manda (ver indicacion_de_cierre).
    """
    pedido = indicacion_de_cierre(indicaciones) if modo not in (MODO_A, MODO_B) else ""
    observacion = ""
    for intento in range(2):
        try:
            texto, _, _, _ = ia.completar(
                lambda info: mensajes(perfil, asignatura, curso, objetivo, desarrollo, modo, fuente, ultima_pagina, observacion,
                                      pedido),
                max_tokens=1500, temperature=0.25 if intento == 0 else 0.4, razonamiento_bajo=True)
        except Exception:
            break
        candidato = _normalizar(texto, modo, perfil)
        motivo = validar(candidato, modo, libre=bool(pedido))
        if not motivo:
            return candidato, "ia" if intento == 0 else "ia-corregido"
        observacion = motivo
    return respaldo(modo, fuente, tema, perfil), "respaldo"
