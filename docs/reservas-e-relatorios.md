# Reservas, avisos e relatórios · Fases 1D e 1E

## Estado da entrega

A Biblioteca Rovuma FC mantém as saídas, renovações, reservas e criação de avisos desactivadas por omissão. Os ecrãs de histórico pessoal e de relatórios respeitam as permissões existentes. Não há envio de correio electrónico, SMS, integrações externas, penalizações ou nova tarefa agendada. Consulte as [decisões institucionais pendentes](circulacao.md).

## Estudante

1. Entre com uma credencial válida. Num piloto autorizado, abra a ficha da obra e escolha **Reservar** junto da edição e localização disponíveis para o seu perfil. Só pode ter um pedido activo por edição. Uma edição já emprestada à sua conta fica excluída.
2. Abra **Minhas leituras → Empréstimos e reservas**. Em **Reservas**, consulte a posição entre pedidos da mesma edição, localização e regra. **Em fila** significa que ainda não há uma cópia atribuída. Quando vir **Para levantamento**, consulte o inventário, o local e o prazo em hora de Maputo. Se o serviço estiver suspenso, contacte o balcão.
3. Use **Cancelar reserva** para libertar um pedido. O pedido encerrado continua no histórico. Uma desistência pode disponibilizar a cópia imediatamente para outro leitor.
4. Em **Avisos**, marque cada mensagem como lida. Consulte sempre o estado actual do pedido antes da deslocação. Um aviso anterior pode ter sido ultrapassado por uma mudança de prazo.
5. **Físicos** mostra entregas, renovações, prazos e devoluções. **Digitais** distingue empréstimos activos, expirados e devolvidos. A consulta do histórico não concede acesso ao documento.

## Operador

São necessárias as duas permissões do [balcão](emprestimos-fisicos.md) e a participação no grupo de operadores da regra. Em **Empréstimos físicos → Reservas**, confira o número institucional, o local, o inventário e o prazo. Confirme a identidade presencialmente. Registe a entrega no balcão com os dois números e só entregue após a confirmação. A aplicação valida o titular, os limites e o exemplar. A renovação fica bloqueada se houver pedidos em espera abrangidos pelo exemplar.

Em **Relatório**, indique as datas inclusivas e a localização. Por omissão aparecem os últimos 30 dias até hoje e todos os balcões autorizados. Os movimentos contam consultas iniciadas, entregas, devoluções, renovações e eventos de reserva nas respectivas datas. As consultas locais usam a associação actual entre exemplares e regras da localização. Alterar essa associação pode alterar contagens históricas. A situação actual conta empréstimos abertos, atrasos, espera e levantamentos pendentes, independentemente do período.

**Exportar CSV** aplica os mesmos filtros e regista a exportação na auditoria. Inclui apenas período, âmbito, localização por identificador, indicador e total. Não inclui leitores, obras ou inventários. O acesso ao CSV deve continuar restrito aos responsáveis pelo serviço.

## Regras de ensaio e modelo

- A migração `circulation.0002_reservations_and_inbox` acrescenta `Reservation`, `Notice` e dois campos opcionais de `LendingRule`. Não cria regras, grupos, mensagens ou autorizações.
- A regra combina o grupo de leitores do perfil e unidade académica, operadores, localização, tipo documental e exemplares autorizados. Só uma regra activa com referência válida pode abranger o leitor e aquela cópia. `pickup_hours` positivo é indispensável para aceitar reservas. `reminder_days` positivo determina a antecedência do primeiro aviso. Ambos ficam sem valor inicial.
- A simulação usa ordem de criação e, em empate, identificador crescente entre pedidos compatíveis. A reserva é por edição e local. Se houver várias regras em cópias distintas, escolhe-se a da primeira cópia elegível livre por identificador ou, sem livres, a da primeira elegível. O pedido mantém essa regra. A atribuição é imediata quando possível e inicia o prazo em horas corridas. A Universidade deve ratificar estes critérios.
- Em PostgreSQL, os serviços serializam alterações pela obra, bloqueiam os exemplares e reavaliam a ocupação. Restrições impedem dois pedidos activos por leitor e edição ou dois levantamentos pendentes da mesma cópia. A cópia atribuída fica excluída das consultas e entregas a terceiros. A recepção de um exemplar, o cancelamento e o processamento de prazos voltam a examinar a fila.
- Um pedido pode passar de espera para levantamento e daí para levantado, cancelado ou expirado. Perda de elegibilidade pode cancelar o pedido. O levantamento liga a reserva ao contrato na mesma transacção. Os eventos de reserva e os avisos acompanham a transacção. A chave de evento por destinatário evita duplicações.

## Rotas autenticadas

| Método | Caminho | Acesso |
| --- | --- | --- |
| GET | `/leituras/emprestimos-fisicos/?secao=fisicos` | Titular, também aceita `digitais`, `reservas` e `avisos` |
| POST | `/leituras/reservar/<edicao>/<local>/` | Leitor elegível |
| POST | `/leituras/reservas/<id>/cancelar/` | Titular |
| POST | `/leituras/avisos/<id>/ler/` | Destinatário |
| GET | `/gestao-biblioteca/reservas/` | Operador do balcão |
| GET | `/gestao-biblioteca/circulacao/relatorio/` | Operador, aceita `inicio`, `fim`, `local` e `formato=csv` |

Os formulários POST exigem sessão e CSRF. As vistas privadas impedem a reutilização por cache. Datas inválidas ou localizações fora do âmbito devolvem HTTP 400 no relatório.

## Instalação, validação e recuperação

1. Antes de intervir numa base existente, suspenda escritas e confirme o restauro da base e dos volumes numa instalação isolada conforme o [guia de operações](operacoes.md). Registe versão, contagens, regras e contratos abertos. Reveja `python manage.py migrate --plan` antes de aplicar `python manage.py migrate` no ambiente autorizado.
2. No código, `PHYSICAL_LOANS_ENABLED`, `PHYSICAL_RESERVATIONS_ENABLED` e `CIRCULATION_NOTICES_ENABLED` são falsos. Reservas exigem os dois primeiros. Para ensaios isolados, os testes usam `override_settings` e grupos fictícios. Uma activação institucional exige revisão das regras, autorizações, privacidade, retenção, horários e frequência do processamento.
3. Execute `python manage.py test circulation catalog.test_availability` e a bateria completa em bases descartáveis. Use PostgreSQL para a disputa da última cópia. Confira os fluxos com teclado, ecrã estreito, dois leitores e operadores de grupos diferentes. Compare o CSV com as entregas e reservas conhecidas.
4. Em ensaio, execute `python manage.py process_circulation` duas vezes. Confirme a expiração, reatribuição e ausência de duplicados. Com avisos activos, o comando cria lembretes de proximidade, vencimento e atraso uma vez por prazo e evento. A fila também gera avisos internos de disponibilidade, cancelamento e expiração. Sem execução periódica, expirações e avisos podem ficar pendentes até novo processamento. Monitorize a última execução bem-sucedida e os erros antes de permitir utilização real.
5. Para suspender, interrompa a criação de novos pedidos, saídas e avisos. Preserve o serviço de devolução, os cancelamentos e os registos existentes. Antes de uma reversão reconcilie os exemplares atribuídos. Recuar para `circulation.0001_initial` elimina reservas, avisos e os dois campos. Ensaie essa reversão apenas numa cópia descartável. Em incidente, preserve alterações posteriores e restaure a versão correspondente dos dados e do código em isolamento. Verifique contagens, ocupação e acessos antes da reabertura.

O ensaio local cobre SQLite e PostgreSQL. A homologação com a Universidade e a publicação em produção permanecem pendentes.
