# Rastreabilidade: requisito → código → teste

Origem dos requisitos e regras: Documento Formal de Requisitos do SGB (RF01–RF11, RNF01–RNF06, RN01–RN12, HU01–HU10).

| RF | Classe / método | Testes |
|---|---|---|
| RF01 | AgendaService.reservar / validar; Atendimento; Intervalo | TesteReserva |
| RF02 | AgendaService.conflitos; Intervalo.sobrepoe; trava de concorrência | TesteIntervalo, TesteReserva, TesteConcorrencia |
| RF03 | FilaService (chegar, consultar, encaixar); FilaPresencial | TesteFila, TesteFilaServico |
| RF04 | Atendimento (estados e transições); AgendaService.iniciar / concluir | TesteAtendimentoEstados, TesteAtendimentoServico |
| RF05 | Atendimento.registrar_recebimento; Recebimento; PagamentoService | TesteAtendimentoFinanceiro, TesteFinanceiro |
| RF06 | Servico; CatalogoService | TesteServico, TesteAcessoECatalogo |
| RF07 | ResumoService.resumo | TesteResumo |
| RF08 | Usuario, Administrador, Atendente, Barbeiro; AcessoService | TesteUsuarios, TesteAcessoECatalogo |
| RF09 | Disponibilidade; Barbeiro; CatalogoService | TesteDisponibilidade, TesteAcessoECatalogo |
| RF10 | AgendaService.remarcar / cancelar / cancelar_por_ausencia | TesteRemarcacaoCancelamento |
| RF11 | RegistroHistorico; ServicoBase._auditar; Recebimento.correcoes | TesteReserva, TesteFinanceiro, TesteRepositorioJSON |

## Regras de negócio → código

| Regra | Onde está implementada |
|---|---|
| RN01 | `Disponibilidade.motivo_indisponibilidade`, `AgendaService.validar` |
| RN02 | `Intervalo.sobrepoe`, `AgendaService.reservar` (trava `RLock`) |
| RN03 / RN04 | `FilaService.encaixar`, `FilaPresencial.reordenar` (motivo e responsável obrigatórios) |
| RN05 | `Servico.duracao_valida`, `AgendaService.validar` |
| RN06 | `AgendaService.cancelar_por_ausencia` (10 min), `Atendimento.atrasado`, `AgendaService.impactos_de_atraso` |
| RN07 | `AgendaService.remarcar` (valida antes de alterar) |
| RN08 | `TRANSICOES` em `models/atendimento.py`, `AgendaService._exigir_proprio` |
| RN09 / RN10 | `Atendimento.aplicar_desconto / registrar_recebimento / corrigir_recebimento`, `Recebimento.corrigir` |
| RN11 | `Servico.inativar`, `Usuario.ativo` (nada é removido pelos serviços) |
| RN12 | `ResumoService.resumo` |

## Requisitos não funcionais

| RNF | Situação nesta entrega |
|---|---|
| RNF02 | Implementado: senhas com PBKDF2 + sal, permissões por perfil, dados pessoais mínimos |
| RNF05 | Implementado e testado: trava na reserva, chave de idempotência nos recebimentos, 100 pares concorrentes |
| RNF01, RNF06 | Fora desta entrega: dependem da interface web (ver `ALTERACOES_JUSTIFICADAS.md`) |
| RNF03, RNF04 | A medir no piloto; a persistência JSON grava de forma atômica |
