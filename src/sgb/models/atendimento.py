"""Atendimento (reserva + execução): estados, intervalo e financeiro (RF01, RF04, RF05, RN08, RN09).

Composição: o Atendimento controla o ciclo de vida de seus Recebimentos.
Associação: referencia Cliente, Barbeiro e Servico (o preço/duração acordados são copiados).
"""
from datetime import datetime
from decimal import Decimal

from .cliente import Cliente
from .enums import EstadoAtendimento as E, MeioPagamento, Origem, SituacaoFinanceira
from .excecoes import PagamentoInvalidoError, TransicaoInvalidaError, ValidacaoError
from .intervalo import Intervalo
from .recebimento import Recebimento
from .servico import Servico, para_decimal
from .usuario import Barbeiro

TRANSICOES = {
    E.AGENDADO: {E.AGUARDANDO, E.CANCELADO},
    E.AGUARDANDO: {E.EM_ANDAMENTO, E.CANCELADO},
    E.EM_ANDAMENTO: {E.CONCLUIDO, E.CANCELADO},
    E.CONCLUIDO: set(),
    E.CANCELADO: set(),
}
ESTADOS_ATIVOS = (E.AGENDADO, E.AGUARDANDO, E.EM_ANDAMENTO)


class Atendimento:
    def __init__(self, id: str, cliente: Cliente, barbeiro: Barbeiro, servico: Servico,
                 intervalo: Intervalo, origem: Origem, criado_por_id: str,
                 estado: E = E.AGENDADO, preco=None):
        self.id = id
        self.cliente = cliente
        self.barbeiro = barbeiro
        self.servico = servico
        self.intervalo = intervalo
        self.origem = origem
        self.criado_por_id = criado_por_id
        self._estado = estado
        self._preco = para_decimal(preco if preco is not None else servico.preco)  # preço acordado
        self._desconto = Decimal("0.00")
        self._recebimentos: list[Recebimento] = []
        self.inicio_real: datetime | None = None
        self.fim_real: datetime | None = None
        self.motivo_cancelamento: str | None = None

    # ---------- estado (RN08) ----------
    @property
    def estado(self) -> E:
        return self._estado

    @property
    def ativo(self) -> bool:
        """Ocupa a agenda do profissional."""
        return self._estado in ESTADOS_ATIVOS

    def _mudar(self, novo: E) -> None:
        if novo not in TRANSICOES[self._estado]:
            raise TransicaoInvalidaError(f"Transição inválida: {self._estado.value} → {novo.value}.")
        self._estado = novo

    def confirmar_chegada(self) -> None:
        self._mudar(E.AGUARDANDO)

    def iniciar(self, agora: datetime) -> None:
        self._mudar(E.EM_ANDAMENTO)
        self.inicio_real = agora

    def concluir(self, agora: datetime) -> None:
        self._mudar(E.CONCLUIDO)
        self.fim_real = agora

    def cancelar(self, motivo: str) -> None:
        if not motivo or not motivo.strip():
            raise ValidacaoError("Informe o motivo do cancelamento.")
        self._mudar(E.CANCELADO)
        self.motivo_cancelamento = motivo.strip()

    def atrasado(self, agora: datetime) -> bool:
        """RN06: atendimento em andamento que ultrapassou o término previsto."""
        return self._estado is E.EM_ANDAMENTO and agora > self.intervalo.fim

    def reprogramar(self, barbeiro: Barbeiro, servico: Servico, intervalo: Intervalo) -> None:
        """RN07: só reservas ainda não iniciadas; mantém o preço acordado se o serviço não mudou."""
        if self._estado not in (E.AGENDADO, E.AGUARDANDO):
            raise TransicaoInvalidaError("Só é possível remarcar reservas ainda não iniciadas.")
        if servico.id != self.servico.id:
            self._preco = servico.preco
        self.barbeiro, self.servico, self.intervalo = barbeiro, servico, intervalo

    # ---------- financeiro (RN09, RN10) ----------
    @property
    def preco(self) -> Decimal:
        return self._preco

    @property
    def desconto(self) -> Decimal:
        return self._desconto

    @property
    def recebimentos(self) -> tuple:
        return tuple(self._recebimentos)

    @property
    def valor_devido(self) -> Decimal:
        return self._preco - self._desconto

    @property
    def total_recebido(self) -> Decimal:
        return sum((r.valor for r in self._recebimentos), Decimal("0.00"))

    @property
    def saldo(self) -> Decimal:
        return self.valor_devido - self.total_recebido

    @property
    def situacao_financeira(self) -> SituacaoFinanceira:
        if self.saldo <= 0:
            return SituacaoFinanceira.QUITADO
        return SituacaoFinanceira.PARCIAL if self.total_recebido > 0 else SituacaoFinanceira.PENDENTE

    def aplicar_desconto(self, valor) -> None:
        d = para_decimal(valor)
        if self._estado is E.CANCELADO:
            raise PagamentoInvalidoError("Atendimento cancelado não aceita desconto.")
        if d < 0 or d > self._preco:
            raise PagamentoInvalidoError("O desconto não pode ser negativo nem exceder o preço.")
        if self._preco - d < self.total_recebido:
            raise PagamentoInvalidoError("O desconto deixaria o valor devido abaixo do já recebido.")
        self._desconto = d

    def registrar_recebimento(self, valor, meio: MeioPagamento, data: datetime,
                              responsavel_id: str, chave: str | None = None) -> Recebimento:
        if self._estado is not E.CONCLUIDO:
            raise PagamentoInvalidoError("O recebimento só é registrado após a conclusão do atendimento.")
        if chave:
            for r in self._recebimentos:
                if r.chave == chave:
                    return r  # reenvio da mesma confirmação: não duplica
        v = para_decimal(valor)
        if v <= 0:
            raise PagamentoInvalidoError("O lançamento deve ser positivo.")
        if v > self.saldo:
            raise PagamentoInvalidoError("O lançamento não pode ultrapassar o saldo.")
        rec = Recebimento(f"{self.id}-R{len(self._recebimentos) + 1}", v, meio, data, responsavel_id, chave)
        self._recebimentos.append(rec)
        return rec

    def obter_recebimento(self, rec_id: str) -> Recebimento:
        for r in self._recebimentos:
            if r.id == rec_id:
                return r
        raise PagamentoInvalidoError("Recebimento inexistente neste atendimento.")

    def corrigir_recebimento(self, rec_id: str, novo_valor, motivo: str,
                             responsavel_id: str, quando: datetime) -> None:
        rec = self.obter_recebimento(rec_id)
        novo = para_decimal(novo_valor)
        if self.total_recebido - rec.valor + novo > self.valor_devido:
            raise PagamentoInvalidoError("A correção ultrapassaria o valor devido.")
        rec.corrigir(novo, motivo, responsavel_id, quando)

    def restaurar(self, estado: E, desconto, inicio_real, fim_real, motivo, recebimentos) -> None:
        """Usado pela persistência para reconstruir o objeto."""
        self._estado, self._desconto = estado, para_decimal(desconto)
        self.inicio_real, self.fim_real, self.motivo_cancelamento = inicio_real, fim_real, motivo
        self._recebimentos = list(recebimentos)

    def __str__(self) -> str:
        return (f"#{self.id} {self.intervalo} {self.barbeiro.nome} | {self.cliente} | "
                f"{self.servico.nome} | {self._estado.value}")

    def __repr__(self) -> str:
        return f"Atendimento(id={self.id!r}, estado={self._estado.name}, intervalo={self.intervalo})"
