"""Enumerações do domínio."""
from enum import Enum


class EstadoAtendimento(Enum):
    AGENDADO = "Agendado"
    AGUARDANDO = "Aguardando"
    EM_ANDAMENTO = "Em andamento"
    CONCLUIDO = "Concluído"
    CANCELADO = "Cancelado"


class SituacaoFinanceira(Enum):
    PENDENTE = "Pendente"
    PARCIAL = "Parcial"
    QUITADO = "Quitado"


class MeioPagamento(Enum):
    DINHEIRO = "Dinheiro"
    PIX = "PIX"
    CARTAO = "Cartão"


class Origem(Enum):
    TELEFONE = "Telefone"
    PRESENCIAL = "Presencial"


class Acao(Enum):
    """Ações protegidas por perfil (RF08)."""
    REGISTRAR_RESERVA = "registrar_reserva"
    REMARCAR = "remarcar"
    CANCELAR = "cancelar"
    CANCELAR_EM_ANDAMENTO = "cancelar_em_andamento"
    CONFIRMAR_CHEGADA = "confirmar_chegada"
    INICIAR_ATENDIMENTO = "iniciar_atendimento"
    CONCLUIR_ATENDIMENTO = "concluir_atendimento"
    GERIR_FILA = "gerir_fila"
    REGISTRAR_RECEBIMENTO = "registrar_recebimento"
    CORRIGIR_RECEBIMENTO = "corrigir_recebimento"
    VER_RESUMO = "ver_resumo"
    VER_HISTORICO = "ver_historico"
    GERIR_CATALOGO = "gerir_catalogo"
    GERIR_DISPONIBILIDADE = "gerir_disponibilidade"
    GERIR_ACESSOS = "gerir_acessos"
