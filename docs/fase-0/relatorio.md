# Biblioteca Rovuma · Auditoria técnica e funcional

**Fase 0 · Universidade Rovuma · 13 de Dezembro de 2026**  
Referência: [`main` em 325e330](https://github.com/mergior-goriate/Biblioteca-Rovuma/commit/325e33064b147829caa03d5abb95029c69a3bb76) · [Inventário verificável](inventario.md) · [Plano de execução e recuperação](plano.md)

## Parecer para decisão

**Manter o sistema e avançar por incrementos. Não abrir ainda o empréstimo físico externo.** A aplicação já resolve a identificação dos leitores, o inventário, a consulta presencial, o empréstimo digital e o acesso a documentos. Para permitir saídas físicas falta uma regra comum que impeça duas utilizações simultâneas do mesmo exemplar, sem confundir uma indisponibilidade temporária com a retirada de uma obra do catálogo.

Recomendo aprovar primeiro o pacote **1A — estabilização e regras de disponibilidade**. Inclui isolar o erro da suite PostgreSQL, confirmar o suporte do volume para carregamentos e definir as políticas físicas com a biblioteca. Não autoriza empréstimos reais, multas ou alterações de produção.

| Evidência | Resultado | Leitura correcta |
|---|---|---|
| Base auditada | 426 ficheiros, 30 modelos próprios, 21 migrações próprias, 74 padrões de URL | O [PR #31](https://github.com/mergior-goriate/Biblioteca-Rovuma/pull/31) está integrado. O [PR #32](https://github.com/mergior-goriate/Biblioteca-Rovuma/pull/32) de identidade FC estava separado na verificação inicial. |
| SQLite local | 82 métodos; 79 sem erro, 3 afectados, 4 erros | Dois formatos falham como subtestes do mesmo método. |
| PostgreSQL 17.12 local | 82 métodos; 74 sem erro, 8 afectados, 9 erros | Quatro erros de ficheiros comuns ao SQLite e cinco de ligação fechada. Compatibilidade **parcial**. |
| Interface | Oito páginas em 390 px sem extravasamento horizontal; o ensaio completo parou em 1280 × 550 | O resultado móvel dirigido não substitui a suite completa. |
| Integrações científicas | 65 entradas no directório; 23 classificadas como API, mais 3 condicionais | Não são 65 motores de pesquisa nem 26 serviços confirmados em funcionamento. |
| Homologação e produção | Não verificadas | Sem acesso a dados reais, alterações de infraestrutura, migrações remotas ou testes contra o ambiente alojado. |

## 1. Método e limites

A auditoria usou uma extracção da árvore Git `e6a3298ec9a75529ba7bb339ec69ceb21f9b19bc`, não a pasta de trabalho com alterações de outros pedidos. Foram levantados módulos, modelos, relações, migrações, formulários, vistas e rotas, comandos, serviços, templates, recursos, CI, documentação e operações. Análise sintáctica dos 93 ficheiros Python, carregamento dos 64 templates (62 HTML e 2 de texto), verificação de sintaxe dos sete scripts JS/MJS próprios e testes dirigidos dos fluxos. Os 203 ficheiros de fornecedor em `static/vendor` foram inventariados como dependências, não sujeitos a revisão linha a linha.

Leitura dos estados: **implementado** significa que há código funcional observável, não certificação de produção. **Parcial** indica falta de algum requisito ou de integração de ponta a ponta. **Ausente** significa que não foi encontrado um fluxo próprio nesta revisão. **Não verificado** aplica-se ao ambiente, credenciais, permissões institucionais ou execução não demonstrada. A evidência por método de teste está no inventário. A revisão de segurança é defensiva e documental; não é um ensaio de intrusão ou uma certificação jurídica.

## 2. Arquitectura existente

A aplicação é um monólito Django modular com processamento de documentos separado. As páginas são geradas no servidor. Não há motivo técnico demonstrado para mudar a stack ou separar cada módulo num serviço.

| Componente | Responsabilidade e contratos a preservar |
|---|---|
| `rovuma` | Configuração, URLs, WSGI, correio por Resend. Django 5.2.19, Python 3.12, psycopg, SQLite em desenvolvimento e PostgreSQL no alojamento. WhiteNoise serve os recursos estáticos. |
| `accounts` | Utilizador personalizado, sessões, inscrição, activação, importação, credenciais, permissões e convites. Formulários e serviços partilham as regras de acesso. |
| `catalog` | Acervo, edições, unidades, consultas locais, importação CSV, referências e descoberta externa. `availability.py` distingue a existência de formatos consultáveis; não controla ocupação física. |
| `documents` | Quarentena, ficheiros, licenças, trabalhos, publicação, empréstimo digital, métricas, índice textual e acesso por intervalos HTTP. |
| `reading` | Leitor PDF.js, página actual, marcadores, notas privadas e obras guardadas. A listagem e a exportação pessoal estão em `catalog/views.py`. |
| `management` e `audit` | Painel e fila filtrados por permissão; eventos com actor, área, acção, referência, detalhes e data. A gestão usa vistas distribuídas pelas aplicações, não um segundo catálogo. |
| Operação | Compose descreve Caddy, Gunicorn, PostgreSQL 17, despachante e processador. O fluxo remoto é opcional. Os scripts Railway de teste e de serviço diferem; um script no repositório não comprova um processo activo. |

**Fluxo documental.** O editor identifica a edição e a autorização, abre uma transferência, envia partes e confirma o ficheiro. A conclusão usa uma ligação física no volume privado, cria a versão, licença e trabalho. O despachante coordena a verificação e a conversão. O trabalhador valida o formato, usa ClamAV e, quando aplicável, LibreOffice. A conclusão técnica não equivale a publicação: há revisão editorial e a versão publicada anterior passa ao histórico. O PDF e o original são servidos por vistas com autorização, não por uma pasta pública.

**Fluxo científico.** O catálogo interno pesquisa a base local. A página científica usa uma fonte por pedido, consulta remota ou índices OAI-PMH locais. A pesquisa é separada por rota, mas as consultas remotas síncronas ainda partilham a capacidade dos processos Web. Isolamento de rotas não é isolamento de recursos.

## 3. Inventário funcional face ao pedido

| Domínio | Implementado ou reutilizável | Parcial ou ausente |
|---|---|---|
| Contas | Cadastro, verificação pela equipa, importação CSV com pré-visualização, renovação, suspensão, reactivação, correcção justificada, activação de uso único, recuperação e alteração de senha, convites e gestão de grupos por comandos. | Campos de identidade institucional existem, sem autenticação federada confirmada. SMTP/Resend configuráveis, entrega real não ensaiada. |
| Acervo | Obras, autores, assuntos, palavras-chave, colecções publicáveis, edições, capas privadas, identificadores, direitos em texto e estados de publicação. Pesquisa por título, subtítulo, autor, assunto, palavra-chave e identificador; filtros de ano, idioma, tipo, colecção e formato. | Tipologia e autoridade bibliográfica incompletas. Histórico editorial e eventos não constituem versões completas de cada metadado. |
| Inventário | Unidade, sala, estante, prateleira, conservação, inventário único e estados de consulta local, manutenção, indisponível ou retirado. Pesquisa administrativa, abertura e fecho de consulta no recinto. | Sem saída física, renovação, fila, reserva, atraso, notificações de circulação, penalizações ou política física. Exemplares catalogados não equivalem a exemplares livres agora. |
| Empréstimo digital | Política por versão publicada em modo de leitura, autorização, lugares, 1–90 dias, requisição, expiração e devolução. Livro/manual: exclusividade por obra; restantes: lugares da política. | Não generalizar estes registos a cópias físicas. Não há lista pessoal completa de contratos físicos e digitais nem histórico unificado. |
| Leitura | Pesquisa no PDF, navegação, zoom, progresso, marcadores, notas por página e versão, caderno pesquisável e TXT, continuação da leitura, temas, perfil e lista de obras guardadas. | Guardar existe no servidor; a ficha não apresenta a acção. Faltam listas nomeadas, preferências de privacidade e notificações, histórico de pesquisa e recomendações. |
| Documentos | PDF, DOCX, ODT e TXT, retoma, limpeza, fila, falhas, repetição, pré-visualização, autorização, revisão, histórico, consulta parcial e original quando permitido. | Validação operacional pendente no volume e processador finais. A conversão é um serviço editorial, não uma ferramenta pública de formatos. |
| Pesquisa integral | `index_document` extrai texto autorizado. A opção OCR usa Tesseract e Poppler, até 50 páginas. Pesquisa exclui versões sob política de empréstimo, mesmo para quem tem empréstimo activo. | Não há índice semântico ou ordenação por relevância demonstrada. OCR real, capacidade e política de excertos por confirmar. |
| Repositório | Reutilizar edições, autores, unidades, originais, licenças, revisão, versões e exportação JSON. O directório inclui ligação para um repositório da Universidade. | Sem depósito académico por autor, fluxo de pareceres do depósito, embargo, licenças CC estruturadas, registo de identificadores persistentes ou servidor OAI-PMH próprio. Uma ligação não é uma integração bidireccional. |
| Bibliografia | RIS, BibTeX e APA textual preliminar por edição; usa dados presentes, campos de artigo/tese e DOI ou URL. | Não certificar APA 7 completa. Faltam Vancouver, Harvard, IEEE, Chicago, ordem autoral explícita, validação de lacunas, importação de referências, projectos, pastas e exportação de conjuntos. |
| Área académica | Hierarquia, associação de obras, vínculos por função, filtros, área pessoal e edição de associações por coordenador ou chefe no seu âmbito. | Não há entidade explícita para cada faculdade/curso, papéis completos de investigador e bibliotecário responsável, ou âmbito transversal em todos os módulos. |
| Aprendizagem | Disciplinas, anos curriculares e obras associadas podem servir de base. | Sem catálogo de cursos com inscrição, aulas, módulos, progresso, avaliação, gestão de participantes ou certificados. Categoria curricular não é curso ministrado. |
| Administração | Obras, estados, consultas abertas, unidades, fila, credenciamento, actividade, pedidos de leitura e de descarregamento nos últimos 30 dias, auditoria e inventário. | Faltam gráficos e séries filtráveis, leitores únicos, relatórios CSV/PDF de circulação, aquisições, doações, histórico de conservação, crescimento e saúde de fontes. |
| Comunicação | Mensagens de interface, convites, activação e recuperação. | Sem central persistente com preferências, estados de entrega, prevenção de duplicados e notificações por vencimento ou reserva. |
| IA | Não identificado assistente integrado. Pesquisa textual e notas são componentes reutilizáveis, não IA. | Todas as funções de IA necessitam de política, autorização por fonte, referências verificáveis, controlo de custos e possibilidade de desactivar. |
| API | Pedidos JSON internos de transferência e leitura; exportação editorial de metadados JSON com campos DC. | Não há contrato REST institucional versionado, OpenAPI, servidor OAI-PMH ou autenticação oficial com o portal académico. |

### Cobertura dos tipos e metadados

`Work.Kind` tem seis valores: livro, manual, manuscrito, trabalho académico, artigo e outro. O formato digital é uma característica de acesso, não necessariamente um novo tipo de obra. Teses, dissertações e monografias podem usar trabalho académico e uma descrição textual, sem distinção controlada. Artigos têm revista, volume, número e páginas; isso não equivale à gestão de fascículos.

Faltam categorias próprias para enciclopédias, dicionários, revistas, periódicos, jornais, relatórios, actas, documentos institucionais, mapas/atlas, multimédia, material didáctico e arquivo histórico. Colecção especial pode ser uma classificação de colecção. Uma categoria multimédia não deve, por si só, permitir ficheiros adicionais na quarentena.

`Identifier` aceita pares esquema/valor, incluindo ISBN, ISSN, DOI, Handle e URI; não se encontrou validação transversal específica de cada esquema. Editora e instituição são texto em `Edition`. A importação de acervo valida até 500 linhas e 250 000 bytes, pré-visualiza e confirma o conteúdo; reaproveita rascunhos por título/idioma e edições por atributos exactos. Não resolve homónimos nem substitui reconciliação por identificador. A exportação JSON percorre edições publicadas e monta a lista em memória.

## 4. Dados, integridade e migrações

| Relação | Garantia observada | Implicação |
|---|---|---|
| Obra → edição → exemplar → localização | Inventário único, relações protegidas; uma consulta aberta por exemplar por restrição condicional. | Uma segunda tabela de empréstimos não participa nessa restrição. Serializar operações sobre o mesmo exemplar. |
| Obra ↔ autores, assuntos, colecções e unidades | Relações muitos-para-muitos. Índices por estado/título, tipo/idioma e ano/obra. | Preservar as chaves e os filtros. Registar ordem de autoria antes de exigir fidelidade bibliográfica. |
| Edição → documento → versão | Documento por edição; restrição de versão publicada e de publicação com páginas e hash. Trabalho, licença, política e índice ligados à versão. | Não alterar bytes de versões existentes para resolver um problema de metadados. |
| Utilizador ↔ versão | Progresso único; nota e marcador únicos por utilizador, versão e página. Guarda de obra por utilizador/obra. | Nunca migrar notas de uma edição para outra apenas por coincidência de página. |
| Política → empréstimos digitais | Validação de prazo e lugares; índice política/prazo; requisição em transacção com bloqueios. | Validar concorrência real em PostgreSQL, não apenas em SQLite. |
| Unidades e fontes | Vínculo único por utilizador/unidade/função; registo científico único por fonte e identificador; cursor por fonte. | Um DOI presente em duas fontes ainda pode originar dois resultados. Preservar a proveniência ao agrupar. |

Foram observadas **42 tabelas SQLite** após instalação limpa, incluindo tabelas Django e de associação. As 21 migrações da aplicação são 2 de contas, 10 de catálogo, 4 de documentos, 3 de leitura e 2 de auditoria. Não foi detectada divergência de modelos. A migração `catalog.0006` corrige publicações sem formato e tem reversão de dados vazia: recuar o esquema não repõe automaticamente os estados anteriores. Esta constatação não autoriza modificar migrações passadas.

## 5. Permissões e protecção de dados

| Perfil ou controlo | Comportamento observado |
|---|---|
| Anónimo | Entrada, pedido de registo, activação e recuperação. Catálogo, leitura e administração exigem autenticação e condições adicionais. |
| Estudante | Conta activa, número institucional e credencial válida. Progresso, notas, marcadores e empréstimos são pessoais. |
| Bibliotecário | Grupo com gestão de acervo, credenciamento e visualização de eventos nas áreas permitidas. Não inclui correcção do número. |
| Administrador | As anteriores mais correcção de número. A verificação da aplicação usa permissões explícitas directas ou de grupo. |
| Técnico e correcção | O grupo técnico não recebe permissões editoriais pelo mapa actual. O grupo de correcção tem apenas a capacidade específica; utilizadores podem combinar grupos. |
| Coordenador e chefe | Na vista de associação de obras, o âmbito abrange a unidade atribuída e descendentes. Só obras publicadas são seleccionáveis; associações não publicadas são preservadas. Exige também acesso base ao portal. |
| Docente ou investigador | Docente é um vínculo académico, não um perfil autónomo de acesso ao portal. Investigador não figura nas quatro funções de vínculo. |
| Auditor | Ver eventos requer `audit.view_event`; as áreas visíveis dependem de permissões editoriais ou de credenciais. Não pressupor visibilidade integral de todos os eventos técnicos. |

Há middleware CSRF e de versão de sessão, tokens de activação com expiração, recuperação via endereço validado, controlo de tentativas por âmbito e endereço pseudonimizado, cabeçalhos de não armazenamento para sessões autenticadas e separação de recursos públicos e ficheiros privados. O acesso ao PDF volta a validar o utilizador e a versão; o percurso editorial tem requisitos próprios. O modo só leitura não impede guardar bytes já recebidos.

**Verificações pendentes antes de usar dados reais:** testar a configuração HTTPS e o proxy no ambiente autorizado; restringir registos de ligações de activação, termos de pesquisa e notas; documentar prazos de retenção dos lotes não confirmados, tentativas, eventos, empréstimos e cópias; confirmar responsáveis, permissões acumuladas e desvinculação. O lote de estudantes apaga o conteúdo após confirmação, não demonstrando por si só limpeza de lotes abandonados. Validar escape de cada novo campo e CSRF das operações de escrita. Não se consultaram segredos nem dados institucionais. Referência de implantação: [lista de verificação do Django 5.2](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/).

## 6. Experiência, acessibilidade e desempenho

- O portal e a gestão têm entradas distintas, temas claro/escuro, navegação responsiva e controlos de teclado. O leitor agrupa navegação, zoom, pesquisa, notas e transcrição. No ensaio móvel dirigido, as oito páginas verificadas não ultrapassaram 390 px.
- No Chrome local, o último link administrativo focado ficou com 99,09% de visibilidade no ecrã de 1280 × 550. Confirmar com teclado, fontes do sistema e ampliação antes de decidir se a correcção é de CSS ou do ensaio. Não relaxar a asserção apenas para obter aprovação.
- A ficha já não contém o botão de guardar, embora o servidor, a mensagem de lista vazia e parte do README pressuponham a acção. O ensaio de navegador verifica deliberadamente a ausência. A equipa deve decidir a experiência pretendida antes de restaurar o botão.
- Para ligações lentas, manter paginação, capas compactas, carregamento retomável e pedidos parciais; medir bytes até à primeira página, latência p95 e custos em dados móveis. Falta validação com leitor de ecrã, ampliação, rede limitada e equipamento de baixo custo.
- `icontains`, junções e `distinct` devem ser medidos com um acervo representativo. A listagem pessoal corta leituras em 50 e marcadores em 100. Medir consultas por página, exportação em memória, pré-carregamento de unidades e limites de resultados antes de acrescentar índices ou serviços.
- `UsageCount` soma aberturas do leitor e pedidos GET autorizados de descarregamento por versão/dia. Não mede pessoas únicas, conclusão de leitura ou transferências concluídas. Não somar pedidos de intervalos PDF a essas contagens.

## 7. Divergências documentais

O README ainda propõe CSV, APA, OCR e indicadores como trabalho futuro, embora haja implementação parcial ou funcional nas secções posteriores e no código. O diagrama de dados não acompanha todas as entidades de leitura, unidades, empréstimos e colheita. A instalação descrita em Novembro e os ficheiros em `docs/resultados` são evidência histórica, não telemetria actual. O manual do bibliotecário, os guias de operações e arquitectura podem ser ampliados. Não se identificaram manuais completos autónomos para estudante, API, privacidade e matrizes de permissões institucionais.

**Próxima leitura:** [fontes científicas, testes e inventário](inventario.md) e [riscos, decisões, fases e reversão](plano.md).
