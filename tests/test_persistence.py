"""Testes de persistência (JSON), repositório, carga inicial e CLI."""
import contextlib
import io
import json
import os
import tempfile
import unittest
from datetime import time

from sgb import cli
from sgb.models import Cliente, Intervalo, MeioPagamento, RegistroNaoEncontradoError, Servico
from sgb.persistence import Repositorio, RepositorioJSON, RepositorioMemoria, carregar_dados_iniciais
from sgb.services import AgendaService, CatalogoService, FilaService, PagamentoService
from tests.base import DADOS, BaseTeste, dt


class TesteRepositorioMemoria(unittest.TestCase):
    def setUp(self):
        self.repo = RepositorioMemoria()

    def test_repositorio_e_abstrato_e_implementacoes_sao_polimorficas(self):
        with self.assertRaises(TypeError):
            Repositorio()
        self.assertIsInstance(self.repo, Repositorio)
        with tempfile.TemporaryDirectory() as d:
            self.assertIsInstance(RepositorioJSON(os.path.join(d, "x.json")), Repositorio)

    def test_crud(self):
        s = Servico("S1", "Corte", 40, 30)
        self.repo.salvar("servicos", s)
        self.assertEqual(self.repo.obter("servicos", "S1"), s)
        s.preco = 45
        self.repo.salvar("servicos", s)  # atualização
        self.assertEqual(self.repo.obter("servicos", "S1").preco, 45)
        self.assertEqual(len(self.repo.listar("servicos")), 1)
        self.repo.remover("servicos", "S1")
        self.assertEqual(self.repo.listar("servicos"), [])

    def test_obter_e_remover_inexistente(self):
        with self.assertRaises(RegistroNaoEncontradoError):
            self.repo.obter("clientes", "X")
        with self.assertRaises(RegistroNaoEncontradoError):
            self.repo.remover("clientes", "X")

    def test_proximo_id_sequencial_por_prefixo(self):
        self.assertEqual([self.repo.proximo_id("A"), self.repo.proximo_id("A"), self.repo.proximo_id("C")],
                         ["A001", "A002", "C001"])


