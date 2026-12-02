"""Testes das classes de domínio: encapsulamento, herança, polimorfismo, dunder e regras (RN01–RN12)."""
import unittest
from datetime import datetime, time
from decimal import Decimal

from sgb.models import (Acao, Administrador, Atendente, Atendimento, Barbeiro, Cliente, Disponibilidade,
                        EntradaFila, EstadoAtendimento as E, FilaPresencial, Intervalo, MeioPagamento, Origem,
                        OrdemDaFilaError, PagamentoInvalidoError, Recebimento, Servico, SituacaoFinanceira,
                        TransicaoInvalidaError, Usuario, ValidacaoError)


def dt(h, m=0, dia=1):
    return datetime(2026, 12, dia, h, m)


def novo_atendimento(preco="40.00"):
    b = Barbeiro("U3", "Barbeiro 1", "b1", servicos_habilitados=["S1"])
    s = Servico("S1", "Corte", preco, 30, 40)
    return Atendimento("A1", Cliente("C1", "Cliente D"), b, s, Intervalo(dt(9), dt(9, 30)), Origem.TELEFONE, "U2")


class TesteIntervalo(unittest.TestCase):
    def test_sobreposicao_parcial_e_conflito(self):  # HU02
        self.assertTrue(Intervalo(dt(10), dt(10, 30)).sobrepoe(Intervalo(dt(10, 15), dt(10, 45))))

    def test_intervalos_consecutivos_sao_permitidos(self):  # RN02
        self.assertFalse(Intervalo(dt(10), dt(10, 30)).sobrepoe(Intervalo(dt(10, 30), dt(11))))

    def test_sobreposicao_e_simetrica_e_contida(self):
        a, b = Intervalo(dt(10), dt(11)), Intervalo(dt(10, 10), dt(10, 20))
        self.assertTrue(a.sobrepoe(b) and b.sobrepoe(a) and a.contem(b) and not b.contem(a))

    def test_termino_deve_ser_posterior(self):
        with self.assertRaises(ValidacaoError):
            Intervalo(dt(10), dt(10))

    def test_len_em_minutos_e_str(self):  # métodos especiais
        iv = Intervalo(dt(8, 40), dt(9, 20))
        self.assertEqual(len(iv), 40)
        self.assertEqual(str(iv), "08:40–09:20")

    def test_igualdade_por_valor(self):
        self.assertEqual(Intervalo(dt(9), dt(10)), Intervalo(dt(9), dt(10)))


class TesteCliente(unittest.TestCase):
    def test_nome_obrigatorio(self):
        with self.assertRaises(ValidacaoError):
            Cliente("C1", "  ")

    def test_telefone_opcional_e_normalizado(self):
        self.assertIsNone(Cliente("C1", "A").telefone)
        self.assertEqual(Cliente("C1", "A", "(99) 3542-5500").telefone, "9935425500")

    def test_telefone_invalido(self):
        with self.assertRaises(ValidacaoError):
            Cliente("C1", "A", "123")

    def test_encapsulamento_valida_alteracao(self):
        c = Cliente("C1", "Ana")
        with self.assertRaises(ValidacaoError):
            c.nome = ""
        self.assertEqual(c.nome, "Ana")

    def test_eq_str_repr_hash(self):
        a, b = Cliente("C1", "Ana"), Cliente("C1", "Outro nome")
        self.assertEqual(a, b)
        self.assertEqual(len({a, b}), 1)
        self.assertEqual(str(a), "Ana")
        self.assertIn("C1", repr(a))


