# Plano de execução e recuperação

**Para aprovação · Fase 0 · 13 de Dezembro de 2026**  
[Relatório](relatorio.md) · [Inventário e resultados por teste](inventario.md)

## 1. Problemas a resolver por ordem de decisão

**P0** impede dar como validado o fluxo afectado. **P1** exige decisão antes do piloto do módulo. **P2** é melhoria planeada. A prioridade é operacional; não representa uma classificação de vulnerabilidades.

| Ref. | Facto ou risco | Acção e prova de fecho |
|---|---|---|
| P0.1 | A suite PostgreSQL tem uma falha dependente da ordem na classe de pesquisa. | Reproduzir o teste de resposta parcial isolado, com os restantes e em ordem inversa. Verificar fecho único da resposta, ligação e isolamento transaccional. Exigir sucesso nos dois motores e acrescentar CI PostgreSQL. |
| P0.2 | O ambiente Windows recusa a ligação física usada ao concluir o carregamento. | Ensaiar no mesmo tipo de volume da instalação, com dados fictícios e teste de retoma, falta de espaço, erro e repetição. Só desenhar alternativa se o destino a exigir, preservando atomicidade, hash e limpeza. |
| P0.3 | A existência de um exemplar local não significa disponibilidade imediata. `catalog/availability.py` e `with_formats` verificam formato; `LocalConsultation` trata apenas ocupação em sala. | Antes de qualquer saída, separar elegibilidade, ocupação e visibilidade. Duas transacções simultâneas devem resultar numa única atribuição, conservando a obra pesquisável quando temporariamente ocupada. |
| P0.4 | Não há prova de cópia restaurável, configuração do processador e operação com dados reais para esta revisão. | Antes de alterar uma base persistente, exigir cópia verificada e restauro isolado. Antes de publicação real, validar as assinaturas, o fluxo integral e a autorização de leitura no destino. |
| P1.1 | A tipologia não cobre todo o pedido. Para livros/manuais a regra de empréstimo digital depende do tipo da obra. | Fazer uma matriz tipo × formato × política e testes de regressão da exclusividade antes de acrescentar novos tipos. |
| P1.2 | Identificador livre e reaproveitamento de rascunhos por título/idioma podem confundir edições homónimas. | Pré-visualizar conflitos por identificador normalizado e exigir resolução humana. Não unir obras ou reescrever valores históricos automaticamente. |
| P1.3 | O âmbito académico actual controla associações, não todos os direitos institucionais. | Aprovar a matriz actor × operação × unidade e testar unidades irmãs, descendentes, utilizador sem vínculo e revogação durante a sessão. |
| P1.4 | A navegação de altura reduzida não atingiu a visibilidade total no Chrome local. A guarda de obras tem servidor, mas não botão na ficha. | Repetir o ensaio com teclado e ampliação. Decidir com a biblioteca se a guarda regressa e alinhar interface, teste e manual. |
| P1.5 | Quotas por fornecedor não são coordenadas por todos os trabalhadores; consultas e falhas externas têm pouca telemetria. | Medir por fonte, limitar concorrência global e respeitar instruções de espera. Testar indisponibilidade sem degradar o catálogo. Não registar texto de pesquisas ou segredos nas métricas. |
| P1.6 | O modelo de permissões, retenção e tratamento de dados pessoais não está documentado para circulação, recomendações e IA. | Obter política institucional, prazos de conservação e canais autorizados. Não activar multas, IA externa, certificados, registo DOI ou SSO por omissão. |
| P2.1 | As contagens diárias não representam utilizadores únicos. Exportações grandes e consultas textuais podem ficar dispendiosas. | Definir dicionário de indicadores; medir planos SQL, memória, duração e volume antes de escolher índices ou filas adicionais. |
| P2.2 | O diagrama e a lista pública de pendências misturam funcionalidades existentes com propostas. | Actualizar manuais, esquema lógico e critérios de aceitação no PR de cada módulo, com data e versão verificadas. |

## 2. Próximo pacote proposto: Fase 1A

**A decisão solicitada é para 1A, não para as oito fases de uma só vez.** Começar pela validação da base técnica e pela regra de disponibilidade. Não se recomenda introduzir novas tabelas persistentes no primeiro PR de diagnóstico.

1. **PR de testes:** reproduzir o ciclo de vida do streaming no PostgreSQL e separar falhas do ambiente de carregamento. Incluir a suite Django com PostgreSQL 17 no CI, sem retirar SQLite nem os trabalhos do processador. Não usar credenciais da Universidade.
2. **PR de disponibilidade:** distinguir “há exemplar para consulta”, “livre agora”, “em consulta”, “reservado”, “emprestado”, “manutenção” e “indisponível/retirado”. Antes de haver circulação externa, só mostrar estados comprovados pelos dados existentes. As vistas pública e administrativa devem consultar a mesma regra. Não exibir a identidade de quem ocupa o exemplar.
3. **Decisão institucional:** confirmar a unidade-piloto; materiais que podem sair; funcionários que autorizam; elegibilidade de estudantes, docentes e investigadores; número máximo, duração, calendário de fecho e fuso Africa/Maputo; regras de renovação; âmbito da fila e prazo de levantamento; retenção, canais e responsáveis. Sem decisão, manter apenas a consulta presencial actual.
4. **Saída de 1A:** teste em simultâneo com a última cópia, prova de que a publicação não regressa a rascunho por ocupação, lista de resultados por ambiente, riscos pendentes e aprovação da equipa bibliotecária. Se o risco for de infraestrutura, exigir evidência da plataforma-alvo, não apenas um teste simulado.

