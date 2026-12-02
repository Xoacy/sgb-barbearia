"""Objeto de valor Intervalo: [início, término) conforme RN02."""
from dataclasses import dataclass
from datetime import datetime

from .excecoes import ValidacaoError


@dataclass(frozen=True)
class Intervalo:
    inicio: datetime
    fim: datetime

    def __post_init__(self):
        if self.fim <= self.inicio:
            raise ValidacaoError("O término deve ser posterior ao início.")

    def sobrepoe(self, outro: "Intervalo") -> bool:
        """RN02: conflito se novo início < término existente e novo término > início existente."""
        return self.inicio < outro.fim and self.fim > outro.inicio

    def contem(self, outro: "Intervalo") -> bool:
        return self.inicio <= outro.inicio and outro.fim <= self.fim

    def __len__(self) -> int:
        """Duração em minutos."""
        return int((self.fim - self.inicio).total_seconds() // 60)

    def __str__(self) -> str:
        return f"{self.inicio:%H:%M}–{self.fim:%H:%M}"
