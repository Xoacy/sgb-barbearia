"""Testes dos serviços: regras de negócio, perfis, fila, financeiro, resumo e concorrência."""
import threading
import unittest
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from sgb.models import (ConflitoDeAgendaError, EstadoAtendimento as E, Intervalo, MeioPagamento, Origem,
                        OrdemDaFilaError, PagamentoInvalidoError, PermissaoNegadaError, SituacaoFinanceira,
                        TransicaoInvalidaError, ValidacaoError)
from tests.base import BaseTeste, dt


class TesteReserva(BaseTeste):
    def test_reserva_calcula_termino_e_registra(self):  # HU01
        at = self.reservar(9, 0, 30)
        self.assertEqual(at.intervalo, Intervalo(dt(9), dt(9, 30)))
        self.assertIs(at.estado, E.AGENDADO)
        self.assertIs(at.origem, Origem.TELEFONE)
        self.assertEqual(at.criado_por_id, self.atendente.id)
        self.assertEqual(at.preco, Decimal("40.00"))
        self.assertEqual(self.repo.obter("atendimentos", at.id), at)

    def test_ids_unicos(self):
        self.assertNotEqual(self.reservar(9).id, self.reservar(10).id)

    def test_conflito_do_mesmo_profissional_e_adjacencia(self):  # HU02
        self.reservar(10, 0, 30)
        with self.assertRaises(ConflitoDeAgendaError):
            self.reservar(10, 15, 30)
        self.assertIs(self.reservar(10, 30, 30).estado, E.AGENDADO)

    def test_profissionais_diferentes_atendem_simultaneamente(self):  # RN01
        self.reservar(10, 0, 30, barbeiro=self.b1)
        self.assertIsNotNone(self.reservar(10, 0, 30, barbeiro=self.b2, cliente=self.cli2))

    def test_reserva_cancelada_libera_intervalo(self):
        at = self.reservar(10)
        self.agenda.cancelar(self.atendente, at.id, "Desistiu")
        self.assertIsNotNone(self.reservar(10, cliente=self.cli2))

    def test_data_no_passado(self):
        self.agora = dt(10)
        with self.assertRaises(ValidacaoError):
            self.reservar(9)

    def test_fora_do_expediente_e_domingo(self):
        with self.assertRaises(ConflitoDeAgendaError):
            self.agenda.reservar(self.atendente, self.cli, self.b1, self.corte, dt(7, 45), 30)
        with self.assertRaises(ConflitoDeAgendaError):
            self.agenda.reservar(self.atendente, self.cli, self.b1, self.corte, dt(9, dia=6), 30)

    def test_duracao_fora_da_faixa(self):  # RN05
        for d in (0, -5, 29, 41):
            with self.assertRaises(ValidacaoError):
                self.reservar(9, 0, d)

    def test_servico_inativo_ou_nao_executado(self):
        self.b1._servicos.discard(self.barba.id)
        with self.assertRaises(ValidacaoError):
            self.reservar(9, 0, 30, servico=self.barba)
        self.barba.inativar()
        with self.assertRaises(ValidacaoError):
            self.reservar(9, 0, 30, barbeiro=self.b2, servico=self.barba)

    def test_profissional_inativo(self):
        self.b1.ativo = False
        with self.assertRaises(ValidacaoError):
            self.reservar(9)

    def test_barbeiro_pode_registrar_reserva(self):
        self.assertIsNotNone(self.reservar(9, usuario=self.b1))

    def test_usuario_desativado_nao_opera(self):  # HU08
        self.atendente.ativo = False
        with self.assertRaises(PermissaoNegadaError):
            self.reservar(9)

    def test_reserva_sem_usuario(self):
        with self.assertRaises(PermissaoNegadaError):
            self.agenda.reservar(None, self.cli, self.b1, self.corte, dt(9), 30)

    def test_reserva_gera_historico(self):  # RF11
        at = self.reservar(9)
        h = self.repo.historico()[-1]
        self.assertEqual((h.entidade, h.entidade_id, h.acao, h.usuario_id), ("atendimento", at.id, "criação", "U002"))

    def test_pausa_e_bloqueio_impedem_reserva(self):  # HU09
        self.catalogo.adicionar_pausa(self.admin, self.b1, time(12), time(13))
        with self.assertRaises(ConflitoDeAgendaError):
            self.reservar(11, 45, 30)
        self.assertIsNotNone(self.reservar(13, 0, 30))
        self.catalogo.adicionar_bloqueio(self.admin, self.b1, Intervalo(dt(15), dt(16)))
        with self.assertRaises(ConflitoDeAgendaError):
            self.reservar(15, 30, 30)


