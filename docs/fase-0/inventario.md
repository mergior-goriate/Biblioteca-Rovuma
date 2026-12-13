# Inventário e evidências · Fase 0

[Relatório](relatorio.md) · [Plano](plano.md) · [Código de referência](https://github.com/mergior-goriate/Biblioteca-Rovuma/tree/325e33064b147829caa03d5abb95029c69a3bb76)

## 1. Pesquisa científica

O directório tem 65 entradas. Há 20 percursos de consulta remota assinalados como API, três pesquisas em índices locais também assinaladas como API, três adaptadores activados por chave e 39 restantes entradas de encaminhamento ou acesso externo. “API” nesta tabela identifica um percurso no código e não comprova que a fonte aceite hoje o pedido. Não se usaram chaves de parceiros, não se colheram catálogos reais e não se presumem licenças institucionais.

**Contrato actual.** `catalog/research.py` escolhe uma fonte, limita o termo a 150 caracteres e devolve normalmente até oito resultados. A pesquisa Internet Archive permite paginação própria. `get_json` limita a resposta a 2 MB e o tempo de espera da operação de rede a sete segundos. A cache de resultados é de 300 segundos, por fonte, termo e página; há limitação local por origem para pesquisas sem cache e uma guarda de três segundos no arXiv. Sem cache partilhada configurada, os processos não coordenam quotas. A mensagem genérica de indisponibilidade não substitui o registo de latência, código e motivo por fonte.

**Dois formatos de resultado.** `row` reduz dados a título, autores, ano e ligação; `scientific_sources.result` suporta atributos adicionais. Alguns DOI chegam apenas como ligação. A uniformização deve manter DOI, URL original, tipo, autores estruturados, data, relação preprint/publicação, presença de resumo, direitos e prova de texto integral separadamente. Uma ligação não confere licença para reproduzir um ficheiro. Não há pesquisa federada simultânea, índice comum de citações, ordenação transversal ou deduplicação por DOI entre todas as fontes.

**Colheita.** SciELO Preprints, OAPEN e DOAB usam `ListRecords` e `oai_dc`, normalização textual, cursor, actualização incremental e tratamento de registos removidos. `sync_scientific_sources` processa por omissão até 25 páginas por fonte e permite retoma. A primeira sincronização pode ficar parcial. Sem calendário e datas do servidor não se pode afirmar que o índice está actualizado. Este cliente de colheita não implementa as seis operações de um [fornecedor OAI-PMH](https://www.openarchives.org/OAI/openarchivesprotocol.html).

### Decisões por fonte prioritária

| Fonte | Evidência e decisão |
|---|---|
| AfricArXiv e Zenodo | Já há adaptadores; AfricArXiv cobre a comunidade seleccionada no Zenodo, não todo o universo do repositório. Partilhar a quota do fornecedor. A [documentação Zenodo](https://developers.zenodo.org/) indica 30 pesquisas REST por minuto; verificar cabeçalhos e condições específicas. |
| bioRxiv e medRxiv | [Interface de preprints](https://api.biorxiv.org/). No código: DOI ou intervalo com diferença até 31 dias; não é pesquisa livre por assunto. Há deduplicação local por DOI. Rever paginação e limites antes de aumentar tráfego. |
| CORE | Adaptador v3 com chave. Confirmar plano, quota e política de texto integral antes de activar. Não expor a chave no cliente. |
| SciELO Preprints, OAPEN e DOAB | Manter os três índices OAI já existentes. Validar cada endpoint, formatos oferecidos, tempo de actualização, exclusões e política de retoma. SciELO geral é outra entrada. |
| PubMed | ESearch e ESummary já implementados. Orçamentar dois pedidos quando há resultados. [NCBI](https://www.ncbi.nlm.nih.gov/sites/books/NBK25497/?report=reader) indica 3 pedidos/s sem chave e, por omissão, 10 com chave. |
| Europe PMC | Adaptador REST existente; a indicação de acesso aberto e o PMCID qualificam a ligação. Confirmar quota e obter apenas o conteúdo permitido. |
| Crossref | Pesquisa bibliográfica, contacto opcional, relação entre preprint e artigo. [Crossref](https://www.crossref.org/documentation/retrieve-metadata/rest-api/access-and-authentication/) distingue pesquisa pública (1/s) e identificada (3/s); respeitar também limites de concorrência devolvidos. Consultar DOI não é registar DOI. |
| OpenAlex e DOAJ | Já existem consultas de obras e artigos. Confirmar exigência de chave, créditos, quota e condições oficiais no momento do ensaio. Não considerar a ausência de chave no código prova de acesso gratuito. |
| arXiv | Integração Atom existente. Os [termos do arXiv](https://info.arxiv.org/help/api/tou.html) limitam as APIs clássicas a um pedido por três segundos e uma ligação simultânea no conjunto das máquinas. Uma guarda por processo é insuficiente para garantir a quota global. |
| OpenAIRE | Apenas ligação no produto. Avaliar [Graph API](https://graph.openaire.eu/docs/apis/graph-api/) para pesquisa de publicações e projectos; confirmar limites por modalidade e condições de reutilização. |
| Semantic Scholar | Apenas ligação. O [Academic Graph](https://webflow.semanticscholar.org/product/api) indica limite inicial de um pedido/s por chave. Avaliar cobertura e autorização antes de usar contagens de citações. |
| BASE | Apenas ligação. A [interface OAI do BASE](https://oai.base-search.net/index.html) exige aprovação do endereço IP. Não planear colheita até obter autorização. |
| Internet Archive | Pesquisa, metadados e leitura de PDF público elegível com pedidos parciais. O acervo externo não recebe exemplar local. Manter separado da aquisição e do depósito institucional. |

Os limites documentais ajudam a dimensionar um piloto; não são contratos garantidos. Para cada fonte sem confirmação, bloquear activação automática até identificar responsável, política de cache, quota, atribuição e procedimento de indisponibilidade. Revalidar a documentação na Fase 3.

### Directório integral

A ligação é a entrada oficial configurada na aplicação, não necessariamente o URL da API. O modo sem adaptador descreve o acesso no directório.

| Fonte | Chave | Percurso identificado |
| --- | --- | --- |
| [PubMed](https://pubmed.ncbi.nlm.nih.gov/) | `pubmed` | API · pesquisa e sumário |
| [Europe PMC](https://europepmc.org/) | `europepmc` | API · metadados e ligação aberta quando indicada |
| [Crossref](https://search.crossref.org/) | `crossref` | API · metadados e relação com preprint |
| [OpenAlex](https://openalex.org/) | `openalex` | API · obras; chave opcional no código |
| [DOAJ](https://doaj.org/) | `doaj` | API · artigos |
| [DataCite](https://commons.datacite.org/) | `datacite` | API · metadados |
| [ERIC](https://eric.ed.gov/) | `eric` | API · metadados |
| [SciELO](https://search.scielo.org/) | `scielo` | Ligação externa |
| [African Journals Online](https://www.ajol.info/) | `ajol` | Ligação externa |
| [African Index Medicus](https://indexmedicus.afro.who.int/) | `aim` | Ligação externa |
| [Google Académico](https://scholar.google.com/) | `scholar` | Ligação externa |
| [DOAB](https://doabooks.org/) | `doab` | Índice local · OAI-PMH |
| [Internet Archive](https://archive.org/) | `internet_archive` | Pesquisa e PDF público elegível |
| [arXiv](https://arxiv.org/) | `arxiv` | Atom · título e metadados |
| [AGRIS](https://agris.fao.org/) | `agris` | Ligação externa |
| [Scopus](https://www.scopus.com/) | `scopus` | Chave · SCOPUS_API_KEY |
| [Web of Science](https://www.webofscience.com/) | `wos` | Chave · WOS_API_KEY |
| [JSTOR](https://www.jstor.org/) | `jstor` | Ligação externa |
| [Cochrane Library](https://www.cochranelibrary.com/) | `cochrane` | Ligação externa |
| [Biblioteca Virtual em Saúde (BVS)](https://pesquisa.bvsalud.org/portal/) | `bvs` | Ligação externa |
| [LILACS](https://lilacs.bvsalud.org/) | `lilacs` | Ligação externa |
| [Embase](https://www.embase.com/) | `embase` | Subscrição |
| [Portal de Periódicos CAPES](https://www.periodicos.capes.gov.br/) | `capes` | Acesso variável |
| [BDTD](https://bdtd.ibict.br/vufind/) | `bdtd` | API · metadados |
| [ResearchGate](https://www.researchgate.net/) | `researchgate` | Ligação externa |
| [APA PsycInfo](https://www.apa.org/pubs/databases/psycinfo) | `psycinfo` | Subscrição |
| [Semantic Scholar](https://www.semanticscholar.org/) | `semantic` | Ligação externa |
| [ScienceDirect](https://www.sciencedirect.com/) | `science_direct` | Acesso variável |
| [IEEE Xplore](https://ieeexplore.ieee.org/) | `ieee` | Acesso variável |
| [ACM Digital Library](https://dl.acm.org/) | `acm` | Acesso variável |
| [Redalyc](https://www.redalyc.org/) | `redalyc` | Ligação externa |
| [RCAAP](https://www.rcaap.pt/) | `rcaap` | Ligação externa |
| [Zenodo](https://zenodo.org/) | `zenodo` | API · metadados |
| [Dimensions](https://www.dimensions.ai/) | `dimensions` | Acesso variável |
| [Research4Life](https://www.research4life.org/) | `hinari` | Acesso institucional |
| [Repositório Científico da Universidade Rovuma](https://revistacientifica.unirovuma.ac.mz/) | `unirovuma` | Ligação externa |
| [Universidade Eduardo Mondlane](https://dsd.uem.mz/) | `uem` | Ligação externa |
| [Repositório Institucional da UFJF](https://repositorio.ufjf.br/home) | `ufjf` | Ligação externa |
| [Biblioteca da OMS e IRIS](https://www.who.int/library/) | `who` | Ligação externa |
| [IRIS OPAS](https://iris.paho.org/) | `paho` | Ligação externa |
| [Biblioteca Virtual em Saúde do Ministério da Saúde (Brasil)](https://bvsms.saude.gov.br/) | `bvsms` | Ligação externa |
| [ROAD – Directory of Open Access Scholarly Resources](https://road.issn.org/) | `road` | Ligação externa |
| [Portal ISSN](https://portal.issn.org/) | `issn` | Acesso variável |
| [Latindex](https://www.latindex.org/latindex/) | `latindex` | Ligação externa |
| [OpenDOAR](https://opendoar.ac.uk/) | `opendoar` | Ligação externa |
| [OpenAIRE Explore](https://explore.openaire.eu/) | `openaire` | Ligação externa |
| [CORE](https://core.ac.uk/) | `core` | Chave · CORE_API_KEY |
| [BASE (Bielefeld Academic Search Engine)](https://www.base-search.net/) | `base` | Ligação externa |
| [LA Referencia](https://www.lareferencia.info/) | `lareferencia` | Ligação externa |
| [AfricArXiv](https://repository.africarxiv.org/) | `africarxiv` | API · comunidade no Zenodo |
| [WorldCat](https://search.worldcat.org/) | `worldcat` | Ligação externa |
| [RePEc](https://repec.org/) | `repec` | Ligação externa |
| [OAPEN Library](https://library.oapen.org/) | `oapen` | Índice local · OAI-PMH |
| [Trove – National Library of Australia](https://trove.nla.gov.au/) | `trove` | Ligação externa |
| [Informit](https://search.informit.org/) | `informit` | Acesso variável |
| [Research Data Australia](https://www.researchdata.ardc.edu.au/) | `researchdataau` | Ligação externa |
| [HAL](https://hal.science/) | `hal` | API · metadados |
| [SciELO Preprints](https://preprints.scielo.org/) | `scielo_preprints` | Índice local · OAI-PMH |
| [bioRxiv](https://www.biorxiv.org/) | `biorxiv` | API · DOI/datas |
| [medRxiv](https://www.medrxiv.org/) | `medrxiv` | API · DOI/datas |
| [OSF Preprints](https://osf.io/preprints/) | `osf` | API · preprints |
| [OpenReview](https://openreview.net/) | `openreview` | API · metadados |
| [Harvard Dataverse](https://dataverse.harvard.edu/) | `dataverse` | API · metadados |
| [Figshare](https://figshare.com/) | `figshare` | API · metadados |
| [Dryad](https://datadryad.org/) | `dryad` | API · metadados |

## 2. Execuções e reprodução

- **Ambiente local:** Windows isolado, Python 3.12.16, Django 5.2.19, dependências fixadas do projecto, SQLite e PostgreSQL 17.12 temporário limitado ao loopback. Dados fictícios, correio em memória e bases descartáveis. Cópias locais do estado SQLite de partida com verificação de integridade e base vazia de referência para PostgreSQL. Não foi copiada ou alterada qualquer base institucional.
- **Configuração:** `python manage.py check` sem problemas nos dois motores; `python manage.py makemigrations --check --dry-run` sem alterações em desenvolvimento. `python manage.py migrate --noinput` concluiu em bases novas de ambos os motores. Não demonstra migração de bases reais já povoadas.
- **Suite:** `python manage.py test --verbosity 2`. SQLite: 82 métodos em 28,142 s, quatro erros em três métodos. PostgreSQL: 82 métodos em 43,026 s, nove erros em oito métodos. Tempos locais descritivos, não um ensaio de desempenho.
- **Ficheiros:** ambos falham em `documents/views.py:91` ao executar `os.link` na finalização. O ambiente recusou a operação com WinError 5. Um método cobre ODT e TXT em dois subtestes. Não há evidência de que o antivírus ou o conversor tenha causado estes erros. Verificar volume Linux representativo antes de propor alteração.
- **PostgreSQL:** o primeiro erro adicional surge em `catalog/tests.py:394`, no segundo pedido do teste de intervalos do Internet Archive. O teste consome a resposta de streaming e depois executa `response.close()`. A ligação está fechada no pedido seguinte. Em `python manage.py test catalog.tests.ResearchTest --reverse --verbosity 2`, os quatro casos anteriormente posteriores passaram, o mesmo teste falhou e os três seguintes deram erro: 8 métodos, 4 erros. Priorizar investigação do ciclo de vida do cliente de teste. A causa exacta ainda não foi demonstrada. Não interpretar a cascata como cinco falhas de fornecedores reais.
- **Falhas externas:** simulações locais de espera excedida, HTTP 429 e resposta inválida na consulta Crossref produziram mensagem de indisponibilidade nos três casos; o catálogo respondeu 200. Não mediu disponibilidade externa nem concorrência real.
- **Interface:** `ops/browser_smoke.py` com Chrome local e contas fictícias falhou em `ops/browser_smoke.py:254`, na navegação administrativa de altura reduzida; a sequência inicial não atingiu a passagem móvel completa. Em ensaio separado a 390 × 844, portal, catálogo, ficha, leitor com texto extraído, leituras, bases, painel e inventário responderam 200, com largura de documento igual a 390 px.
- **CI, revisão anterior à integração com árvore equivalente:** [Django e processadores](https://github.com/mergior-goriate/Biblioteca-Rovuma/actions/runs/49104981948) e [interface](https://github.com/mergior-goriate/Biblioteca-Rovuma/actions/runs/49104981930) concluíram com sucesso no PR #31. A suite Django do workflow usa SQLite. A tarefa Compose sobe PostgreSQL e testa um percurso documental, não toda a suite nesse motor. O processador local de CI usa uma assinatura de ensaio; existe ainda o trabalho remoto com assinaturas oficiais. Não foi executado Docker/ClamAV/LibreOffice localmente nesta auditoria.
- **Histórico:** `docs/resultados` indica 28 testes PostgreSQL, 32 SQLite e um restauro com hash, autorização e HTTP 206. Não são resultados da suite actual. Não se ensaiou o Restic institucional nem se verificou o envio de correio real.

### Matriz por método

Os nomes omitem o prefixo `test_`. “Erro” assinala erro de execução, não necessariamente um defeito funcional. “OK” é específico deste ensaio, incluindo dependências simuladas. A origem dos testes é `accounts/tests.py`, `catalog/tests.py`, `catalog/test_scientific_sources.py`, `documents/tests.py` e `documents/test_remote_processor.py`.

| Classe | Método | SQLite | PostgreSQL |
| --- | --- | --- | --- |
| `CredentialRenewalTests` | `authorized_renewal_restores_access_and_audits` | OK | OK |
| `CredentialRenewalTests` | `missing_validity_is_explained` | OK | OK |
| `CredentialRenewalTests` | `renewal_does_not_reactivate_suspended_or_pending_accounts` | OK | OK |
| `CredentialRenewalTests` | `requires_confirmation_reason_and_valid_future_date` | OK | OK |
| `CredentialRenewalTests` | `student_cannot_renew_own_credential` | OK | OK |
| `SeparateLoginTests` | `authenticated_portal_response_is_private_and_not_stored` | OK | OK |
| `SeparateLoginTests` | `management_logout_returns_to_management_login` | OK | OK |
| `SeparateLoginTests` | `portal_logout_returns_to_student_login` | OK | OK |
| `SeparateLoginTests` | `student_credentials_cannot_open_administrative_session` | OK | OK |
| `SeparateLoginTests` | `student_login_omits_administration_link` | OK | OK |
| `StaffInvitationTests` | `cannot_invite_existing_account_or_use_an_unconfigured_host` | OK | OK |
| `StaffInvitationTests` | `individual_invitation_activates_and_grants_only_library_role` | OK | OK |
| `StaffInvitationTests` | `invitation_form_accepts_https_same_origin_referer_without_token_path` | OK | OK |
| `StaffInvitationTests` | `reissue_invalidates_old_link_and_preserves_account` | OK | OK |
| `StudentRegistrationTests` | `self_registration_requires_institutional_approval` | OK | OK |
| `ScientificSourceTests` | `hal_opens_source_full_text_and_ignores_unsafe_links` | OK | OK |
| `ScientificSourceTests` | `harvest_resumes_updates_and_removes_deleted_records` | OK | OK |
| `ScientificSourceTests` | `medrxiv_handles_doi_and_published_version` | OK | OK |
| `CatalogueTest` | `academic_filters_combine_and_preserve_student_scope` | OK | OK |
| `CatalogueTest` | `academic_visibility` | OK | OK |
| `CatalogueTest` | `apa_article_and_structured_author` | OK | OK |
| `CatalogueTest` | `apa_export` | OK | OK |
| `CatalogueTest` | `bibliographic_export_respects_work_and_edition` | OK | OK |
| `CatalogueTest` | `collection_visibility_and_combined_filter` | OK | OK |
| `CatalogueTest` | `coordinator_can_only_manage_assigned_units` | OK | OK |
| `CatalogueTest` | `export_metadata_only_editor_and_published` | OK | OK |
| `CatalogueTest` | `import_preview_duplicates_and_permissions` | OK | OK |
| `CatalogueTest` | `last_local_copy_unpublishes_work_without_digital_edition` | OK | OK |
| `CatalogueTest` | `local_consultation_and_return` | OK | OK |
| `CatalogueTest` | `metadata_save_preserves_concurrent_publication_change` | OK | OK |
| `CatalogueTest` | `saved_works_are_private_idempotent_and_follow_publication` | OK | OK |
| `CatalogueTest` | `scoped_academic_membership` | OK | OK |
| `ResearchTest` | `arxiv_search_renders_preprints_in_the_portal` | OK | OK |
| `ResearchTest` | `directory_and_external_links` | OK | OK |
| `ResearchTest` | `external_provider_does_not_scrape` | OK | OK |
| `ResearchTest` | `internet_archive_pdf_streams_public_byte_ranges` | OK | Erro |
| `ResearchTest` | `internet_archive_reader_opens_only_public_full_text` | OK | Erro |
| `ResearchTest` | `internet_archive_search_displays_texts_and_original_records` | OK | Erro |
| `ResearchTest` | `pubmed_search` | OK | Erro |
| `ResearchTest` | `requires_authentication` | OK | Erro |
| `LibraryTest` | `background_checks_publish_and_replacement` | Erro | Erro |
| `LibraryTest` | `bad_import_is_reported_before_confirmation` | OK | OK |
| `LibraryTest` | `cover_is_private_and_optimized` | OK | OK |
| `LibraryTest` | `daily_cleanup_removes_expired_partial_uploads_and_counters` | OK | OK |
| `LibraryTest` | `dashboard_filters_match_lists` | OK | OK |
| `LibraryTest` | `dashboard_links_and_document_queue_respect_permissions` | OK | OK |
| `LibraryTest` | `digital_loan_limits_and_expiration` | OK | OK |
| `LibraryTest` | `download_and_byte_ranges` | OK | OK |
| `LibraryTest` | `draft_publication_requires_reviewed_version_or_physical_copy` | OK | OK |
| `LibraryTest` | `drafts_processing_unknown_and_raw_paths` | OK | OK |
| `LibraryTest` | `expired_and_suspended_accounts_cannot_read` | OK | OK |
| `LibraryTest` | `failed_docx_cannot_publish` | OK | OK |
| `LibraryTest` | `guest_catalogue_bytes_and_download` | OK | OK |
| `LibraryTest` | `import_is_idempotent_and_does_not_suspend_missing` | OK | OK |
| `LibraryTest` | `index_command_and_permission` | OK | OK |
| `LibraryTest` | `large_upload_above_100_mib_and_resume` | Erro | Erro |
| `LibraryTest` | `legacy_management_redirect_preserves_route_query_and_method` | OK | OK |
| `LibraryTest` | `login_and_recovery_throttle` | OK | OK |
| `LibraryTest` | `management_dashboard_and_audit_scope` | OK | OK |
| `LibraryTest` | `manual_identity_activation_is_single_use` | OK | OK |
| `LibraryTest` | `new_digital_work_and_expanded_upload_formats` | 2 erros | 2 erros |
| `LibraryTest` | `new_digital_work_with_cover_storage_failure_preserves_form` | OK | OK |
| `LibraryTest` | `notebook_search_and_filtered_export` | OK | OK |
| `LibraryTest` | `notes_are_private_and_follow_access` | OK | OK |
| `LibraryTest` | `odt_and_text_format_validation` | OK | OK |
| `LibraryTest` | `old_admin_routes_are_unavailable` | OK | OK |
| `LibraryTest` | `page_note_validation_edit_and_delete` | OK | OK |
| `LibraryTest` | `password_recovery_changes_existing_account` | OK | OK |
| `LibraryTest` | `password_recovery_via_resend` | OK | OK |
| `LibraryTest` | `physical_inventory_uses_existing_editor_permissions` | OK | OK |
| `LibraryTest` | `physical_location_and_native_search` | OK | OK |
| `LibraryTest` | `portal_and_management_have_distinct_navigation_and_permissions` | OK | OK |
| `LibraryTest` | `profile_number_immutable` | OK | OK |
| `LibraryTest` | `progress_and_bookmarks` | OK | OK |
| `LibraryTest` | `published_catalogue_and_all_digital_works` | OK | OK |
| `LibraryTest` | `search_text_respects_lending_and_publication` | OK | OK |
| `LibraryTest` | `suspend_invalidates_open_and_reactivated_session` | OK | OK |
| `LibraryTest` | `technical_profile_has_no_editorial_access` | OK | OK |
| `PrivateTransportTests` | `authorization_and_converted_formats_round_trip` | OK | OK |
| `PrivateTransportTests` | `isolated_worker_result_and_cleanup` | OK | OK |
| `PrivateTransportTests` | `rejects_insecure_external_origin` | OK | OK |
| `PrivateTransportTests` | `remote_origin_uses_https` | OK | OK |

## 3. Esquema lógico

Campos locais e numerosos-para-numerosos declarados por modelo. A última coluna indica restrições nomeadas em Meta; não enumera chaves primárias, unicidades de campo ou índices implícitos.

| Modelo | Campos | Restrições nomeadas |
| --- | --- | --- |
| `accounts.User` | id, password, last_login, is_superuser, username, first_name, last_name, email, is_staff, is_active, date_joined, institutional_number, credential_until, verified_email, state, identity_source, identity_subject, session_version, activation_token_hash, activation_expires, groups, user_permissions | — |
| `accounts.ImportBatch` | id, source, operator, payload, confirmed, created | — |
| `accounts.Attempt` | id, scope, address, count, updated | unique_attempt_scope |
| `catalog.Author` | id, name, apa_name | — |
| `catalog.Subject` | id, name | — |
| `catalog.Collection` | id, name, description, published | — |
| `catalog.Work` | id, title, subtitle, kind, language, summary, keywords, terms, state, is_demo, modified, authors, subjects, collections | — |
| `catalog.Edition` | id, work, label, publisher, year, journal, volume, issue, pages, thesis_type, institution, source_url, edition_number | — |
| `catalog.Identifier` | id, edition, scheme, value | unique_bibliographic_identifier |
| `catalog.Location` | id, name, description, unit, room, shelf, level | — |
| `catalog.Copy` | id, edition, location, condition, inventory, state | — |
| `catalog.AcademicUnit` | id, name, level, parent, works | — |
| `catalog.LocalConsultation` | id, copy, reader, opened, closed | one_open_local_consultation |
| `catalog.AcademicMembership` | id, user, unit, role | unique_academic_membership |
| `catalog.ScientificRecord` | id, source, identifier, title, authors, year, url, search_text | scientific_record_source_id |
| `catalog.ScientificHarvest` | source, token, started_on, completed_through | — |
| `documents.Document` | id, edition | — |
| `documents.Version` | id, document, original_name, file_format, access_mode, authorization, sha256, pages, state, created | one_live_version, published_version_verified |
| `documents.Job` | id, version, run, state, error, changed | — |
| `documents.Upload` | id, owner, edition, name, size, offset, mode, authorization, updated, version | — |
| `documents.Licence` | id, version, recorded_by, reference, recorded_at | — |
| `documents.LoanPolicy` | id, version, seats, days, authorization | valid_loan_limits |
| `documents.DigitalLoan` | id, policy, reader, started, expires, returned | — |
| `documents.SearchText` | id, version, authorization, text, indexed | — |
| `documents.UsageCount` | id, version, day, readers, downloads | unique_daily_version_usage |
| `reading.Progress` | id, user, version, page, updated | one_progress_per_version |
| `reading.Bookmark` | id, user, version, page, created | unique_bookmark_page |
| `reading.PageNote` | id, user, version, page, text, updated | unique_page_note |
| `reading.SavedWork` | id, user, work, created | one_saved_entry_per_work |
| `audit.Event` | id, actor, area, action, reference, details, created | — |

### Migrações da aplicação

| Aplicação | Sequência existente |
| --- | --- |
| accounts | `0001_initial`, `0002_alter_attempt_id_alter_importbatch_id_and_more` |
| catalog | `0001_initial`, `0002_copy_condition_location_level_location_room_and_more`, `0003_edition_edition_year_work_idx_and_more`, `0004_marcar_obras_de_demonstracao`, `0005_collection_work_collections`, `0006_retirar_obras_sem_formatos`, `0007_academicunit_localconsultation`, `0008_academicmembership`, `0009_author_apa_name_edition_edition_number_and_more`, `0010_scientificharvest_scientificrecord` |
| documents | `0001_initial`, `0002_loanpolicy_digitalloan_loanpolicy_valid_loan_limits_and_more`, `0003_searchtext`, `0004_usagecount` |
| reading | `0001_initial`, `0002_savedwork`, `0003_pagenote` |
| audit | `0001_initial`, `0002_alter_event_id` |

### Formulários e comandos

Formulários nomeados encontrados no código próprio, além dos componentes de autenticação Django e formulários dinâmicos para dados relacionados:

- `accounts/views.py:LocalAuthenticationForm`
- `accounts/views.py:StudentRegistrationForm`
- `accounts/views.py:ManagementAuthenticationForm`
- `accounts/views.py:VerifiedEmailResetForm`
- `accounts/views.py:CredentialRenewalForm`
- `catalog/academic.py:UnitForm`
- `catalog/academic.py:ConsultationForm`
- `catalog/academic.py:MembershipForm`
- `catalog/academic.py:UnitWorksForm`
- `catalog/views.py:WorkForm`
- `catalog/views.py:CollectionForm`
- `documents/loans.py:PolicyForm`
- `documents/views.py:UploadForm`

Comandos específicos: contas (`create_staff`, `invite_staff`, `set_role`, `demo_rovuma`); catálogo (`seed_sample_books`, `sync_scientific_sources`); documentos (`clean_uploads`, `dispatch_documents`, `index_document`, `requeue_restored_documents`). Não executar os comandos de demonstração em produção.

## 4. Rotas e vistas

Inventário dos padrões registados, não uma lista de serviços públicos. A expressão final apenas preserva os endereços administrativos antigos. As rotas de escrita continuam sujeitas às regras de acesso descritas no relatório.

| Padrão | Nome | Vista |
| --- | --- | --- |
| `/` | `home` | `catalog.views.home` |
| `/portal/` | `portal` | `catalog.views.portal` |
| `/conta/cadastrar/` | `register_student` | `accounts.views.register_student` |
| `/entrar/` | `login` | `accounts.views.LocalLogin` |
| `/sair/` | `logout` | `accounts.views.sign_out` |
| `/conta/activar/<str:token>/` | `activate` | `accounts.views.activate` |
| `/conta/recuperar/` | `password_reset` | `accounts.views.LocalReset` |
| `/conta/recuperar/enviado/` | `password_reset_done` | `django.contrib.auth.views.PasswordResetDoneView` |
| `/conta/recuperar/<uidb64>/<token>/` | `password_reset_confirm` | `django.contrib.auth.views.PasswordResetConfirmView` |
| `/conta/recuperar/concluido/` | `password_reset_complete` | `django.contrib.auth.views.PasswordResetCompleteView` |
| `/conta/senha/` | `password_change` | `accounts.views.LocalChange` |
| `/conta/senha/guardada/` | `password_change_done` | `django.contrib.auth.views.PasswordChangeDoneView` |
| `/perfil/` | `profile` | `accounts.views.profile` |
| `/academica/` | `academic_portal` | `catalog.academic.academic_portal` |
| `/academica/unidade/<int:pk>/obras/` | `academic_works` | `catalog.academic.scoped_works` |
| `/academica/minha/` | `my_academic` | `catalog.academic.my_academic` |
| `/gestao-biblioteca/academica/funcoes/` | `academic_memberships` | `catalog.academic.memberships` |
| `/gestao-biblioteca/academica/funcoes/<int:pk>/retirar/` | `academic_revoke` | `catalog.academic.revoke_membership` |
| `/gestao-biblioteca/academica/` | `academic_manage` | `catalog.academic.units` |
| `/gestao-biblioteca/academica/<int:pk>/` | `academic_edit` | `catalog.academic.units` |
| `/gestao-biblioteca/consultas/` | `consultations` | `catalog.academic.consultations` |
| `/gestao-biblioteca/consultas/<int:pk>/devolver/` | `return_copy` | `catalog.academic.return_copy` |
| `/bases-de-dados/` | `research` | `catalog.research.research` |
| `/bases-de-dados/internet-archive/<str:identifier>/` | `archive_reader` | `catalog.research.archive_reader` |
| `/bases-de-dados/internet-archive/<str:identifier>/pdf/` | `archive_pdf` | `catalog.research.archive_pdf` |
| `/catalogo/` | `catalogue` | `catalog.views.catalogue` |
| `/obra/<int:pk>/` | `work` | `catalog.views.detail` |
| `/obra/<int:pk>/capa/` | `cover` | `catalog.views.cover` |
| `/obra/<int:pk>/edicao/<int:edition_pk>/exportar/<slug:format>/` | `work_bibliography` | `catalog.views.export_bibliography` |
| `/obra/<int:pk>/guardar/` | `save_work` | `catalog.views.save_work` |
| `/leituras/` | `library` | `catalog.views.library` |
| `/leituras/notas/` | `notebook` | `catalog.views.notebook` |
| `/emprestimo/<uuid:pk>/` | `loan_page` | `documents.loans.loan_page` |
| `/emprestimo/<uuid:pk>/requisitar/` | `loan_borrow` | `documents.loans.borrow` |
| `/emprestimo/<uuid:pk>/devolver/` | `loan_return` | `documents.loans.give_back` |
| `/gestao-biblioteca/emprestimo/<uuid:pk>/` | `loan_configure` | `documents.loans.configure` |
| `/ler/<uuid:pk>/` | `reader` | `reading.views.reader` |
| `/ler/<uuid:pk>/progresso/` | `reading_update` | `reading.views.update` |
| `/documento/<uuid:pk>/pdf/` | `pdf` | `documents.views.pdf` |
| `/documento/<uuid:pk>/descarregar/` | `download` | `documents.views.download` |
| `/gestao-biblioteca/palavra-passe/` | `management_password` | `accounts.views.LocalChange` |
| `/gestao-biblioteca/entrar/` | `management_login` | `accounts.views.ManagementLogin` |
| `/gestao-biblioteca/sair/` | `management_logout` | `accounts.views.sign_out` |
| `/gestao-biblioteca/pre-visualizar/<uuid:pk>/` | `reader_preview` | `reading.views.preview` |
| `/gestao-biblioteca/` | `management` | `management.views.dashboard` |
| `/gestao-biblioteca/documentos/` | `document_queue` | `management.views.document_queue` |
| `/gestao-biblioteca/obras/` | `collection` | `catalog.views.collection` |
| `/gestao-biblioteca/obras/metadados/` | `export_metadata` | `catalog.views.export_metadata` |
| `/gestao-biblioteca/obras/importar/` | `import_collection` | `catalog.views.import_collection` |
| `/gestao-biblioteca/obras/nova/` | `new_work` | `catalog.views.edit_work` |
| `/gestao-biblioteca/obras/nova/digital/` | `new_digital_work` | `catalog.views.edit_work` |
| `/gestao-biblioteca/obras/<int:pk>/` | `manage_work` | `catalog.views.manage_work` |
| `/gestao-biblioteca/obras/<int:pk>/editar/` | `edit_work` | `catalog.views.edit_work` |
| `/gestao-biblioteca/obras/<int:pk>/estado/` | `work_state` | `catalog.views.work_state` |
| `/gestao-biblioteca/coleccoes/` | `manage_collections` | `catalog.views.manage_collections` |
| `/gestao-biblioteca/coleccoes/nova/` | `new_collection` | `catalog.views.edit_collection` |
| `/gestao-biblioteca/coleccoes/<int:pk>/editar/` | `edit_collection` | `catalog.views.edit_collection` |
| `/gestao-biblioteca/exemplares/` | `inventory` | `catalog.views.inventory` |
| `/gestao-biblioteca/localizacoes/` | `locations` | `catalog.views.locations` |
| `/gestao-biblioteca/registo/<slug:kind>/` | `new_location` | `catalog.views.edit_related` |
| `/gestao-biblioteca/registo/<slug:kind>/editar/<int:pk>/` | `edit_location` | `catalog.views.edit_related` |
| `/gestao-biblioteca/registo/<slug:kind>/<int:parent>/` | `new_related` | `catalog.views.edit_related` |
| `/gestao-biblioteca/registo/<slug:kind>/<int:parent>/<int:pk>/` | `edit_related` | `catalog.views.edit_related` |
| `/gestao-biblioteca/carregar/<int:pk>/` | `upload` | `documents.views.upload_page` |
| `/gestao-biblioteca/carregar/<int:pk>/iniciar/` | `start_upload` | `documents.views.start_upload` |
| `/gestao-biblioteca/partes/<uuid:upload_id>/` | `upload_chunks` | `documents.views.chunks` |
| `/gestao-biblioteca/documento/<uuid:pk>/` | `editorial` | `documents.views.editorial` |
| `/gestao-biblioteca/estudantes/` | `students` | `accounts.views.students` |
| `/gestao-biblioteca/estudantes/<int:pk>/` | `credential` | `accounts.views.credential` |
| `/gestao-biblioteca/estudantes/<int:pk>/corrigir/` | `correct` | `accounts.views.correct` |
| `/gestao-biblioteca/importar/` | `imports` | `accounts.views.imports` |
| `/gestao-biblioteca/importar/<int:pk>/` | `import_preview` | `accounts.views.import_preview` |
| `/gestao-biblioteca/auditoria/` | `audit` | `audit.views.events` |
| `^gestao(?:/(?P<route>.*))?$` | Redireccionamento | `rovuma.urls.redirect_legacy_management` |
