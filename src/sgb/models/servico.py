"""Serviço do catálogo (RF06): preço e duração com validação."""
from decimal import Decimal, InvalidOperation

from .excecoes import ValidacaoError


def para_decimal(valor) -> Decimal:
    try:
        return Decimal(str(valor)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        raise ValidacaoError(f"Valor monetário inválido: {valor!r}")


class Servico:
    def __init__(self, id: str, nome: str, preco, duracao_min: int,
                 duracao_max: int | None = None, ativo: bool = True):
        self.id = id
        self.nome = nome
        self.preco = preco
        self._duracao_min = self._duracao_max = None
        self.definir_duracao(duracao_min, duracao_max if duracao_max is not None else duracao_min)
        self.ativo = ativo

    @property
    def nome(self) -> str:
        return self._nome

    @nome.setter
    def nome(self, valor: str) -> None:
        if not valor or not valor.strip():
            raise ValidacaoError("O nome do serviço é obrigatório.")
        self._nome = valor.strip()

    @property
    def preco(self) -> Decimal:
        return self._preco

    @preco.setter
    def preco(self, valor) -> None:
        preco = para_decimal(valor)
        if preco < 0:
            raise ValidacaoError("O preço não pode ser negativo.")
        self._preco = preco

    @property
    def duracao_min(self) -> int:
        return self._duracao_min

    @property
    def duracao_max(self) -> int:
        return self._duracao_max

    def definir_duracao(self, minimo: int, maximo: int) -> None:
        """RF06/HU06: duração positiva; faixa coerente."""
        if not isinstance(minimo, int) or not isinstance(maximo, int) or minimo <= 0 or maximo < minimo:
            raise ValidacaoError("A duração deve ser positiva e a faixa coerente (mín ≤ máx).")
        self._duracao_min, self._duracao_max = minimo, maximo

    def duracao_valida(self, minutos: int) -> bool:
        """RN05: duração prevista dentro da faixa do serviço."""
        return self._duracao_min <= minutos <= self._duracao_max

    def inativar(self) -> None:
        self.ativo = False  # RN11: nunca removido, apenas inativado

    def __eq__(self, outro) -> bool:
        return isinstance(outro, Servico) and self.id == outro.id

    def __hash__(self) -> int:
        return hash(self.id)

    def __str__(self) -> str:
        return f"{self.nome} (R$ {self.preco}, {self._duracao_min}–{self._duracao_max} min)"

    def __repr__(self) -> str:
        return f"Servico(id={self.id!r}, nome={self.nome!r}, preco={self.preco})"
