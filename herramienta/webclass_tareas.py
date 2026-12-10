"""
Automatización de asignación de tareas (planificaciones) en Webclass
(proyecto.webescuela.cl) para el segundo semestre 2026.

Reemplaza el flujo manual de:
  entrar a cada unidad -> revisar cada clase -> abrir "Asignar alumno"
  -> tildar "Todos los Alumnos" -> completar instrucciones y fechas -> Guardar

Requiere: pip install requests
"""

from __future__ import annotations

import argparse
import csv
import datetime
import getpass
import html
import json
import os
import re
import sys
import unicodedata

import keyring
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

import rutas

KEYRING_SERVICE = "webclass-tareas"

# ------------------------------------------------------------------------ ítems
# Cada herramienta informa lo que considera con una línea `##ITEM {json}`; la
# barra la usa para las casillas de la vista previa y para contar después qué
# se hizo y qué no. Los scripts (libro, tareas, subir) comparten estas ayudas.
ITEMS: list[dict] = []


def item(clave: str, estado: str, titulo: str, grupo: str = "", que: str = "",
         detalle: str = "", motivo: str = "", opciones: list[dict] | None = None,
         sin_clase: dict | None = None) -> None:
    """Informa un ítem. estado: propuesto | hecho | ya | pendiente | error | omitido.

    `opciones` ([{"id", "texto"}]) son las clases entre las que el docente puede
    elegir cuando la herramienta no pudo decidir sola. `sin_clase` ({campo, clave,
    dia, titulo}) deja marcarlo «no hubo clase» desde la vista previa de la barra.
    """
    dato = {"clave": str(clave), "estado": estado, "titulo": titulo, "grupo": grupo,
            "que": que, "detalle": detalle, "motivo": motivo}
    if opciones:
        dato["opciones"] = opciones
    if sin_clase:
        dato["sin_clase"] = sin_clase
    ITEMS.append(dato)
    if sys.stdout:                  # con pythonw no hay consola
        print("##ITEM " + json.dumps(dato, ensure_ascii=False), flush=True)


def leer_seleccion(ruta: str | None) -> set[str] | None:
    """Claves que el docente marcó en la vista previa (None = todo)."""
    if not ruta:
        return None
    with open(ruta, encoding="utf-8") as f:
        return {str(c) for c in json.load(f).get("claves", [])}


def dias_de_meses(texto: str, hoy: datetime.date | None = None) -> set[str]:
    """«09/2026,10/2026» -> todos los días de esos meses hasta hoy, como «dd/mm/aaaa».

    Los días que todavía no llegan no cuentan: «lo pendiente» es lo que ya pasó.
    """
    hoy = hoy or datetime.date.today()
    dias: set[str] = set()
    for parte in texto.split(","):
        parte = parte.strip()
        if not parte:
            continue
        try:
            mes, anio = (int(x) for x in parte.split("/"))
            dia = datetime.date(anio, mes, 1)
        except ValueError:
            raise ValueError(f"No entendí el mes «{parte}»: usa MM/AAAA (por ejemplo 09/2026).") from None
        while dia.month == mes and dia <= hoy:
            dias.add(dia.strftime("%d/%m/%Y"))
            dia += datetime.timedelta(days=1)
    if not dias:
        raise ValueError("Esos meses no tienen días que ya hayan pasado.")
    return dias


def leer_elecciones(ruta: str | None) -> dict[str, str]:
    """Clases que el docente escogió a mano: {clave del bloque: id de la clase}."""
    if not ruta:
        return {}
    with open(ruta, encoding="utf-8") as f:
        return {str(k): str(v) for k, v in json.load(f).get("elecciones", {}).items()}


def imprimir_resultado(items: list[dict], firmas: list[str] | tuple = (), vacio: str = "") -> None:
    """El cierre de la corrida: qué intenté, qué hice y qué no, en palabras simples."""
    if not sys.stdout:
        return
    import barra_utiles as bu
    bloques = bu.agrupar_items(items)
    propuestos = [it for it in items if it["estado"] == "propuesto"]
    intentados = sum(len(bloques[k]) for k in ("hecho", "ya", "no_pude"))
    print("\n=== Resultado ===")
    if propuestos:
        print(f"  Haría ({len(propuestos)}):")
        for it in propuestos:
            print(f"    - {it['titulo']}" + (f": {it['detalle']}" if it["detalle"] else ""))
    if not items:
        print(f"  {vacio or 'No había nada por hacer.'}")
    else:
        if intentados or bloques["omitido"]:
            print(f"  Intenté: {intentados}"
              + (f"  (omitiste {len(bloques['omitido'])})" if bloques["omitido"] else ""))
        if bloques["hecho"]:
            print(f"  Hice ({len(bloques['hecho'])}):")
            for it in bloques["hecho"]:
                print(f"    - {it['titulo']}" + (f": {it['detalle']}" if it["detalle"] else ""))
        if bloques["no_pude"]:
            print(f"  No pude ({len(bloques['no_pude'])}):")
            for it in bloques["no_pude"]:
                e = bu.explicar_motivo(it["motivo"] or it["detalle"])
                print(f"    - {it['titulo']}: {e['que']}")
                if e["hacer"]:
                    print(f"        Qué hacer: {e['hacer']}")
        if bloques["ya"]:
            print(f"  Ya estaba hecho ({len(bloques['ya'])}):")
            if len(bloques["ya"]) > 6:      # una lista larga tapa lo importante
                print("    (son muchos: no se detallan)")
            else:
                for it in bloques["ya"]:
                    print(f"    - {it['titulo']}")
        if bloques["omitido"]:
            print(f"  Omitido por ti ({len(bloques['omitido'])}):")
            for it in bloques["omitido"]:
                print(f"    - {it['titulo']}")
    if firmas:
        print("\n  FALTA TU FIRMA en:")
        for f in firmas:
            print(f"    {f}")


BASE ="https://proyecto.webescuela.cl/sistema/webclass"
# El formulario de login vive en un dominio distinto al de la app; el POST de
# autenticación debe ir contra este dominio o el servidor responde "Usuario
# incorrecto" aunque las credenciales sean correctas.
LOGIN_BASE = "https://plataforma.webescuela.cl/sistema/webclass"
HEADERS = {"User-Agent": "Mozilla/5.0"}

# Cada docente es un perfil independiente: su RUT, su id de usuario en Webclass
# y SUS unidades. Nunca se mezclan en una misma corrida: una corrida usa un
# solo perfil. Así el script no puede tocar las unidades de otro docente por
# error, que es el riesgo real al automatizar más de una cuenta.
#
# Los perfiles NO van escritos en el código (este archivo se reparte a otros
# docentes): cada uno vive en personal\perfiles\<clave>.json, que arma
# configurar.py. "iduser" es el seguro: al iniciar sesión se compara contra el
# usuario real de la sesión y, si no calzan, la corrida se aborta antes de
# escribir nada.
PERFILES: dict[str, dict] = {}
PERFIL_POR_DEFECTO = ""

# Cada docente corre configurar.py en su PC y queda un archivo en
# perfiles\<nombre>.json con su RUT, sus cursos y sus unidades. Así la
# herramienta sirve a cualquier profesor sin tocar este código.
def carpeta_datos() -> str:
    """Carpeta donde se escriben registros y logs (datos\\, o todo junto si no hay)."""
    return rutas.DATOS


CARPETA_PERFILES = rutas.PERFILES


def cargar_perfiles() -> None:
    """Suma a PERFILES lo que haya en la carpeta perfiles\\."""
    if not os.path.isdir(CARPETA_PERFILES):
        return
    for archivo in sorted(os.listdir(CARPETA_PERFILES)):
        if not archivo.endswith(".json"):
            continue
        ruta = os.path.join(CARPETA_PERFILES, archivo)
        try:
            # utf-8-sig: si el docente edita el perfil con el Bloc de notas,
            # Windows le deja una marca al principio que rompe json.load.
            with open(ruta, encoding="utf-8-sig") as f:
                perfil = json.load(f)
            faltan = {"rut", "iduser", "curso_ids", "unidades"} - set(perfil)
            if faltan:
                print(f"Perfil {archivo}: le faltan datos ({', '.join(sorted(faltan))}); "
                      "vuelve a correr configurar.py", file=sys.stderr)
                continue
            PERFILES[archivo[:-5]] = perfil
        except (OSError, ValueError) as exc:
            print(f"Perfil {archivo}: no se pudo leer ({exc})", file=sys.stderr)