class TesteRemarcacaoCancelamento(BaseTeste):
    def test_remarcar_com_sucesso(self):
        at = self.reservar(9)
        self.agenda.remarcar(self.atendente, at.id, inicio=dt(14), barbeiro=self.b2)
        self.assertEqual((at.intervalo.inicio, at.barbeiro), (dt(14), self.b2))
        self.assertEqual(self.repo.historico()[-1].acao, "remarcação")
        self.assertIsNotNone(self.reservar(9, cliente=self.cli2))  # intervalo anterior liberado

    def test_remarcar_para_intervalo_ocupado_mantem_original(self):  # HU10, RN07
        self.reservar(14)
        at = self.reservar(9)
        with self.assertRaises(ConflitoDeAgendaError):
            self.agenda.remarcar(self.atendente, at.id, inicio=dt(14))
        self.assertEqual(at.intervalo.inicio, dt(9))
        self.assertIs(at.estado, E.AGENDADO)

    def test_remarcar_dentro_do_proprio_intervalo_nao_conflita_consigo(self):
        at = self.reservar(9, 0, 30)
        self.agenda.remarcar(self.atendente, at.id, inicio=dt(9, 10))
        self.assertEqual(at.intervalo.inicio, dt(9, 10))

    def test_remarcar_trocando_servico_atualiza_preco(self):
        at = self.reservar(9, 0, 30)
        self.agenda.remarcar(self.atendente, at.id, servico=self.barba, duracao=25)
        self.assertEqual((at.servico, at.preco), (self.barba, Decimal("25.00")))

    def test_remarcar_concluido_recusado(self):
        at = self.concluido()
        with self.assertRaises(TransicaoInvalidaError):
            self.agenda.remarcar(self.atendente, at.id, inicio=dt(15))

    def test_cancelar_exige_motivo_e_preserva_historico(self):
        at = self.reservar(9)
        with self.assertRaises(ValidacaoError):
            self.agenda.cancelar(self.atendente, at.id, "")
        self.agenda.cancelar(self.atendente, at.id, "Pediu para cancelar")
        h = self.repo.historico()[-1]
        self.assertEqual((h.acao, h.motivo), ("cancelamento", "Pediu para cancelar"))

    def test_cancelar_em_andamento_so_administrador(self):  # RN08
        at = self.reservar(9)
        self.agenda.confirmar_chegada(self.atendente, at.id)
        self.agenda.iniciar(self.b1, at.id)
        with self.assertRaises(PermissaoNegadaError):
            self.agenda.cancelar(self.atendente, at.id, "Erro")
        self.agenda.cancelar(self.admin, at.id, "Cliente passou mal")
        self.assertIs(at.estado, E.CANCELADO)

    def test_ausencia_respeita_tolerancia_de_10_minutos(self):  # RN06
        at = self.reservar(9)
        self.agora = dt(9, 10)
        with self.assertRaises(TransicaoInvalidaError):
            self.agenda.cancelar_por_ausencia(self.atendente, at.id)
        self.agora = dt(9, 11)
        self.agenda.cancelar_por_ausencia(self.atendente, at.id)
        self.assertEqual(at.motivo_cancelamento, "Ausência do cliente")

    def test_ausencia_nao_vale_para_quem_chegou(self):
        at = self.reservar(9)
        self.agenda.confirmar_chegada(self.atendente, at.id)
        self.agora = dt(10)
        with self.assertRaises(TransicaoInvalidaError):
            self.agenda.cancelar_por_ausencia(self.atendente, at.id)


