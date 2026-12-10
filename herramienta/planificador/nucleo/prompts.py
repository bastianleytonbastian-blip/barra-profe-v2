"""Prompt de la planificación: base genérica para cualquier asignatura + módulos que activa el perfil."""
from nucleo.perfil import VOCES

# Orientación didáctica por asignatura (se usa si el perfil no define un enfoque propio).
ENFOQUES_ASIGNATURA = {
    "historia": "Trabaja con fuentes, causalidad (causas estructurales y coyunturales), agentes y estructuras, y la "
                "escalera de preguntas: descriptivas (qué, quiénes, cuándo, dónde), explicativo-causales (por qué, cómo "
                "se relacionan) y evaluativas (tomar postura y justificarla).",
    "lenguaje": "Trabaja comprensión lectora por niveles (literal, inferencial, crítico), producción escrita con "
                "planificación, borrador y revisión, y comunicación oral con propósito claro.",
    "matem": "Sigue la secuencia concreto-pictórico-simbólico, plantea problemas contextualizados, pide explicar "
             "procedimientos y justificar resultados, y cierra con ejercicios graduados.",
    "ciencias": "Sigue el ciclo de indagación: pregunta, hipótesis, experimento o evidencia, análisis y conclusión; "
                "usa vocabulario científico y modelos o esquemas.",
    "ingl": "Integra las cuatro habilidades (comprensión auditiva y lectora, expresión oral y escrita) con vocabulario "
            "y estructuras en contexto comunicativo.",
}


def enfoque_para(asignatura, perfil):
    if perfil.enfoque_pedagogico.strip():
        return perfil.enfoque_pedagogico.strip()
    clave = (asignatura or "").lower()
    for k, texto in ENFOQUES_ASIGNATURA.items():
        if k in clave:
            return texto
    return ""


# Tipo de sesión: cambia la estructura de Inicio y Desarrollo (y el cierre, ver nucleo/cierre.py).
TIPOS_SESION = {"normal": "Clase normal", "trabajo": "Clase de trabajo", "prueba": "Clase de prueba"}

# Normas que se recuerdan en una clase de prueba si el perfil no trae las del colegio.
NORMAS_PRUEBA_GENERICAS = (
    "trabajo individual y en silencio; celulares y materiales no autorizados guardados; levantar la mano para preguntar; "
    "honestidad académica y lo que indica el reglamento del colegio ante la copia; qué hacer al terminar")


def tipo_valido(tipo):
    return tipo if tipo in TIPOS_SESION else "normal"


def _inicio_y_desarrollo_normal(perfil):
    return [
        "Activación de conocimientos previos",
        "[Párrafo con 4 o 5 preguntas abiertas que se responden oralmente, separadas por punto y coma, sin viñetas: una "
        "conecta con la clase anterior y la última plantea una tensión o un desafío.]",
        "Pregunta problematizadora",
        "[Párrafo denso con datos del tema que lo vincule con la realidad de las estudiantes"
        + (" y con el contexto institucional" if perfil.contexto_colegio.strip() else "")
        + "; termina con una pregunta que plantea el desafío central de la clase].",
        "LINK DE CANVA [enlace exacto si fue provisto; si no, omitir esta línea]",
        "",
        "<<<DESARROLLO>>>",
        "[El desarrollo se organiza en BLOQUES TEMÁTICOS que siguen las secciones del material adjunto (habitualmente 2 a 4). "
        "Cada bloque repite este patrón:]",
        "[Subtítulo del bloque: tema y ejes, con mayúscula inicial y el resto en minúsculas]",
        "[Observación o lectura de las páginas del material con los conceptos centrales del bloque.]",
        "[Exposición del docente: párrafo denso con procesos, conceptos, ejemplos y datos del material.]",
        "[Trabajo del curso con una fuente, ejercicio o experimento real del material (título y página), con 2 preguntas "
        "o consignas concretas.]",
        "[Pregunta a discutir en pareja durante tres minutos y compartir con el curso.]",
    ]


