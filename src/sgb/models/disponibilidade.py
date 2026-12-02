"""Disponibilidade do profissional: expediente, pausas e bloqueios (RF09, RN01)."""
from datetime import datetime, time

from .excecoes import ValidacaoError
from .intervalo import Intervalo


class Disponibilidade:
    def __init__(self, dias=(0, 1, 2, 3, 4, 5), abertura: time = time(8, 0),
                 fechamento: time = time(19, 0), pausas=None, bloqueios=None):
        self.definir_expediente(dias, abertura, fechamento)
        self._pausas: list[tuple[time, time]] = list(pausas or [])
        self._bloqueios: list[Intervalo] = list(bloqueios or [])

    @property
    def dias(self) -> tuple:
        return self._dias

    @property
    def abertura(self) -> time:
        return self._abertura

    @property
    def fechamento(self) -> time:
        return self._fechamento

    @property
    def pausas(self) -> tuple:
        return tuple(self._pausas)

    @property
    def bloqueios(self) -> tuple:
        return tuple(self._bloqueios)

    def definir_expediente(self, dias, abertura: time, fechamento: time) -> None:
        if abertura >= fechamento:
            raise ValidacaoError("A abertura deve ser anterior ao fechamento.")
        if not dias or any(d not in range(7) for d in dias):
            raise ValidacaoError("Dias da semana inválidos (0=segunda ... 6=domingo).")
        self._dias, self._abertura, self._fechamento = tuple(sorted(set(dias))), abertura, fechamento

    def adicionar_pausa(self, inicio: time, fim: time) -> None:
        if inicio >= fim:
            raise ValidacaoError("Pausa inválida.")
        self._pausas.append((inicio, fim))

    def adicionar_bloqueio(self, intervalo: Intervalo) -> None:
        self._bloqueios.append(intervalo)

    def motivo_indisponibilidade(self, intervalo: Intervalo) -> str | None:
        """None se o intervalo cabe integralmente; senão o motivo (RN01)."""
        i, f = intervalo.inicio, intervalo.fim
        if i.date() != f.date():
            return "O atendimento não pode atravessar dias."
        if i.weekday() not in self._dias:
            return "A barbearia não funciona neste dia."
        if i.time() < self._abertura or f.time() > self._fechamento:
            return "Fora do expediente."
        for p_ini, p_fim in self._pausas:
            pausa = Intervalo(datetime.combine(i.date(), p_ini), datetime.combine(i.date(), p_fim))
            if pausa.sobrepoe(intervalo):
                return "Intervalo atravessa uma pausa."
        if any(b.sobrepoe(intervalo) for b in self._bloqueios):
            return "Intervalo atravessa um bloqueio."
        return None

    def comporta(self, intervalo: Intervalo) -> bool:
        return self.motivo_indisponibilidade(intervalo) is None
