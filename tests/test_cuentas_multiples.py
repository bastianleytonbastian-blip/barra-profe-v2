"""RUT con más de una cuenta en WebClass (profesora y antigua alumna): al entrar, WebClass pide elegir (accion=3).

Nada de esto toca WebClass: una sesión falsa responde como el login.
"""

import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "herramienta"))

import webclass_tareas as w  # noqa: E402

CLAVE = "Cl@ve 123&x"

SELECTOR_JS = """<div class="cuentas"><p>Su RUT tiene más de un usuario. Seleccione con cuál ingresar:</p>
<div class="cuenta" onclick="inicioExterno(1, '20111222a', 'Cl@ve 123&amp;x', -1, 'https://x/')">
  <button onclick="inicioExterno(1, '20111222a', 'Cl@ve 123&amp;x', -1, 'https://x/')">Alumno · 2014 · 4° Medio A</button></div>
<div class="cuenta"><button onclick="inicioExterno(1, '20111222', 'Cl@ve 123&amp;x', -1, 'https://x/')">Profesor · Colegio Ejemplo</button></div>
</div>"""

SELECTOR_ENLACES = """<ul><li><a href="redireccionamientoSeleccionUsuario.php?id=3011111">Usuario alumno (2015)</a></li>
<li><a href="redireccionamientoSeleccionUsuario.php?id=3500001">Usuario profesor</a></li></ul>"""

SELECTOR_FORMULARIOS = """<form action="seleccion.php" method="post"><input type="hidden" name="iduser" value="3011111">
<button>Entrar</button></form><form action="seleccion.php" method="post"><input type="hidden" name="iduser"
value="3500001"><button>Entrar</button></form>"""


class SesionFalsa:
    def __init__(self, respuestas):
        self.respuestas = list(respuestas)          # lo que contesta cada POST al login, en orden
        self.posts, self.gets = [], []

    def get(self, url, **k):
        self.gets.append((url, k.get("params")))
        return mock.Mock(text="", status_code=200)

    def post(self, url, data=None, **_k):
        self.posts.append((url, dict(data or {})))
        respuesta = self.respuestas.pop(0) if self.respuestas else None
        return mock.Mock(json=lambda: respuesta, status_code=200, text=str(respuesta))


class Selector(unittest.TestCase):
    def test_lee_botones_enlaces_y_formularios(self):
        js = w.opciones_de_cuenta(SELECTOR_JS)
        self.assertEqual([(o["funcion"], o["args"][1]) for o in js],
                         [("inicioExterno", "20111222a"), ("inicioExterno", "20111222")])
        self.assertEqual(js[0]["args"][2], CLAVE, "los argumentos llegan sin comillas ni entidades")
        self.assertIn("Alumno", js[0]["texto"])
        self.assertEqual([o["url"] for o in w.opciones_de_cuenta(SELECTOR_ENLACES)],
                         ["redireccionamientoSeleccionUsuario.php?id=3011111",
                          "redireccionamientoSeleccionUsuario.php?id=3500001"])
        self.assertEqual([o["campos"] for o in w.opciones_de_cuenta(SELECTOR_FORMULARIOS)],
                         [{"iduser": "3011111"}, {"iduser": "3500001"}])

    def test_elige_por_el_id_del_perfil_y_si_no_por_profesor(self):
        self.assertIn("3500001", w.elegir_cuenta(w.opciones_de_cuenta(SELECTOR_ENLACES), "3500001")["url"])
        self.assertEqual(w.elegir_cuenta(w.opciones_de_cuenta(SELECTOR_FORMULARIOS), "3500001")["campos"],
                         {"iduser": "3500001"})
        self.assertIn("Profesor", w.elegir_cuenta(w.opciones_de_cuenta(SELECTOR_JS), "")["texto"])
        self.assertIn("profesor", w.elegir_cuenta(w.opciones_de_cuenta(SELECTOR_ENLACES), "")["texto"])

    def test_ante_la_duda_no_elige(self):
        self.assertIsNone(w.elegir_cuenta(w.opciones_de_cuenta(SELECTOR_FORMULARIOS), ""), "dos «Entrar» iguales")
        sin_etiqueta = SELECTOR_ENLACES.replace("Usuario alumno", "Usuario 1").replace("Usuario profesor", "Usuario 2")
        self.assertIsNone(w.elegir_cuenta(w.opciones_de_cuenta(sin_etiqueta), "3500001999"),
                          "ni el id del perfil ni la palabra «profesor»")
        self.assertIn("profesor", w.elegir_cuenta(w.opciones_de_cuenta(SELECTOR_ENLACES), "3500001999")["texto"],
                      "sin el id, la que dice «profesor» (verificar_sesion confirma después)")
        self.assertIsNone(w.elegir_cuenta([], "3500001"))

    def test_id_del_perfil_segun_el_rut(self):
        with mock.patch.dict(w.PERFILES, {"jaz": {"rut": "20111222-3", "iduser": "3500001"}}, clear=True):
            self.assertEqual(w.cuenta_esperada("20111222-3"), "3500001")
            self.assertEqual(w.cuenta_esperada("1-9"), "")