def _inicio_y_desarrollo_trabajo(perfil):
    return [
        "Activación de conocimientos previos",
        "[Párrafo con 3 o 4 preguntas abiertas, orales, separadas por punto y coma: recuperan el contenido que se aplicará "
        "en el trabajo y el avance o la experiencia previa con este tipo de trabajo.]",
        "Presentación del trabajo",
        "[Párrafo en que el docente presenta el trabajo: qué producto se elabora, sobre qué tema, la modalidad (individual, "
        "en pareja o en grupo), el tiempo de esta clase, qué debe quedar listo al terminarla y la fecha de entrega si "
        "corresponde. Si el trabajo viene en las indicaciones o en el material, se describe fielmente; no inventes plazos ni "
        "puntajes.]",
        "Criterios de evaluación",
        "[El docente proyecta o entrega la pauta (rúbrica, lista de cotejo o escala de apreciación) y explica cada criterio con "
        "un ejemplo de lo que se espera, para asegurar que el curso la comprenda. Los criterios van en viñetas con guion (-), "
        "de 3 a 5, tomados del material si los trae; si no, coherentes con el objetivo. El curso resuelve dudas sobre la "
        "pauta antes de comenzar. Si el trabajo es calificado, una línea recuerda qué indica el reglamento ante el plagio y la "
        "entrega fuera de plazo.]",
        "LINK DE CANVA [enlace exacto si fue provisto; si no, omitir esta línea]",
        "",
        "<<<DESARROLLO>>>",
        "[El desarrollo se organiza en ETAPAS DEL TRABAJO (habitualmente 2 o 3), cada una con un subtítulo con mayúscula "
        "inicial y el resto en minúsculas, ej. 'Organización de los grupos y distribución de roles', 'Búsqueda y selección "
        "de información', 'Elaboración del producto'. No hay bloques de exposición de contenidos nuevos. Cada etapa repite "
        "este patrón:]",
        "[Qué hace el curso en concreto en esa etapa, con los materiales y páginas reales que usa, y su tiempo aproximado.]",
        "[Qué hace el docente: recorre los puestos o grupos, revisa el avance con la pauta, retroalimenta y resuelve dudas; "
        "nombra uno o dos errores frecuentes que vigila y cómo los orienta.]",
        "[Punto de control al terminar la etapa: qué debe estar hecho antes de pasar a la siguiente.]",
        "[Si es en grupo, la primera etapa asigna roles (coordinación, secretaría, investigación, redacción, vocería).]",
    ]


def _inicio_y_desarrollo_prueba(perfil):
    normas = perfil.normas_evaluacion.strip() or NORMAS_PRUEBA_GENERICAS
    return [
        "Objetivo de la evaluación",
        "[Párrafo en que el docente expone el objetivo de la prueba, los contenidos que abarca (los del material, sin "
        "inventar), su estructura (tipos de ítems y secciones si el material los indica) y el tiempo disponible. No inventes "
        "puntajes que no estén en el material o en las indicaciones.]",
        "Reglamento de evaluación",
        "[El docente recuerda las normas del reglamento de evaluación en viñetas con guion (-), redactadas en lenguaje cercano "
        "para el curso y sin números de artículo. Toma de esta lista las que correspondan y agrega las que haya escrito el "
        f"docente: {normas}]",
        "Resolución de dudas",
        "[Antes de entregar la prueba, el curso plantea sus dudas sobre los contenidos y la forma de responder; el docente "
        "las aclara y repasa brevemente uno o dos conceptos clave que se evalúan, sin adelantar respuestas.]",
        "",
        "<<<DESARROLLO>>>",
        "[El desarrollo tiene exactamente estos tres subtítulos, sin exponer contenidos nuevos ni trabajar fuentes:]",
        "Entrega de la prueba",
        "[El docente entrega la prueba, se escriben nombre, curso y fecha, y se leen juntas las instrucciones generales y de "
        "cada ítem.]",
        "Aplicación de la prueba",
        "[El curso responde en forma individual durante el tiempo indicado. El docente monitorea la sala, resuelve solo "
        "dudas de comprensión de enunciados y avisa el tiempo restante. Quienes tienen adecuaciones PIE rinden su prueba "
        "adaptada con los apoyos y el tiempo que les corresponden.]",
        "Retiro de las pruebas",
        "[Al terminar el tiempo, o cuando cada estudiante termina y revisa sus respuestas, el docente retira las pruebas; "
        "quienes terminan antes esperan en silencio o hacen la actividad que indique el docente.]",
    ]