cargar_perfiles()

# Quien esté activo en la barra manda. En los PC de sala de profesores, las
# tareas programadas y los accesos del escritorio quedaron con el perfil del
# docente que instaló: sin esto, lo que subiera cualquier otro se registraba
# a nombre de ese.
_activo = rutas.perfil_activo("")
if _activo in PERFILES:
    PERFIL_POR_DEFECTO = _activo
elif PERFILES:
    PERFIL_POR_DEFECTO = sorted(PERFILES)[0]

# El perfil por defecto conserva el CSV histórico; los demás escriben el suyo
# para no mezclar los registros de dos docentes en el mismo archivo.
REGISTRO_CSV = "registro_asignaciones.csv"

# Alias del perfil por defecto, para no romper la tarea programada ni los
# scripts auxiliares que importan estos nombres directamente.
# Sin ningún perfil (PC recién instalado, antes de configurar.py) quedan vacíos
# en vez de reventar al importar: configurar.py importa este módulo.
_PERFIL_INICIAL = PERFILES.get(PERFIL_POR_DEFECTO, {})
UNIDADES = _PERFIL_INICIAL.get("unidades", [])
CURSO_IDS = _PERFIL_INICIAL.get("curso_ids", {})
RUT_USUARIO = _PERFIL_INICIAL.get("rut", "")


def crear_session() -> requests.Session:
    """Sesión HTTP con reintentos automáticos.

    Webclass corta conexiones a mitad de camino con cierta frecuencia
    (RemoteDisconnected, Read timed out). Sin reintentos, un solo hipo de red
    mata la corrida completa y deja clases sin asignar en silencio; fue lo que
    pasó el 19 y el 20 de agosto de 2026.

    Se reintentan también los POST (que urllib3 por defecto no reintenta, por
    no ser idempotentes) porque en esta API *todo* es POST. Reasignar una tarea
    ya asignada es inofensivo: Webclass la sobrescribe con los mismos datos en
    vez de duplicarla.
    """
    session = requests.Session()
    reintentos = Retry(
        total=3,
        backoff_factor=2,  # espera ~2s, 4s y 8s entre intentos
        status_forcelist=[500, 502, 503, 504],
        allowed_methods=frozenset(["GET", "POST"]),
        raise_on_status=False,
    )
    adaptador = HTTPAdapter(max_retries=reintentos)
    session.mount("https://", adaptador)
    session.mount("http://", adaptador)
    return session


def login(session: requests.Session, rut: str, password: str) -> None:
    # Primero pisamos la portada de login para que el servidor emita PHPSESSID.
    session.get(f"{LOGIN_BASE}/", headers=HEADERS, timeout=30)

    login_headers = {
        **HEADERS,
        "X-Requested-With": "XMLHttpRequest",
        "Referer": f"{LOGIN_BASE}/",
        "Origin": "https://plataforma.webescuela.cl",
    }
    resp = session.post(
        f"{LOGIN_BASE}/autentificacion/controlador/controladorUsuario.php",
        data={
            "nombre": rut,
            "pass": password,
            "colegio": -1,
            "url": f"{LOGIN_BASE}/",
            "desaf": "/trainer/home/mantenedorcolegios",
            "caso": 1,
            "accion": 1,
        },
        headers=login_headers,
        timeout=30,
    )
    try:
        accion, texto = resp.json()
    except ValueError:
        raise RuntimeError(
            "Login fallido: el servidor no devolvió JSON. "
            f"HTTP {resp.status_code}. Respuesta cruda:\n{resp.text[:1000]}"
        ) from None

    if accion == 3:
        # Más de una cuenta con ese RUT (p. ej. una ex-alumna que después es profesora): WebClass pide elegir.
        accion, texto = entrar_a_la_cuenta(session, texto, rut, password)
        if accion is None:
            return                      # la opción elegida ya dejó la sesión lista

    if accion != 1:
        raise RuntimeError(
            f"Login fallido: {re.sub('<[^>]+>', '', texto)} (accion={accion})"
        )

    # Sigue la redirección final que entrega el login (deja la sesión lista).
    session.get(f"https://plataforma.webescuela.cl{texto}", headers=HEADERS, timeout=30)


# ---------------------------------------------------- RUT con más de una cuenta
# Hay personas con dos usuarios en WebClass bajo el mismo RUT: el de profesora y uno antiguo de cuando eran alumnas.
# Al entrar, WebClass responde accion=3 con un selector de cuentas (HTML). La barra elige la de profesora: la del
# iduser del perfil o, si no se sabe (primera configuración), la única que diga «profesor». verificar_sesion() confirma
# después que la sesión sea la correcta, así que una mala elección se detiene antes de escribir nada.
DIAGNOSTICO_LOGIN = "diagnostico_login.html"


def cuenta_esperada(rut: str) -> str:
    """El iduser de la cuenta de profesor que usa el perfil de ese RUT ('' si todavía no hay perfil)."""
    return next((str(p["iduser"]) for p in PERFILES.values() if p.get("rut") == rut and p.get("iduser")), "")


def _argumentos_js(texto: str) -> list[str]:
    """«1, 'ana', \"x,y\", 3» -> ['1', 'ana', 'x,y', '3']: los argumentos literales de una llamada JavaScript."""
    return [a if a[:1] not in "'\"" else a[1:-1]
            for a in re.findall(r"""\s*('(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*"|[^,]+?)\s*(?:,|$)""", texto)]


def opciones_de_cuenta(pagina: str) -> list[dict]:
    """Las cuentas que ofrece el selector: [{"texto", "tipo": enlace|formulario|js, "url"|"campos"|"funcion"+"args"}]."""
    opciones = []
    for m in re.finditer(r"<form\b([^>]*)>(.*?)</form>", pagina, re.S | re.I):
        atributos, cuerpo = m.group(1), m.group(2)
        campos = {n: html.unescape(v) for n, v in
                  re.findall(r"<input\b[^>]*?name=[\"']([^\"']+)[\"'][^>]*?value=[\"']([^\"']*)[\"']", cuerpo, re.I)}
        accion = re.search(r"action=[\"']([^\"']*)[\"']", atributos, re.I)
        metodo = re.search(r"method=[\"']([^\"']*)[\"']", atributos, re.I)
        opciones.append({"tipo": "formulario", "url": html.unescape(accion.group(1)) if accion else "",
                         "metodo": (metodo.group(1) if metodo else "post").lower(), "campos": campos,
                         "texto": " ".join(html.unescape(re.sub(r"<[^>]+>", " ", cuerpo)).split())})
    sin_formularios = re.sub(r"<form\b.*?</form>", " ", pagina, flags=re.S | re.I)
    # Cada etiqueta por separado (un <div> con clic puede tener dentro un <button> con el suyo): su texto llega hasta
    # su primer cierre, que basta para leer la etiqueta de la cuenta.
    for m in re.finditer(r"<(a|button|div|li|span|tr)\b([^>]*)>", sin_formularios, re.I):
        atributos = m.group(2)
        cierre = re.search(rf"</{m.group(1)}\s*>", sin_formularios[m.end():], re.I)
        cuerpo = sin_formularios[m.end(): m.end() + cierre.start()] if cierre else ""
        texto = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", cuerpo)).split())
        js = re.search(r"onclick=\"([^\"]*)\"|onclick='([^']*)'|href=[\"']javascript:([^\"']*)[\"']", atributos, re.I)
        if js:
            llamada = re.match(r"\s*([\w.$]+)\s*\((.*)\)\s*;?\s*$", html.unescape(next(g for g in js.groups() if g)),
                               re.S)
            if llamada:
                opciones.append({"tipo": "js", "funcion": llamada.group(1), "args": _argumentos_js(llamada.group(2)),
                                 "texto": texto})
            continue
        enlace = re.search(r"href=[\"']([^\"'#][^\"']*)[\"']", atributos, re.I)
        if m.group(1).lower() == "a" and enlace:
            opciones.append({"tipo": "enlace", "url": html.unescape(enlace.group(1)), "texto": texto})
    # Un botón dentro de otro elemento con el mismo clic es la misma cuenta: una sola opción, con el texto más largo.
    unicas: dict = {}
    for o in opciones:
        llave = (o["tipo"], o.get("url"), o.get("funcion"), tuple(o.get("args", [])),
                 tuple(sorted(o.get("campos", {}).items())))
        if llave not in unicas or len(o["texto"]) > len(unicas[llave]["texto"]):
            unicas[llave] = o
    return list(unicas.values())


