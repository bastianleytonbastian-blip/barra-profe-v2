"""Firmar el libro con la Firma Digital Simple: qué se firma, qué se manda y cómo se piden los códigos.

Nada de esto toca WebClass ni el Mineduc: el envío y el código se simulan.
"""

import datetime
import io
import json
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "herramienta"))

import webclass_firmar as F  # noqa: E402

COMPLETO = {"id": 501, "id_bloque_detalle": 9001, "dia_semana": 2, "inicio": "08:00", "termino": "08:45",
            "nombreAsignatura": "Lenguaje", "val_oa": 1, "val_leccionario": 1, "val_asistencia": 1, "val_firma": 0}


class QueSeFirma(unittest.TestCase):
    def test_solo_lo_registrado_y_sin_firma(self):
        self.assertEqual(F.clasificar(COMPLETO), ("firmar", ""))
        self.assertEqual(F.clasificar(dict(COMPLETO, val_firma=1))[0], "firmado")
        estado, motivo = F.clasificar(dict(COMPLETO, val_oa=0, val_asistencia=None))
        self.assertEqual(estado, "pendiente")
        self.assertIn("OA, asistencia", motivo)
        self.assertEqual(F.clasificar(dict(COMPLETO, es_electivo=True))[0], "pendiente", "los talleres, en WebClass")
        self.assertEqual(F.clasificar(dict(COMPLETO, dia_semana=None))[0], "pendiente")

    def test_un_tipo_de_clase_guardado_que_no_es_realizada_no_se_firma_aqui(self):
        self.assertEqual(F.por_tipo_guardado(None), ("firmar", ""))
        self.assertEqual(F.por_tipo_guardado({"bloqueHorario_tipo_clase_id": 1})[0], "firmar")
        self.assertEqual(F.por_tipo_guardado({"bloqueHorario_tipo_clase_id": "2"})[0], "pendiente")


class LoQueSeManda(unittest.TestCase):
    def test_los_mismos_campos_que_el_libro(self):
        campos = F.campos_de_firma(COMPLETO, 4321, datetime.date(2026, 12, 1), 3500001, "123456")
        self.assertEqual(campos["signerID"], "3500001")
        self.assertEqual(campos["sessionUsuario"], "3500001")
        self.assertEqual((campos["blockID"], campos["detail"]), ("501", "9001"))
        self.assertEqual((campos["attendanceDate"], campos["classID"], campos["diaSemana"]), ("2026-12-01", "4321", "2"))
        self.assertEqual((campos["signatureCode"], campos["isElectivo"], campos["tipoClaseId"]), ("123456", "0", "1"))
        self.assertEqual(campos["tipoClaseComentario"], F.COMENTARIO_TIPO_CLASE)
        self.assertTrue(all(isinstance(v, str) for v in campos.values()))

    def test_respeta_el_comentario_guardado(self):
        tipo = {"bloqueHorario_tipo_clase_id": 1, "detalle": "Clase con salida pedagógica", "numero_resolucion": ""}
        campos = F.campos_de_firma(COMPLETO, 1, datetime.date(2026, 12, 1), 1, "123456", tipo)
        self.assertEqual(campos["tipoClaseComentario"], "Clase con salida pedagógica")

    def test_lee_la_respuesta_como_los_avisos_del_libro(self):
        self.assertEqual(F.resultado_de(200, {"message": "Firmado"}), "ok")
        self.assertEqual(F.resultado_de(422, {"OTPVERIFY": False}), "codigo")
        self.assertEqual(F.resultado_de(200, {"OTPVERIFY": False}), "codigo")
        self.assertEqual(F.resultado_de(500, {"OTPVERIFY": True}), "guardado")
        self.assertEqual(F.resultado_de(422, {"OTPVERIFY": "RUT_NO_EXISTE"}), "rut_no_existe")
        self.assertEqual(F.resultado_de(422, {"OTPVERIFY": "E"}), "rut_invalido")
        self.assertEqual(F.resultado_de(419, None), "sesion")
        self.assertEqual(F.resultado_de(500, None), "servicio")
        self.assertEqual(F.resultado_de(500, {"OTPVERIFY": ["raro"]}), "servicio")


