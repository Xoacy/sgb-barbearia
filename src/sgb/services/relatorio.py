"""Resumo gerencial (RF07, RN12)."""
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from ..models import Acao, EstadoAtendimento as E
from .base import ServicoBase


@dataclass
class ResumoGerencial:
    concluidos: int = 0
    cancelados: int = 0
    pendencias: int = 0
    por_servico: Counter = field(default_factory=Counter)
    recebido_por_meio: dict = field(default_factory=lambda: defaultdict(lambda: Decimal("0.00")))
    saldo_pendente: Decimal = Decimal("0.00")

    @property
    def total_recebido(self) -> Decimal:
        return sum(self.recebido_por_meio.values(), Decimal("0.00"))


class ResumoService(ServicoBase):
    def resumo(self, usuario, inicio: date, fim: date) -> ResumoGerencial:
        self._exigir(usuario, Acao.VER_RESUMO)
        r = ResumoGerencial()
        for at in self.repo.listar("atendimentos"):
            # RN12: serviços pela data da conclusão; cancelamentos à parte; reservas não são receita
            if at.estado is E.CONCLUIDO and inicio <= at.fim_real.date() <= fim:
                r.concluidos += 1
                r.por_servico[at.servico.nome] += 1
                if at.saldo > 0:
                    r.pendencias += 1
                    r.saldo_pendente += at.saldo
            elif at.estado is E.CANCELADO and inicio <= at.intervalo.inicio.date() <= fim:
                r.cancelados += 1
            for rec in at.recebimentos:  # recebimentos pela data do lançamento
                if inicio <= rec.data.date() <= fim:
                    r.recebido_por_meio[rec.meio] += rec.valor
        return r