def elegir_cuenta(opciones: list[dict], iduser: str) -> dict | None:
    """La opción de la cuenta de profesor: la que lleva el iduser del perfil; si no, la única que dice «profesor»."""
    def datos(o: dict) -> str:
        return " ".join([o.get("url", ""), *o.get("args", []), *o.get("campos", {}).values()])
    if iduser:
        con_id = [o for o in opciones if re.search(rf"(?<!\d){re.escape(iduser)}(?!\d)", datos(o))]
        if len(con_id) == 1:
            return con_id[0]
    profes = [o for o in opciones if re.search(r"profesor|docente", _sin_tildes(o["texto"]))
              and not re.search(r"alumn|estudiante|apoderad", _sin_tildes(o["texto"]))]
    return profes[0] if len(profes) == 1 else None


def _sin_clave(texto: str, password: str) -> str:
    """El texto sin la contraseña (tal cual, codificada para URL o como HTML), para guardarlo de diagnóstico."""
    from urllib.parse import quote, quote_plus
    for forma in sorted({password, quote(password), quote_plus(password), html.escape(password)}, key=len,
                        reverse=True):
        if forma:
            texto = texto.replace(forma, "********")
    return texto


def entrar_a_la_cuenta(session: requests.Session, selector: str, rut: str, password: str):
    """Elige en el selector de WebClass la cuenta de profesor y la sigue.

    Devuelve (accion, texto) si la opción era un nuevo intento de login, o (None, None) si ya quedó la sesión.
    RuntimeError, con el selector guardado sin la clave, si no hay una opción clara.
    """
    opciones = opciones_de_cuenta(selector)
    elegida = elegir_cuenta(opciones, cuenta_esperada(rut))
    if elegida is None or (elegida["tipo"] == "js" and elegida["funcion"] not in ("inicioExterno",
                                                                                  "inicioExternoDesafio")):
        rastro = os.path.join(carpeta_datos(), DIAGNOSTICO_LOGIN)
        try:
            with open(rastro, "w", encoding="utf-8") as f:
                f.write(_sin_clave(selector, password))
        except OSError:
            rastro = "(no se pudo guardar)"
        cuantas = len(opciones) or "varias"
        raise RuntimeError(
            f"Este RUT tiene más de una cuenta en WebClass (por ejemplo la de profesora y una antigua de alumna) y "
            f"WebClass pide elegir entre {cuantas} opciones. No pude saber con seguridad cuál es la de profesor(a), "
            f"así que no entré a ninguna. Envíale este archivo a quien mantiene la barra (no lleva tu contraseña): "
            f"{rastro}")
    print(f"WebClass pidió elegir cuenta: entro a «{elegida['texto'][:60] or 'la de profesor'}».")
    if elegida["tipo"] == "js":
        # inicioExterno(accion, nombre, pass, colegio, url[, desafio]): el mismo login, con la cuenta elegida.
        a = elegida["args"] + [""] * 6
        datos = {"accion": a[0], "nombre": a[1], "pass": a[2] or password, "colegio": a[3] or -1, "url": a[4],
                 "caso": 1}
        if elegida["funcion"] == "inicioExternoDesafio":
            datos["desaf"] = a[5]
        resp = session.post(f"{LOGIN_BASE}/autentificacion/controlador/controladorUsuario.php", data=datos,
                            headers={**HEADERS, "X-Requested-With": "XMLHttpRequest", "Referer": f"{LOGIN_BASE}/"},
                            timeout=30)
        accion, texto = resp.json()
        if accion == 3:
            raise RuntimeError("WebClass volvió a pedir elegir cuenta después de elegir la de profesor(a).")
        return accion, texto
    from urllib.parse import urljoin
    url = urljoin(f"{LOGIN_BASE}/", elegida["url"])
    if elegida["tipo"] == "formulario" and elegida["metodo"] == "post":
        session.post(url, data=elegida["campos"], headers=HEADERS, timeout=30)
    else:
        session.get(url, params=elegida.get("campos") or None, headers=HEADERS, timeout=30)
    return None, None


def listar_clases(session: requests.Session, id_unidad: int) -> list[dict]:
    """Devuelve todas las clases de una unidad con su estado de asignación."""
    resp = session.post(
        f"{BASE}/home/planificacion/controladores/controladorPlanificacion.php",
        data={"caso": 2, "accion": 2, "idclase": 0, "idplan": id_unidad},
        headers=HEADERS,
        timeout=180,
    )
    text = resp.text

    marcas = list(
        re.finditer(
            r'data-clase="(\d+)"[^>]*data-autor="(\d+)"[^>]*data-nombre="([^"]+)"',
            text,
        )
    )

    clases = []
    for i, m in enumerate(marcas):
        inicio_chunk = m.start()
        fin_chunk = marcas[i + 1].start() if i + 1 < len(marcas) else len(text)
        chunk = text[inicio_chunk:fin_chunk]

        idclase = m.group(1)

        m_tarea = re.search(
            r"asignar_alumno\.php\?id=" + idclase + r"&unidad=\d+'\"[\s\S]{0,250}?<b>(\d+)</b>",
            chunk,
        )
        m_ini = re.search(r'id="fechainicio_\d+"[\s\S]*?value=\'([^\']+)\'', chunk)
        m_fin = re.search(r'id="fechatermino_\d+"[\s\S]*?value=\'([^\']+)\'', chunk)

        clases.append(
            {
                "idclase": idclase,
                "nombre": html.unescape(m.group(3)).strip(),
                "asignados": int(m_tarea.group(1)) if m_tarea else None,
                "fechaini": m_ini.group(1) if m_ini else None,
                "fechafin": m_fin.group(1) if m_fin else None,
            }
        )
    return clases


def datos_clase(session: requests.Session, idclase: str, id_unidad: int) -> dict:
    """Lee del formulario de asignación los ids de colegio/profesor/nivel/usuario."""
    resp = session.get(
        f"{BASE}/home/planificacion/asignar_alumno.php",
        params={"id": idclase, "unidad": id_unidad},
        headers=HEADERS,
        timeout=90,
    )
    text = resp.text

    def campo(nombre: str) -> str | None:
        m = re.search(rf'id="{nombre}"[^>]*value="([^"]*)"', text)
        return m.group(1) if m else None

    return {
        "idcolegio": campo("idcolegio"),
        "idprofesor": campo("idprofesor"),
        "idnivel": campo("idnivel"),
        "iduser": campo("iduser"),
    }


DESTINOS = os.path.join(rutas.PERSONAL, "destinos.json")


def elegir_destinos(session: requests.Session, perfil: dict, solo_nuevas: bool = True) -> None:
    """Pregunta, unidad por unidad, a dónde asignar sus clases.

    Se hace una vez y queda guardado en personal\\destinos.json. Las opciones
    son las que ofrece el propio Webclass, así que incluyen los talleres.
    """
    elegidos = destinos_elegidos()
    print("\n=== A dónde se asigna cada unidad ===")
    print("  Enter deja lo que ya está. «s» salta la unidad.\n")
    for info in perfil["unidades"]:
        id_unidad, curso = info["id"], info["curso"]
        actual = elegidos.get(str(id_unidad))
        if actual and solo_nuevas:
            print(f"  {curso}: {info['nombre'][:46]}\n      ya está: {actual['nombre']}\n")
            continue
        clases = listar_clases(session, id_unidad)
        if not clases:
            print(f"  {curso}: {info['nombre'][:46]} — sin clases, se salta.\n")
            continue
        datos = datos_clase(session, clases[0]["idclase"], id_unidad)
        opciones = destinos_de_clase(session, clases[0]["idclase"], id_unidad, datos)
        if not opciones:
            print(f"  {curso}: no pude leer los destinos, se salta.\n")
            continue
        por_defecto = actual["id"] if actual else perfil["curso_ids"].get(curso)
        print(f"  {curso}: {info['nombre'][:46]}")
        for n, o in enumerate(opciones, 1):
            marca = " (actual)" if o["id"] == por_defecto else ""
            print(f"      {n:>2}. {o['nombre']}{marca}")
        respuesta = input("      ¿A cuál? [Enter = dejar como está, s = saltar]: ").strip()
        if respuesta.lower() == "s" or not respuesta:
            print()
            continue
        try:
            destino = opciones[int(respuesta) - 1]
        except (ValueError, IndexError):
            print("      No entendí ese número; se deja como estaba.\n")
            continue
        guardar_destino(id_unidad, destino)
        print(f"      guardado: {destino['nombre']}\n")
    print(f"Queda en: {DESTINOS}")