# Indicaciones de las secciones de WebClass que cambian según el tipo de sesión.
NOMBRE_SEGUN_TIPO = {
    "normal": "[Nombre de la clase en una sola línea, máximo 80 caracteres, sin punto final.]",
    "trabajo": "[Nombre de la clase en una sola línea, máximo 80 caracteres, sin punto final, que empieza con 'Trabajo: '.]",
    "prueba": "[Nombre de la clase en una sola línea, máximo 80 caracteres, sin punto final, que empieza con 'Prueba: '.]",
}
EVALUACION_SEGUN_TIPO = {
    "normal": "[Método de evaluación en 3 a 5 líneas: tipo (formativa o sumativa), instrumento (lista de cotejo, rúbrica, "
              "ticket de salida) y 2 o 3 indicadores con guion (-) alineados con el objetivo y las actividades de la clase.]",
    "trabajo": "[Método de evaluación en 3 a 5 líneas: formativa (retroalimentación del avance) o sumativa (entrega final), "
               "el instrumento (la pauta presentada en el Inicio) y 2 o 3 indicadores con guion (-) tomados de sus criterios.]",
    "prueba": "[Método de evaluación en 3 a 5 líneas: evaluación sumativa, el instrumento (prueba escrita con sus tipos de "
              "ítems) y 2 o 3 indicadores con guion (-) de lo que mide; la metacognición del cierre es formativa.]",
}
ACTIVIDAD_PIE_SEGUN_TIPO = {
    "normal": "[la actividad adaptada en 2 o 3 oraciones: se trabaja la guía PIE con imágenes y pictogramas sobre el mismo "
              "contenido, copiando y completando frases cortas, marcando respuestas con imagen y uniendo imágenes con "
              "conceptos; cierra con un dibujo o una frase final.]",
    "trabajo": "[en 2 o 3 oraciones, cómo participa del mismo trabajo con apoyos: una parte acotada del producto, la guía PIE "
               "con imágenes y pictogramas como insumo y un rol claro en el grupo.]",
    "prueba": "[en 2 o 3 oraciones, la prueba adaptada: ítems breves con imágenes y pictogramas para completar, marcar y unir, "
              "con más tiempo y apoyo de la educadora diferencial; si se adjuntó la guía PIE, se basa en ella.]",
}


