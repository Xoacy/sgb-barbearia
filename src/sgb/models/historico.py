"""Registro de rastreabilidade operacional (RF11)."""
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class RegistroHistorico:
    quando: datetime
    usuario_id: str
    entidade: str
    entidade_id: str
    acao: str
    anterior: str = ""
    novo: str = ""
    motivo: str = ""

    def __str__(self) -> str:
        return (f"{self.quando:%d/%m %H:%M} [{self.usuario_id}] {self.entidade} {self.entidade_id}: "
                f"{self.acao} {self.anterior} → {self.novo} {self.motivo}".rstrip())