class Codigos(unittest.TestCase):
    """enviar() responde según un guion; pedir() entrega códigos de una lista y anota cada mensaje."""

    def correr(self, claves, guion, codigos):
        guion, codigos = list(guion), list(codigos)
        self.enviados, self.mensajes = [], []

        def enviar(clave, codigo):
            self.enviados.append((clave, codigo))
            return guion.pop(0)

        def pedir(mensaje, quedan):
            self.mensajes.append((mensaje, quedan))
            return codigos.pop(0) if codigos else ""
        return F.firmar_en_orden(claves, enviar, pedir)

    def test_un_codigo_firma_varios_si_el_mineduc_lo_acepta(self):
        r = self.correr(["a", "b", "c"], ["ok", "ok", "ok"], ["111111"])
        self.assertEqual({k: v[0] for k, v in r.items()}, {"a": "hecho", "b": "hecho", "c": "hecho"})
        self.assertEqual(len(self.mensajes), 1)

    def test_cuando_vence_pide_el_siguiente_y_reintenta_el_mismo_bloque(self):
        r = self.correr(["a", "b"], ["ok", "codigo", "ok"], ["111111", "222222"])
        self.assertEqual(self.enviados, [("a", "111111"), ("b", "111111"), ("b", "222222")])
        self.assertEqual(r["b"], ("hecho", ""))
        self.assertIn("firmé 1", self.mensajes[1][0])
        self.assertEqual(self.mensajes[1][1], 1, "queda uno")

    def test_tres_codigos_nuevos_rechazados_detienen_todo(self):
        r = self.correr(["a", "b"], ["codigo"] * 3, ["111111", "222222", "333333", "444444"])
        self.assertEqual(len(self.enviados), 3, "no prueba un cuarto código")
        self.assertEqual(r["a"][0], "pendiente")
        self.assertEqual(r["b"][0], "pendiente")
        self.assertIn("rechazó 3", r["b"][1])

    def test_un_rechazo_y_luego_bien_reinicia_la_cuenta(self):
        r = self.correr(["a", "b", "c"], ["codigo", "ok", "codigo", "codigo", "ok", "ok"],
                        ["111111", "222222", "333333", "444444"])
        self.assertEqual([v[0] for v in r.values()], ["hecho", "hecho", "hecho"])

    def test_si_el_mineduc_no_responde_no_sigue(self):
        r = self.correr(["a", "b"], ["servicio"], ["111111"])
        self.assertEqual(r["a"][0], "error")
        self.assertEqual(r["b"], ("pendiente", F.DETENCIONES["servicio"]))
        self.assertEqual(len(self.enviados), 1)

    def test_no_seguir_deja_lo_demas_pendiente(self):
        r = self.correr(["a", "b"], ["ok", "codigo"], ["111111"])          # el segundo código no se escribe
        self.assertEqual(r["a"][0], "hecho")
        self.assertEqual(r["b"][0], "pendiente")

    def test_aceptado_pero_no_guardado_sigue_con_el_mismo_codigo(self):
        r = self.correr(["a", "b"], ["guardado", "ok"], ["111111"])
        self.assertEqual((r["a"][0], r["b"][0]), ("error", "hecho"))
        self.assertEqual(len(self.mensajes), 1)


class PedirALaBarra(unittest.TestCase):
    def pedir(self, respuesta):
        salida = io.StringIO()
        with mock.patch.object(sys, "stdin", io.StringIO(respuesta)), mock.patch.object(sys, "stdout", salida):
            codigo = F.pedir_codigo_a_la_barra("Escribe el código", 4)
        return codigo, salida.getvalue()

    def test_pide_con_una_linea_y_lee_seis_digitos(self):
        codigo, salida = self.pedir("123 456\n")
        self.assertEqual(codigo, "123456")
        linea = salida.strip()
        self.assertTrue(linea.startswith("##CODIGO "))
        self.assertEqual(json.loads(linea[len("##CODIGO "):]), {"mensaje": "Escribe el código", "quedan": 4})

    def test_lo_demas_es_no_seguir_y_el_codigo_no_se_imprime(self):
        for respuesta in ("", "\n", "12345\n", "abcdef\n", "1234567\n"):
            codigo, salida = self.pedir(respuesta)
            self.assertEqual(codigo, "", respuesta)
        codigo, salida = self.pedir("654321\n")
        self.assertNotIn("654321", salida)


if __name__ == "__main__":
    unittest.main()