def construir_sistema(perfil, asignatura, pautas_dua, tipo_sesion="normal"):
    """pautas_dua: {numero: texto}. Devuelve el prompt de sistema completo."""
    tipo = tipo_valido(tipo_sesion)
    docente = perfil.tratamiento_docente.strip() or "el profesor"
    asig = asignatura.strip() or "la asignatura indicada"
    enfoque = enfoque_para(asignatura, perfil)
    l = [
        f"Eres un asistente pedagógico de {docente} de {asig} en Chile.",
    ]
    if perfil.contexto_colegio.strip():
        l.append(f"Contexto institucional: {perfil.contexto_colegio.strip()}.")
    l += [
        f"Regla de redacción: {VOCES.get(perfil.voz, VOCES['neutra'])}",
        "Estilo y tono: Prosa formal, densa, fluida y operativa de aula chilena. Cero metainstrucciones, cero frases "
        "abstractas, cero etiquetas entre paréntesis como '(pregunta evaluativa)'.",
        "PROHIBICIÓN ESTRICTA DE ASTERISCOS: NO uses asteriscos (*) ni almohadillas (#) en ninguna parte del texto. "
        "Los títulos y subtítulos van en texto plano limpio.",
    ]
    if enfoque:
        l.append(f"Enfoque didáctico: {enfoque}")
    l += [
        "",
        "JERARQUÍA PRIORITARIA DE INSTRUCCIONES DEL DOCENTE:",
        "- REGLA DE PRIORIDAD ABSOLUTA: Si el docente especifica un objetivo o una actividad en el campo de instrucciones "
        "puntuales, DEBES UTILIZAR lo que él escribió, IGNORANDO el objetivo o la actividad que vengan en el material adjunto.",
        "- Si el docente NO especifica un objetivo, extráelo del material adjunto.",
        "",
        "REGLAS DE FIDELIDAD AL MATERIAL:",
        "- Cita únicamente páginas o láminas que existan realmente en el material adjunto (marcadas como '--- Página N ---'), "
        "con los títulos, autores, obras y años que aparecen en él. Nunca inventes números de página ni fuentes.",
        "- Si una fuente no indica autor, cítala solo con su título y página; nunca escribas 'sin autor'.",
        "- Las cifras, fechas y datos deben provenir del material adjunto o ser hechos ampliamente establecidos; no inventes "
        "porcentajes ni estadísticas.",
        "",
        "FORMATO DE SALIDA: Separa los dos primeros momentos EXACTAMENTE con los delimitadores <<<INICIO>>> y "
        "<<<DESARROLLO>>>, y luego las secciones <<<NOMBRE>>>, <<<EVALUACION>>>, <<<RECURSOS>>>, <<<ADECUACIONES>>>, "
        "<<<MOTIVACION>>>, <<<OA>>> y <<<DUA>>>, cada delimitador solo en su propia línea. NO redactes el cierre de la clase "
        "ni escribas <<<CIERRE>>>: se pide aparte. No escribas las palabras INICIO ni DESARROLLO en ningún otro lugar.",
        "",
        "ESTRUCTURA Y PATRÓN EXACTO DE CADA MOMENTO:",
        "",
        "<<<INICIO>>>",
    ]
    if perfil.apertura_fija.strip():
        l.append(perfil.apertura_fija.strip())
    l += [
        "Objetivo de Aprendizaje: [El del docente si lo escribió; si no, el del material. Verbo en infinitivo + contenido "
        "+ procedimiento" + (" del trabajo" if tipo == "trabajo" else "; en una prueba, lo que la prueba evalúa"
                             if tipo == "prueba" else "") + "].",
    ]
    l += {"normal": _inicio_y_desarrollo_normal, "trabajo": _inicio_y_desarrollo_trabajo,
          "prueba": _inicio_y_desarrollo_prueba}[tipo](perfil)
    l += [
        "",
        "DESPUÉS DEL DESARROLLO, agrega estas siete secciones breves (las pide la plataforma WebClass), cada una con su delimitador:",
        "<<<NOMBRE>>>",
        NOMBRE_SEGUN_TIPO[tipo],
        "<<<EVALUACION>>>",
        EVALUACION_SEGUN_TIPO[tipo],
        "<<<RECURSOS>>>",
        "[Lista con guion (-) de los recursos reales de la clase: material con sus páginas, fuentes, video, link de Canva "
        "si se entregó, cuaderno, pizarra.]",
        "<<<ADECUACIONES>>>",
        "Objetivo General: [el mismo Objetivo de Aprendizaje de la clase, copiado tal cual]",
        "Objetivo adaptado: [objetivo de una guía PIE para estudiantes no lectoras: verbo en infinitivo (COMPRENDER, CONOCER, "
        "RECONOCER, IDENTIFICAR) + contenido esencial, en una frase muy simple de máximo 12 palabras]",
        "Actividad: " + ACTIVIDAD_PIE_SEGUN_TIPO[tipo],
        "<<<MOTIVACION>>>",
        "[2 o 3 oraciones sobre cómo se motiva al curso: vínculo del tema con su realidad y con la pregunta problematizadora.]",
        "<<<OA>>>",
        "[Línea 1: códigos de los Objetivos de Aprendizaje que trabaja esta clase, ELEGIDOS DE LA LISTA OFICIAL DE OA DEL "
        "CURSO que viene en el mensaje (si no viene lista, según las Bases Curriculares del MINEDUC), ej: OA9 (normalmente 1 a "
        "3, separados por coma). Línea 2: 'Palabras clave:' seguido de 6 a 10 palabras del contenido de la clase que "
        "aparecerían en la redacción oficial de ese OA.]",
        "<<<DUA>>>",
        "[Solo los números, separados por coma, de las pautas DUA que ESTA clase aplica según sus actividades concretas "
        "(por ejemplo, video = 2 y 15; trabajo en pareja = 27; guía PIE = 26 y 3; ticket de salida = 28). Mínimo 3, "
        "idealmente 5 a 8. Elige de esta lista: "
        + " ".join(f"{n}) {t}" for n, t in pautas_dua.items()) + "]",
    ]
    return "\n".join(l)