class TesteAtendimentoServico(BaseTeste):
    def test_fluxo_chegada_inicio_conclusao(self):
        at = self.reservar(9)
        self.agenda.confirmar_chegada(self.atendente, at.id)
        self.agora = dt(9, 3)
        self.agenda.iniciar(self.b1, at.id)
        self.agora = dt(9, 35)
        self.agenda.concluir(self.b1, at.id)
        self.assertEqual((at.estado, at.inicio_real, at.fim_real), (E.CONCLUIDO, dt(9, 3), dt(9, 35)))

    def test_transicao_invalida_pelo_servico(self):
        at = self.reservar(9)
        with self.assertRaises(TransicaoInvalidaError):
            self.agenda.iniciar(self.b1, at.id)

    def test_nao_inicia_segundo_atendimento_do_mesmo_profissional(self):  # HU04
        a1, a2 = self.reservar(9), self.reservar(9, 30, cliente=self.cli2)
        for a in (a1, a2):
            self.agenda.confirmar_chegada(self.atendente, a.id)
        self.agenda.iniciar(self.b1, a1.id)
        with self.assertRaises(ConflitoDeAgendaError):
            self.agenda.iniciar(self.b1, a2.id)

    def test_barbeiro_altera_apenas_os_proprios(self):  # RN08
        at = self.reservar(9)
        self.agenda.confirmar_chegada(self.atendente, at.id)
        with self.assertRaises(PermissaoNegadaError):
            self.agenda.iniciar(self.b2, at.id)
        with self.assertRaises(PermissaoNegadaError):
            self.agenda.confirmar_chegada(self.b2, at.id)

    def test_barbeiro_nao_cancela(self):
        at = self.reservar(9)
        with self.assertRaises(PermissaoNegadaError):
            self.agenda.cancelar(self.b1, at.id, "x")

    def test_agenda_do_dia_ordenada_e_filtrada(self):
        self.reservar(11); self.reservar(9); self.reservar(10, barbeiro=self.b2, cliente=self.cli2)
        self.assertEqual([a.intervalo.inicio.hour for a in self.agenda.agenda_do_dia(date(2026, 12, 1))], [9, 10, 11])
        self.assertEqual(len(self.agenda.agenda_do_dia(date(2026, 12, 1), self.b2)), 1)
        self.assertEqual(self.agenda.agenda_do_dia(date(2026, 12, 2)), [])

    def test_horarios_livres(self):
        self.reservar(8, 0, 30)
        livres = self.agenda.horarios_livres(self.b1, date(2026, 12, 1), 30)
        self.assertNotIn(dt(8, 0), livres)
        self.assertIn(dt(8, 30), livres)

    def test_atraso_sinaliza_impacto_nas_proximas_reservas(self):  # RN06
        a1, a2 = self.reservar(9), self.reservar(9, 30, cliente=self.cli2)
        self.agenda.confirmar_chegada(self.atendente, a1.id)
        self.agora = dt(9)
        self.agenda.iniciar(self.b1, a1.id)
        self.agora = dt(9, 40)
        impactos = self.agenda.impactos_de_atraso()
        self.assertEqual(impactos[0][0], a1)
        self.assertIn(a2, impactos[0][1])

    def test_sem_atraso_sem_impacto(self):
        self.reservar(9)
        self.assertEqual(self.agenda.impactos_de_atraso(), [])