class TesteServico(unittest.TestCase):
    def test_preco_decimal_com_duas_casas(self):
        self.assertEqual(Servico("S", "Corte", 40, 30).preco, Decimal("40.00"))

    def test_preco_negativo_recusado(self):
        with self.assertRaises(ValidacaoError):
            Servico("S", "Corte", -1, 30)

    def test_preco_invalido_recusado(self):
        with self.assertRaises(ValidacaoError):
            Servico("S", "Corte", "abc", 30)

    def test_duracao_zero_ou_negativa_recusada(self):  # HU06
        for d in (0, -10):
            with self.assertRaises(ValidacaoError):
                Servico("S", "Corte", 40, d)

    def test_faixa_incoerente_recusada(self):
        with self.assertRaises(ValidacaoError):
            Servico("S", "Corte", 40, 40, 30)

    def test_duracao_valida_dentro_da_faixa(self):  # RN05
        s = Servico("S", "Corte", 40, 30, 40)
        self.assertTrue(s.duracao_valida(30) and s.duracao_valida(40))
        self.assertFalse(s.duracao_valida(29) or s.duracao_valida(41))

    def test_inativar_nao_remove(self):  # RN11
        s = Servico("S", "Corte", 40, 30)
        s.inativar()
        self.assertFalse(s.ativo)

    def test_eq_hash_str_e_repr(self):
        s = Servico("S1", "Corte", 40, 30, 40)
        self.assertIn("30–40 min", str(s))
        self.assertIn("S1", repr(s))
        self.assertEqual(s, Servico("S1", "Outro", 10, 20))
        self.assertEqual(len({s, Servico("S1", "Outro", 10, 20)}), 1)


class TesteDisponibilidade(unittest.TestCase):
    def setUp(self):
        self.d = Disponibilidade()

    def iv(self, h1, m1, h2, m2, dia=1):
        return Intervalo(dt(h1, m1, dia), dt(h2, m2, dia))

    def test_dentro_do_expediente(self):
        self.assertTrue(self.d.comporta(self.iv(8, 0, 8, 30)))
        self.assertTrue(self.d.comporta(self.iv(18, 30, 19, 0)))

    def test_fora_do_expediente(self):  # RN01
        self.assertEqual(self.d.motivo_indisponibilidade(self.iv(7, 30, 8, 0)), "Fora do expediente.")
        self.assertIsNotNone(self.d.motivo_indisponibilidade(self.iv(18, 45, 19, 15)))

    def test_domingo_fechado(self):
        self.assertIn("não funciona", self.d.motivo_indisponibilidade(self.iv(9, 0, 9, 30, dia=6)))

    def test_nao_atravessa_dias(self):
        self.assertIsNotNone(self.d.motivo_indisponibilidade(Intervalo(dt(18), dt(9, 0, 2))))

    def test_pausa_bloqueia_intervalos_que_a_atravessam(self):  # HU09
        self.d.adicionar_pausa(time(12), time(13))
        self.assertFalse(self.d.comporta(self.iv(11, 45, 12, 15)))
        self.assertTrue(self.d.comporta(self.iv(11, 30, 12, 0)))
        self.assertTrue(self.d.comporta(self.iv(13, 0, 13, 30)))

    def test_bloqueio_pontual(self):
        self.d.adicionar_bloqueio(self.iv(15, 0, 16, 0))
        self.assertFalse(self.d.comporta(self.iv(15, 30, 16, 0)))
        self.assertTrue(self.d.comporta(self.iv(15, 30, 16, 0, dia=2)))

    def test_expediente_invalido(self):
        with self.assertRaises(ValidacaoError):
            Disponibilidade(abertura=time(19), fechamento=time(8))
        with self.assertRaises(ValidacaoError):
            Disponibilidade(dias=(7,))

    def test_pausa_invalida(self):
        with self.assertRaises(ValidacaoError):
            self.d.adicionar_pausa(time(13), time(12))

    def test_colecoes_sao_somente_leitura(self):
        self.d.adicionar_pausa(time(12), time(13))
        self.assertIsInstance(self.d.pausas, tuple)