### Continuação da Fase 1, após revisão

| Pacote | Dependência e desenho incremental | Aceitação mínima | Esforço |
|---|---|---|---|
| 1A · Estabilização | CI em dois motores, volume, regras de ocupação, política escrita. | Cobertura verde no ambiente suportado, consulta local explícita, matriz assinada. | 5–9 dias-pessoa |
| 1B · Metadados | Acrescentar tipos e autoridades por campos opcionais, sem remover códigos actuais. Separar categoria, formato, licença e elegibilidade. | Importação antiga preservada, conflitos apresentados, referências sem invenções, reversão ensaiada. | 8–15 |
| 1C · Circulação externa | Depois de 1A e dos tipos necessários de 1B. Registo por exemplar, leitor, operador, datas e política aplicada. | Entrega, devolução idempotente e renovação auditadas, bloqueio de conflito com consulta e duas saídas simultâneas. | 12–20 |
| 1D · Reservas e avisos | Contratos estáveis e política de fila. Reservar por obra/edição segundo decisão; atribuir cópia só no momento acordado. | Ordem determinística, desistência, expiração e reatribuição; sem notificações duplicadas. | 10–18 |
| 1E · Área pessoal e relatórios | Depois de 1C/1D. Histórico privado, atrasos e exportação por âmbito. | Conferir totais, privacidade, acessibilidade, documentação e restauro em homologação. | 6–10 |

**Desenho proposto, sem implementação nesta fase.** Manter `LocalConsultation` para o recinto e `DigitalLoan` para versões. Introduzir empréstimo físico separado, com unicidade de empréstimo aberto por exemplar. Para proteger também a consulta presencial, os dois fluxos têm de bloquear a mesma linha `Copy` em transacção, revalidar estado, credencial, política e ocupação e escrever o evento antes de confirmar. Uma restrição única por tabela não resolve conflitos entre tabelas. Definir ordem de bloqueio comum para reservas e devoluções. Testar com ligações PostgreSQL independentes.

Guardar no contrato o prazo aplicado, sem reescrever empréstimos anteriores se a regra mudar. Começar com notificações internas, um identificador por evento/destinatário/canal e envio após confirmação. Uma nova tentativa deve respeitar a chave de idempotência. Atraso não implica multa. Dados de circulação não devem surgir em pesquisa pública ou em relatórios de outros departamentos.

## 3. Sequência global, complexidade e dependências

Estimativas iniciais em **dias-pessoa de engenharia**, não prazos de calendário. Incluem desenvolvimento, testes e documentação básica; excluem espera por aprovações, licenças, migração de acervo real, revisão jurídica, formação e compra de infraestrutura. Refinar cada intervalo com o âmbito e dados de um piloto. Trabalhos transversais de segurança, acessibilidade e recuperação são exigidos desde a primeira entrega.

| Fase | Entrega delimitada | Dependências e critério de revisão | Complexidade / estimativa |
|---|---|---|---|
| 0 | Relatório, inventário, evidências e plano. | Revisão técnica e validação das prioridades pela biblioteca. | Documentação submetida |
| 1 | Acervo e circulação, conforme pacotes acima. | Política formal e base técnica estável. Aprovar cada pacote por separado. | Alta · 41–72 |
| 2 | Primeiro depósito de uma unidade, revisão, licença, embargo, versão preservada, DC, JSON/XML, fornecedor OAI-PMH. | Tipologia e âmbito. Demonstrar embargo em todos os canais, retiradas e retomada da colheita; identificadores apenas com mandato. | Muito alta · 35–60 |
| 3 | Pesquisa por campos e filtros, fusão com proveniência e regras de quota, indexação e OCR. | Rever fontes actuais antes de novos adaptadores. Primeiro duas fontes; medir latência, falhas e precisão. Não confundir metadados com acesso integral. | Alta · 24–45 |
| 4 | Projectos, listas, importação, organização e exportação; APA 7, Vancouver, Harvard, IEEE e Chicago. | Metadados e autores ordenados. Exemplos validados por bibliotecários, casos incompletos e ida/volta RIS/BibTeX. | Alta · 22–40 |
| 5 | Piloto de curso, instrutor, módulos, recursos, inscrições, progresso e avaliações. | Vínculos e direitos de mídia. Autorizar publicação por unidade e reservar certificação a regulamento próprio. | Muito alta · 35–65 |
| 6 | Piloto de assistência desligável com fontes autorizadas e citações por página. | Índice validado, política de dados e orçamento aprovados. Revalidar acesso na recuperação e na resposta; recusar sem evidência, distinguir inferência; medir custos e testar revogação. | Muito alta · 25–50 para piloto |
| 7 | Indicadores por unidade e período, relatórios, doações, aquisições e conservação. | Recolher eventos definidos desde a fase 1. Reconciliar amostra manual, separar leitores únicos, pedidos e circulação. | Alta · 25–50 |
| 8 | API versionada, OpenAPI, interoperabilidade, federação de identidade, acessibilidade e desempenho. | Contrato e ambiente oficial de identidade, dados de ensaio, limites e autorização por âmbito. Não substituir contas existentes. | Alta · 20–45 sem espera externa |

