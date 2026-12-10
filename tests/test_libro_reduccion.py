"""Reducción de jornada en el libro: OAT como OA personalizado, textos de UTP y unidad del día."""
import datetime
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "herramienta"))

import webclass_libro as libro  # noqa: E402


class ReduccionDeJornada(unittest.TestCase):
    def test_oa_personalizado_como_la_pagina_del_libro(self):
        oa = libro.oa_personalizado("OAT", "Valorar el tiempo libre")
        self.assertEqual(oa["personalizado"], 1)
        self.assertEqual(oa["sectorNombre"], "OA Personalizado")
        self.assertEqual((oa["objetivoId"], oa["objetivoNomenclatura"], oa["objetivoNombre"]),
                         ("OAT", "OAT", "Valorar el tiempo libre"))

    def test_textos_de_utp_por_defecto_y_cambiables_en_el_perfil(self):
        base = libro.textos_reduccion({})
        self.assertEqual(base["clase"], "Reducción de jornada")
        self.assertIn("tiempo libre y de recreación", base["oat"])
        self.assertEqual(base["leccionario"], "Cambio de actividad por el periodo final del semestre.")
        propio = libro.textos_reduccion({"reduccion_jornada": {"leccionario": "Otro texto"}})
        self.assertEqual(propio["leccionario"], "Otro texto")
        self.assertEqual(propio["oat"], base["oat"])

    def test_unidad_con_la_clase_mas_cercana_al_dia(self):
        unidades = [{"id": 1}, {"id": 2}]
        cache = {1: [{"fechaini": "02/09/2026"}], 2: [{"fechaini": "25/11/2026"}, {"fechaini": ""}]}
        self.assertEqual(libro.unidad_para_fecha(unidades, datetime.date(2026, 12, 1), cache)["id"], 2)
        self.assertEqual(libro.unidad_para_fecha(unidades, datetime.date(2026, 12, 1), {})["id"], 1)


class DiasEscritos(unittest.TestCase):
    HOY = datetime.date(2026, 12, 2)

    def test_rango_solo_dias_habiles(self):
        import barra_utiles as bu
        dias = bu.dias_escritos("02/11 al 17/11", self.HOY)
        self.assertEqual((dias[0], dias[-1], len(dias)), (datetime.date(2026, 11, 2), datetime.date(2026, 11, 17), 12))

    def test_varios_dias_y_rango_con_guion(self):
        import barra_utiles as bu
        self.assertEqual(bu.dias_escritos("3-11-26 - 4/11, 01/12", self.HOY),
                         [datetime.date(2026, 11, 3), datetime.date(2026, 11, 4), datetime.date(2026, 12, 1)])

    def test_rango_al_reves_o_futuro_no_sirve(self):
        import barra_utiles as bu
        with self.assertRaises(ValueError):
            bu.dias_escritos("17/11 al 02/11", self.HOY)
        with self.assertRaises(ValueError):
            bu.dias_escritos("10/12", self.HOY)


if __name__ == "__main__":
    unittest.main()
