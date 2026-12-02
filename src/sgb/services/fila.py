"""Fila presencial e encaixe (RF03, RN03, RN04)."""
from dataclasses import dataclass
from datetime import datetime, timedelta

from ..models import (Acao, Barbeiro, Cliente, ConflitoDeAgendaError, EntradaFila, Intervalo, Origem,
                      OrdemDaFilaError, Servico)
from .agenda import AgendaService
from .base import ServicoBase


@dataclass(frozen=True)
class SituacaoEncaixe:
    tipo: str  # ENCAIXE | ESPERA | INDISPONIVEL
    barbeiro: Barbeiro | None = None
    inicio: datetime | None = None
    espera_min: int = 0


class FilaService(ServicoBase):
    def __init__(self, repo, agenda: AgendaService, relogio=datetime.now):
        super().__init__(repo, relogio)
        self.agenda = agenda

    def chegar(self, usuario, cliente: Cliente, servico: Servico, preferencia: Barbeiro | None = None) -> EntradaFila:
        self._exigir(usuario, Acao.GERIR_FILA)
        entrada = EntradaFila(self.repo.proximo_id("F"), cliente, servico, self.relogio(), preferencia)
        self.repo.fila.adicionar(entrada)
        self._auditar(usuario, "fila", entrada.id, "chegada", novo=str(cliente))
        self.repo.confirmar()
        return entrada

    def consultar(self, entrada_id: str) -> SituacaoEncaixe:
        """Indica encaixe imediato, espera estimada ou indisponibilidade (RF03)."""
        entrada = self.repo.fila.obter(entrada_id)
        agora = self.relogio().replace(second=0, microsecond=0)
        candidatos = ([entrada.barbeiro_preferido] if entrada.barbeiro_preferido else
                      [b for b in self.repo.listar("usuarios") if isinstance(b, Barbeiro)])
        duracao, melhor = entrada.servico.duracao_max, None  # estimativa conservadora
        for b in candidatos:
            if not b.ativo or not b.executa(entrada.servico.id):
                continue
            t = agora
            limite = datetime.combine(agora.date(), b.disponibilidade.fechamento)
            while t + timedelta(minutes=duracao) <= limite:
                iv = Intervalo(t, t + timedelta(minutes=duracao))
                if b.disponibilidade.comporta(iv) and not self.agenda.conflitos(b, iv):
                    if melhor is None or t < melhor[1]:
                        melhor = (b, t)
                    break
                t += timedelta(minutes=1)
        if melhor is None:
            return SituacaoEncaixe("INDISPONIVEL")
        espera = int((melhor[1] - agora).total_seconds() // 60)
        return SituacaoEncaixe("ENCAIXE" if espera == 0 else "ESPERA", melhor[0], melhor[1], espera)

    def reordenar(self, usuario, entrada_id: str, nova_posicao: int, motivo: str):
        """RN04: mudança excepcional, com motivo e responsável registrados."""
        self._exigir(usuario, Acao.GERIR_FILA)
        decisao = self.repo.fila.reordenar(entrada_id, nova_posicao, motivo, usuario.id, self.relogio())
        self._auditar(usuario, "fila", entrada_id, "reordenação", decisao.posicao_anterior,
                      decisao.posicao_nova, motivo)
        self.repo.confirmar()
        return decisao

    def encaixar(self, usuario, entrada_id: str):
        """Vincula o primeiro da fila a um profissional livre agora; revalida a agenda."""
        self._exigir(usuario, Acao.GERIR_FILA)
        fila = self.repo.fila
        entrada = fila.obter(entrada_id)
        if fila.primeiro() is not entrada:
            raise OrdemDaFilaError("Só o primeiro da fila pode ser encaixado sem decisão de reordenação.")
        sit = self.consultar(entrada_id)
        if sit.tipo != "ENCAIXE":
            raise ConflitoDeAgendaError("Não há intervalo livre agora; o cliente permanece na fila.")
        at = self.agenda.reservar(usuario, entrada.cliente, sit.barbeiro, entrada.servico, sit.inicio,
                                  entrada.servico.duracao_max, Origem.PRESENCIAL, presente=True)
        fila.remover(entrada_id)
        self._auditar(usuario, "fila", entrada_id, "encaixe", novo=at.id)
        self.repo.confirmar()
        return at

    def desistir(self, usuario, entrada_id: str, motivo: str) -> None:
        self._exigir(usuario, Acao.GERIR_FILA)
        if not motivo or not motivo.strip():
            raise OrdemDaFilaError("Informe o motivo da desistência.")
        self.repo.fila.remover(entrada_id)
        self._auditar(usuario, "fila", entrada_id, "desistência", motivo=motivo)
        self.repo.confirmar()