class TesteFilaServico(BaseTeste):
    def test_chegada_e_permissao(self):
        e = self.fila.chegar(self.atendente, self.cli, self.corte)
        self.assertIn(e.id, self.repo.fila)
        with self.assertRaises(PermissaoNegadaError):
            self.fila.chegar(self.b1, self.cli2, self.corte)

    def test_consulta_encaixe_imediato(self):
        self.agora = dt(8)
        e = self.fila.chegar(self.atendente, self.cli, self.corte)
        s = self.fila.consultar(e.id)
        self.assertEqual((s.tipo, s.espera_min), ("ENCAIXE", 0))

    def test_consulta_espera_estimada(self):
        self.agora = dt(8)
        self.reservar(8, 0, 40, barbeiro=self.b1); self.reservar(8, 0, 40, barbeiro=self.b2, cliente=self.cli2)
        e = self.fila.chegar(self.atendente, self.novo_cliente("Cliente C"), self.corte)
        s = self.fila.consultar(e.id)
        self.assertEqual((s.tipo, s.espera_min, s.inicio), ("ESPERA", 40, dt(8, 40)))

    def test_consulta_indisponivel_no_fim_do_expediente(self):
        self.agora = dt(18, 50)
        e = self.fila.chegar(self.atendente, self.cli, self.corte)
        self.assertEqual(self.fila.consultar(e.id).tipo, "INDISPONIVEL")

    def test_preferencia_de_profissional(self):
        self.agora = dt(8)
        self.reservar(8, 0, 40, barbeiro=self.b1)
        e = self.fila.chegar(self.atendente, self.cli2, self.corte, preferencia=self.b1)
        s = self.fila.consultar(e.id)
        self.assertEqual((s.barbeiro, s.tipo), (self.b1, "ESPERA"))

    def _cenario_t03(self):
        """Barbeiro 2 livre 08:40–09:10; primeiro da fila (corte, 40 min) não cabe; segundo (barba) cabe."""
        self.agora = dt(8, 40)
        self.reservar(8, 40, 40, barbeiro=self.b1)
        self.reservar(9, 10, 30, barbeiro=self.b2, cliente=self.cli2)
        e1 = self.fila.chegar(self.atendente, self.novo_cliente("Cliente E"), self.corte)
        e2 = self.fila.chegar(self.atendente, self.novo_cliente("Cliente F"), self.barba)
        return e1, e2

    def test_ordem_mantida_quando_primeiro_nao_cabe(self):  # RN04, HU03
        e1, e2 = self._cenario_t03()
        self.assertEqual(self.fila.consultar(e1.id).tipo, "ESPERA")
        self.assertEqual(self.fila.consultar(e2.id).tipo, "ENCAIXE")
        with self.assertRaises(OrdemDaFilaError):
            self.fila.encaixar(self.atendente, e2.id)  # não ultrapassa automaticamente
        with self.assertRaises(ConflitoDeAgendaError):
            self.fila.encaixar(self.atendente, e1.id)  # primeiro não cabe: permanece na fila
        self.assertEqual(len(self.repo.fila), 2)

    def test_reordenacao_registrada_permite_encaixe_sem_sobrepor(self):
        e1, e2 = self._cenario_t03()
        self.fila.reordenar(self.atendente, e2.id, 1, "Consenso dos clientes")
        at = self.fila.encaixar(self.atendente, e2.id)
        self.assertEqual((at.barbeiro, at.intervalo.inicio, at.estado, at.origem),
                         (self.b2, dt(8, 40), E.AGUARDANDO, Origem.PRESENCIAL))
        self.assertLessEqual(at.intervalo.fim, dt(9, 10))  # não sobrepõe a reserva das 09:10
        self.assertEqual([e.id for e in self.repo.fila], [e1.id])
        acoes = [h.acao for h in self.repo.historico()]
        self.assertIn("reordenação", acoes)
        self.assertIn("encaixe", acoes)

    def test_reordenar_exige_motivo(self):
        e1, e2 = self._cenario_t03()
        with self.assertRaises(OrdemDaFilaError):
            self.fila.reordenar(self.atendente, e2.id, 1, "")

    def test_desistencia_exige_motivo(self):
        e = self.fila.chegar(self.atendente, self.cli, self.corte)
        with self.assertRaises(OrdemDaFilaError):
            self.fila.desistir(self.atendente, e.id, "")
        self.fila.desistir(self.atendente, e.id, "Foi embora")
        self.assertEqual(len(self.repo.fila), 0)


