"""Recebimentos (RF05, RN09, RN10)."""
from ..models import Acao, MeioPagamento
from .base import ServicoBase


class PagamentoService(ServicoBase):
    def aplicar_desconto(self, usuario, at_id: str, valor):
        self._exigir(usuario, Acao.REGISTRAR_RECEBIMENTO)
        at = self.repo.obter("atendimentos", at_id)
        anterior = at.desconto
        at.aplicar_desconto(valor)
        self._auditar(usuario, "atendimento", at.id, "desconto", anterior, at.desconto)
        self.repo.confirmar()
        return at

    def receber(self, usuario, at_id: str, valor, meio: MeioPagamento, chave: str | None = None):
        self._exigir(usuario, Acao.REGISTRAR_RECEBIMENTO)
        at = self.repo.obter("atendimentos", at_id)
        existentes = len(at.recebimentos)
        rec = at.registrar_recebimento(valor, meio, self.relogio(), usuario.id, chave)
        if len(at.recebimentos) > existentes:  # reenvio idempotente não gera novo histórico
            self._auditar(usuario, "recebimento", rec.id, "lançamento", novo=str(rec))
            self.repo.confirmar()
        return rec

    def corrigir(self, usuario, at_id: str, rec_id: str, novo_valor, motivo: str):
        self._exigir(usuario, Acao.CORRIGIR_RECEBIMENTO)
        at = self.repo.obter("atendimentos", at_id)
        anterior = at.obter_recebimento(rec_id).valor
        at.corrigir_recebimento(rec_id, novo_valor, motivo, usuario.id, self.relogio())
        self._auditar(usuario, "recebimento", rec_id, "correção", anterior, novo_valor, motivo)
        self.repo.confirmar()
        return at
