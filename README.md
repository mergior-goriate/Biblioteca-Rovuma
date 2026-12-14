# Biblioteca Rovuma FC

O cadastro de estudante, o acesso administrativo e a recuperação de palavra-passe usam formulários adaptados ao telemóvel. Quem abre a recuperação pelo acesso administrativo pode regressar directamente à entrada da equipa.

[Menu de informações, ajuda e preferências do navegador](docs/atalhos-portal.md)

Em **Perfil → Editar nome e fotografia**, escolha um nome de apresentação e uma fotografia privada. [Guia de perfil](docs/perfil.md)

O Catálogo usa os mesmos cartões dos destaques da página inicial. A etiqueta verde **Livre agora** indica disponibilidade para consulta local.

[Central de notificações, preferências e operação](docs/notificacoes.md)

Em **Continuar a ler** e **Minhas leituras**, seleccione a capa ou o título para retomar a obra. A barra indica a posição da página no documento. Em **Perfil**, use **Painel pessoal e preferências** para ajustar as opções de leitura.

Em **Cursos e recursos**, seleccione **Meus cursos** para consultar as inscrições activas. O Assistente académico indica quantas fontes estão autorizadas e oferece acesso à pesquisa unificada quando não há fontes.

No menu lateral do estudante, seleccione **Painel pessoal** para consultar o seu progresso ou **Cursos e recursos** para explorar a oferta de formação.

O microscópio identifica o Laboratório académico e a lupa sobre um livro identifica a Pesquisa unificada. No Laboratório académico, os atalhos do cabeçalho dão acesso à pesquisa e, para estudantes, ao caderno de notas. Na Pesquisa unificada, abra **Fontes e acesso externo** para escolher as bases a consultar.

[Laboratório académico · referências, projectos e ferramentas de investigação](docs/laboratorio.md)

[Pesquisa unificada e indexação autorizada](docs/descoberta.md)

[Repositório institucional · depósito, revisão e OAI-PMH](docs/repositorio.md)

[Operações de circulação, políticas e relatórios](docs/operacoes-circulacao.md)

Ao actualizar uma instalação existente, execute `python manage.py migrate` para actualizar os dados das obras de demonstração. Se criou a obra adicional com `demo_rovuma` no SQLite local, volte a executar esse comando com as suas palavras-passe de demonstração para renovar a cópia local do PDF.

Biblioteca digital e catálogo do acervo físico da Universidade Rovuma. A aplicação reúne a pesquisa e a leitura de obras, a localização de exemplares e a gestão do acervo, dos documentos e do credenciamento de estudantes. O acesso é reservado a contas autorizadas.