class TesteFinanceiro(BaseTeste):
    def test_exemplo_hu05_pelo_servico(self):
        at = self.concluido()
        self.pag.aplicar_desconto(self.atendente, at.id, "5")
        self.pag.receber(self.atendente, at.id, "10", MeioPagamento.DINHEIRO)
        self.pag.receber(self.atendente, at.id, "15", MeioPagamento.PIX)
        self.assertEqual((at.saldo, at.situacao_financeira), (Decimal("10.00"), SituacaoFinanceira.PARCIAL))
        self.pag.receber(self.atendente, at.id, "10", MeioPagamento.CARTAO)
        self.assertEqual((at.saldo, at.situacao_financeira), (Decimal("0.00"), SituacaoFinanceira.QUITADO))

    def test_reenvio_idempotente_nao_duplica_nem_audita_de_novo(self):  # RNF05
        at = self.concluido()
        self.pag.receber(self.atendente, at.id, "10", MeioPagamento.PIX, chave="k")
        n = len(self.repo.historico())
        self.pag.receber(self.atendente, at.id, "10", MeioPagamento.PIX, chave="k")
        self.assertEqual((len(at.recebimentos), len(self.repo.historico())), (1, n))

    def test_recebimento_antes_da_conclusao_ou_cancelado(self):
        at = self.reservar(15)
        with self.assertRaises(PagamentoInvalidoError):
            self.pag.receber(self.atendente, at.id, "10", MeioPagamento.PIX)
        self.agenda.cancelar(self.atendente, at.id, "x")
        with self.assertRaises(PagamentoInvalidoError):
            self.pag.receber(self.atendente, at.id, "10", MeioPagamento.PIX)

    def test_barbeiro_nao_recebe(self):
        at = self.concluido()
        with self.assertRaises(PermissaoNegadaError):
            self.pag.receber(self.b1, at.id, "10", MeioPagamento.PIX)

    def test_correcao_somente_administrador_com_historico(self):  # RN10
        at = self.concluido()
        rec = self.pag.receber(self.atendente, at.id, "30", MeioPagamento.PIX)
        with self.assertRaises(PermissaoNegadaError):
            self.pag.corrigir(self.atendente, at.id, rec.id, "25", "erro")
        self.pag.corrigir(self.admin, at.id, rec.id, "25", "Valor digitado errado")
        self.assertEqual(at.total_recebido, Decimal("25.00"))
        h = self.repo.historico()[-1]
        self.assertEqual((h.acao, h.anterior, h.novo, h.motivo), ("correção", "30.00", "25", "Valor digitado errado"))


