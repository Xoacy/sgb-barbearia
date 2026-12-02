# Alterações justificadas em relação ao PRD/SRS

| # | Alteração | Justificativa |
|---|---|---|
| 1 | Reserva e atendimento ficam em uma única classe `Atendimento`. | O modelo de dados do SRS já tratava "Reserva / atendimento" como uma entidade; evita duplicar estado. |
| 2 | `Intervalo` é um objeto de valor próprio. | Concentra a regra RN02 (sobreposição) em um só lugar, reutilizada por agenda, pausas e bloqueios. |
| 3 | `Barbeiro` herda de `Usuario` e possui uma `Disponibilidade` (composição). | Cada usuário tem um perfil nesta versão; a disponibilidade pertence ao profissional. |
| 4 | `Recebimento` tem chave de idempotência opcional. | Implementa a exigência de RNF05 (reenvio não duplica recebimento). |
| 5 | Persistência em arquivo JSON, com gravação atômica. | Atende ao MVP simples do PRD e à TED 04; o contrato `Repositorio` permite trocar por banco relacional. |
| 6 | A espera estimada do encaixe usa a duração máxima do serviço. | Estimativa conservadora: o sistema não promete encaixe antes da confirmação. |
| 7 | Atendente também inicia e conclui atendimentos. | O fluxo do PRD lista barbeiro e atendente; o barbeiro continua restrito aos próprios atendimentos (RN08). |
| 8 | Interface por linha de comando, sem a aplicação web responsiva. | A TED 04 avalia domínio, persistência e testes. RNF01 (360 px) e RNF06 (acessibilidade) dependem de interface web e ficam para a próxima etapa. |
| 9 | Preços da carga inicial (R$ 40,00 e R$ 25,00) são demonstrativos. | O PRD diz que os preços são configuráveis por Francisco e que os valores dos exemplos não são tabela real. |
