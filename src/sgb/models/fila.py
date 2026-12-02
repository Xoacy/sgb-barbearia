"""Fila presencial: ordem de chegada preservada (RF03, RN04)."""
from dataclasses import dataclass
from datetime import datetime

from .cliente import Cliente
from .excecoes import OrdemDaFilaError, RegistroNaoEncontradoError
from .servico import Servico
from .usuario import Barbeiro


@dataclass
class EntradaFila:
    id: str
    cliente: Cliente
    servico: Servico
    chegada: datetime
    barbeiro_preferido: Barbeiro | None = None


@dataclass(frozen=True)
class DecisaoFila:
    """Registro da mudança excepcional de ordem (consenso ou decisão de Francisco)."""
    quando: datetime
    responsavel_id: str
    motivo: str
    entrada_id: str
    posicao_anterior: int
    posicao_nova: int


class FilaPresencial:
    def __init__(self, entradas=None, decisoes=None):
        self._entradas: list[EntradaFila] = list(entradas or [])
        self._decisoes: list[DecisaoFila] = list(decisoes or [])

    def adicionar(self, entrada: EntradaFila) -> None:
        self._entradas.append(entrada)

    def obter(self, entrada_id: str) -> EntradaFila:
        for e in self._entradas:
            if e.id == entrada_id:
                return e
        raise RegistroNaoEncontradoError(f"Entrada {entrada_id} não está na fila.")

    def remover(self, entrada_id: str) -> EntradaFila:
        entrada = self.obter(entrada_id)
        self._entradas.remove(entrada)
        return entrada

    def primeiro(self) -> EntradaFila | None:
        return self._entradas[0] if self._entradas else None

    def posicao(self, entrada_id: str) -> int:
        return self._entradas.index(self.obter(entrada_id)) + 1

    def reordenar(self, entrada_id: str, nova_posicao: int, motivo: str,
                  responsavel_id: str, quando: datetime) -> DecisaoFila:
        """RN04: só com motivo e responsável registrados."""
        if not motivo or not motivo.strip() or not responsavel_id:
            raise OrdemDaFilaError("A mudança de ordem exige motivo e responsável.")
        if not 1 <= nova_posicao <= len(self._entradas):
            raise OrdemDaFilaError("Posição inválida.")
        antiga = self.posicao(entrada_id)
        entrada = self._entradas.pop(antiga - 1)
        self._entradas.insert(nova_posicao - 1, entrada)
        decisao = DecisaoFila(quando, responsavel_id, motivo.strip(), entrada_id, antiga, nova_posicao)
        self._decisoes.append(decisao)
        return decisao

    @property
    def decisoes(self) -> tuple:
        return tuple(self._decisoes)

    def __len__(self) -> int:
        return len(self._entradas)

    def __iter__(self):
        return iter(self._entradas)

    def __contains__(self, entrada_id) -> bool:
        return any(e.id == entrada_id for e in self._entradas)

    def __str__(self) -> str:
        if not self._entradas:
            return "Fila vazia"
        return "; ".join(f"{i}. {e.cliente} ({e.servico.nome}, {e.chegada:%H:%M})"
                         for i, e in enumerate(self._entradas, 1))