class TesteResumo(BaseTeste):
    def _cenario_hu07(self):
        a1, a2, a3 = self.concluido(9), self.concluido(10), self.concluido(11)
        self.pag.receber(self.atendente, a1.id, "40", MeioPagamento.PIX)
        self.pag.receber(self.atendente, a2.id, "40", MeioPagamento.DINHEIRO)
        cancelado = self.reservar(14)
        self.agenda.cancelar(self.atendente, cancelado.id, "Desistiu")
        return a3

    def test_resumo_do_periodo_hu07(self):
        self._cenario_hu07()
        r = self.resumo.resumo(self.admin, date(2026, 12, 1), date(2026, 12, 1))
        self.assertEqual((r.concluidos, r.cancelados, r.pendencias), (3, 1, 1))
        self.assertEqual(r.por_servico["Corte"], 3)
        self.assertEqual(r.total_recebido, Decimal("80.00"))
        self.assertEqual(r.recebido_por_meio[MeioPagamento.PIX], Decimal("40.00"))
        self.assertEqual(r.saldo_pendente, Decimal("40.00"))

    def test_periodo_sem_dados(self):
        self._cenario_hu07()
        r = self.resumo.resumo(self.admin, date(2026, 12, 2), date(2026, 12, 3))
        self.assertEqual((r.concluidos, r.cancelados, r.total_recebido), (0, 0, Decimal("0.00")))

    def test_reserva_agendada_nao_e_receita(self):
        self.reservar(15)
        self.assertEqual(self.resumo.resumo(self.admin, date(2026, 12, 1), date(2026, 12, 1)).total_recebido,
                         Decimal("0.00"))

    def test_correcao_substitui_valor_no_resumo(self):  # RN10/RN12
        at = self.concluido()
        rec = self.pag.receber(self.atendente, at.id, "40", MeioPagamento.PIX)
        self.pag.corrigir(self.admin, at.id, rec.id, "35", "Desconto combinado")
        self.assertEqual(self.resumo.resumo(self.admin, date(2026, 12, 1), date(2026, 12, 1)).total_recebido,
                         Decimal("35.00"))

    def test_recebimento_conta_pela_data_do_lancamento(self):  # RN12
        at = self.concluido()
        self.agora = dt(9, mes=12, dia=2)
        self.pag.receber(self.atendente, at.id, "40", MeioPagamento.PIX)
        dia1 = self.resumo.resumo(self.admin, date(2026, 12, 1), date(2026, 12, 1))
        dia2 = self.resumo.resumo(self.admin, date(2026, 12, 2), date(2026, 12, 2))
        self.assertEqual((dia1.concluidos, dia1.total_recebido), (1, Decimal("0.00")))
        self.assertEqual((dia2.concluidos, dia2.total_recebido), (0, Decimal("40.00")))

    def test_somente_proprietario_ve_resumo(self):  # HU08
        for u in (self.b1, self.atendente):
            with self.assertRaises(PermissaoNegadaError):
                self.resumo.resumo(u, date(2026, 12, 1), date(2026, 12, 1))