def opciones_de_unidades(session: requests.Session, perfil: dict, ids: list[str]) -> None:
    """Escribe, por cada unidad pedida, las opciones de destino que ofrece Webclass.

    Una línea `##OPCIONES {json}` por unidad. Es para el editor de la barra:
    solo se consulta lo que el docente quiere cambiar, no todas las unidades.
    """
    por_id = {str(u["id"]): u for u in perfil["unidades"]}
    for n, id_unidad in enumerate(ids, 1):
        print(f"##PROGRESO {n - 1}/{len(ids)} unidad {id_unidad}", flush=True)
        info = por_id.get(str(id_unidad))
        salida = {"unidad": str(id_unidad), "opciones": [], "error": ""}
        if not info:
            salida["error"] = "esa unidad no está en tu perfil"
        else:
            try:
                clases = listar_clases(session, id_unidad)
                if not clases:
                    salida["error"] = "la unidad no tiene clases"
                else:
                    datos = datos_clase(session, clases[0]["idclase"], id_unidad)
                    opciones = destinos_de_clase(session, clases[0]["idclase"], id_unidad, datos)
                    salida["opciones"] = [{"id": o["id"], "nombre": o["nombre"]}
                                          for o in opciones]
                    if not opciones:
                        salida["error"] = "Webclass no devolvió destinos"
            except Exception as exc:  # noqa: BLE001
                salida["error"] = str(exc)[:160]
        print("##OPCIONES " + json.dumps(salida, ensure_ascii=False), flush=True)
    print(f"##PROGRESO {len(ids)}/{len(ids)}", flush=True)


def destinos_elegidos() -> dict:
    """Lo que el docente eligió para cada unidad: {id_unidad: {id, nombre}}.

    Se pregunta una sola vez por unidad y queda guardado, porque las
    excepciones (una unidad de 5BA que se asigna a 5BB, o un taller) son
    fijas durante el año.
    """
    try:
        with open(DESTINOS, encoding="utf-8-sig") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def guardar_destino(id_unidad: int, destino: dict) -> None:
    elegidos = destinos_elegidos()
    elegidos[str(id_unidad)] = {"id": destino["id"], "nombre": destino["nombre"]}
    os.makedirs(os.path.dirname(DESTINOS), exist_ok=True)
    with open(DESTINOS, "w", encoding="utf-8") as f:
        json.dump(elegidos, f, ensure_ascii=False, indent=1)


def destinos_de_clase(session: requests.Session, idclase: str, id_unidad: int,
                      datos: dict) -> list[dict]:
    """A dónde se puede asignar esa clase, según el propio Webclass.

    Es el desplegable que sale en «Asignar alumno»: los cursos del nivel y
    también los talleres (T.E: de estudio, T.J: de jornada). Hasta ahora se
    asignaba siempre al curso de la unidad, y por eso un taller de Química
    terminaba asignado al curso entero en vez de a su sección.
    """
    resp = session.post(
        f"{BASE}/home/planificacion/controladores/controladorAsignacion.php",
        data={"idClase": idclase, "idCurso": "", "idColegio": datos["idcolegio"],
              "idNivel": datos["idnivel"], "idProfesor": datos["idprofesor"],
              "idunidad": id_unidad, "caso": 1, "accion": 1},
        headers={**HEADERS, "X-Requested-With": "XMLHttpRequest"}, timeout=90)
    salida = []
    for valor, texto in re.findall(r'<option[^>]*value="([^"]*)"[^>]*>([^<]*)</option>',
                                   resp.text):
        nombre = html.unescape(texto).strip()
        if not valor.strip() or not nombre:
            continue
        salida.append({"id": int(valor), "nombre": nombre,
                       "es_taller": nombre.upper().startswith(("T.E", "T.J", "ELECTIVO"))})
    return salida


def es_diferenciada(asignatura: str) -> bool:
    """Plan diferenciado (PD): sus alumnas son las del electivo, no el curso entero."""
    return "diferenciad" in _sin_tildes(asignatura)


def _sin_tildes(texto: str) -> str:
    limpio = unicodedata.normalize("NFD", texto or "")
    return "".join(c for c in limpio if unicodedata.category(c) != "Mn").lower()


_PALABRAS_VACIAS = {"electivo", "formacion", "diferenciada", "para", "como", "desde"}


def electivo_de(asignatura: str, opciones: list[dict]) -> dict | None:
    """El «Electivo …» del desplegable que corresponde a una asignatura de PD.

    «Participación y Argumentación en Democracia - (Formación diferenciada)» calza con
    «Electivo Participación y Argumentación 4M». Se elige el que comparte más palabras,
    y solo si es claramente el mejor: ante la duda, None (nunca el curso entero).
    """
    base = _sin_tildes(asignatura.split(" - (")[0])
    palabras = {p for p in re.findall(r"[a-z]{4,}", base) if p not in _PALABRAS_VACIAS}
    puntajes = []
    for o in opciones:
        nombre = _sin_tildes(o["nombre"])
        if not nombre.startswith("electivo"):
            continue
        puntos = len(palabras & set(re.findall(r"[a-z]{4,}", nombre)))
        puntajes.append((puntos, o))
    puntajes.sort(key=lambda par: -par[0])
    if not puntajes or puntajes[0][0] < 2 or (len(puntajes) > 1 and puntajes[1][0] == puntajes[0][0]):
        return None
    return puntajes[0][1]


def listar_alumnas(
    session: requests.Session, idclase: str, idcurso: int, idcolegio: str, idprofesor: str
) -> list[str]:
    resp = session.post(
        f"{BASE}/home/planificacion/controladores/controladorAsignacion.php",
        data={
            "idClase": idclase,
            "idCurso": idcurso,
            "idColegio": idcolegio,
            "idProfesor": idprofesor,
            "caso": 1,
            "accion": 2,
        },
        headers=HEADERS,
        timeout=90,
    )
    text = resp.text
    ids = re.findall(r'name="alumno_\d+"\s*\r?\n?\s*id="alumno_\d+"\s*value="(\d+)"', text)
    # El listado de Webclass a veces repite a la misma alumna en dos filas
    # (dato duplicado en la matrícula del curso); se deduplica preservando el orden.
    return list(dict.fromkeys(ids))


def asignar_tarea(
    session: requests.Session,
    *,
    idclase: str,
    idcurso: int,
    idcolegio: str,
    idprofesor: str,
    iduser: str,
    alumnas: list[str],
    instruccion: str,
    fechaini: str,
    fechafin: str,
) -> None:
    id_alumno = "".join(f"{a}," for a in alumnas)

    resp = session.post(
        f"{BASE}/home/planificacion/controladores/controladorAsignacion.php",
        data={
            "idClase": idclase,
            "idAlumno": id_alumno,
            "idCurso": idcurso,
            "idProfesor": idprofesor,
            "instruccion": instruccion,
            "fechaini": fechaini,
            "fechafin": fechafin,
            "iduser": iduser,
            "instruccion_pie": instruccion,
            "ver_planificacion": 0,
            "caso": 0,
            "accion": 1,
        },
        headers=HEADERS,
        timeout=30,
    )
    resp.raise_for_status()


def finalizar_unidad(session: requests.Session, id_unidad: int, iduser: str) -> None:
    """Equivalente al botón 'Guardar y regresar' (cierra la unidad)."""
    session.post(
        f"{BASE}/home/planificacion/controladores/controladorAsignacion.php",
        data={"profesor": iduser, "ver_planificacion": 0, "caso": 3},
        headers=HEADERS,
        timeout=30,
    )


def archivo_registro(perfil: str) -> str:
    """CSV donde registrar: uno por docente, siempre dentro de datos\\.

    El docente a quien pertenece el histórico (ver rutas.registro) conserva
    `registro_asignaciones.csv`; los demás escriben el suyo, así no se mezclan
    en un PC compartido.
    """
    return rutas.registro(os.path.splitext(REGISTRO_CSV)[0], perfil)


