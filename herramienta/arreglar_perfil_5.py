# -*- coding: utf-8 -*-
"""Devuelve al perfil de la Barra las dos unidades de 5° que estaban en unidades_ignoradas."""
import sys, io, json, os, shutil, datetime
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
import unidades as U

PERFIL = os.path.join("..", "personal", "perfiles", "bastian.json")
FUENTE = r"C:\Users\Trabajo\Documents\.claude\Webclass Asignar\personal\perfiles\bastian.json"
FALTAN = ["7571921", "7571920"]   # 5BA y 5BB - Cuerpo humano y salud Cigarro

perfil = json.load(open(PERFIL, encoding="utf-8"))
print("antes: ", len(perfil["unidades"]), "unidades | ignoradas:", perfil.get("unidades_ignoradas"))

# Los datos de las dos unidades salen de la copia de trabajo, que sí las tiene.
incluir = []
if os.path.exists(FUENTE):
    otro = json.load(open(FUENTE, encoding="utf-8"))
    por_id = {str(u["id"]): u for u in otro.get("unidades", [])}
    for i in FALTAN:
        if i in por_id:
            u = por_id[i]
            incluir.append({"curso": u["curso"], "id": u["id"],
                            "nombre": u.get("nombre", ""),
                            "asignatura": u.get("asignatura", "Ciencias Naturales")})
faltantes = [i for i in FALTAN if i not in {str(u["id"]) for u in incluir}]
for i, (curso, nombre) in zip(faltantes, [("5BA", "5BA - Cuerpo humano y salud  Cigarro"),
                                          ("5BB", "5BB - Cuerpo humano y salud  Cigarro")]):
    incluir.append({"curso": curso, "id": int(i), "nombre": nombre,
                    "asignatura": "Ciencias Naturales"})

print("se incluyen:")
for u in incluir:
    print("   ", u["curso"], u["id"], "|", u["nombre"], "|", u["asignatura"])
assert len(incluir) == 2, incluir

copia = PERFIL + ".bak-" + datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
shutil.copy2(PERFIL, copia)
print("respaldo:", os.path.abspath(copia))

nuevo = U.aplicar_decision(perfil, incluir=incluir, ignorar_ids=[])
json.dump(nuevo, open(PERFIL, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

rel = json.load(open(PERFIL, encoding="utf-8"))
print("después:", len(rel["unidades"]), "unidades | ignoradas:", rel.get("unidades_ignoradas"))
for u in rel["unidades"]:
    if str(u["id"]) in FALTAN:
        print("   OK ->", u["curso"], u["id"], "|", u.get("nombre"), "|", u.get("asignatura"))
# El perfil no perdió nada más
assert set(rel.keys()) == set(perfil.keys()), (set(rel) ^ set(perfil))
print("claves del perfil intactas:", len(rel.keys()))
