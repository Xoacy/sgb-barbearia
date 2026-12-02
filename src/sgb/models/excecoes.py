"""Exceções de domínio do SGB (tratamento de situações inválidas)."""


class SGBError(Exception):
    """Erro base do domínio."""


class ValidacaoError(SGBError):
    """Dado inválido (campo obrigatório, valor negativo, data no passado...)."""


class ConflitoDeAgendaError(SGBError):
    """Intervalo indisponível: sobreposição, expediente, pausa ou bloqueio (RN01/RN02)."""


class TransicaoInvalidaError(SGBError):
    """Mudança de estado não permitida (RN08)."""


class PermissaoNegadaError(SGBError):
    """Perfil sem permissão para a operação (RF08)."""


class PagamentoInvalidoError(SGBError):
    """Desconto ou recebimento fora das regras (RN09/RN10)."""


class OrdemDaFilaError(SGBError):
    """Tentativa de ultrapassar a ordem de chegada sem decisão registrada (RN04)."""


class RegistroNaoEncontradoError(SGBError):
    """Identificador inexistente no repositório."""
