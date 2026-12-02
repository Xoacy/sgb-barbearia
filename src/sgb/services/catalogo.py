"""Catálogo e disponibilidade (RF06, RF09, RN11)."""
from datetime import time

from ..models import Acao, Barbeiro, ConflitoDeAgendaError, Disponibilidade, Intervalo, Servico
from .base import ServicoBase


class CatalogoService(ServicoBase):
    def cadastrar_servico(self, usuario, nome, preco, duracao_min, duracao_max=None) -> Servico:
        self._exigir(usuario, Acao.GERIR_CATALOGO)
        s = Servico(self.repo.proximo_id("S"), nome, preco, duracao_min, duracao_max)
        self.repo.salvar("servicos", s)
        self._auditar(usuario, "servico", s.id, "criação", novo=str(s))
        self.repo.confirmar()
        return s

    def alterar_servico(self, usuario, servico_id, preco=None, duracao_min=None, duracao_max=None) -> Servico:
        """Atendimentos já reservados mantêm preço e duração (cópia no Atendimento)."""
        self._exigir(usuario, Acao.GERIR_CATALOGO)
        s = self.repo.obter("servicos", servico_id)
        anterior = str(s)
        if preco is not None:
            s.preco = preco
        if duracao_min is not None or duracao_max is not None:
            s.definir_duracao(s.duracao_min if duracao_min is None else duracao_min,
                              s.duracao_max if duracao_max is None else duracao_max)
        self._auditar(usuario, "servico", s.id, "alteração", anterior, str(s))
        self.repo.confirmar()
        return s

    def inativar_servico(self, usuario, servico_id) -> Servico:
        self._exigir(usuario, Acao.GERIR_CATALOGO)
        s = self.repo.obter("servicos", servico_id)
        s.inativar()
        self._auditar(usuario, "servico", s.id, "inativação")
        self.repo.confirmar()
        return s

    def cadastrar_barbeiro(self, usuario, nome, login, senha, servicos=()) -> Barbeiro:
        self._exigir(usuario, Acao.GERIR_ACESSOS)
        b = Barbeiro(self.repo.proximo_id("U"), nome, login, Disponibilidade(), servicos)
        b.definir_senha(senha)
        self.repo.salvar("usuarios", b)
        self._auditar(usuario, "usuario", b.id, "criação", novo="Barbeiro")
        self.repo.confirmar()
        return b

    def definir_expediente(self, usuario, barbeiro: Barbeiro, dias, abertura: time, fechamento: time):
        self._exigir(usuario, Acao.GERIR_DISPONIBILIDADE)
        barbeiro.disponibilidade.definir_expediente(dias, abertura, fechamento)
        self._auditar(usuario, "profissional", barbeiro.id, "expediente", novo=f"{abertura}–{fechamento}")
        self.repo.confirmar()

    def adicionar_pausa(self, usuario, barbeiro: Barbeiro, inicio: time, fim: time):
        self._exigir(usuario, Acao.GERIR_DISPONIBILIDADE)
        barbeiro.disponibilidade.adicionar_pausa(inicio, fim)
        self._auditar(usuario, "profissional", barbeiro.id, "pausa", novo=f"{inicio}–{fim}")
        self.repo.confirmar()

    def impactos_do_bloqueio(self, barbeiro: Barbeiro, intervalo: Intervalo) -> list:
        return [a for a in self.repo.listar("atendimentos")
                if a.barbeiro == barbeiro and a.ativo and a.intervalo.sobrepoe(intervalo)]

    def adicionar_bloqueio(self, usuario, barbeiro: Barbeiro, intervalo: Intervalo):
        """HU09: bloqueio que afeta reservas existentes exige resolução prévia."""
        self._exigir(usuario, Acao.GERIR_DISPONIBILIDADE)
        impactos = self.impactos_do_bloqueio(barbeiro, intervalo)
        if impactos:
            raise ConflitoDeAgendaError("O bloqueio afeta reservas: " + "; ".join(str(a) for a in impactos))
        barbeiro.disponibilidade.adicionar_bloqueio(intervalo)
        self._auditar(usuario, "profissional", barbeiro.id, "bloqueio", novo=str(intervalo))
        self.repo.confirmar()