def registrar_asignacion(
    *, unidad_nombre: str, id_unidad: int, curso: str, idclase: str,
    clase_nombre: str, fecha_clase: str, num_alumnas: int,
    archivo: str = REGISTRO_CSV,
) -> None:
    existe = os.path.exists(archivo)
    with open(archivo, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if not existe:
            writer.writerow([
                "fecha_asignacion", "unidad", "idunidad", "curso", "idclase",
                "clase", "fecha_clase", "alumnas_asignadas",
            ])
        writer.writerow([
            datetime.date.today().isoformat(), unidad_nombre, id_unidad, curso,
            idclase, clase_nombre, fecha_clase, num_alumnas,
        ])


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--hoy",
        action="store_true",
        help="Solo asigna clases cuya fecha de inicio sea hoy.",
    )
    parser.add_argument(
        "--fecha",
        metavar="DD/MM/YYYY",
        help="Solo asigna clases cuya fecha de inicio sea esta (en vez de hoy).",
    )
    parser.add_argument(
        "--dias-atras",
        type=int,
        default=0,
        metavar="N",
        help=(
            "Además de la fecha elegida, recupera las clases de los N días "
            "anteriores que sigan sin asignar. Existe porque la corrida diaria "
            "solo mira el día de hoy: una clase creada después de esa corrida, o "
            "creada más tarde para una fecha ya pasada, quedaba sin asignar para "
            "siempre. No cambia qué se asigna (siempre clases pendientes, con su "
            "propia fecha), solo hasta cuándo se mira hacia atrás."
        ),
    )
    parser.add_argument(
        "--unidades",
        metavar="5BA,6BB,...",
        help="Lista de cursos separados por coma a procesar (por defecto, todas).",
    )
    parser.add_argument(
        "--perfil",
        choices=sorted(PERFILES),
        default=PERFIL_POR_DEFECTO,
        help=(
            "Docente cuyo perfil se ejecuta: su RUT y SUS unidades. "
            f"Por defecto '{PERFIL_POR_DEFECTO}'. Una corrida usa un solo "
            "perfil; nunca se mezclan unidades de dos docentes."
        ),
    )
    parser.add_argument(
        "--guardar-clave",
        action="store_true",
        help=(
            "Guarda la contraseña en el llavero de Windows (Credential Manager) "
            "para que corridas futuras no la pidan por teclado. Pide la clave una "
            "sola vez y termina sin asignar nada."
        ),
    )
    parser.add_argument(
        "--destinos",
        action="store_true",
        help=(
            "Pregunta, unidad por unidad, a dónde asignar sus clases, con la "
            "misma lista que ofrece Webclass (cursos y talleres). Solo pregunta "
            "por las que no estén elegidas; con --rehacer-destinos pregunta todas."
        ),
    )
    parser.add_argument(
        "--rehacer-destinos",
        action="store_true",
        help="Como --destinos, pero vuelve a preguntar también por las ya elegidas.",
    )
    parser.add_argument(
        "--ver-destinos",
        action="store_true",
        help="Muestra a dónde se asigna hoy cada unidad. No escribe nada.",
    )
    parser.add_argument(
        "--simular",
        action="store_true",
        help="Muestra qué clases se asignarían, sin asignar nada (vista previa).",
    )
    parser.add_argument(
        "--seleccion",
        metavar="ARCHIVO.json",
        help="Solo asigna las clases cuyo id esté en {\"claves\": [...]} (lo que se "
             "marcó en la vista previa de la barra).",
    )
    parser.add_argument(
        "--meses",
        metavar="MM/AAAA,MM/AAAA",
        help="Solo asigna las clases pendientes cuya fecha caiga en esos meses (hasta "
             "hoy). Reemplaza a --hoy/--dias-atras.",
    )
    parser.add_argument(
        "--confirmar-muchas",
        action="store_true",
        help="Asigna aunque un mismo día tenga más clases de las que caben (el docente lo confirmó en la vista "
             "previa). Sin esto, la corrida se detiene antes de escribir nada.",
    )
    parser.add_argument(
        "--opciones-destino",
        metavar="ID,ID",
        help="Para esas unidades, escribe a dónde se pueden asignar (##OPCIONES). "
             "No escribe nada en Webclass.",
    )
    parser.add_argument(
        "--buscar-unidades",
        action="store_true",
        help="Busca en Webclass unidades que el perfil no conoce y las informa (##ITEM "
             "unidad:<id>). No escribe nada.",
    )
    parser.add_argument(
        "--guardar-unidades",
        action="store_true",
        help="Con --seleccion: las unidades nuevas marcadas (unidad:<id>) se suman al "
             "perfil y las demás se anotan como rechazadas.",
    )
    return parser.parse_args()


# La clase que «Reducción de jornada» (libro) crea solo con el título: es para el libro, no una tarea de las alumnas.
CLASE_REDUCCION = "Reducción de jornada"


def es_de_reduccion(nombre: str, perfil: dict | None = None) -> bool:
    """¿Es la clase «Reducción de jornada» del libro? (el perfil puede llamarla distinto: «reduccion_jornada»)."""
    propia = ((perfil or {}).get("reduccion_jornada") or {}).get("clase") or CLASE_REDUCCION
    return " ".join(_sin_tildes(nombre).split()) == " ".join(_sin_tildes(propia).split())


def filtrar_pendientes(clases: list[dict], fechas_filtro: set[str] | None, sin_clases: dict,
                       perfil: dict | None = None) -> tuple[list[dict], list[dict], list[dict]]:
    """(por asignar, sin clase, de reducción): las clases sin alumnas asignadas de esas fechas. Las de días que el
    docente marcó como «no hubo clase» (feriados, vacaciones…) y las «Reducción de jornada» del libro van aparte: no
    se asignan ni se vuelven a ofrecer."""
    import barra_utiles as bu
    pendientes = [c for c in clases if c["asignados"] == 0]
    if fechas_filtro:
        pendientes = [c for c in pendientes if c["fechaini"] in fechas_filtro]
    no_hubo = [c for c in pendientes if bu.clase_sin_tarea(sin_clases, c["idclase"], c["fechaini"])]
    reduccion = [c for c in pendientes if c not in no_hubo and es_de_reduccion(c["nombre"], perfil)]
    return [c for c in pendientes if c not in no_hubo and c not in reduccion], no_hubo, reduccion


GRUPO_UNIDADES = "UNIDADES NUEVAS"
CLAVE_UNIDAD = "unidad:"


def informar_unidad_nueva(u: dict, pendientes: int | None, estado: str = "propuesto",
                          motivo: str = "") -> None:
    cuenta = ("no se pudo contar sus clases" if pendientes is None
              else f"{pendientes} clases pendientes")
    item(f"{CLAVE_UNIDAD}{u['id']}", estado, f"{u['curso']} · {u['nombre']}", GRUPO_UNIDADES,
         "unidad nueva", cuenta, motivo)


def pendientes_de(session: requests.Session, id_unidad: int) -> int | None:
    try:
        return sum(1 for c in listar_clases(session, id_unidad) if c["asignados"] == 0)
    except Exception:  # noqa: BLE001  (contar es solo informativo)
        return None


def unidades_nuevas(perfil_nombre: str, perfil: dict, cursos: set[str] | None = None,
                    forzar: bool = False) -> tuple[list[dict], bool]:
    """Unidades que Webclass ofrece y el perfil no conoce. Un fallo de red no frena la corrida."""
    import unidades
    try:
        nuevas, en_vivo = unidades.buscar_nuevas(perfil_nombre, perfil, forzar=forzar,
                                                 con_origen=True)
    except Exception as exc:  # noqa: BLE001
        print(f"(No pude buscar unidades nuevas: {str(exc)[:80]})")
        return [], False
    if cursos:
        nuevas = [u for u in nuevas if u["curso"] in cursos]
    return nuevas, en_vivo


WEBICP = "https://webicp2.webescuela.cl"
MODULO_LIBRO = "/classbook"
CAMPOS_FIRMA = ("idusuario", "vence", "firma")


def _atributo(etiqueta: str, nombre: str) -> str | None:
    m = re.search(rf'\b{re.escape(nombre)}\s*=\s*(?:"([^"]*)"|\'([^\']*)\'|([^\s>]+))', etiqueta, re.I)
    if not m:
        return None
    return html.unescape(next(g for g in m.groups() if g is not None))