class TesteUsuarios(unittest.TestCase):
    def test_usuario_e_abstrato(self):  # abstração
        with self.assertRaises(TypeError):
            Usuario("U", "x", "x")

    def test_polimorfismo_de_permissoes(self):
        adm, ate, bar = Administrador("1", "F", "f"), Atendente("2", "A", "a"), Barbeiro("3", "B", "b")
        self.assertTrue(all(adm.pode(a) for a in Acao))
        self.assertTrue(ate.pode(Acao.GERIR_FILA) and not ate.pode(Acao.CORRIGIR_RECEBIMENTO))
        self.assertTrue(bar.pode(Acao.INICIAR_ATENDIMENTO))
        self.assertFalse(bar.pode(Acao.VER_RESUMO) or bar.pode(Acao.GERIR_ACESSOS))
        self.assertEqual({adm.perfil, ate.perfil, bar.perfil}, {"Proprietário", "Atendente", "Barbeiro"})

    def test_heranca(self):
        self.assertTrue(all(issubclass(c, Usuario) for c in (Administrador, Atendente, Barbeiro)))

    def test_usuario_desativado_perde_acesso(self):  # HU08
        u = Administrador("1", "F", "f")
        u.ativo = False
        self.assertFalse(u.pode(Acao.VER_RESUMO))

    def test_senha_nao_fica_em_texto_legivel(self):  # RNF02
        u = Atendente("2", "A", "a")
        u.definir_senha("segredo1")
        self.assertNotIn("segredo1", "".join(map(str, u.credenciais)))
        self.assertTrue(u.verificar_senha("segredo1"))
        self.assertFalse(u.verificar_senha("errada"))

    def test_senha_curta_recusada(self):
        with self.assertRaises(ValidacaoError):
            Atendente("2", "A", "a").definir_senha("123")

    def test_usuario_sem_senha_nao_autentica(self):
        self.assertFalse(Atendente("2", "A", "a").verificar_senha("qualquer"))

    def test_login_invalido_e_normalizado(self):
        with self.assertRaises(ValidacaoError):
            Atendente("2", "A", "com espaco")
        self.assertEqual(Atendente("2", "A", "ABC").login, "abc")

    def test_nome_obrigatorio(self):
        with self.assertRaises(ValidacaoError):
            Atendente("2", " ", "a")

    def test_barbeiro_servicos_habilitados(self):
        b = Barbeiro("3", "B", "b", servicos_habilitados=["S1"])
        self.assertTrue(b.executa("S1") and not b.executa("S2"))
        b.habilitar("S2")
        self.assertTrue(b.executa("S2"))
        self.assertIsInstance(b.disponibilidade, Disponibilidade)  # composição

    def test_eq_str_repr(self):
        self.assertEqual(Atendente("2", "A", "a"), Atendente("2", "Outro", "o"))
        self.assertEqual(str(Barbeiro("3", "Ana", "ana")), "Ana (Barbeiro)")
        self.assertIn("Barbeiro", repr(Barbeiro("3", "Ana", "ana")))


class TesteAtendimentoEstados(unittest.TestCase):
    def setUp(self):
        self.a = novo_atendimento()

    def test_estado_inicial_agendado(self):
        self.assertIs(self.a.estado, E.AGENDADO)
        self.assertTrue(self.a.ativo)

    def test_fluxo_completo_registra_horarios_reais(self):  # HU04
        self.a.confirmar_chegada()
        self.a.iniciar(dt(9, 2))
        self.a.concluir(dt(9, 35))
        self.assertIs(self.a.estado, E.CONCLUIDO)
        self.assertEqual((self.a.inicio_real, self.a.fim_real), (dt(9, 2), dt(9, 35)))
        self.assertFalse(self.a.ativo)

    def test_transicoes_invalidas(self):  # RN08
        with self.assertRaises(TransicaoInvalidaError):
            self.a.iniciar(dt(9))  # sem chegada
        with self.assertRaises(TransicaoInvalidaError):
            self.a.concluir(dt(9))
        self.a.confirmar_chegada()
        with self.assertRaises(TransicaoInvalidaError):
            self.a.confirmar_chegada()

    def test_concluido_nao_retorna(self):
        self.a.confirmar_chegada(); self.a.iniciar(dt(9)); self.a.concluir(dt(9, 30))
        with self.assertRaises(TransicaoInvalidaError):
            self.a.cancelar("tarde")

    def test_cancelar_exige_motivo_e_preserva(self):
        with self.assertRaises(ValidacaoError):
            self.a.cancelar(" ")
        self.a.cancelar("Desistência")
        self.assertIs(self.a.estado, E.CANCELADO)
        self.assertEqual(self.a.motivo_cancelamento, "Desistência")
        with self.assertRaises(TransicaoInvalidaError):
            self.a.confirmar_chegada()

    def test_atraso_sinalizado(self):  # RN06
        self.a.confirmar_chegada(); self.a.iniciar(dt(9))
        self.assertFalse(self.a.atrasado(dt(9, 30)))
        self.assertTrue(self.a.atrasado(dt(9, 31)))

    def test_nao_atrasa_se_nao_esta_em_andamento(self):
        self.assertFalse(self.a.atrasado(dt(12)))

    def test_reprogramar_so_antes_de_iniciar(self):
        self.a.confirmar_chegada(); self.a.iniciar(dt(9))
        with self.assertRaises(TransicaoInvalidaError):
            self.a.reprogramar(self.a.barbeiro, self.a.servico, Intervalo(dt(10), dt(10, 30)))

    def test_reprogramar_mantem_preco_acordado_do_mesmo_servico(self):
        self.a.servico.preco = "99"
        self.a.reprogramar(self.a.barbeiro, self.a.servico, Intervalo(dt(10), dt(10, 30)))
        self.assertEqual(self.a.preco, Decimal("40.00"))

    def test_str_e_repr(self):
        self.assertIn("Agendado", str(self.a))
        self.assertIn("A1", repr(self.a))


