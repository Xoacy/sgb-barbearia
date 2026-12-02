"""Cenário comum: terça-feira 01/12/2026, 07:30, com serviços, usuários e relógio controlável."""
import os
import unittest
from datetime import datetime

from sgb.models import Cliente
from sgb.persistence import RepositorioMemoria, carregar_dados_iniciais
from sgb.services import (AcessoService, AgendaService, CatalogoService, FilaService,
                          PagamentoService, ResumoService)

DADOS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "dados_iniciais.json")


def dt(h, m=0, dia=1, mes=12):
    return datetime(2026, mes, dia, h, m)


class BaseTeste(unittest.TestCase):
    def setUp(self):
        self.agora = dt(7, 30)
        self.rel = lambda: self.agora
        self.repo = RepositorioMemoria()
        carregar_dados_iniciais(self.repo, DADOS)
        self.agenda = AgendaService(self.repo, self.rel)
        self.fila = FilaService(self.repo, self.agenda, self.rel)
        self.pag = PagamentoService(self.repo, self.rel)
        self.resumo = ResumoService(self.repo, self.rel)
        self.catalogo = CatalogoService(self.repo, self.rel)
        self.acesso = AcessoService(self.repo, self.rel)
        self.admin = self.repo.obter("usuarios", "U001")
        self.atendente = self.repo.obter("usuarios", "U002")
        self.b1 = self.repo.obter("usuarios", "U003")
        self.b2 = self.repo.obter("usuarios", "U004")
        self.corte = self.repo.obter("servicos", "S001")
        self.barba = self.repo.obter("servicos", "S002")
        self.cli = self.novo_cliente("Cliente A")
        self.cli2 = self.novo_cliente("Cliente B")

    def novo_cliente(self, nome):
        c = Cliente(self.repo.proximo_id("C"), nome)
        self.repo.salvar("clientes", c)
        return c

    def reservar(self, h, m=0, dur=30, barbeiro=None, servico=None, cliente=None, usuario=None):
        return self.agenda.reservar(usuario or self.atendente, cliente or self.cli, barbeiro or self.b1,
                                    servico or self.corte, dt(h, m), dur)

    def concluido(self, h=9, m=0, dur=30):
        """Atendimento concluído do Barbeiro 1 (valor R$ 40,00)."""
        at = self.reservar(h, m, dur)
        self.agora = dt(h, m)
        self.agenda.confirmar_chegada(self.atendente, at.id)
        self.agenda.iniciar(self.b1, at.id)
        self.agora = dt(h, m + dur if m + dur < 60 else 59)
        self.agenda.concluir(self.b1, at.id)
        return at