def formulario_del_libro(pagina: str, modulo: str = MODULO_LIBRO) -> dict | None:
    """El formulario oculto con que el botón del menú entra a un módulo del libro (webicp2).

    Lo arma el propio Webclass en la portada del profesor: ahí viene el username con que se entra al libro (casi
    siempre el RUT sin dígito, pero no siempre cuando la persona tiene más de una cuenta) y, desde diciembre de 2026,
    también el token para pedir la firma (idusuario/vence/firma en blanco y desactivados, más data-lw-token).
    Devuelve {"campos": lo que el navegador enviaría tal cual, "token": data-lw-token} o None.
    """
    candidatos = []
    for f in re.finditer(r"<form\b([^>]*)>(.*?)</form>", pagina or "", re.S | re.I):
        if "loginfromwebclass" not in (_atributo(f.group(1), "action") or "").lower():
            continue
        campos, token = {}, ""
        for etiqueta in re.findall(r"<input\b[^>]*>", f.group(2), re.I):
            nombre = _atributo(etiqueta, "name")
            if nombre in CAMPOS_FIRMA:
                token = token or (_atributo(etiqueta, "data-lw-token") or "")
                continue                     # van vacíos y desactivados: solo se envían si hay firma
            if nombre and not re.search(r"\bdisabled\b", etiqueta, re.I) and nombre not in campos:
                campos[nombre] = _atributo(etiqueta, "value") or ""
        if campos.get("username"):
            candidatos.append({"campos": campos, "token": token})
    exacto = [c for c in candidatos if c["campos"].get("module", "").strip() == modulo]
    if exacto:
        return exacto[0]
    # Otro módulo sirve para saber el username, pero no se mandan sus campos (anio, origen…) al libro.
    return {"campos": {"username": candidatos[0]["campos"]["username"]}, "token": candidatos[0]["token"]} \
        if candidatos else None


def firma_del_libro(session: requests.Session, modulo: str, token: str) -> dict | None:
    """Pide a Webclass la firma que le dice al libro con cuál cuenta entrar, como lo hace loginWebclass.js.

    Con una sola cuenta Webclass suele contestar {"firma": null} y el formulario se manda tal cual; para quien tiene
    más de una (ex-alumna y profesora con el mismo RUT) la firma es lo que evita que el libro tome la otra.
    """
    if not token:
        return None
    origen = BASE.split("/sistema")[0]
    try:
        r = session.post(f"{BASE}/utils/firmaLoginWebclass.php", data={"module": modulo, "token": token},
                         headers={**HEADERS, "Origin": origen,      # sin Origin/Referer el servidor responde 403
                                  "Referer": f"{BASE}/home/portada_profesor.php"}, timeout=90)
        datos = r.json() if r.status_code == 200 else None
    except (requests.RequestException, ValueError):
        return None
    if not isinstance(datos, dict) or not datos.get("firma"):
        return None
    if not all(datos.get(c) not in (None, "") for c in ("idusuario", "vence", "username")):
        return None
    return datos


def entrar_al_libro(session: requests.Session, rut: str, modulo: str = MODULO_LIBRO):
    """Lo mismo que el botón «Libro de clases» de Webclass: lee el formulario de la portada, pide la firma y entra.

    Devuelve (respuesta de loginFromWebclass, detalle). detalle dice cómo se entró, para el diagnóstico.
    """
    try:
        pagina = session.get(f"{BASE}/home/portada_profesor.php", headers=HEADERS, timeout=90).text
    except requests.RequestException:
        pagina = ""
    formulario = formulario_del_libro(pagina, modulo)
    datos = {"username": rut.split("-")[0], "module": modulo}
    firma = None
    if formulario:
        datos.update(formulario["campos"])
        datos["module"] = (datos.get("module") or modulo).strip()
        firma = firma_del_libro(session, datos["module"], formulario["token"])
    if firma:
        datos.update({c: firma[c] for c in CAMPOS_FIRMA}, username=firma["username"])
    detalle = {"formulario": bool(formulario), "token": bool(formulario and formulario["token"]),
               "firmado": bool(firma), "usuario_es_rut": str(datos["username"]) == rut.split("-")[0]}
    resp = session.post(f"{WEBICP}/loginFromWebclass", data=datos, headers=HEADERS, timeout=120)
    return resp, detalle


def usuario_del_libro(session: requests.Session, rut: str) -> str:
    """El username del formulario del libro en la portada del profesor (si no aparece, el RUT sin dígito)."""
    try:
        pagina = session.get(f"{BASE}/home/portada_profesor.php", headers=HEADERS, timeout=90).text
    except requests.RequestException:
        pagina = ""
    formulario = formulario_del_libro(pagina)
    return formulario["campos"]["username"] if formulario else rut.split("-")[0]


def por_que_no_entro(resp, portada: str, resp_login=None, detalle: dict | None = None) -> str:
    """Explica, con lo que devolvió Webclass, por qué no se llegó al libro.

    El libro de clases (webicp2) es un sistema aparte del de planificaciones:
    una cuenta puede entrar perfectamente a uno y no tener acceso al otro, y
    eso antes salía como un «¿cambió Webclass?» que no ayudaba a nadie.

    resp_login es lo que contestó loginFromWebclass, el paso anterior: cuando
    ese no prende, la portada del libro devuelve un redirect al sistema viejo
    y el problema está ahí, no en la portada.
    """
    rastro = os.path.join(carpeta_datos(), "diagnostico_libro.html")
    si_no = {True: "sí", False: "no"}
    como = ("" if detalle is None else
            "<!-- cómo se entró: formulario del libro en la portada: "
            f"{si_no[bool(detalle.get('formulario'))]}; token de firma: {si_no[bool(detalle.get('token'))]}; "
            f"Webclass firmó la entrada: {si_no[bool(detalle.get('firmado'))]}; "
            f"usuario enviado = RUT: {si_no[bool(detalle.get('usuario_es_rut'))]} -->\n")
    try:
        with open(rastro, "w", encoding="utf-8") as f:
            f.write(como + "<!-- loginFromWebclass: "
                    f"HTTP {getattr(resp_login, 'status_code', '?')} -->\n"
                    f"{getattr(resp_login, 'text', '')}\n"
                    f"<!-- portada-profesor: HTTP {resp.status_code} {resp.url} -->\n"
                    f"{portada}")
    except OSError:
        rastro = "(no se pudo guardar)"

    texto = portada.lower()
    if resp.status_code >= 500:
        causa = "el libro de clases respondió con un error del servidor; suele ser pasajero."
    elif resp.status_code == 403 or "no tiene permiso" in texto:
        causa = "el libro dice que esa cuenta no tiene permiso para entrar."
    elif "portada_profesor.php" in texto and "location.href" in texto:
        # No es un rechazo: es el libro nuevo mandando de vuelta al antiguo.
        causa = ("el libro nuevo no tomó la sesión y devolvió al sistema antiguo. "
                 "Suele pasar cuando el usuario con que se entra al libro no es el "
                 "mismo con que se entró a Webclass: por ejemplo si esa persona "
                 "tiene más de un perfil (ex-alumna y profesora) con el mismo RUT.")
        if detalle is not None and not detalle.get("formulario"):
            causa += " No encontré en la portada el botón del libro, así que entré con el RUT."
        elif detalle is not None and not detalle.get("firmado"):
            causa += (" Webclass no firmó la entrada (esa firma es la que le dice al libro cuál de las cuentas "
                      "usar), así que entré con el usuario del formulario, sin firma.")
    elif "password" in texto or "contrase" in texto or "iniciar sesi" in texto:
        causa = ("el libro devolvió su propia pantalla de inicio de sesión. Esa cuenta "
                 "entra a Webclass pero no tiene habilitado el módulo Libro de Clases: "
                 "hay que pedírselo a UTP o a informática del colegio.")
    else:
        causa = ("el libro respondió algo que no reconozco; puede que Webclass haya "
                 "cambiado la página.")
    return (f"No pude entrar al libro de clases: {causa}\n"
            f"  (HTTP {resp.status_code}, terminó en {resp.url})\n"
            f"  Guardé lo que respondió en: {rastro}")


def obtener_password(rut: str = RUT_USUARIO) -> str:
    guardada = keyring.get_password(KEYRING_SERVICE, rut)
    if guardada:
        return guardada
    return getpass.getpass(f"Contraseña Webclass para el usuario {rut}: ")