class TesteAtendimentoFinanceiro(unittest.TestCase):
    def setUp(self):
        self.a = novo_atendimento()
        self.a.confirmar_chegada(); self.a.iniciar(dt(9)); self.a.concluir(dt(9, 30))

    def receber(self, v, meio=MeioPagamento.DINHEIRO, chave=None):
        return self.a.registrar_recebimento(v, meio, dt(10), "U2", chave)

    def test_exemplo_hu05(self):
        self.a.aplicar_desconto("5")
        self.receber("10"); self.receber("15", MeioPagamento.PIX)
        self.assertEqual((self.a.valor_devido, self.a.total_recebido, self.a.saldo),
                         (Decimal("35.00"), Decimal("25.00"), Decimal("10.00")))
        self.assertIs(self.a.situacao_financeira, SituacaoFinanceira.PARCIAL)
        self.receber("10", MeioPagamento.CARTAO)
        self.assertIs(self.a.situacao_financeira, SituacaoFinanceira.QUITADO)

    def test_sem_pagamento_fica_pendente(self):
        self.assertIs(self.a.situacao_financeira, SituacaoFinanceira.PENDENTE)

    def test_lancamento_deve_ser_positivo(self):
        for v in ("0", "-5"):
            with self.assertRaises(PagamentoInvalidoError):
                self.receber(v)

    def test_lancamento_nao_ultrapassa_saldo(self):  # RN09
        with self.assertRaises(PagamentoInvalidoError):
            self.receber("40.01")

    def test_desconto_nao_excede_preco_nem_e_negativo(self):
        for d in ("40.01", "-1"):
            with self.assertRaises(PagamentoInvalidoError):
                self.a.aplicar_desconto(d)

    def test_desconto_integral_sem_recebimento_ficticio(self):  # RN09
        self.a.aplicar_desconto("40")
        self.assertEqual(self.a.valor_devido, Decimal("0.00"))
        self.assertIs(self.a.situacao_financeira, SituacaoFinanceira.QUITADO)
        self.assertEqual(self.a.recebimentos, ())

    def test_desconto_nao_pode_ficar_abaixo_do_recebido(self):
        self.receber("30")
        with self.assertRaises(PagamentoInvalidoError):
            self.a.aplicar_desconto("20")

    def test_reenvio_com_mesma_chave_nao_duplica(self):  # RNF05
        r1 = self.receber("10", chave="k1")
        r2 = self.receber("10", chave="k1")
        self.assertIs(r1, r2)
        self.assertEqual(self.a.total_recebido, Decimal("10.00"))

    def test_nao_recebe_antes_de_concluir_nem_se_cancelado(self):
        pendente = novo_atendimento()
        with self.assertRaises(PagamentoInvalidoError):
            pendente.registrar_recebimento("10", MeioPagamento.PIX, dt(9), "U2")
        pendente.cancelar("x")
        with self.assertRaises(PagamentoInvalidoError):
            pendente.registrar_recebimento("10", MeioPagamento.PIX, dt(9), "U2")
        with self.assertRaises(PagamentoInvalidoError):
            pendente.aplicar_desconto("1")

    def test_correcao_preserva_historico_e_nao_soma_versoes(self):  # RN10
        r = self.receber("30")
        self.a.corrigir_recebimento(r.id, "25", "Erro de digitação", "U1", dt(11))
        self.assertEqual(self.a.total_recebido, Decimal("25.00"))
        self.assertEqual(r.correcoes[0]["anterior"], "30.00")
        self.assertEqual(r.correcoes[0]["responsavel_id"], "U1")

    def test_correcao_exige_motivo_e_respeita_valor_devido(self):
        r = self.receber("30")
        with self.assertRaises(PagamentoInvalidoError):
            self.a.corrigir_recebimento(r.id, "20", " ", "U1", dt(11))
        with self.assertRaises(PagamentoInvalidoError):
            self.a.corrigir_recebimento(r.id, "41", "erro", "U1", dt(11))
        with self.assertRaises(PagamentoInvalidoError):
            self.a.corrigir_recebimento("inexistente", "10", "erro", "U1", dt(11))