class TesteAcessoECatalogo(BaseTeste):
    def test_autenticacao(self):
        self.assertEqual(self.acesso.autenticar("FRANCISCO", "admin123"), self.admin)
        with self.assertRaises(PermissaoNegadaError):
            self.acesso.autenticar("francisco", "errada")
        with self.assertRaises(PermissaoNegadaError):
            self.acesso.autenticar("inexistente", "x")

    def test_usuario_desativado_nao_autentica_nem_opera(self):  # HU08
        self.acesso.alterar_acesso(self.admin, self.atendente.id, False)
        with self.assertRaises(PermissaoNegadaError):
            self.acesso.autenticar("atendente", "atende123")
        with self.assertRaises(PermissaoNegadaError):
            self.reservar(9)
        self.acesso.alterar_acesso(self.admin, self.atendente.id, True)
        self.assertIsNotNone(self.reservar(9))

    def test_criar_usuario_somente_administrador(self):
        novo = self.acesso.criar_usuario(self.admin, "Atendente", "Maria", "maria", "senha123")
        self.assertEqual(self.acesso.autenticar("maria", "senha123"), novo)
        with self.assertRaises(PermissaoNegadaError):
            self.acesso.criar_usuario(self.atendente, "Atendente", "X", "x", "senha123")
        with self.assertRaises(ValidacaoError):
            self.acesso.criar_usuario(self.admin, "Atendente", "Maria 2", "maria", "senha123")
        with self.assertRaises(ValidacaoError):
            self.acesso.criar_usuario(self.admin, "Gerente", "Z", "z", "senha123")

    def test_alterar_preco_nao_afeta_reservas_existentes(self):  # HU06
        antiga = self.reservar(9)
        self.catalogo.alterar_servico(self.admin, self.corte.id, preco="50")
        nova = self.reservar(10, cliente=self.cli2)
        self.assertEqual((antiga.preco, nova.preco), (Decimal("40.00"), Decimal("50.00")))

    def test_duracao_invalida_no_catalogo(self):
        with self.assertRaises(ValidacaoError):
            self.catalogo.alterar_servico(self.admin, self.corte.id, duracao_min=0)
        with self.assertRaises(ValidacaoError):
            self.catalogo.cadastrar_servico(self.admin, "Sobrancelha", 15, -1)

    def test_servico_inativo_nao_e_reservavel(self):  # HU06
        self.catalogo.inativar_servico(self.admin, self.barba.id)
        with self.assertRaises(ValidacaoError):
            self.reservar(9, 0, 25, servico=self.barba)
        self.assertIn(self.barba, self.repo.listar("servicos"))  # RN11: não removido

    def test_catalogo_so_para_proprietario(self):
        with self.assertRaises(PermissaoNegadaError):
            self.catalogo.cadastrar_servico(self.atendente, "Pigmentação", 60, 30)

    def test_cadastro_de_servico_e_barbeiro(self):
        s = self.catalogo.cadastrar_servico(self.admin, "Pigmentação", "60", 30, 45)
        b = self.catalogo.cadastrar_barbeiro(self.admin, "Barbeiro 3", "barbeiro3", "senha123", [s.id])
        self.assertTrue(b.executa(s.id))
        self.assertIsNotNone(self.reservar(9, 0, 30, barbeiro=b, servico=s))

    def test_bloqueio_com_impacto_exige_resolucao(self):  # HU09
        at = self.reservar(12, 0, 30)
        bloqueio = Intervalo(dt(12), dt(13))
        self.assertEqual(self.catalogo.impactos_do_bloqueio(self.b1, bloqueio), [at])
        with self.assertRaises(ConflitoDeAgendaError):
            self.catalogo.adicionar_bloqueio(self.admin, self.b1, bloqueio)
        self.agenda.cancelar(self.atendente, at.id, "Resolvido")
        self.catalogo.adicionar_bloqueio(self.admin, self.b1, bloqueio)
        with self.assertRaises(ConflitoDeAgendaError):
            self.reservar(12, 0, 30)

    def test_expediente_configuravel(self):
        self.catalogo.definir_expediente(self.admin, self.b1, (0, 1, 2, 3, 4), time(9), time(17))
        with self.assertRaises(ConflitoDeAgendaError):
            self.reservar(8, 0, 30)
        with self.assertRaises(PermissaoNegadaError):
            self.catalogo.definir_expediente(self.atendente, self.b1, (0,), time(9), time(17))


class TesteConcorrencia(BaseTeste):
    """RNF05: em 100 pares de tentativas concorrentes, no máximo uma reserva por par."""

    def _slots(self):
        dia, slots = date(2026, 12, 2), []
        while len(slots) < 100:
            if dia.weekday() != 6:
                slots += [datetime.combine(dia, time(8)) + timedelta(minutes=30 * k) for k in range(10)]
            dia += timedelta(days=1)
        return slots[:100]

    def test_100_pares_concorrentes_confirmam_no_maximo_uma(self):
        clientes = [self.cli, self.cli2]
        for inicio in self._slots():
            barreira, resultados = threading.Barrier(2), []

            def tentar(c):
                barreira.wait()
                try:
                    self.agenda.reservar(self.atendente, c, self.b1, self.corte, inicio, 30)
                    resultados.append("ok")
                except ConflitoDeAgendaError:
                    resultados.append("conflito")

            ts = [threading.Thread(target=tentar, args=(c,)) for c in clientes]
            [t.start() for t in ts]
            [t.join() for t in ts]
            self.assertEqual(sorted(resultados), ["conflito", "ok"], inicio)
        ativos = [a for a in self.repo.listar("atendimentos") if a.ativo]
        self.assertEqual(len(ativos), 100)
        for i, a in enumerate(ativos):  # nenhuma sobreposição confirmada (CS01)
            self.assertFalse(any(a.intervalo.sobrepoe(b.intervalo) for b in ativos[i + 1:]))


if __name__ == "__main__":
    unittest.main()
