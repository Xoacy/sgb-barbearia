import os
import unittest

from sgb.models import ConflitoDeAgendaError, PermissaoNegadaError
from sgb.web import Demo

DADOS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "dados_iniciais.json")


class TesteWebDemo(unittest.TestCase):
    def setUp(self):
        self.d = Demo(DADOS)
        self.reserva = {"login": "atendente", "cliente": "Ana", "barbeiro_id": "U003", "servico_id": "S001", "hora": "08:30"}

    def test_reserva_e_conflito(self):
        self.assertIn("A001", self.d.agir("reservar", self.reserva))
        with self.assertRaises(ConflitoDeAgendaError):
            self.d.agir("reservar", dict(self.reserva, cliente="Bia"))
        self.assertEqual(len(self.d.estado()["atendimentos"]), 1)

    def test_resumo_exige_proprietario(self):
        with self.assertRaises(PermissaoNegadaError):
            self.d.agir("resumo", {"login": "atendente"})
        self.assertIn("Resumo", self.d.agir("resumo", {"login": "francisco"}))

    def test_fila_encaixe_e_reinicio(self):
        self.d.agir("chegar", {"login": "atendente", "cliente": "Caio", "servico_id": "S002"})
        self.assertEqual(self.d.estado()["fila"][0]["tipo"], "ENCAIXE")
        self.d.agir("encaixar", {"login": "atendente", "id": "F001"})
        self.assertEqual(self.d.estado()["fila"], [])
        self.d.agir("reiniciar", {})
        self.assertEqual(self.d.estado()["atendimentos"], [])


if __name__ == "__main__":
    unittest.main()