class TesteRecebimento(unittest.TestCase):
    def test_valor_positivo(self):
        with self.assertRaises(PagamentoInvalidoError):
            Recebimento("R1", 0, MeioPagamento.PIX, dt(9), "U1")

    def test_valor_somente_leitura(self):
        r = Recebimento("R1", 10, MeioPagamento.PIX, dt(9), "U1")
        with self.assertRaises(AttributeError):
            r.valor = 5
        self.assertIn("PIX", str(r))
        self.assertIn("R1", repr(r))


class TesteFila(unittest.TestCase):
    def setUp(self):
        s = Servico("S1", "Corte", 40, 30, 40)
        self.fila = FilaPresencial()
        for i, h in enumerate((10, 11, 12), 1):
            self.fila.adicionar(EntradaFila(f"F{i}", Cliente(f"C{i}", f"Cliente {i}"), s, dt(8, h - 2)))

    def test_ordem_de_chegada(self):
        self.assertEqual([e.id for e in self.fila], ["F1", "F2", "F3"])
        self.assertEqual(self.fila.primeiro().id, "F1")

    def test_len_iter_contains(self):  # métodos especiais
        self.assertEqual(len(self.fila), 3)
        self.assertIn("F2", self.fila)
        self.assertNotIn("F9", self.fila)

    def test_reordenar_com_motivo_registra_decisao(self):  # RN04
        d = self.fila.reordenar("F3", 1, "Consenso dos clientes", "U1", dt(9))
        self.assertEqual([e.id for e in self.fila], ["F3", "F1", "F2"])
        self.assertEqual((d.posicao_anterior, d.posicao_nova), (3, 1))
        self.assertEqual(len(self.fila.decisoes), 1)

    def test_reordenar_sem_motivo_ou_posicao_invalida(self):
        with self.assertRaises(OrdemDaFilaError):
            self.fila.reordenar("F3", 1, "", "U1", dt(9))
        with self.assertRaises(OrdemDaFilaError):
            self.fila.reordenar("F3", 9, "ok", "U1", dt(9))
        self.assertEqual([e.id for e in self.fila], ["F1", "F2", "F3"])

    def test_remover_e_inexistente(self):
        self.fila.remover("F1")
        self.assertEqual(len(self.fila), 2)
        with self.assertRaises(Exception):
            self.fila.remover("F1")

    def test_str(self):
        self.assertIn("1. Cliente 1", str(self.fila))
        self.assertEqual(str(FilaPresencial()), "Fila vazia")


if __name__ == "__main__":
    unittest.main()
