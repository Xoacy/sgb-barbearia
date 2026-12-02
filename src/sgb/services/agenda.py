"""Agenda: reservas, conflitos, remarcação e atendimento (RF01, RF02, RF04, RF09, RF10, RN01–RN08)."""
import threading
from datetime import date, datetime, timedelta

from ..models import (Acao, Atendimento, Barbeiro, Cliente, ConflitoDeAgendaError,
                      EstadoAtendimento as E, Intervalo, Origem, PermissaoNegadaError, Servico,
                      TransicaoInvalidaError, ValidacaoError)
from .base import ServicoBase

TOLERANCIA = timedelta(minutes=10)  # RN06


class AgendaService(ServicoBase):
    def __init__(self, repo, relogio=datetime.now):
        super().__init__(repo, relogio)
        # RN02/RNF05: checagem + confirmação como operação indivisível
        self._trava = threading.RLock()

    # ---------- consultas ----------
    def conflitos(self, barbeiro: Barbeiro, intervalo: Intervalo, ignorar_id: str | None = None) -> list:
        return [a for a in self.repo.listar("atendimentos")
                if a.barbeiro == barbeiro and a.ativo and a.id != ignorar_id and a.intervalo.sobrepoe(intervalo)]

    def agenda_do_dia(self, dia: date, barbeiro: Barbeiro | None = None) -> list:
        itens = [a for a in self.repo.listar("atendimentos")
                 if a.intervalo.inicio.date() == dia and (barbeiro is None or a.barbeiro == barbeiro)]
        return sorted(itens, key=lambda a: (a.intervalo.inicio, a.barbeiro.id))

    def horarios_livres(self, barbeiro: Barbeiro, dia: date, duracao: int, passo: int = 10) -> list:
        """Inícios possíveis no dia para uma duração (apoio ao RF01 e ao encaixe)."""
        disp = barbeiro.disponibilidade
        atual = datetime.combine(dia, disp.abertura)
        fim_dia = datetime.combine(dia, disp.fechamento)
        livres = []
        while atual + timedelta(minutes=duracao) <= fim_dia:
            iv = Intervalo(atual, atual + timedelta(minutes=duracao))
            if disp.comporta(iv) and not self.conflitos(barbeiro, iv):
                livres.append(atual)
            atual += timedelta(minutes=passo)
        return livres

    # ---------- RF01 / RF02 ----------
    def validar(self, barbeiro: Barbeiro, servico: Servico, inicio: datetime, duracao: int,
                ignorar_id: str | None = None) -> Intervalo:
        if not isinstance(duracao, int) or duracao <= 0:
            raise ValidacaoError("A duração deve ser positiva.")
        if not servico.ativo:
            raise ValidacaoError("Serviço inativo não pode ser reservado.")
        if not barbeiro.ativo:
            raise ValidacaoError("Profissional inativo.")
        if not barbeiro.executa(servico.id):
            raise ValidacaoError("O profissional não executa este serviço.")
        if not servico.duracao_valida(duracao):
            raise ValidacaoError(f"A duração deve estar entre {servico.duracao_min} e {servico.duracao_max} min.")
        if inicio < self.relogio().replace(second=0, microsecond=0):
            raise ValidacaoError("A data/hora está no passado.")
        intervalo = Intervalo(inicio, inicio + timedelta(minutes=duracao))
        motivo = barbeiro.disponibilidade.motivo_indisponibilidade(intervalo)
        if motivo:
            raise ConflitoDeAgendaError(motivo)
        if self.conflitos(barbeiro, intervalo, ignorar_id):
            raise ConflitoDeAgendaError("O profissional já possui reserva neste intervalo.")
        return intervalo

    def reservar(self, usuario, cliente: Cliente, barbeiro: Barbeiro, servico: Servico, inicio: datetime,
                 duracao: int, origem: Origem = Origem.TELEFONE, presente: bool = False) -> Atendimento:
        self._exigir(usuario, Acao.REGISTRAR_RESERVA)
        with self._trava:
            intervalo = self.validar(barbeiro, servico, inicio, duracao)
            at = Atendimento(self.repo.proximo_id("A"), cliente, barbeiro, servico, intervalo, origem,
                             usuario.id, E.AGUARDANDO if presente else E.AGENDADO)
            self.repo.salvar("atendimentos", at)
            self._auditar(usuario, "atendimento", at.id, "criação", novo=f"{barbeiro.nome} {intervalo}")
            self.repo.confirmar()
            return at

    # ---------- RF10 / RN07 ----------
    def remarcar(self, usuario, at_id: str, inicio: datetime | None = None, barbeiro: Barbeiro | None = None,
                 servico: Servico | None = None, duracao: int | None = None) -> Atendimento:
        self._exigir(usuario, Acao.REMARCAR)
        with self._trava:
            at = self.repo.obter("atendimentos", at_id)
            if at.estado not in (E.AGENDADO, E.AGUARDANDO):
                raise TransicaoInvalidaError("Só é possível remarcar reservas ainda não iniciadas.")
            novo_b, novo_s = barbeiro or at.barbeiro, servico or at.servico
            novo_ini = inicio or at.intervalo.inicio
            nova_dur = duracao or len(at.intervalo)
            # valida tudo ANTES de alterar: em falha a reserva original permanece válida
            novo_iv = self.validar(novo_b, novo_s, novo_ini, nova_dur, ignorar_id=at.id)
            anterior = f"{at.barbeiro.nome} {at.intervalo}"
            at.reprogramar(novo_b, novo_s, novo_iv)
            self._auditar(usuario, "atendimento", at.id, "remarcação", anterior, f"{novo_b.nome} {novo_iv}")
            self.repo.confirmar()
            return at

    def cancelar(self, usuario, at_id: str, motivo: str) -> Atendimento:
        at = self.repo.obter("atendimentos", at_id)
        acao = Acao.CANCELAR_EM_ANDAMENTO if at.estado is E.EM_ANDAMENTO else Acao.CANCELAR
        self._exigir(usuario, acao)
        with self._trava:
            anterior = at.estado.value
            at.cancelar(motivo)
            self._auditar(usuario, "atendimento", at.id, "cancelamento", anterior, at.estado.value, motivo)
            self.repo.confirmar()
            return at

    def cancelar_por_ausencia(self, usuario, at_id: str) -> Atendimento:
        """RN06: só após a tolerância de 10 minutos; nunca automático."""
        at = self.repo.obter("atendimentos", at_id)
        if self.relogio() <= at.intervalo.inicio + TOLERANCIA:
            raise TransicaoInvalidaError("A tolerância de 10 minutos ainda não terminou.")
        if at.estado is not E.AGENDADO:
            raise TransicaoInvalidaError("Só reservas não confirmadas podem ser canceladas por ausência.")
        return self.cancelar(usuario, at_id, "Ausência do cliente")

    # ---------- RF04 ----------
    def _exigir_proprio(self, usuario, at: Atendimento) -> None:
        """RN08: o barbeiro altera apenas os próprios atendimentos."""
        if isinstance(usuario, Barbeiro) and at.barbeiro != usuario:
            raise PermissaoNegadaError("O barbeiro só altera os próprios atendimentos.")

    def confirmar_chegada(self, usuario, at_id: str) -> Atendimento:
        self._exigir(usuario, Acao.CONFIRMAR_CHEGADA)
        at = self.repo.obter("atendimentos", at_id)
        self._exigir_proprio(usuario, at)
        at.confirmar_chegada()
        self._auditar(usuario, "atendimento", at.id, "estado", "Agendado", at.estado.value)
        self.repo.confirmar()
        return at

    def iniciar(self, usuario, at_id: str) -> Atendimento:
        self._exigir(usuario, Acao.INICIAR_ATENDIMENTO)
        with self._trava:
            at = self.repo.obter("atendimentos", at_id)
            self._exigir_proprio(usuario, at)
            if any(a.estado is E.EM_ANDAMENTO and a.barbeiro == at.barbeiro for a in self.repo.listar("atendimentos")):
                raise ConflitoDeAgendaError("O profissional já tem um atendimento em andamento.")
            at.iniciar(self.relogio())
            self._auditar(usuario, "atendimento", at.id, "estado", "Aguardando", at.estado.value)
            self.repo.confirmar()
            return at

    def concluir(self, usuario, at_id: str) -> Atendimento:
        self._exigir(usuario, Acao.CONCLUIR_ATENDIMENTO)
        at = self.repo.obter("atendimentos", at_id)
        self._exigir_proprio(usuario, at)
        at.concluir(self.relogio())
        self._auditar(usuario, "atendimento", at.id, "estado", "Em andamento", at.estado.value)
        self.repo.confirmar()
        return at

    # ---------- RN06 ----------
    def impactos_de_atraso(self) -> list:
        """Para cada atendimento atrasado, as próximas reservas do mesmo profissional afetadas."""
        agora, resultado = self.relogio(), []
        for at in self.repo.listar("atendimentos"):
            if at.atrasado(agora):
                afetadas = [b for b in self.repo.listar("atendimentos")
                            if b.barbeiro == at.barbeiro and b.ativo and b.id != at.id
                            and b.intervalo.inicio < agora + timedelta(minutes=30)
                            and b.intervalo.inicio >= at.intervalo.inicio]
                resultado.append((at, afetadas))
        return resultado