**Ambiente de teste:** [Portal do leitor](https://biblioteca-web-teste.up.railway.app/portal/) · [Catálogo](https://biblioteca-web-teste.up.railway.app/catalogo/) · [Painel administrativo](https://biblioteca-web-teste.up.railway.app/gestao-biblioteca/)

## O que foi implementado

O [PR #10](https://github.com/MergiorGoriate/Biblioteca-Rovuma/pull/10) integrou no ramo `main` a interface actualizada do painel administrativo, incluindo o tema escuro e a navegação adaptada a telemóvel.

### Portal e catálogo

- Pesquisa por título, subtítulo, autor, assunto, palavra-chave ou identificador. O catálogo tem filtros por tipo, idioma, ano e formato, incluindo obras digitais, físicas ou disponíveis nos dois formatos.
- Página inicial com obras em destaque e a secção **Continuar a ler**. A ficha de cada obra apresenta edições, identificadores, modalidades de acesso digital e, quando aplicável, exemplares para consulta local.
- O catálogo pode ser filtrado pelas colecções publicadas pela biblioteca. Na ficha da obra, é possível descarregar a referência de cada edição em RIS ou BibTeX. Os estudantes podem guardar obras digitais ou físicas em **Minhas leituras**.
- Inventário físico com unidade, sala, estante e prateleira. No catálogo, **Consulta local** inclui exemplares ocupados. **Livre agora na biblioteca** mostra obras com pelo menos um exemplar livre no momento da pesquisa. A ficha apresenta o total e a situação de cada exemplar. A entrega é confirmada ao balcão, sem reserva automática.
- Leitor de PDF no navegador com navegação por página, ajuste de largura, pesquisa no texto quando disponível, marcadores e retoma da última página. **Minhas leituras** reúne o progresso e os marcadores do estudante.
- **Notas privadas por página.** No leitor, abra **Nota privada**, escreva até 2 000 caracteres e escolha **Guardar nota**. Pode editar ou apagar a nota sem afectar o marcador. Cada nota pertence ao estudante e à versão consultada.
- **Minhas leituras → Caderno de notas** permite pesquisar por texto ou título, voltar à página anotada e exportar todas as notas disponíveis ou apenas os resultados em TXT. O ficheiro inclui título, edição, página, data e nota, sem o conteúdo do PDF. As notas só aparecem enquanto a obra e a versão estiverem publicadas e o estudante tiver acesso. Um novo empréstimo da mesma versão volta a dar acesso às notas.
- No ambiente de teste, o portal e o painel têm uma interface adaptada a computador e telemóvel, com navegação por ícones e modos claro e escuro que guardam a preferência. As barras superiores de pesquisa ficam fixas durante a deslocação. No catálogo, os filtros ficam na barra superior e a barra de deslocação fica na extremidade direita da página.

### Painel administrativo

- Entrada própria em `/gestao-biblioteca/entrar/` e painel em `/gestao-biblioteca/`. As secções disponíveis dependem das permissões da conta. As ligações anteriores em `/gestao/` encaminham para o painel actual.
- Visão geral com contagens do acervo, da fila de documentos e do credenciamento. Os atalhos conduzem às listas correspondentes.
- Gestão de obras, edições, autores, assuntos, identificadores, capas, localizações e exemplares físicos. O inventário permite pesquisar por obra, localização ou número de inventário.
- Em **Obras e edições → Colecções**, a equipa bibliotecária pode criar e publicar colecções por curso ou disciplina. A associação é feita no formulário de cada obra.
- Pesquisa de obras pelo título, filtro por estado e acção **Nova obra**. A barra superior fixa no ambiente de teste mantém acessíveis a pesquisa, a mudança de tema, **Abrir portal** e **Sair**. Em telemóvel, os atalhos administrativos estão no **Menu administrativo**.
- Fila com estados de processamento e revisão, motivo de falha e opção de reagendar. O bibliotecário regista a autorização de uso, pré-visualiza o PDF, confirma a revisão e publica. Quando uma nova versão é publicada, a anterior passa para o histórico.

### Contas, acesso e auditoria

- Contas individuais para funcionários, com convites de activação e atribuição explícita de permissões editoriais, técnicas ou de correcção. Os estudantes entram com o número institucional, que é guardado como texto para preservar os zeros iniciais.
- Importação de estudantes por CSV com pré-visualização e erros por linha. O painel permite gerir a validade do credenciamento, emitir ligações de activação de uso único, suspender e reactivar contas. As correcções de número exigem permissão específica e justificação.
- Activação e alteração de palavra-passe, mensagens de validação nos formulários e recuperação pelo endereço previamente validado. A entrega de correio pode ser configurada por SMTP ou pela API do Resend. A alteração da palavra-passe e a suspensão invalidam sessões anteriores.
- Registo de acções administrativas e verificação da validade da conta e das permissões nos pedidos de leitura e descarregamento, incluindo pedidos parciais de PDF. No modo **Só leitura**, a aplicação bloqueia o descarregamento pela rota própria. Os bytes já entregues ao navegador podem ser copiados ou capturados.

### Documentos e infra-estrutura

- Carregamento de PDF, DOCX, ODT e TXT (UTF-8) em partes, com retoma de transferências e limpeza das transferências expiradas. Os ficheiros ficam em quarentena até à validação do formato e à análise antivírus. O processador converte DOCX, ODT e TXT em PDF para revisão.
- A aplicação usa Python 3.12 e Django, com SQLite em desenvolvimento local e PostgreSQL na instalação alojada. Os metadados ficam na base de dados e o acervo fica em armazenamento privado. O leitor usa PDF.js.
- A instalação via `compose.yaml` inclui PostgreSQL, Gunicorn, Caddy, um despachante e um processador sem rede. O ramo principal inclui também `compose.processor.yaml` para [instalar o processador num servidor separado](https://github.com/MergiorGoriate/Biblioteca-Rovuma/blob/main/docs/operacoes.md#processador-num-servidor-separado) e ligar o despachante a um gateway HTTPS autenticado. Nesse modo, o conversor trabalha sem rede e o actualizador de assinaturas ClamAV corre num contentor próprio.
- O procedimento de cópia e restauro inclui cópias encriptadas com Restic e recuperação conjunta da base de dados e dos ficheiros privados. O restauro local foi ensaiado com PostgreSQL e com verificação da integridade e leitura autorizada de um PDF.

## Obras de demonstração

O ambiente de teste tem quatro livros fictícios com capas próprias. Três têm PDF e dois têm exemplares fictícios no inventário.

| Obra | Acesso de teste |
| --- | --- |
| Métodos de investigação científica | Só leitura |
| Fundamentos de biologia | Leitura, descarregamento e consulta local |
| Ecologia e conservação | Só leitura |
| Escrita académica | Consulta local |

## Executar localmente

Clone o repositório e instale as dependências com Python 3.12. Se estiver a actualizar uma instalação existente, execute `python manage.py migrate` para criar a tabela de notas antes de iniciar a nova versão.

```sh
git clone https://github.com/mergior-goriate/Biblioteca-Rovuma.git
cd Biblioteca-Rovuma
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```

Em Windows, active o ambiente com `.venv\Scripts\activate` ou execute `.venv\Scripts\python.exe` directamente. Abra o [portal local](http://127.0.0.1:8000/portal/) ou a [entrada administrativa local](http://127.0.0.1:8000/gestao-biblioteca/entrar/).

Para experimentar com SQLite, defina `DEMO_STUDENT_PASSWORD` e `DEMO_STAFF_PASSWORD` no ambiente com palavras-passe escolhidas por si e execute `python manage.py demo_rovuma`. O comando cria as contas locais `000042` e `bibliotecario.demo` e uma obra fictícia adicional. No ambiente local de desenvolvimento, execute `python manage.py seed_sample_books --confirm-test-environment` para carregar os quatro livros da tabela.

Para ensaiar o processamento local, instale ClamAV com as respectivas assinaturas e LibreOffice Writer. Com o servidor de desenvolvimento activo, execute `python manage.py dispatch_documents` e `python -m documents.worker --spool var/spool` em terminais separados. Para ensaios locais com ficheiros fictícios, o processador aceita a opção `--development-no-antivirus`. Para uma instalação de uso real, siga o [procedimento de instalação e primeiro convite](docs/operacoes.md#produção). As migrações criam a estrutura de uma base vazia e a primeira conta de serviço é criada por convite.

## Testes

```sh
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```

A suite verifica permissões, activação, recuperação da palavra-passe, importação, pesquisa, leitura de PDFs, transferência de documentos, publicação e auditoria. Para repetir a validação visual do ramo de teste, prepare as duas contas e as obras de demonstração, mantenha o servidor local activo e execute:

```sh
python -m pip install playwright
python -m playwright install chromium
python ops/browser_smoke.py
```

O ensaio em Chromium verifica a interface em dimensões de computador e telemóvel, incluindo as barras fixas, os filtros, a mudança de tema e o leitor. O processamento de documentos tem validação própria no GitHub Actions. O correio local é simulado em memória. A entrega a destinatários reais depende da configuração do remetente e do serviço de correio.

- [Validação da interface em computador e telemóvel](https://github.com/MergiorGoriate/Biblioteca-Rovuma/actions/runs/43934769411)
- [Resultados dos ensaios locais com SQLite, PostgreSQL e restauro](docs/resultados/)

## Estado da instalação

Na verificação de 17 de Novembro de 2026, o projecto tinha um ambiente `teste` no Railway. A aplicação Web e o PostgreSQL estavam activos e o [serviço de processamento](https://railway.com/project/d011fa3c-6791-4cff-a62f-be1a6eed3ff3/service/9d64126d-d2ae-439c-bcf6-2e0b949e34d7?environmentId=632543be-e6be-4848-b52b-0c0c4ba499c2) estava offline. A revisão publicada em teste era [`33685ef`](https://github.com/MergiorGoriate/Biblioteca-Rovuma/commit/33685efbcae5aa0a9de6a26b20ed35a6bf4342cd), do ramo `reconstrucao-modulos`. As obras fictícias já processadas continuam disponíveis para demonstração com contas autorizadas.

## O que falta para o piloto

- **Activar e validar o processador.** Ligar o despachante a um processador com capacidade suficiente, actualizar as assinaturas oficiais do ClamAV e ensaiar o percurso da quarentena à publicação com um PDF e um DOCX. Se o alojamento Web continuar no Railway, o [procedimento de instalação num servidor separado](docs/operacoes.md#processador-num-servidor-separado) descreve uma opção para o processador.
- **Preparar a instalação institucional.** Confirmar com a Universidade Rovuma o alojamento, o domínio com HTTPS, os responsáveis pela operação e a separação entre teste e produção.
- **Preparar as contas e o acervo inicial.** Seleccionar um curso ou uma faculdade para o piloto, registar as obras e localizações reais e documentar os direitos de consulta e descarregamento. Usar a importação CSV com uma lista institucional validada enquanto se avalia a ligação ao portal académico.
- **Validar o correio e as cópias externas.** Confirmar a entrega e o uso de uma ligação real de recuperação de palavra-passe. Agendar cópias encriptadas da base e dos ficheiros privados, testar o restauro conjunto num ambiente isolado e atribuir a alguém a resposta a falhas do processador e das cópias.
- **Testar com estudantes e bibliotecários.** Confirmar pesquisa, retoma de leitura, localização de exemplares físicos e publicação de uma obra. Incluir telemóveis e ligações móveis no ensaio.

## Recursos a adicionar

- **Importação do acervo em lote.** Importar obras, edições e exemplares por CSV, com pré-visualização, detecção de duplicados e erros por linha.
- **Referências em APA.** Acrescentar à ficha uma referência em APA, com metadados adequados a cada tipo de publicação.

## Recursos avançados propostos

- **Pesquisa no texto integral e OCR.** Indexar o texto dos PDFs autorizados para que as obras possam ser encontradas por termos do conteúdo. Aplicar reconhecimento óptico de caracteres às digitalizações que o precisem. A pesquisa e os excertos devem respeitar as permissões de cada obra.
- **Autenticação institucional.** Integrar o início de sessão com o portal académico e actualizar o credenciamento a partir de uma fonte oficial depois de a Universidade confirmar o fornecedor de identidade, o protocolo e as regras de acesso.
- **Integração com um repositório académico.** Permitir o intercâmbio de metadados de monografias e outras publicações autorizadas, de acordo com as regras institucionais de divulgação e embargo.
- **Indicadores de utilização do acervo.** Apresentar consultas e descarregamentos autorizados por colecção ou período, com dados agregados para apoiar decisões sobre o acervo.

## Documentação

- [Auditoria técnica e funcional da Fase 0](docs/fase-0/relatorio.md) · [Inventário e testes](docs/fase-0/inventario.md) · [Plano de execução](docs/fase-0/plano.md)
- [Instalação, actualização e recuperação](docs/operacoes.md)
- [Manual do bibliotecário](docs/bibliotecario.md)
- [Catalogação, classificação, importação CSV e metadados de edições](docs/catalogacao.md)
- [Arquitectura de referência](docs/arquitectura.md) e [diagrama técnico](docs/arquitectura.svg)
- [Modelo de dados](docs/modelo-de-dados.md)
- [Validação e dependências](docs/validacao.md)

### Fluxos acrescentados no ramo de desenvolvimento

- Importação do acervo: CSV por texto, máximo de 500 linhas, pré-visualização e rejeição de inventários duplicados. Localizações devem existir; novas obras ficam em rascunho.
- Referência bibliográfica textual preliminar (APA): usa os metadados presentes; nomes de autores estão armazenados como texto e artigos e dissertações ainda necessitam de campos bibliográficos específicos para conformidade plena.
- Área académica: unidades hierárquicas (áreas, departamentos, graus, anos e disciplinas), associação a obras e consulta de obras publicadas. A edição exige a permissão existente de gestão de acervo; delegação de âmbito por departamento e perfis académicos ainda não está implementada.
- Consulta física: entrega e devolução no recinto, com uma consulta aberta por exemplar e credenciamento válido. A regra de consulta local mantém-se; não constitui autorização de empréstimo externo.
- [Empréstimos físicos](docs/emprestimos-fisicos.md) com regras por balcão, perfil e exemplar, controlo de prazos, renovação, devolução e histórico privado. As saídas e renovações externas estão desactivadas até à aprovação institucional. A migração não concede permissões nem cria regras.
- [Reservas, avisos e relatórios de circulação](docs/reservas-e-relatorios.md). O estudante consulta o seu histórico em **Minhas leituras → Empréstimos e reservas**. O balcão acompanha a fila e exporta totais por período e localização. A criação de reservas e avisos fica desactivada por omissão.
- Painel: números de consultas locais em curso e unidades académicas.

A migração `catalog.0007` cria as novas tabelas. Não altera a configuração do Railway, Neon ou o estado dos exemplares existentes.

### Segunda fase

- Funções académicas por unidade: estudante/docente consultam as suas unidades; coordenador/chefe de departamento podem associar obras publicadas na sua unidade e descendentes. O bibliotecário gere a estrutura e atribui funções. O grupo `administrador` agrega as permissões administrativas existentes, sem conceder superutilizador automaticamente.
- Empréstimo digital opcional: o bibliotecário indica autorização de empréstimo, lugares simultâneos e prazo (1–90 dias) por versão publicada em modo só leitura. Documentos sem política continuam a seguir as regras anteriores. A devolução/expiração impede novas requisições HTTP de leitura; não é DRM e não revoga bytes anteriormente entregues ao navegador.
- APA: nomes bibliográficos explícitos, metadados de edição, publicação em revista, trabalhos académicos e DOI/URL. Exportação em texto simples, sem itálico; validar dados incompletos antes de citar.
- Pesquisa textual por autorização: `python manage.py index_document UUID --authorization 'referência de autorização'` indexa o texto local do PDF. A opção `--ocr` usa Tesseract com português e inglês e Poppler instalados, em documentos de até 50 páginas; não altera o contentor Railway actual. A pesquisa não revela resultados de texto sob empréstimo restrito nem de versões não publicadas. OCR necessita de ensaio no servidor destinado ao processamento.
- Indicadores agregados: aberturas do leitor e pedidos de descarregamento autorizados nos últimos 30 dias (não são contagens de pessoas únicas nem confirmação de transferência completa).
- Exportação de metadados publicados em JSON com campos alinhados com Dublin Core, sem ficheiros ou dados de contas. O envio a repositório externo e autenticação institucional continuam dependentes dos parâmetros oficiais e autorização da Universidade: URL do serviço, protocolo, credenciais, mapeamento de atributos, política de acesso/embargo e ambiente de ensaio.
- Importação CSV aceita ficheiro ou texto, exige confirmação da pré-visualização e revalida duplicados. Migrações novas em `catalog` e `documents`. Não modificar Railway nem Neon antes de validar migrações, backups e testes de PostgreSQL.

### Fontes científicas externas

A página **Bases de dados científicas** usa APIs públicas para pesquisar obras e dados. O adaptador do AfricArXiv consulta a sua colecção no Zenodo. No bioRxiv e no medRxiv, a pesquisa aceita um DOI ou um intervalo de até 31 dias, no formato `AAAA-MM-DD/AAAA-MM-DD`, com uma amostra de resultados do intervalo. A pesquisa no CORE é disponibilizada quando o serviço tem `CORE_API_KEY`.

O SciELO Preprints, a OAPEN Library e o DOAB disponibilizam recolha de metadados via OAI-PMH. Para tornar os registos pesquisáveis no portal, aplique a migração e execute a sincronização com acesso à mesma base de dados do serviço Web.

```sh
python manage.py migrate --noinput
python manage.py sync_scientific_sources
```

Cada execução processa até 25 páginas por fonte e guarda a posição. Programe o comando num processo agendado para retomar a primeira recolha e manter o índice actualizado. Pode limitar a execução a uma fonte com `--source scielo_preprints`, `--source oapen` ou `--source doab`, e ajustar o lote com `--max-pages`. A saída indica se a fonte foi actualizada ou se ainda restam páginas. O portal abre os documentos no respectivo repositório.

[Aprendizagem e painel pessoal](docs/aprendizagem.md) · [Assistente académico local](docs/assistente.md)

[Gestão, indicadores e notificações](docs/gestao.md)

[API, autenticação institucional e optimização](docs/integracao.md)

## Auditoria após a fase 8

[Estado dos 15 objectivos](docs/auditoria-8/README.md) · [Inventário técnico](docs/auditoria-8/inventario.md) · [Prioridades e recuperação](docs/auditoria-8/plano.md) · [Guia por perfil](docs/auditoria-8/guias.md)