class TesteRepositorioJSON(BaseTeste):
    def setUp(self):
        super().setUp()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.caminho = os.path.join(self.tmp.name, "dados", "sgb.json")

    def _repo_json(self):
        repo = RepositorioJSON(self.caminho)
        carregar_dados_iniciais(repo, DADOS)
        return repo

    def test_carga_inicial_cria_arquivo_e_e_idempotente(self):
        repo = self._repo_json()
        self.assertTrue(os.path.exists(self.caminho))
        self.assertEqual((len(repo.listar("usuarios")), len(repo.listar("servicos"))), (4, 2))
        carregar_dados_iniciais(repo, DADOS)
        self.assertEqual(len(repo.listar("usuarios")), 4)

    def test_dados_permanecem_apos_reabrir(self):
        repo = self._repo_json()
        agenda = AgendaService(repo, self.rel)
        fila = FilaService(repo, agenda, self.rel)
        pag, catalogo = PagamentoService(repo, self.rel), CatalogoService(repo, self.rel)
        adm, ate, b1, b2 = (repo.obter("usuarios", i) for i in ("U001", "U002", "U003", "U004"))
        corte, barba = repo.obter("servicos", "S001"), repo.obter("servicos", "S002")
        cli1 = Cliente(repo.proximo_id("C"), "Ana", "99 3542-5500")
        cli2 = Cliente(repo.proximo_id("C"), "Beto")
        repo.salvar("clientes", cli1); repo.salvar("clientes", cli2)
        catalogo.adicionar_pausa(adm, b1, time(12), time(13))
        catalogo.adicionar_bloqueio(adm, b1, Intervalo(dt(15), dt(16)))
        at = agenda.reservar(ate, cli1, b1, corte, dt(9), 35)
        agenda.confirmar_chegada(ate, at.id); self.agora = dt(9); agenda.iniciar(b1, at.id)
        self.agora = dt(9, 40); agenda.concluir(b1, at.id)
        pag.aplicar_desconto(ate, at.id, "5")
        rec = pag.receber(ate, at.id, "10", MeioPagamento.PIX, chave="k1")
        pag.corrigir(adm, at.id, rec.id, "12", "Ajuste")
        e1 = fila.chegar(ate, cli2, barba, b2)
        e2 = fila.chegar(ate, cli1, corte)
        fila.reordenar(ate, e2.id, 1, "Consenso")

        novo = RepositorioJSON(self.caminho)
        at2 = novo.obter("atendimentos", at.id)
        self.assertEqual((at2.estado, at2.intervalo, at2.inicio_real, at2.fim_real),
                         (at.estado, at.intervalo, at.inicio_real, at.fim_real))
        self.assertEqual((at2.cliente.telefone, at2.barbeiro, at2.servico), ("9935425500", b1, corte))
        self.assertEqual((at2.desconto, at2.valor_devido, at2.saldo), (at.desconto, at.valor_devido, at.saldo))
        r2 = at2.recebimentos[0]
        self.assertEqual((r2.valor, r2.meio, r2.chave, r2.correcoes), (rec.valor, rec.meio, "k1", rec.correcoes))
        self.assertEqual([e.id for e in novo.fila], [e2.id, e1.id])
        self.assertEqual(novo.fila.decisoes[0].motivo, "Consenso")
        self.assertEqual(novo.fila.obter(e1.id).barbeiro_preferido, b2)
        self.assertEqual(len(novo.historico()), len(repo.historico()))
        b1n = novo.obter("usuarios", "U003")
        self.assertEqual(b1n.disponibilidade.pausas, ((time(12), time(13)),))
        self.assertEqual(b1n.disponibilidade.bloqueios, (Intervalo(dt(15), dt(16)),))
        self.assertTrue(b1n.executa("S001"))
        self.assertTrue(novo.obter("usuarios", "U001").verificar_senha("admin123"))
        self.assertEqual(novo.proximo_id("A"), "A002")  # contadores continuam

    def test_arquivo_nao_guarda_senha_em_texto_legivel(self):  # RNF02
        self._repo_json()
        with open(self.caminho, encoding="utf-8") as f:
            texto = f.read()
        for senha in ("admin123", "atende123", "barba123", "barba456"):
            self.assertNotIn(senha, texto)
        self.assertIsInstance(json.loads(texto)["usuarios"], list)

    def test_gravacao_atomica_nao_deixa_temporarios(self):
        self._repo_json()
        self.assertEqual([f for f in os.listdir(os.path.dirname(self.caminho)) if f.endswith(".tmp")], [])

    def test_estado_cancelado_e_motivo_persistem(self):
        repo = self._repo_json()
        agenda = AgendaService(repo, self.rel)
        c = Cliente(repo.proximo_id("C"), "Ana")
        repo.salvar("clientes", c)
        at = agenda.reservar(repo.obter("usuarios", "U002"), c, repo.obter("usuarios", "U003"),
                             repo.obter("servicos", "S001"), dt(9), 30)
        agenda.cancelar(repo.obter("usuarios", "U002"), at.id, "Desistiu")
        at2 = RepositorioJSON(self.caminho).obter("atendimentos", at.id)
        self.assertEqual((at2.estado.name, at2.motivo_cancelamento), ("CANCELADO", "Desistiu"))

    def test_remover_cliente_persistido(self):
        repo = self._repo_json()
        repo.salvar("clientes", Cliente("C9", "Zé")); repo.confirmar()
        repo.remover("clientes", "C9"); repo.confirmar()
        with self.assertRaises(RegistroNaoEncontradoError):
            RepositorioJSON(self.caminho).obter("clientes", "C9")


class TesteCLI(unittest.TestCase):
    def test_demo_executa_o_fluxo_central(self):
        saida = io.StringIO()
        with contextlib.redirect_stdout(saida):
            cli.main(["demo"])
        texto = saida.getvalue()
        self.assertIn("ConflitoDeAgendaError", texto)
        self.assertIn("ENCAIXE", texto)
        self.assertIn("Parcial", texto)
        self.assertIn("recebido=R$ 20.00", texto)


if __name__ == "__main__":
    unittest.main()