class Login(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        parche = mock.patch.object(w, "carpeta_datos", lambda: self.tmp)
        parche.start()
        self.addCleanup(parche.stop)
        perfiles = mock.patch.dict(w.PERFILES, {"jaz": {"rut": "20111222-3", "iduser": "3500001"}}, clear=True)
        perfiles.start()
        self.addCleanup(perfiles.stop)

    def test_cuenta_normal_igual_que_antes(self):
        s = SesionFalsa([[1, "/sistema/webclass/home/"]])
        w.login(s, "1-9", "x")
        self.assertEqual(len(s.posts), 1)
        self.assertTrue(s.gets[-1][0].endswith("/sistema/webclass/home/"))

    def test_con_selector_de_botones_entra_como_profesora(self):
        s = SesionFalsa([[3, SELECTOR_JS], [1, "/sistema/webclass/home/"]])
        w.login(s, "20111222-3", CLAVE)
        segundo = s.posts[1][1]
        self.assertEqual((segundo["nombre"], segundo["pass"], segundo["accion"]), ("20111222", CLAVE, "1"))
        self.assertTrue(s.gets[-1][0].endswith("/sistema/webclass/home/"))

    def test_con_selector_de_enlaces_sigue_el_de_su_perfil(self):
        s = SesionFalsa([[3, SELECTOR_ENLACES]])
        w.login(s, "20111222-3", CLAVE)
        self.assertTrue(s.gets[-1][0].endswith("redireccionamientoSeleccionUsuario.php?id=3500001"))

    def test_si_no_sabe_cual_no_entra_y_guarda_el_selector_sin_la_clave(self):
        s = SesionFalsa([[3, SELECTOR_FORMULARIOS.replace("3500001", "3999999") + f"<!-- {CLAVE} -->"]])
        with self.assertRaises(RuntimeError) as error:
            w.login(s, "20111222-3", CLAVE)
        self.assertIn("más de una cuenta", str(error.exception))
        self.assertEqual(len(s.posts), 1, "no intentó ninguna cuenta")
        with open(os.path.join(self.tmp, w.DIAGNOSTICO_LOGIN), encoding="utf-8") as f:
            guardado = f.read()
        self.assertNotIn(CLAVE, guardado)
        self.assertIn("3011111", guardado)

    def test_una_funcion_desconocida_tampoco_se_adivina(self):
        s = SesionFalsa([[3, '<button onclick="otraCosa(3500001)">Profesor</button>']])
        with self.assertRaises(RuntimeError):
            w.login(s, "20111222-3", CLAVE)


if __name__ == "__main__":
    unittest.main()