A estrutura de faculdades, responsáveis, papéis e preferências é transversal: definir o mínimo para o piloto em 1A; corresponder autores e revisores em 2; ampliar disciplinas e instrutores em 5. Não esperar até à fase 7 para restringir o acesso por unidade.

## 4. Testes, publicação e recuperação

### Condição de entrada

- Fixar o SHA de origem, trabalhar em ramo dedicado e confirmar a situação dos PRs pendentes. Registar requisitos, responsável, dados afectados e plano de reversão. Nunca reutilizar números de migração sem verificar a ponta de cada aplicação após integração de outros PRs.
- Para bases persistentes, obter autorização e cópia coerente da base e dos ficheiros privados. Validar o restauro antes da alteração. Não ensaiar em produção. Usar dados fictícios ou anonimizados com autorização.
- Definir janela, responsável por interrupção, tempo máximo de indisponibilidade e perda aceitável de dados. Sem estes valores não prometer objectivos de recuperação.

### Matriz mínima de aceitação

| Área | Prova exigida em cada entrega relevante |
|---|---|
| Aplicação | `python manage.py check`, `python manage.py makemigrations --check --dry-run`, plano de migração, instalação limpa, actualização de cópia isolada e `python manage.py test` em SQLite e PostgreSQL. |
| Acesso | Anónimo, suspenso, expirado, titular, outro leitor, técnico, editor, credenciamento, correcção, coordenador, unidade irmã e papéis acumulados. Confirmar negações e ausência de alterações indevidas. |
| Integridade | Dois operadores com o último exemplar, disputa entre reserva e consulta, dupla devolução, prazos em mudança de dia, duplicados CSV e retoma após erro. |
| Ficheiros | Interrupção/retoma, espaço e permissões do volume, formatos aceites e recusados, análise e conversão isoladas, revisão, leitura HTTP 200/206, intervalo inválido 416, devolução e retirada. |
| Integrações | Respostas simuladas com atraso, 429, 5xx, XML/JSON inválido, página repetida e fonte indisponível. Confirmar que o catálogo responde e que a indisponibilidade não se confunde com zero resultados. |
| Interface | Teclado, foco visível, leitor de ecrã, ampliação, temas, telemóvel de baixo custo, rede lenta e navegação administrativa em janela baixa. |
| Desempenho | Registar número de consultas, p50/p95, memória, taxa de erro e atraso das filas, antes e depois. Cargas autorizadas somente num ambiente isolado. |
| Homologação | Validar com bibliotecário, representante dos leitores e administração técnica; anexar evidências sem dados pessoais. Rever alteração e documentação antes de qualquer implantação separadamente autorizada. |

### Procedimento de recuperação

1. Seguir [operações](../operacoes.md) e [rotina de cópia](../../ops/backup.sh) conforme a topologia real. Em Compose, coordenar os escritores e a fila, copiar PostgreSQL e armazenamento privado de forma coerente e registar o identificador do snapshot Restic. O procedimento exclui transferências em curso. Manter segredos de recuperação em canal separado.
2. Restaurar numa rede e volumes vazios. Validar integridade, contagens, relações, inventários, saldos de circulação, amostras SHA-256, acesso autorizado e negado, leitura 206 e criação de novo documento fictício. Testar o tratamento da fila restaurada e a perda esperada de transferências parciais, sem reenviar comunicações reais.
3. Ensaiar a versão candidata na cópia. Preferir migrações aditivas, preenchimento por lotes e activação gradual. Documentar como desactivar novas escritas sem ocultar obrigações de devolução abertas.
4. Em falha, suspender as operações afectadas e reconciliar eventos posteriores ao snapshot. Reverter código apenas quando compatível com o esquema; de outro modo restaurar conjuntamente base e ficheiros no ponto aprovado. Não executar reversão destrutiva nem perder entregas ou devoluções já registadas.
5. Medir tempos e perda efectiva; recolher aprovação para reabertura. Verificar os processos novamente. Guardar evidências e actualizar manuais e matriz de estado.

## 5. Estado da decisão

**Fase 0 entregue para revisão. Fases 1–8 não iniciadas.** O primeiro pedido de aprovação é limitado ao pacote 1A. Não inclui alterar PostgreSQL institucional, Railway, certificados, credenciais, integração de identidade ou disponibilizar o serviço em produção.
