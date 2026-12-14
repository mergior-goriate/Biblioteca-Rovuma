# Auditoria técnica e funcional da Biblioteca Rovuma FC

**14 de Dezembro de 2026** · [Revisão examinada](https://github.com/mergior-goriate/Biblioteca-Rovuma/commit/fe8ffcd744270efe80853d3707ed1551da0974d4) · [Inventário de rotas, tabelas e testes](inventario.md) · [Plano de execução](plano.md)

## Decisão

Manter a homologação. A revisão examinada coincide com a árvore da main e com a publicação de teste confirmada pelo Railway. A auditoria não autoriza produção. O principal bloqueio é a ausência de evidência de restauro da base e dos originais do mesmo instante. Nos dois volumes de teste, o painel indicou «Sem Backups». A consulta anterior ao Neon não identificou a base da Biblioteca. Isto não exclui uma cópia externa gerida pela equipa.

## Arquitectura e dados

O projecto é uma aplicação Django 5.2 com 13 aplicações de domínio, páginas renderizadas no servidor e JavaScript para o leitor, tema e carregamentos. Gunicorn serve a aplicação. WhiteNoise serve recursos estáticos. O esquema Compose prevê proxy, PostgreSQL, despachante e processador isolado. O arranque de teste no Railway difere do Compose. A existência de um comando não comprova que esteja agendado.

1. A conta local ou institucional passa pelo controlo de sessão. A validade académica e as permissões determinam as operações. O catálogo consulta a base local mesmo quando os fornecedores científicos estão indisponíveis.
2. Work agrega autores, assuntos e colecções. Edition contém a descrição editorial e identificadores. Copy liga a edição a um local e inventário. Consultas, empréstimos e reservas partilham restrições de disponibilidade. Testes simultâneos confirmam exclusão no PostgreSQL.
3. Document identifica a edição digital. Upload, Version e Job separam recepção, conversão e publicação. Os binários ficam fora das tabelas. Progress, Bookmark e PageNote relacionam leitor e versão. Uma cópia só do PostgreSQL não recupera os ficheiros.
4. Deposit e Revision mantêm histórico, embargo, licença e resumo criptográfico. RepositoryText e SearchText são índices derivados. Source acrescenta autorização do assistente vinculada à versão e data do índice.
5. Project organiza referências privadas, anexos, anotações e histórico. Course organiza módulos e aulas. Enrollment e Completion separam inscrição e progresso. Certificate regista emissão e revogação.
6. Event regista actos administrativos. Activity agrega eventos diários por visitante pseudonimizado e versão. Operation documenta o trabalho de acervo. ApiKey mantém o resumo da chave e versão de sessão. O inventário anexo detalha 56 modelos e 38 migrações próprias.

## Cobertura dos 15 objectivos

«Validado» significa que o fluxo indicado tem interface, persistência, validação, controlo de acesso, documentação e evidência em desenvolvimento. «Parcial» indica limites de implementação ou dependências por validar. Todos os módulos abaixo integram a suite local com PostgreSQL. Nenhum recebe classificação de operacional em produção.

| Área | Implementado e evidência | Estado e limite |
|---|---|---|
| 1. Física | Localizações, exemplares, condição, consulta em sala, devolução e disponibilidade. ConcurrentConsultationTests e navegador. | Validado localmente. Falta reconciliação com o inventário real. |
| 2. Digital | Carregamento por partes, quarentena, revisão, versões, leitor PDF, notas, marcadores, pesquisa e descarga condicionada. LibraryTest e PrivateTransportTests. | Parcial no destino. Falta provar o ciclo integral de conversão e antivírus com assinaturas actualizadas no ambiente alvo. |
| 3. Catálogo | Metadados, autores, identificadores, capas, colecções, filtros, importação, fichas e exportações. CatalogueTest e navegador. | Fluxos principais validados em desenvolvimento. |
| 4. Empréstimos | Empréstimo digital por licença, regras físicas, renovações, atrasos, reservas, fila e avisos. RaceTests e ConcurrentTests. | Parcial. Empréstimos físicos e reservas estão desligados no código. Testes usam configurações temporárias. |
| 5. Repositório | Depósito, revisão independente, publicação, versões, embargo, verificação de integridade e OAI-PMH. Deposits. | Validado localmente. Agendamento da verificação de integridade por confirmar. |
| 6. Pesquisa científica | Directório, metadados, pesquisa local e federada, deduplicação, recolha incremental e tratamento de falhas. ResearchTest, ScientificSourceTests e DiscoveryTests. | Parcial. Credenciais, cobertura e disponibilidade externa não certificadas. |
| 7. Laboratório | Projectos individuais, anexos, notas, pesquisa, histórico e pastas de leitura. LabTests. | Validado localmente com análise de anexos simulada em parte dos testes. |
| 8. Bibliografia | Importação, DOI, detecção de duplicados, estilos, exportação TXT, RIS, BibTeX e JSON. LabTests e leitor. | Validado localmente. Referências incompletas exigem revisão humana. |
| 9. Formação | Ofertas, materiais, multimédia, perguntas, progresso, gestão de participantes e certificados autorizados. CourseTests. | Parcial em homologação. Página acessível, sem cursos na selecção observada. |
| 10. Área pessoal | Painel, leituras, reservas, notificações, referências, cursos, histórico e preferências. CourseTests e Operations. | Painel visto em homologação. Entrega real de correio por confirmar. |
| 11. Assistente | Pesquisa semântica local, excertos, conceitos, comparação, estratégia, recomendações e métricas. AssistantTests. | Parcial. A conta de teste mostrou zero fontes. Limites de 12 documentos e 60 mil caracteres por documento. |
| 12. Administração | Unidades, membros, papéis, convites, credenciais, auditoria, doações, aquisições e conservação. OfficeTests e testes de âmbito académico. | Parcial. Operações registam intervenções sem actualizar automaticamente o estado do exemplar. Gestão de cursos tem coordenação global distinta da académica. |
| 13. Estatísticas | Período, gráficos, exportação PDF e CSV, estados e contagens de actividade. OfficeTests. | Validado localmente. Em homologação comprovou-se o redireccionamento anónimo. Falta conferir valores com sessão de gestão. |
| 14. Interoperabilidade | REST v1, OpenAPI, JSON, Dublin Core, OAI-PMH, chaves revogáveis e adaptador OAuth com PKCE. BridgeTests. | Parcial. Guia e OpenAPI acessíveis em teste, consulta anónima recusada. Fornecedor institucional simulado. |
| 15. Preservação | Versões, hashes, verificação de depósitos, cópia Restic para Compose e comandos de recuperação. | Parcial e bloqueante. Não foi demonstrado restauro conjunto dos volumes Railway. |

## Permissões e segurança

- accounts/access.py exige conta activa e considera número e validade para estudantes. A sessão é invalidada quando a versão da conta muda. A função administrativa depende das permissões atribuídas. O nome do grupo, por si, não confere poderes.
- O bibliotecário gere acervo e credenciamento. A correcção do número, circulação, revisão de depósitos, curadoria do assistente e certificação têm permissões distintas. O papel técnico vem sem permissões. A auditoria restringe as áreas por competência.
- catalog/academic.py limita a gestão académica de obras aos descendentes do responsável. learning/views.py permite a um instrutor gerir ofertas atribuídas e ao coordenador de cursos gerir todas. Não atribuir esse papel global a coordenadores departamentais que só devem gerir o próprio ramo.
- documents/views.py verifica cada acesso e aplica empréstimo ao leitor. A equipa editorial pode rever versões processadas. O depósito impede auto-aprovação. O laboratório verifica propriedade. Os ficheiros entregues ao navegador continuam copiáveis.
- O registo de utilização é pseudonimizado. A conservação proposta depende da execução de retention. Não há evidência de execução periódica. As exportações administrativas devem permanecer sob controlo de acesso.
- O ensaio de check --deploy com DEBUG desligado e configuração fictícia devolveu security.W005 e security.W021. O projecto limita HSTS ao host. Avaliar domínio, subdomínios e responsabilidade institucional antes de decidir inclusão e pré-carregamento. Não foram alterados cabeçalhos. Esta revisão não é uma certificação de segurança.

## Experiência e integrações

O navegador confirmou a pesquisa, páginas de obra, leitura, marcadores, colecções, exportação, administração, inventário e submissão para fila em 1440 × 900 e 390 × 844. O ensaio também reduz a janela administrativa. Há foco visível, ligação para saltar para o conteúdo, tema, transcrição do PDF e redução de movimento. Faltam ensaio com leitor de ecrã real, medição em rede móvel lenta e navegação com acervo volumoso. Sem cursos ou fontes autorizadas, o utilizador vê estados vazios e não consegue experimentar os fluxos principais.

O directório em catalog/research.py tem 65 entradas. São 23 marcadas API, 29 ligações externas, 7 de acesso variável, 4 por subscrição, uma institucional e uma que requer chave. discovery/providers.py selecciona 17 fontes para descoberta. SciELO Preprints, OAPEN e DOAB usam recolha local. CORE, BASE e OpenAlex têm configuração de chaves. O laboratório pode enviar um DOI à Crossref. A selecção de APIs externas transmite os termos de pesquisa. A pesquisa federada executa até três consultas externas em paralelo, mas aguarda os resultados. A pesquisa do catálogo permanece separada. A suite simula indisponibilidade e valida normalização de respostas. Não se testaram contratos pagos ao vivo.

## Funcionalidades não encontradas

Na árvore auditada não foi encontrado um agendamento integrado que comprove restauro conjunto periódico do Railway, um fluxo de pagamento e reconciliação contabilística das aquisições ou um painel de atribuição do papel global de cursos limitado por departamento. Não se deve confundir estas lacunas com fluxos existentes mas desligados, nem presumir que serviços fora do repositório não existem. Pagamentos não constam como requisito aprovado.

## Evidência da repetição local

| Verificação | Resultado |
|---|---|
| python manage.py check | Sem problemas |
| python manage.py makemigrations --check --dry-run | Sem alterações pendentes |
| python manage.py test --verbosity 2 com SQLite | 157 passaram, 4 ignorados por exigirem bloqueios de linha |
| Mesmo comando com PostgreSQL 17 | 161 passaram, incluindo as quatro corridas de concorrência |
| Migrações recentes sobre base sintética | Cópia verificada antes da transição, aplicação, reversão e reaplicação nos dois motores. Seis exemplares e relações de controlo preservados. Não foi ensaiada reversão de todas as migrações históricas. |
| ops/browser_smoke.py | Ambos os tamanhos passaram com contas e documentos fictícios |
| Processamento | Testes de fila, transportes, rejeição e formatos. As verificações de contentores da revisão anterior passaram no PR #46. Não se executou um antivírus real contra o acervo de homologação. |

Fontes de evidência de homologação são as verificações da sessão de 14 de Dezembro e o estado da publicação da revisão. Os acessos ao painel pessoal, cursos e assistente ocorreram após a fase 6. As verificações da API e do acesso anónimo administrativo ocorreram após a fase 8. A auditoria actual não modificou dados persistentes ou configurações remotas.
