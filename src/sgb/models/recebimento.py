"""Recebimento: lançamento financeiro com histórico de correções (RF05, RN10)."""
from datetime import datetime
from decimal import Decimal

from .enums import MeioPagamento
from .excecoes import PagamentoInvalidoError
from .servico import para_decimal


class Recebimento:
    def __init__(self, id: str, valor, meio: MeioPagamento, data: datetime,
                 responsavel_id: str, chave: str | None = None, correcoes=None):
        self.id = id
        self.meio = meio
        self.data = data
        self.responsavel_id = responsavel_id
        self.chave = chave  # chave de idempotência: reenvio não duplica (RNF05)
        self._valor = self._validar(valor)
        self._correcoes: list[dict] = list(correcoes or [])

    @staticmethod
    def _validar(valor) -> Decimal:
        v = para_decimal(valor)
        if v <= 0:
            raise PagamentoInvalidoError("O lançamento deve ser positivo.")
        return v

    @property
    def valor(self) -> Decimal:
        return self._valor

    @property
    def correcoes(self) -> tuple:
        return tuple(self._correcoes)

    def corrigir(self, novo_valor, motivo: str, responsavel_id: str, quando: datetime) -> None:
        """RN10: preserva valor anterior, autor e data; substitui o valor vigente."""
        if not motivo or not motivo.strip():
            raise PagamentoInvalidoError("Informe o motivo da correção.")
        novo = self._validar(novo_valor)
        self._correcoes.append({"anterior": str(self._valor), "novo": str(novo), "motivo": motivo.strip(),
                                "responsavel_id": responsavel_id, "quando": quando.isoformat()})
        self._valor = novo

    def __str__(self) -> str:
        return f"R$ {self._valor} em {self.meio.value}"

    def __repr__(self) -> str:
        return f"Recebimento(id={self.id!r}, valor={self._valor}, meio={self.meio.name})"