def verificar_sesion(session: requests.Session, perfil: str, iduser_esperado: str) -> None:
    """Confirma que la sesión abierta es la del perfil que se va a ejecutar.

    Es el seguro contra el error más caro al manejar dos docentes: correr el
    perfil de uno con la sesión del otro y escribir en unidades ajenas. Aborta
    antes de tocar nada.
    """
    resp = session.get(
        f"{BASE}/home/planificacion/index.php", params={"wc": 1},
        headers=HEADERS, timeout=90,
    )
    m = re.search(r'id="iduser"[^>]*value="([^"]*)"', resp.text)
    if not m:
        raise RuntimeError(
            "No se pudo leer el usuario de la sesión para verificar el perfil. "
            "Puede que la sesión no se haya iniciado bien o que Webclass haya "
            "cambiado la página."
        )
    real = m.group(1)
    if real != iduser_esperado:
        raise RuntimeError(
            f"PERFIL EQUIVOCADO: se pidió el perfil '{perfil}' (usuario "
            f"{iduser_esperado}) pero la sesión abierta es del usuario {real}. "
            "Se aborta sin escribir nada para no tocar unidades de otro docente."
        )
    print(f"Perfil '{perfil}' verificado (usuario {real}).")


def main() -> None:
    args = parse_args()

    perfil_nombre = args.perfil
    perfil = PERFILES[perfil_nombre]
    rut = perfil["rut"]
    if not rut:
        raise ValueError(
            f"El perfil '{perfil_nombre}' todavía no tiene RUT configurado. "
            "Vuelve a correr configurar.py."
        )

    if args.guardar_clave:
        clave = getpass.getpass(
            f"Contraseña Webclass del usuario {rut} (perfil '{perfil_nombre}'; "
            "se guardará en el llavero de Windows): "
        )
        keyring.set_password(KEYRING_SERVICE, rut, clave)
        print("Contraseña guardada en el Credential Manager de Windows.")
        return

    if args.ver_destinos:
        elegidos = destinos_elegidos()
        print("\n=== A dónde se asigna cada unidad ===\n")
        for info in perfil["unidades"]:
            e = elegidos.get(str(info["id"]))
            donde = e["nombre"] if e else f"{info['curso']} (por defecto)"
            print(f"  {info['curso']:>14}  {info['nombre'][:44]:46} -> {donde}")
        print(f"\n  Elegidos a mano: {len(elegidos)}. Para cambiarlos: --destinos")
        return

    if args.destinos or args.rehacer_destinos:
        session = crear_session()
        login(session, rut, obtener_password(rut))
        verificar_sesion(session, perfil_nombre, perfil["iduser"])
        elegir_destinos(session, perfil, solo_nuevas=not args.rehacer_destinos)
        return

    if args.opciones_destino:
        session = crear_session()
        login(session, rut, obtener_password(rut))
        verificar_sesion(session, perfil_nombre, perfil["iduser"])
        opciones_de_unidades(session, perfil,
                             [i.strip() for i in args.opciones_destino.split(",") if i.strip()])
        return

    seleccion = leer_seleccion(args.seleccion)

    if args.guardar_unidades:
        import unidades as U
        nuevas, _ = unidades_nuevas(perfil_nombre, perfil)
        elegidas = [u["id"] for u in nuevas if f"{CLAVE_UNIDAD}{u['id']}" in (seleccion or set())]
        rechazadas = [u["id"] for u in nuevas if u["id"] not in elegidas]
        U.decidir(perfil_nombre, perfil, nuevas, elegidas, rechazadas)
        print(f"Unidades incluidas: {len(elegidas)} · rechazadas (no se vuelve a preguntar): "
              f"{len(rechazadas)}")
        return

    if args.buscar_unidades:
        session = crear_session()
        login(session, rut, obtener_password(rut))
        verificar_sesion(session, perfil_nombre, perfil["iduser"])
        nuevas, _ = unidades_nuevas(perfil_nombre, perfil, forzar=True)
        print(f"\n=== Unidades nuevas en Webclass: {len(nuevas)} ===")
        for u in nuevas:
            informar_unidad_nueva(u, pendientes_de(session, u["id"]))
            print(f"  {u['curso']} · {u['nombre']}")
        if not nuevas:
            print("  Tu perfil ya tiene todas las unidades que ofrece Webclass.")
        return

    unidades_perfil = perfil["unidades"]
    curso_ids = perfil["curso_ids"]
    if not unidades_perfil:
        raise ValueError(
            f"El perfil '{perfil_nombre}' no tiene unidades configuradas. "
            "Vuelve a correr configurar.py."
        )

    unidades = unidades_perfil
    if args.unidades:
        cursos = {c.strip().upper() for c in args.unidades.split(",")}
        desconocidos = cursos - {u["curso"] for u in unidades_perfil}
        if desconocidos:
            raise ValueError(
                f"Curso(s) desconocido(s) en el perfil '{perfil_nombre}': "
                f"{', '.join(sorted(desconocidos))}"
            )
        unidades = [u for u in unidades_perfil if u["curso"] in cursos]

    # Con --dias-atras, el filtro deja de ser una sola fecha y pasa a ser el
    # conjunto de días desde el que se recupera hacia atrás. El criterio sigue
    # siendo el mismo (clases pendientes, cada una con su propia fecha); lo
    # único que cambia es cuántos días se miran.
    fechas_filtro = None
    if args.meses:
        fechas_filtro = dias_de_meses(args.meses)
        print(f"Meses elegidos: {args.meses}")
    elif args.fecha or args.hoy:
        if args.fecha:
            base = datetime.datetime.strptime(args.fecha, "%d/%m/%Y").date()
        else:
            base = datetime.date.today()
        fechas_filtro = {
            (base - datetime.timedelta(days=n)).strftime("%d/%m/%Y")
            for n in range(max(args.dias_atras, 0) + 1)
        }

    inicio_corrida = datetime.datetime.now()
    print(f"=== Corrida iniciada: {inicio_corrida.strftime('%d/%m/%Y %H:%M:%S')} "
          f"| perfil: {perfil_nombre} ===")

    password = obtener_password(rut)

    session = crear_session()
    print("Iniciando sesión...")
    login(session, rut, password)
    verificar_sesion(session, perfil_nombre, perfil["iduser"])
    print("Sesión iniciada.\n")

    registro = archivo_registro(perfil_nombre)
    elegidos = destinos_elegidos()
    import barra_utiles as bu
    sin_clases = bu.leer_sin_clases(rutas.sin_clases(perfil_nombre))

    # Unidades que el perfil no conoce. En la vista previa se muestran todas con casilla;
    # en la corrida real solo entran las marcadas (y se guardan en el perfil). Sin vista
    # previa (corrida automática) no se incluye nada sin que el docente lo decida.
    nuevas, en_vivo = unidades_nuevas(perfil_nombre, perfil,
                                      {c.strip().upper() for c in args.unidades.split(",")}
                                      if args.unidades else None)
    curso_ids = dict(curso_ids)
    nuevas_ids = set()
    if nuevas and args.simular:
        incluidas = nuevas
    elif nuevas and seleccion is not None:
        import unidades as U
        marcadas = [u for u in nuevas if f"{CLAVE_UNIDAD}{u['id']}" in seleccion]
        # Lo no marcado se rechaza solo si es la misma lista de la vista previa (aún en caché).
        rechazadas = [] if en_vivo else [u["id"] for u in nuevas if u not in marcadas]
        U.decidir(perfil_nombre, perfil, nuevas, [u["id"] for u in marcadas], rechazadas)
        incluidas = marcadas
    else:
        incluidas = []
        for u in nuevas:
            informar_unidad_nueva(u, None, "pendiente",
                                  "unidad nueva sin revisar: usa «Asignar» con vista previa")
    for u in incluidas:
        curso_ids.setdefault(u["curso"], u.get("curso_id"))
        nuevas_ids.add(str(u["id"]))
    unidades = list(unidades) + [{"curso": u["curso"], "id": u["id"], "nombre": u["nombre"],
                                  "asignatura": u.get("asignatura", "")}
                                 for u in incluidas]

    # Freno: antes de escribir nada se cuentan las clases por fecha. Más de las que caben en un día casi siempre son
    # clases «guardadas» en esa fecha y no clases de ese día (el 02/12/2026 se asignaron así 114 de una vez).
    clases_de: dict = {}
    if not args.simular:
        fechas = []
        for info in unidades:
            clases_de[info["id"]] = listar_clases(session, info["id"])
            pendientes, _no_hubo, _reduccion = filtrar_pendientes(clases_de[info["id"]], fechas_filtro, sin_clases,
                                                                  perfil)
            fechas += [c["fechaini"] for c in pendientes if seleccion is None or str(c["idclase"]) in seleccion]
        muchas = bu.dias_con_muchas_clases(fechas)
        if muchas and not getattr(args, "confirmar_muchas", False):
            raise RuntimeError(
                f"Me detuve sin asignar nada: hay {bu.texto_muchas_clases(muchas)}, más de las que caben en un día "
                f"({bu.LIMITE_CLASES_POR_DIA}). Suelen ser clases guardadas en esa fecha, no clases de ese día. "
                "Revísalas en WebClass (cámbiales la fecha) o, si de verdad hay que asignarlas, usa «Asignar clases» "
                "en la barra y confírmalo en la vista previa.")

    resumen = []

    for n_unidad, info in enumerate(unidades, 1):
        curso = info["curso"]
        id_unidad = info["id"]
        # La barra lee estas líneas para mover su barra de carga.
        print(f"##PROGRESO {n_unidad - 1}/{len(unidades)} {curso}", flush=True)
        # El destino puede no ser el curso de la unidad: hay unidades de un
        # curso que se asignan a otro, y talleres que son solo una sección.
        elegido = elegidos.get(str(id_unidad))
        idcurso = elegido["id"] if elegido else curso_ids[curso]
        donde = f" -> {elegido['nombre']}" if elegido else ""
        print(f"=== {curso}: {info['nombre']} (unidad {id_unidad}){donde} ===")

        clases = clases_de[id_unidad] if id_unidad in clases_de else listar_clases(session, id_unidad)
        es_nueva = str(id_unidad) in nuevas_ids
        if es_nueva:
            informar_unidad_nueva(info, sum(1 for c in clases if c["asignados"] == 0),
                                  "propuesto" if args.simular else "hecho")
            if not clases:
                print("  (La unidad nueva aún no tiene clases.)")
                continue

        # Una unidad sin NINGUNA clase no es un caso normal: significa que la
        # sesión se cayó (Webclass devuelve la página de login) o que cambió el
        # HTML y los regex dejaron de calzar. Sin este chequeo el script
        # reportaría "0 pendientes" y terminaría "exitoso" sin asignar nada.
        if not clases:
            raise RuntimeError(
                f"La unidad {curso} ({info['nombre']}, id {id_unidad}) devolvió "
                "CERO clases. Esto casi siempre significa que la sesión expiró o "
                "que Webclass cambió el HTML; NO que esté todo asignado. "
                "Revisar manualmente antes de confiar en esta corrida."
            )

        pendientes, no_hubo, de_reduccion = filtrar_pendientes(clases, fechas_filtro, sin_clases, perfil)
        for c in no_hubo:
            print(f"  [SIN CLASES] {c['nombre']}: marcaste que no hubo esa clase ({c['fechaini'] or 'sin fecha'}).")
        for c in de_reduccion:
            print(f"  [REDUCCIÓN] {c['nombre']} ({c['fechaini'] or 'sin fecha'}): es del libro, no se asigna a las alumnas.")
        print(f"  {len(clases)} clases, {len(pendientes)} pendientes de asignar."
              + (f" ({len(no_hubo)} sin clase: no se asignan)" if no_hubo else ""))

        # Plan diferenciado sin destino elegido: va al «Electivo …», nunca al curso entero
        # (el curso trae a todas las alumnas; el electivo, solo las que lo toman).
        if pendientes and not elegido and es_diferenciada(info.get("asignatura", "")):
            datos0 = datos_clase(session, pendientes[0]["idclase"], id_unidad)
            electivo = electivo_de(info["asignatura"],
                                   destinos_de_clase(session, pendientes[0]["idclase"], id_unidad, datos0))
            if not electivo:
                motivo = ("es plan diferenciado y no encontré su «Electivo» en Webclass: "
                          "elígelo en «A dónde asigno cada unidad»")
                print(f"  [PENDIENTE] {motivo}.")
                for c in pendientes:
                    item(c["idclase"], "pendiente", f"{curso} · {c['nombre']}", curso, "asignación",
                         motivo=motivo)
                    resumen.append((curso, c["nombre"], "PENDIENTE (electivo sin elegir)"))
                print(f"##PROGRESO {n_unidad}/{len(unidades)} {curso}", flush=True)
                continue
            idcurso = electivo["id"]
            print(f"  Plan diferenciado -> {electivo['nombre']}")
            if not args.simular:
                guardar_destino(id_unidad, electivo)       # queda a la vista en el editor de destinos

        procesadas = 0
        for clase in pendientes:
            idclase = clase["idclase"]
            nombre = clase["nombre"]
            fechaini = clase["fechaini"]
            fechafin = clase["fechafin"]
            titulo = f"{curso} · {nombre}"
            dia = bu.fecha_de_estado(fechaini)
            marca = {"campo": "clases", "clave": str(idclase), "dia": dia.isoformat() if dia else "",
                     "titulo": f"{titulo} ({fechaini})" if fechaini else titulo}

            if seleccion is not None and str(idclase) not in seleccion:
                print(f"  Omitida por ti: {nombre}")
                item(idclase, "omitido", titulo, curso, "asignación")
                resumen.append((curso, nombre, "omitida por ti"))
                continue
            procesadas += 1

            if not fechaini or not fechafin:
                print(f"  [SALTADA] {nombre}: sin fecha de inicio/término definida.")
                item(idclase, "pendiente", titulo, curso, "asignación",
                     motivo="sin fecha de inicio/término definida", sin_clase=marca)
                resumen.append((curso, nombre, "SALTADA (sin fechas)"))
                continue

            datos = datos_clase(session, idclase, id_unidad)
            alumnas = listar_alumnas(
                session, idclase, idcurso, datos["idcolegio"], datos["idprofesor"]
            )

            if not alumnas:
                print(f"  [SALTADA] {nombre}: no se encontraron alumnas en {curso}.")
                item(idclase, "pendiente", titulo, curso, "asignación",
                     motivo=f"no se encontraron alumnas en {curso}", sin_clase=marca)
                resumen.append((curso, nombre, "SALTADA (sin alumnas)"))
                continue

            detalle = f"{len(alumnas)} alumnas ({fechaini} - {fechafin})"
            if args.simular:
                print(f"  [SIMULAR] {nombre}: se asignaría a {len(alumnas)} alumnas "
                      f"({fechaini} - {fechafin}).")
                item(idclase, "propuesto", titulo, curso, "asignación", detalle, sin_clase=marca)
                resumen.append((curso, nombre, f"se asignaría ({len(alumnas)} alumnas)"))
                continue

            asignar_tarea(
                session,
                idclase=idclase,
                idcurso=idcurso,
                idcolegio=datos["idcolegio"],
                idprofesor=datos["idprofesor"],
                iduser=datos["iduser"],
                alumnas=alumnas,
                instruccion=nombre,
                fechaini=fechaini,
                fechafin=fechafin,
            )
            print(f"  [OK] {nombre}: asignada a {len(alumnas)} alumnas ({fechaini} - {fechafin}).")
            item(idclase, "hecho", titulo, curso, "asignación", detalle)
            resumen.append((curso, nombre, f"OK ({len(alumnas)} alumnas)"))
            registrar_asignacion(
                unidad_nombre=info["nombre"], id_unidad=id_unidad, curso=curso,
                idclase=idclase, clase_nombre=nombre, fecha_clase=fechaini,
                num_alumnas=len(alumnas), archivo=registro,
            )

        if procesadas and not args.simular:
            iduser = datos_clase(session, pendientes[0]["idclase"], id_unidad)["iduser"]
            finalizar_unidad(session, id_unidad, iduser)

        print()
        print(f"##PROGRESO {n_unidad}/{len(unidades)} {curso}", flush=True)

    print("=== Resumen ===")
    for curso, nombre, estado in resumen:
        print(f"  {curso} | {nombre} -> {estado}")

    if not resumen:
        print("  No había clases pendientes de asignar en ninguna unidad.")
    if not args.simular:
        imprimir_resultado(ITEMS, vacio="No había clases pendientes de asignar en ninguna unidad.")

    fin_corrida = datetime.datetime.now()
    duracion = (fin_corrida - inicio_corrida).total_seconds()
    print(
        f"\n=== Corrida exitosa: {fin_corrida.strftime('%d/%m/%Y %H:%M:%S')} "
        f"(duró {duracion:.1f}s) ==="
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001
        momento = datetime.datetime.now().strftime("%d/%m/%Y %H:%M:%S")
        print(f"\n=== Corrida FALLIDA: {momento} — {exc} ===", file=sys.stderr)
        sys.exit(1)
