# Central de notificações

O sino junto ao selector de tema abre a caixa pessoal. Estudantes usam `/notificacoes/` e gestores usam `/gestao-biblioteca/notificacoes/`. O número indica avisos por ler. Use os separadores Todas e Por ler para filtrar a lista. As preferências ficam abaixo da lista, inclusive quando a caixa está vazia. Marcar uma ou todas como lidas também actualiza o painel pessoal e o histórico de circulação.

## Preferências e privacidade

Os avisos de serviço são internos. Em Preferências de notificações pode autorizar o correio e, como estudante, novidades académicas. Ambas as opções começam desligadas e são partilhadas com o painel pessoal. O correio contém apenas um aviso genérico. Não inclui dados bibliográficos, decisões, credenciais ou ligações de activação. A entrega exige conta elegível, endereço verificado, consentimento e aviso ainda por ler. Convites ficam na caixa da conta pendente para consulta após activação. A entrega segura do convite de activação continua separada.

## Eventos

- Empréstimo físico ou digital registado. Na circulação física a regra define os dias de antecedência. Há avisos no próprio dia, em atraso e quando uma reserva está pronta.
- A aprovação, devolução, rejeição e publicação de uma versão avisam o autor. Na revisão, indique um motivo antes de rejeitar. A decisão impede a publicação e leitura do ficheiro dessa versão. O autor pode submeter outra versão.
- Novos cursos publicados e publicações do repositório dos últimos sete dias chegam aos estudantes inscritos nas novidades. Um credenciamento a vencer nos próximos sete dias gera um aviso próprio.
- Convites administrativos, mudança de estado, renovação, correcção de número e mudança de palavra-passe pelo formulário local geram avisos individuais.

## Instalação e recuperação

Antes de migrar uma base existente, valide uma cópia com restauro isolado. A migração repository.0003 acrescenta uma escolha de estado sem apagar dados. Execute migrate em homologação e confirme que versões rejeitadas nunca são servidas. Para voltar ao código anterior, interrompa decisões e verifique se existem versões rejected. Se existirem, mantenha a protecção de leitura e reconcilie essas versões antes de reverter. Sem versões rejeitadas, reverta a aplicação repository para 0002 e recupere o código anterior.

Em homologação configure `CIRCULATION_NOTICES_ENABLED=1`. Para envio autorizado configure também o transporte e `CIRCULATION_EMAIL_ENABLED=1`. Execute `python manage.py process_circulation --interval 300` num processo separado ou agende o comando sem intervalo. Valide duas execuções com caixa de teste. Desligar o envio mantém o histórico. Não reponha estados sending ou failed sem confirmar o resultado no fornecedor de correio.

## Integrações

A chave única de Notice combina destinatário e evento. A fila reserva cada envio por actualização condicional. O sinal interno circulation.queue.notice_created comunica apenas notice_id depois da confirmação da transacção. Apenas código previamente autorizado deve subscrever o sinal, validar o consentimento específico e garantir idempotência. Não há webhook externo nem garantia de reenvio do sinal. Os formulários usam POST com CSRF e limitam as alterações ao utilizador autenticado. Não foi criada uma API pública.
