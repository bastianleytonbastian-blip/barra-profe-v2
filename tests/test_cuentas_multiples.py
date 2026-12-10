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


FIRMA_VACIA = ('<input type="hidden" name="idusuario" value="" disabled><input type="hidden" name="vence" value="" '
               'disabled><input type="hidden" name="firma" value="" disabled data-lw-token="tok123abc">')
PORTADA = f"""<form method="POST" name="webicp" action="https://webicp2.webescuela.cl/loginFromWebclass">{FIRMA_VACIA}
<script src="/sistema/webclass/js/loginWebclass.js?v=1"></script>   <input name="username" value="20111222" hidden>
</form>
<form method="POST" name="informeHogarform" style="display: none;"
      action="https://webicp2.webescuela.cl/loginFromWebclass">{FIRMA_VACIA}  <input name="anio" value="2026" hidden>
  <input name="username" value="20111222" hidden>
  <input name="module" value="/homeReport/2026" hidden>
</form>
<form method="POST" name="classbook" action="https://webicp2.webescuela.cl/loginFromWebclass" style='display:none;'>{FIRMA_VACIA}
    <input name="username" value="20111222" hidden>
    <input name="module" value="/classbook" hidden>
</form>"""


class SesionDelLibro:
    """Portada con los formularios del libro, firmaLoginWebclass y loginFromWebclass."""

    def __init__(self, portada=PORTADA, firma=None, estado_firma=200):
        self.portada, self.firma, self.estado_firma = portada, firma, estado_firma
        self.posts = []

    def get(self, url, **_k):
        return mock.Mock(text=self.portada if "portada_profesor.php" in url else "", status_code=200)

    def post(self, url, data=None, headers=None, **_k):
        self.posts.append((url, dict(data or {}), dict(headers or {})))
        if "firmaLoginWebclass" in url:
            return mock.Mock(status_code=self.estado_firma, json=lambda: self.firma)
        return mock.Mock(status_code=200, text="")

    def enviado_al_libro(self):
        return [d for u, d, _h in self.posts if u.endswith("/loginFromWebclass")]


class EntradaAlLibro(unittest.TestCase):
    """Webclass agregó idusuario/vence/firma (vacíos) y loginWebclass.js, que pide la firma antes de enviar."""

    def test_lee_el_formulario_del_libro_con_los_campos_nuevos(self):
        f = w.formulario_del_libro(PORTADA)
        self.assertEqual(f["campos"], {"username": "20111222", "module": "/classbook"},
                         "el del libro, no el del informe al hogar; sin los campos de firma desactivados")
        self.assertEqual(f["token"], "tok123abc")

    def test_otro_modulo_solo_aporta_el_usuario(self):
        sin_libro = PORTADA.split('<form method="POST" name="classbook"')[0].replace("20111222", "20111222b")
        self.assertEqual(w.formulario_del_libro(sin_libro)["campos"], {"username": "20111222b"})
        self.assertIsNone(w.formulario_del_libro("<form action='/otra'><input name='username' value='1'></form>"))

    def test_usuario_del_libro_vuelve_a_leer_el_formulario(self):
        s = SesionDelLibro(PORTADA.replace("20111222", "20111222b"))
        self.assertEqual(w.usuario_del_libro(s, "20111222-3"), "20111222b")

    def test_con_firma_entra_con_la_cuenta_que_dice_webclass(self):
        s = SesionDelLibro(firma={"idusuario": 3500001, "vence": 1765400000, "firma": "abc", "username": "20111222p"})
        _resp, como = w.entrar_al_libro(s, "20111222-3")
        url, pedido, cabeceras = s.posts[0]
        self.assertTrue(url.endswith("/utils/firmaLoginWebclass.php"))
        self.assertEqual(pedido, {"module": "/classbook", "token": "tok123abc"})
        self.assertIn("Referer", cabeceras, "sin Origin/Referer el servidor responde 403")
        self.assertEqual(s.enviado_al_libro(), [{"username": "20111222p", "module": "/classbook",
                                                 "idusuario": 3500001, "vence": 1765400000, "firma": "abc"}])
        self.assertEqual(como, {"formulario": True, "token": True, "firmado": True, "usuario_es_rut": False})

    def test_sin_firma_manda_el_formulario_tal_cual(self):
        for firma, estado in (({"firma": None}, 200), (None, 403), ({"firma": "x"}, 200)):  # el último: incompleta
            s = SesionDelLibro(PORTADA.replace('value="20111222"', 'value="20111222b"'), firma, estado)
            _resp, como = w.entrar_al_libro(s, "20111222-3")
            self.assertEqual(s.enviado_al_libro(), [{"username": "20111222b", "module": "/classbook"}])
            self.assertFalse(como["firmado"])

    def test_sin_formulario_entra_con_el_rut_como_antes(self):
        s = SesionDelLibro("<html>otra portada</html>")
        _resp, como = w.entrar_al_libro(s, "20111222-3")
        self.assertEqual([u for u, _d, _h in s.posts], ["https://webicp2.webescuela.cl/loginFromWebclass"],
                         "sin token no se pide firma")
        self.assertEqual(s.enviado_al_libro(), [{"username": "20111222", "module": "/classbook"}])
        self.assertFalse(como["formulario"])

    def test_el_diagnostico_cuenta_como_se_entro(self):
        tmp = tempfile.mkdtemp()
        portada = '<script>location.href="https://x/sistema/webclass/home/portada_profesor.php"</script>'
        resp = mock.Mock(status_code=200, url="https://webicp2.webescuela.cl/portada-profesor")
        como = {"formulario": True, "token": True, "firmado": False, "usuario_es_rut": True}
        with mock.patch.object(w, "carpeta_datos", lambda: tmp):
            texto = w.por_que_no_entro(resp, portada, None, como)
        self.assertIn("no firmó", texto)
        with open(os.path.join(tmp, "diagnostico_libro.html"), encoding="utf-8") as f:
            self.assertIn("Webclass firmó la entrada: no", f.read())


if __name__ == "__main__":
    unittest.main()
