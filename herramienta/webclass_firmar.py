"""
Firma bloques del libro de clases con la Firma Digital Simple del Mineduc: el código de 6 dígitos de tu autenticador.

La firma la das tú: cuando hace falta un código, esta herramienta se lo pide a la barra (una línea «##CODIGO {…}») y
lo lee de su entrada. El código nunca se escribe en pantalla, en registros ni en archivos, y no se guarda.

    webclass.exe firmar --fechas 01/12/2026,02/12/2026 --simular    qué falta firmar (no firma nada)
    webclass.exe firmar --fechas 01/12/2026,02/12/2026              firma (pide el código a la barra)

Solo se firman bloques tuyos con OA, leccionario y asistencia ya registrados: firmar es dar fe de eso. Los talleres
electivos y lo marcado como «no hubo clases» no se firman desde aquí.

Un código dura unos 30 segundos. Se firma con él todo lo que se pueda; cuando el Mineduc ya no lo acepta (venció o no
se puede repetir), se pide el siguiente. Tres códigos recién escritos rechazados seguidos detienen la corrida, para no
arriesgar un bloqueo de la firma.
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import sys

import barra_utiles as bu
import webclass_libro as L
import webclass_tareas as w

FIRMAR_URL = f"{L.WEBICP}/api/fdsClaveUnica/validateAndSignAttendanceBlock"
TIPO_URL = f"{L.WEBICP}/api/fdsClaveUnica/getTipoClase"
COMENTARIO_TIPO_CLASE = "Clase realizada según calendarización."      # el que trae el libro por defecto
MAX_RECHAZOS = 3
MAX_DIAS = 250

PRIMER_MENSAJE = "Escribe el código de 6 dígitos que muestra ahora tu autenticador."
DETENCIONES = {
    "sesion": "La sesión del libro venció mientras esperaba el código. Vuelve a ejecutar «Firmar pendientes».",
    "servicio": "El Mineduc no responde (tu código no fue rechazado). Espera unos minutos y vuelve a intentar.",
    "rut_no_existe": "Tu RUT no está registrado en el verificador de identidad del Mineduc (EDE): para firmar, "
                     "primero hay que enrolarse ahí.",
    "rut_invalido": "El Mineduc dice que el RUT no es válido.",
}


# ------------------------------------------------------------------ qué se puede firmar
def clasificar(b: dict) -> tuple[str, str]:
    """(«firmar» | «firmado» | «pendiente», por qué no se firma)."""
    if b.get("val_firma"):
        return "firmado", ""
    if b.get("es_electivo"):
        return "pendiente", "Es un taller electivo: fírmalo en WebClass (la barra todavía no firma talleres)."
    faltan = [n for n, k in (("OA", "val_oa"), ("leccionario", "val_leccionario"), ("asistencia", "val_asistencia"))
              if not b.get(k)]
    if faltan:
        return "pendiente", f"Le falta {', '.join(faltan)}: queda sin firmar (si hubo clase, regístrala primero)."
    if b.get("id") in (None, "") or b.get("id_bloque_detalle") in (None, "") or b.get("dia_semana") in (None, ""):
        return "pendiente", "No pude leer los datos del bloque: fírmalo en WebClass."
    return "firmar", ""


def por_tipo_guardado(tipo: dict | None) -> tuple[str, str]:
    """Si el bloque ya tiene un «tipo de clase» guardado (getTipoClase), ¿se puede firmar desde aquí?
    Solo «clase realizada» (1): una clase suspendida u otro tipo lleva resolución y archivo, y eso se firma en WebClass."""
    if tipo and str(tipo.get("bloqueHorario_tipo_clase_id")) not in ("1", "None", ""):
        return "pendiente", "Tiene guardado otro tipo de clase (suspendida u otra, con resolución): fírmalo en WebClass."
    return "firmar", ""


def campos_de_firma(b: dict, curso_id, fecha: datetime.date, iduser, codigo: str,
                    tipo: dict | None = None) -> dict[str, str]:
    """Lo mismo que manda el libro al firmar un bloque propio (no de otra persona ni un taller). `tipo` es lo que el
    bloque ya tenga guardado como «tipo de clase» (el libro lo carga antes de firmar y lo vuelve a mandar)."""
    tipo = tipo or {}
    campos = {
        "signerID": iduser, "blockID": b["id"], "detail": b["id_bloque_detalle"],
        "attendanceDate": fecha.isoformat(), "classID": curso_id, "comentario": "", "signatureCode": codigo,
        "diaSemana": b["dia_semana"], "sessionUsuario": iduser, "isElectivo": 0,
        # «Tipo de clase» (desde 2023 es obligatorio): clase realizada, con el comentario que trae el libro.
        "tipoClaseId": 1, "tipoClaseSuspendidaId": "",
        "tipoClaseComentario": tipo.get("detalle") or COMENTARIO_TIPO_CLASE,
        "tipoClaseNumeroResolucion": tipo.get("numero_resolucion") or "",
        "tipoClaseFechaResolucion": tipo.get("fecha_resolucion") or "", "tipoClaseFile": "",
    }
    return {k: str(v) for k, v in campos.items()}


def tipo_guardado(s, token: str, detalle) -> dict | None:
    """El «tipo de clase» que el bloque ya tiene guardado (None si no tiene). Error de red: RuntimeError."""
    try:
        r = s.post(TIPO_URL, files={"detail": (None, str(detalle))},
                   headers={**w.HEADERS, "X-CSRF-TOKEN": token, "X-Requested-With": "XMLHttpRequest"}, timeout=120)
        datos = r.json()
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"no pude leer el tipo de clase: {str(exc)[:80]}") from None
    return (datos.get("data") or {}) if isinstance(datos, dict) and datos.get("hasData") == 1 else None


def resultado_de(estado_http: int, datos) -> str:
    """ok | codigo (no aceptado) | guardado (aceptado pero no guardó) | sesion | rut_no_existe | rut_invalido |
    servicio. Igual que los avisos del libro: lo decide el OTPVERIFY que devuelve el Mineduc."""
    otp = datos.get("OTPVERIFY") if isinstance(datos, dict) else None
    if otp is False:
        return "codigo"
    if 200 <= estado_http < 300:
        return "ok"
    if estado_http == 419:
        return "sesion"
    if otp is True:
        return "guardado"
    return {"RUT_NO_EXISTE": "rut_no_existe", "E": "rut_invalido"}.get(otp, "servicio") if isinstance(otp, str) \
        else "servicio"


# ------------------------------------------------------------------ firmar, código a código
def firmar_en_orden(claves: list[str], enviar, pedir_codigo) -> dict[str, tuple[str, str]]:
    """Firma en orden. enviar(clave, código) -> resultado_de(...); pedir_codigo(mensaje, quedan) -> «123456» o «»
    (no seguir). Devuelve {clave: (estado, motivo)} con estado hecho | error | pendiente."""
    resultados: dict[str, tuple[str, str]] = {}
    codigo, usos, rechazos, mensaje, detener = "", 0, 0, PRIMER_MENSAJE, ""
    for n, clave in enumerate(claves):
        if detener:
            resultados[clave] = ("pendiente", detener)
            continue
        while True:
            if not codigo:
                codigo, usos = pedir_codigo(mensaje, len(claves) - n), 0
                if not codigo:
                    detener = "No se firmó: no se escribió el código."
                    resultados[clave] = ("pendiente", detener)
                    break
            r = enviar(clave, codigo)
            if r == "ok":
                usos, rechazos = usos + 1, 0
                resultados[clave] = ("hecho", "")
                break
            if r == "codigo":
                if usos:            # ya firmó con él: venció o el Mineduc no lo deja repetir
                    mensaje = (f"Ese código ya no sirve (firmé {usos} con él). Escribe el que muestra ahora "
                               "tu autenticador.")
                else:
                    rechazos += 1
                    if rechazos >= MAX_RECHAZOS:
                        detener = (f"El Mineduc rechazó {MAX_RECHAZOS} códigos seguidos: me detuve para no "
                                   "bloquear tu firma. Revisa que la hora de tu celular esté en automático.")
                        resultados[clave] = ("pendiente", detener)
                        break
                    mensaje = ("Ese código no fue aceptado: es incorrecto o ya venció. Escribe el que muestra "
                               "ahora tu autenticador.")
                codigo = ""
                continue
            if r == "guardado":
                usos += 1
                resultados[clave] = ("error", "El Mineduc aceptó el código, pero WebClass no guardó la firma. "
                                              "Vuelve a intentarlo con este bloque.")
                break
            detener = DETENCIONES.get(r, DETENCIONES["servicio"])
            resultados[clave] = ("error", detener)
            break
    return resultados


def pedir_codigo_a_la_barra(mensaje: str, quedan: int) -> str:
    """Pide el código a la barra y lo lee de la entrada. Nada que no sean 6 dígitos sirve («» = no seguir)."""
    print("##CODIGO " + json.dumps({"mensaje": mensaje, "quedan": quedan}, ensure_ascii=False), flush=True)
    linea = sys.stdin.readline() if sys.stdin else ""
    codigo = re.sub(r"\s", "", linea)
    return codigo if re.fullmatch(r"\d{6}", codigo) else ""


def enviar_firma(s, token: str, campos: dict[str, str]) -> str:
    try:
        r = s.post(FIRMAR_URL, files={k: (None, v) for k, v in campos.items()},      # multipart, como el libro
                   headers={**w.HEADERS, "X-CSRF-TOKEN": token, "X-Requested-With": "XMLHttpRequest"}, timeout=120)
    except Exception:  # noqa: BLE001  (sin respuesta: igual que el libro, «el Mineduc no responde»)
        return "servicio"
    try:
        datos = r.json()
    except ValueError:
        datos = None
    return resultado_de(r.status_code, datos)


# ------------------------------------------------------------------ la corrida
def etiqueta(curso: str, b: dict) -> str:
    return f"{curso} {b['inicio']}-{b['termino']} {(b.get('nombreAsignatura') or '')[:22]}".strip()


def grupo(dia: datetime.date) -> str:
    return f"{L.DIAS_CORTOS[dia.weekday()]} {dia:%d/%m}"


def clave_de(curso: str, b: dict, dia: datetime.date) -> str:
    return bu.clave_con_fecha(L.clave_bloque(curso, f"{b['inicio']}-{b['termino']}", b.get("id_bloque_detalle")), dia)


def bloques_por_firmar(s, token: str, perfil: dict, dias: list[datetime.date], sin_clases: dict) -> list[dict]:
    """Tus bloques sin firma de esos días: [{clave, curso, curso_id, dia, bloque, estado, motivo}]."""
    filas = []
    for n, dia in enumerate(dias, 1):
        print(f"##PROGRESO {n - 1}/{len(dias)} Leyendo {dia:%d/%m}", flush=True)
        for curso, bloques in L.bloques_de_cursos(s, perfil["curso_ids"], dia, perfil["iduser"], token).items():
            for b in bloques:
                clave = clave_de(curso, b, dia)
                if clave in sin_clases.get("bloques", {}):
                    continue                                   # marcaste que esa clase no se hizo
                estado, motivo = clasificar(b)
                tipo = None
                if estado == "firmar":
                    try:
                        tipo = tipo_guardado(s, token, b["id_bloque_detalle"])
                        estado, motivo = por_tipo_guardado(tipo)
                    except RuntimeError as exc:
                        estado, motivo = "pendiente", f"No lo firmo: {exc}."
                if estado != "firmado":
                    filas.append({"clave": clave, "curso": curso, "curso_id": perfil["curso_ids"][curso], "dia": dia,
                                  "bloque": b, "estado": estado, "motivo": motivo, "tipo": tipo})
    print(f"##PROGRESO {len(dias)}/{len(dias)}", flush=True)
    return sorted(filas, key=lambda f: (f["dia"], f["bloque"].get("inicio") or "", f["curso"]))


def sigue_sin_firma(s, token: str, perfil: dict, fila: dict) -> bool:
    """Relee el bloque en WebClass (el mes completo del curso, sin lo guardado en memoria)."""
    for b in L.bloques_del_dia(s, fila["curso_id"], fila["dia"], perfil["iduser"], token):
        if clave_de(fila["curso"], b, fila["dia"]) == fila["clave"]:
            return not b.get("val_firma")
    return True


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--fechas", required=True, metavar="DD/MM/YYYY,DD/MM/YYYY", help="Los días a revisar.")
    p.add_argument("--perfil", choices=sorted(w.PERFILES), default=w.PERFIL_POR_DEFECTO)
    p.add_argument("--simular", action="store_true", help="Solo lista lo que falta firmar; no firma nada.")
    p.add_argument("--seleccion", metavar="ARCHIVO.json", help="Solo los bloques marcados en la vista previa.")
    args = p.parse_args()

    perfil = w.PERFILES[args.perfil]
    sin_clases = bu.leer_sin_clases(w.rutas.sin_clases(args.perfil))
    seleccion = w.leer_seleccion(args.seleccion)
    hoy = datetime.date.today()
    dias = [d for d in L._lista_de_fechas(args.fechas) if d <= hoy and not bu.dia_sin_clases(sin_clases, d)]
    if not dias or len(dias) > MAX_DIAS:
        raise ValueError(f"Las fechas no sirven: hace falta al menos un día hábil que ya haya pasado, y como máximo "
                         f"{MAX_DIAS}.")
    print(f"=== Firmar el libro: {len(dias)} días ({dias[0]:%d/%m/%Y} al {dias[-1]:%d/%m/%Y}) ===")

    s, token = L.sesion_libro(perfil)
    filas = bloques_por_firmar(s, token, perfil, dias, sin_clases)
    for f in filas:
        if f["estado"] == "pendiente":
            w.item(f["clave"], "pendiente", etiqueta(f["curso"], f["bloque"]), grupo(f["dia"]), "firma",
                   motivo=f["motivo"])
    por_firmar = [f for f in filas if f["estado"] == "firmar"]
    if args.simular:
        for f in por_firmar:
            w.item(f["clave"], "propuesto", etiqueta(f["curso"], f["bloque"]), grupo(f["dia"]), "firma",
                   "OA, leccionario y asistencia registrados")
        w.imprimir_resultado(w.ITEMS, vacio="No tienes bloques sin firmar en esos días.")
        return

    elegidos = [f for f in por_firmar if seleccion is None or f["clave"] in seleccion]
    for f in por_firmar:
        if f not in elegidos:
            w.item(f["clave"], "omitido", etiqueta(f["curso"], f["bloque"]), grupo(f["dia"]), "firma")
    por_clave = {f["clave"]: f for f in elegidos}
    hechas = 0

    def enviar(clave: str, codigo: str) -> str:
        nonlocal hechas
        f = por_clave[clave]
        print(f"##PROGRESO {hechas}/{len(elegidos)} Firmando {f['curso']} {f['dia']:%d/%m}", flush=True)
        r = enviar_firma(s, token, campos_de_firma(f["bloque"], f["curso_id"], f["dia"], perfil["iduser"], codigo,
                                                   f["tipo"]))
        hechas += r in ("ok", "guardado")
        marca = {"ok": "[FIRMADO]", "codigo": "[CÓDIGO NO ACEPTADO]"}.get(r, "[NO FIRMADO]")
        print(f"  {marca} {f['dia']:%d/%m} {etiqueta(f['curso'], f['bloque'])}")
        return r

    resultados = firmar_en_orden(list(por_clave), enviar, pedir_codigo_a_la_barra) if elegidos else {}
    print(f"##PROGRESO {len(elegidos)}/{len(elegidos)}", flush=True)

    # Lo que WebClass dijo que firmó, se comprueba releyéndolo (sin lo que se leyó antes de firmar).
    if any(estado == "hecho" for estado, _m in resultados.values()):
        L._BLOQUES_DEL_MES.clear()
    for clave, (estado, motivo) in resultados.items():
        f = por_clave[clave]
        if estado == "hecho":
            try:
                if sigue_sin_firma(s, token, perfil, f):
                    estado, motivo = "error", "WebClass respondió que firmó, pero el bloque sigue sin firma."
            except Exception:  # noqa: BLE001  (no poder comprobar no deshace la firma)
                pass
        w.item(clave, estado, etiqueta(f["curso"], f["bloque"]), grupo(f["dia"]), "firma",
               motivo=motivo)
    w.imprimir_resultado(w.ITEMS, vacio="No tienes bloques sin firmar en esos días.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nCancelado.")
        sys.exit(1)
    except Exception as exc:  # noqa: BLE001
        print(f"\nERROR: {exc}", file=sys.stderr)
        sys.exit(1)
