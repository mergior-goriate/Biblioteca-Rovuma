# Inventário técnico · fe8ffcd

[Voltar à auditoria](README.md). Registo extraído do resolvedor Django, registo de aplicações e testes de 14 de Dezembro de 2026. Exclui modelos internos do Django. As rotas são padrões de inversão por nome, não uma lista de acessos públicos.

## 13 aplicações e 56 modelos

As 38 migrações incluem ramificações e fusões. A lista de relações mostra os campos explícitos de ligação a outros modelos. Não inclui relações inversas ou tabelas intermédias automáticas.

### accounts · 2 migrações

| Tabela | Relações |
|---|---|
| `accounts_user` | groups, user_permissions |
| `accounts_importbatch` | operator |
| `accounts_attempt` | — |

### catalog · 15 migrações

| Tabela | Relações |
|---|---|
| `catalog_author` | — |
| `catalog_subject` | — |
| `catalog_collection` | — |
| `catalog_work` | authors, subjects, collections |
| `catalog_edition` | work |
| `catalog_identifier` | edition |
| `catalog_location` | — |
| `catalog_copy` | edition, location |
| `catalog_academicunit` | parent, works |
| `catalog_localconsultation` | copy, reader |
| `catalog_academicmembership` | user, unit |
| `catalog_scientificrecord` | — |
| `catalog_scientificharvest` | — |

### documents · 4 migrações

| Tabela | Relações |
|---|---|
| `documents_document` | edition |
| `documents_version` | document |
| `documents_job` | version |
| `documents_upload` | owner, edition, version |
| `documents_licence` | version, recorded_by |
| `documents_loanpolicy` | version |
| `documents_digitalloan` | policy, reader |
| `documents_searchtext` | version |
| `documents_usagecount` | version |

### reading · 3 migrações

| Tabela | Relações |
|---|---|
| `reading_progress` | user, version |
| `reading_bookmark` | user, version |
| `reading_pagenote` | user, version |
| `reading_savedwork` | user, work |

### audit · 2 migrações

| Tabela | Relações |
|---|---|
| `audit_event` | actor |

### circulation · 3 migrações

| Tabela | Relações |
|---|---|
| `circulation_lendingrule` | location, readers, operators, copies |
| `circulation_physicalloan` | copy, reader, rule, issued_by, returned_by |
| `circulation_renewal` | loan, operator |
| `circulation_reservation` | reader, edition, location, rule, copy, loan |
| `circulation_notice` | recipient |

### repository · 2 migrações

| Tabela | Relações |
|---|---|
| `repository_deposit` | owner |
| `repository_revision` | deposit, department, catalog_authors |

### discovery · 1 migrações

| Tabela | Relações |
|---|---|
| `discovery_repositorytext` | revision |

### lab · 1 migrações

| Tabela | Relações |
|---|---|
| `lab_project` | owner |
| `lab_reference` | project |
| `lab_attachment` | reference |
| `lab_annotation` | attachment |
| `lab_searchhistory` | owner |

### learning · 2 migrações

| Tabela | Relações |
|---|---|
| `learning_preferences` | user |
| `learning_course` | department, subject, instructors |
| `learning_module` | course |
| `learning_lesson` | module, material |
| `learning_question` | lesson |
| `learning_enrollment` | learner, course |
| `learning_completion` | enrollment, lesson |
| `learning_certificate` | enrollment, signer |

### assist · 1 migrações

| Tabela | Relações |
|---|---|
| `assist_source` | version, revision, operator |
| `assist_usage` | — |

### office · 1 migrações

| Tabela | Relações |
|---|---|
| `office_operation` | unit, copy, actor |
| `office_activity` | version |

### bridge · 1 migrações

| Tabela | Relações |
|---|---|
| `bridge_apikey` | owner |

## 122 rotas nomeadas

| Nome | Padrão |
|---|---|
| `academic_edit` | `/gestao-biblioteca/academica/{pk}/` |
| `academic_manage` | `/gestao-biblioteca/academica/` |
| `academic_memberships` | `/gestao-biblioteca/academica/funcoes/` |
| `academic_portal` | `/academica/` |
| `academic_revoke` | `/gestao-biblioteca/academica/funcoes/{pk}/retirar/` |
| `academic_works` | `/academica/unidade/{pk}/obras/` |
| `activate` | `/conta/activar/{token}/` |
| `add_reference` | `/laboratorio/projecto/{pk}/nova/` |
| `api_guide` | `/api/v1/` |
| `api_schema` | `/api/v1/openapi.json` |
| `api_work` | `/api/v1/obras/{pk}/` |
| `api_works` | `/api/v1/obras/` |
| `archive_pdf` | `/bases-de-dados/internet-archive/{identifier}/pdf/` |
| `archive_reader` | `/bases-de-dados/internet-archive/{identifier}/` |
| `assistant` | `/assistente/` |
| `audit` | `/gestao-biblioteca/auditoria/` |
| `cancel_reservation` | `/leituras/reservas/{pk}/cancelar/` |
| `catalogue` | `/catalogo/` |
| `certificate` | `/cursos/certificado/{pk}/` |
| `circulation_report` | `/gestao-biblioteca/circulacao/relatorio/` |
| `clear_history` | `/laboratorio/limpar/` |
| `collection` | `/gestao-biblioteca/obras/` |
| `consultations` | `/gestao-biblioteca/consultas/` |
| `correct` | `/gestao-biblioteca/estudantes/{pk}/corrigir/` |
| `course` | `/cursos/{pk}/` |
| `courses` | `/cursos/` |
| `cover` | `/obra/{pk}/capa/` |
| `credential` | `/gestao-biblioteca/estudantes/{pk}/` |
| `dashboard` | `/cursos/painel/` |
| `decide` | `/repositorio/versao/{pk}/decidir/` |
| `deposit` | `/repositorio/registo/{pk}/` |
| `desk_reservations` | `/gestao-biblioteca/reservas/` |
| `discover` | `/descoberta/` |
| `document_queue` | `/gestao-biblioteca/documentos/` |
| `download` | `/documento/{pk}/descarregar/` |
| `edit_collection` | `/gestao-biblioteca/coleccoes/{pk}/editar/` |
| `edit_location` | `/gestao-biblioteca/registo/{kind}/editar/{pk}/` |
| `edit_reference` | `/laboratorio/projecto/{pk}/editar/{ref}/` |
| `edit_related` | `/gestao-biblioteca/registo/{kind}/{parent}/{pk}/` |
| `edit_work` | `/gestao-biblioteca/obras/{pk}/editar/` |
| `editorial` | `/gestao-biblioteca/documento/{pk}/` |
| `export_dc` | `/repositorio/registo/{pk}/{fmt}/` |
| `export_metadata` | `/gestao-biblioteca/obras/metadados/` |
| `from_search` | `/laboratorio/guardar/` |
| `home` | `/` |
| `import_collection` | `/gestao-biblioteca/obras/importar/` |
| `import_preview` | `/gestao-biblioteca/importar/{pk}/` |
| `import_refs` | `/laboratorio/projecto/{pk}/importar/` |
| `imports` | `/gestao-biblioteca/importar/` |
| `institution_callback` | `/institucional/retorno/` |
| `institution_start` | `/institucional/entrar/` |
| `inventory` | `/gestao-biblioteca/exemplares/` |
| `join_course` | `/cursos/{pk}/inscrever/` |
| `lab` | `/laboratorio/` |
| `lab_download` | `/laboratorio/referencia/{pk}/{fmt}/` |
| `lab_record` | `/laboratorio/referencia/{pk}/` |
| `lesson` | `/cursos/aula/{pk}/` |
| `library` | `/leituras/` |
| `loan_borrow` | `/emprestimo/{pk}/requisitar/` |
| `loan_configure` | `/gestao-biblioteca/emprestimo/{pk}/` |
| `loan_page` | `/emprestimo/{pk}/` |
| `loan_return` | `/emprestimo/{pk}/devolver/` |
| `locations` | `/gestao-biblioteca/localizacoes/` |
| `login` | `/entrar/` |
| `logout` | `/sair/` |
| `manage_collections` | `/gestao-biblioteca/coleccoes/` |
| `manage_course` | `/cursos/{pk}/gestao/` |
| `manage_work` | `/gestao-biblioteca/obras/{pk}/` |
| `management` | `/gestao-biblioteca/` |
| `management_login` | `/gestao-biblioteca/entrar/` |
| `management_logout` | `/gestao-biblioteca/sair/` |
| `management_password` | `/gestao-biblioteca/palavra-passe/` |
| `my_academic` | `/academica/minha/` |
| `new_collection` | `/gestao-biblioteca/coleccoes/nova/` |
| `new_course` | `/cursos/novo/` |
| `new_digital_work` | `/gestao-biblioteca/obras/nova/digital/` |
| `new_location` | `/gestao-biblioteca/registo/{kind}/` |
| `new_related` | `/gestao-biblioteca/registo/{kind}/{parent}/` |
| `new_revision` | `/repositorio/registo/{pk}/nova/` |
| `new_work` | `/gestao-biblioteca/obras/nova/` |
| `notebook` | `/leituras/notas/` |
| `oai` | `/repositorio/oai/` |
| `office` | `/gestao-biblioteca/indicadores/` |
| `original_pdf` | `/repositorio/versao/{pk}/original/` |
| `participant` | `/cursos/{pk}/participantes/{enrollment}/` |
| `password_change` | `/conta/senha/` |
| `password_change_done` | `/conta/senha/guardada/` |
| `password_reset` | `/conta/recuperar/` |
| `password_reset_complete` | `/conta/recuperar/concluido/` |
| `password_reset_confirm` | `/conta/recuperar/{uidb64}/{token}/` |
| `password_reset_done` | `/conta/recuperar/enviado/` |
| `pdf` | `/documento/{pk}/pdf/` |
| `physical_desk` | `/gestao-biblioteca/emprestimos-fisicos/` |
| `physical_history` | `/leituras/emprestimos-fisicos/` |
| `physical_issue` | `/gestao-biblioteca/emprestimos-fisicos/entregar/` |
| `physical_renew` | `/gestao-biblioteca/emprestimos-fisicos/{pk}/renovar/` |
| `physical_return` | `/gestao-biblioteca/emprestimos-fisicos/{pk}/devolver/` |
| `policies` | `/gestao-biblioteca/politicas/` |
| `portal` | `/portal/` |
| `profile` | `/perfil/` |
| `project` | `/laboratorio/projecto/{pk}/` |
| `read_notice` | `/leituras/avisos/{pk}/ler/` |
| `reader` | `/ler/{pk}/` |
| `reader_preview` | `/gestao-biblioteca/pre-visualizar/{pk}/` |
| `reading_update` | `/ler/{pk}/progresso/` |
| `receipt` | `/gestao-biblioteca/comprovativo/{pk}/` |
| `register_student` | `/conta/cadastrar/` |
| `remove_reference` | `/laboratorio/referencia/{pk}/remover/` |
| `repository` | `/repositorio/` |
| `research` | `/bases-de-dados/` |
| `reserve_edition` | `/leituras/reservar/{edition_id}/{location_id}/` |
| `return_copy` | `/gestao-biblioteca/consultas/{pk}/devolver/` |
| `revision` | `/repositorio/versao/{pk}/` |
| `save_work` | `/obra/{pk}/guardar/` |
| `start_upload` | `/gestao-biblioteca/carregar/{pk}/iniciar/` |
| `students` | `/gestao-biblioteca/estudantes/` |
| `submit_deposit` | `/repositorio/depositar/` |
| `upload` | `/gestao-biblioteca/carregar/{pk}/` |
| `upload_chunks` | `/gestao-biblioteca/partes/{upload_id}/` |
| `work` | `/obra/{pk}/` |
| `work_bibliography` | `/obra/{pk}/edicao/{edition_pk}/exportar/{format}/` |
| `work_state` | `/gestao-biblioteca/obras/{pk}/estado/` |

## 161 testes Django

A suite PostgreSQL passou integralmente. As quatro exclusões de SQLite exigem bloqueios por linha. Os resultados não atestam o funcionamento dos serviços externos reais.

| Classe | Caso | PostgreSQL 17 | SQLite |
|---|---|---|---|
| accounts.tests.CredentialRenewalTests | `test_authorized_renewal_restores_access_and_audits` | Passou | Passou |
| accounts.tests.CredentialRenewalTests | `test_missing_validity_is_explained` | Passou | Passou |
| accounts.tests.CredentialRenewalTests | `test_renewal_does_not_reactivate_suspended_or_pending_accounts` | Passou | Passou |
| accounts.tests.CredentialRenewalTests | `test_requires_confirmation_reason_and_valid_future_date` | Passou | Passou |
| accounts.tests.CredentialRenewalTests | `test_student_cannot_renew_own_credential` | Passou | Passou |
| accounts.tests.SeparateLoginTests | `test_authenticated_portal_response_is_private_and_not_stored` | Passou | Passou |
| accounts.tests.SeparateLoginTests | `test_management_logout_returns_to_management_login` | Passou | Passou |
| accounts.tests.SeparateLoginTests | `test_portal_logout_returns_to_student_login` | Passou | Passou |
| accounts.tests.SeparateLoginTests | `test_student_credentials_cannot_open_administrative_session` | Passou | Passou |
| accounts.tests.SeparateLoginTests | `test_student_login_omits_administration_link` | Passou | Passou |
| accounts.tests.StaffInvitationTests | `test_cannot_invite_existing_account_or_use_an_unconfigured_host` | Passou | Passou |
| accounts.tests.StaffInvitationTests | `test_individual_invitation_activates_and_grants_only_library_role` | Passou | Passou |
| accounts.tests.StaffInvitationTests | `test_invitation_form_accepts_https_same_origin_referer_without_token_path` | Passou | Passou |
| accounts.tests.StaffInvitationTests | `test_reissue_invalidates_old_link_and_preserves_account` | Passou | Passou |
| accounts.tests.StudentRegistrationTests | `test_self_registration_requires_institutional_approval` | Passou | Passou |
| assist.tests.AssistantTests | `test_evidence_and_privacy` | Passou | Passou |
| assist.tests.AssistantTests | `test_modes_and_embargo` | Passou | Passou |
| assist.tests.AssistantTests | `test_permissions` | Passou | Passou |
| assist.tests.AssistantTests | `test_recheck` | Passou | Passou |
| bridge.tests.BridgeTests | `test_disabled` | Passou | Passou |
| bridge.tests.BridgeTests | `test_key` | Passou | Passou |
| bridge.tests.BridgeTests | `test_login` | Passou | Passou |
| bridge.tests.BridgeTests | `test_page` | Passou | Passou |
| bridge.tests.BridgeTests | `test_profile_exchange` | Passou | Passou |
| bridge.tests.BridgeTests | `test_retention` | Passou | Passou |
| catalog.test_availability.AvailabilityTests | `test_block_reassignment_during_consultation_but_allow_condition_notes` | Passou | Passou |
| catalog.test_availability.AvailabilityTests | `test_last_copy_remains_published_without_disclosing_the_reader` | Passou | Passou |
| catalog.test_availability.AvailabilityTests | `test_mixed_editions_filters_and_non_local_states` | Passou | Passou |
| catalog.test_availability.AvailabilityTests | `test_only_staff_can_change_occupancy_and_credentials_must_be_valid` | Passou | Passou |
| catalog.test_metadata.MetadataTests | `test_author_directory_and_orcid` | Passou | Passou |
| catalog.test_metadata.MetadataTests | `test_csv_extended_preview_and_conflict_rollback` | Passou | Passou |
| catalog.test_metadata.MetadataTests | `test_ebook_cannot_bypass_exclusive_loan` | Passou | Passou |
| catalog.test_metadata.MetadataTests | `test_edition_fields_and_protected_exports` | Passou | Passou |
| catalog.test_metadata.MetadataTests | `test_identifier_rules_and_editor` | Passou | Passou |
| catalog.test_metadata.MetadataTests | `test_kinds_and_classification` | Passou | Passou |
| catalog.test_scientific_sources.ScientificSourceTests | `test_hal_opens_source_full_text_and_ignores_unsafe_links` | Passou | Passou |
| catalog.test_scientific_sources.ScientificSourceTests | `test_harvest_resumes_updates_and_removes_deleted_records` | Passou | Passou |
| catalog.test_scientific_sources.ScientificSourceTests | `test_medrxiv_handles_doi_and_published_version` | Passou | Passou |
| catalog.tests.CatalogueTest | `test_academic_filters_combine_and_preserve_student_scope` | Passou | Passou |
| catalog.tests.CatalogueTest | `test_academic_visibility` | Passou | Passou |
| catalog.tests.CatalogueTest | `test_apa_article_and_structured_author` | Passou | Passou |
| catalog.tests.CatalogueTest | `test_apa_export` | Passou | Passou |
| catalog.tests.CatalogueTest | `test_bibliographic_export_respects_work_and_edition` | Passou | Passou |
| catalog.tests.CatalogueTest | `test_collection_visibility_and_combined_filter` | Passou | Passou |
| catalog.tests.CatalogueTest | `test_coordinator_can_only_manage_assigned_units` | Passou | Passou |
| catalog.tests.CatalogueTest | `test_export_metadata_only_editor_and_published` | Passou | Passou |
| catalog.tests.CatalogueTest | `test_import_preview_duplicates_and_permissions` | Passou | Passou |
| catalog.tests.CatalogueTest | `test_last_local_copy_unpublishes_work_without_digital_edition` | Passou | Passou |
| catalog.tests.CatalogueTest | `test_local_consultation_and_return` | Passou | Passou |
| catalog.tests.CatalogueTest | `test_metadata_save_preserves_concurrent_publication_change` | Passou | Passou |
| catalog.tests.CatalogueTest | `test_saved_works_are_private_idempotent_and_follow_publication` | Passou | Passou |
| catalog.tests.CatalogueTest | `test_scoped_academic_membership` | Passou | Passou |
| catalog.tests.ResearchTest | `test_arxiv_search_renders_preprints_in_the_portal` | Passou | Passou |
| catalog.tests.ResearchTest | `test_directory_and_external_links` | Passou | Passou |
| catalog.tests.ResearchTest | `test_external_provider_does_not_scrape` | Passou | Passou |
| catalog.tests.ResearchTest | `test_internet_archive_pdf_streams_public_byte_ranges` | Passou | Passou |
| catalog.tests.ResearchTest | `test_internet_archive_reader_opens_only_public_full_text` | Passou | Passou |
| catalog.tests.ResearchTest | `test_internet_archive_search_displays_texts_and_original_records` | Passou | Passou |
| catalog.tests.ResearchTest | `test_pubmed_search` | Passou | Passou |
| catalog.tests.ResearchTest | `test_requires_authentication` | Passou | Passou |
| circulation.test_operations.Operations | `test_files_and_receipt` | Passou | Passou |
| circulation.test_operations.Operations | `test_policy_access_and_create` | Passou | Passou |
| circulation.test_operations.Operations | `test_private_email_once` | Passou | Passou |
| circulation.test_reservations.ClosedQueueTests | `test_disabled_even_with_matching_groups` | Passou | Passou |
| circulation.test_reservations.QueueTests | `test_access_and_explicit_rule` | Passou | Passou |
| circulation.test_reservations.QueueTests | `test_cancel_then_collect_specific_copy` | Passou | Passou |
| circulation.test_reservations.QueueTests | `test_consultations_counted_once_and_dates_do_not_change_snapshot` | Passou | Passou |
| circulation.test_reservations.QueueTests | `test_digital_history_only_for_owner` | Passou | Passou |
| circulation.test_reservations.QueueTests | `test_expiry_releases_to_earliest_compatible_request` | Passou | Passou |
| circulation.test_reservations.QueueTests | `test_local_return_and_suspension` | Passou | Passou |
| circulation.test_reservations.QueueTests | `test_other_eligible_rule_with_free_copy` | Passou | Passou |
| circulation.test_reservations.QueueTests | `test_private_inbox_and_deadlines_once_per_event` | Passou | Passou |
| circulation.test_reservations.QueueTests | `test_report_protects_scope_and_exports_only_totals` | Passou | Passou |
| circulation.test_reservations.QueueTests | `test_return_promotes_and_waiter_prevents_renewal` | Passou | Passou |
| circulation.tests.ClosedTests | `test_off_by_default_even_with_rule_and_permissions` | Passou | Passou |
| circulation.tests.ClosedTests | `test_suspension_allows_only_returns_even_after_credential_expiry` | Passou | Passou |
| circulation.tests.LifecycleTests | `test_database_constraint_and_audit_rollback` | Passou | Passou |
| circulation.tests.LifecycleTests | `test_desk_history_private_and_idempotent` | Passou | Passou |
| circulation.tests.LifecycleTests | `test_overdue_and_changed_rule_preserve_agreed_due_date` | Passou | Passou |
| circulation.tests.LifecycleTests | `test_permissions_scope_csrf_and_post_only` | Passou | Passou |
| circulation.tests.LifecycleTests | `test_physical_and_local_share_availability` | Passou | Passou |
| circulation.tests.LifecycleTests | `test_rule_and_reader_must_be_unambiguous_and_eligible` | Passou | Passou |
| discovery.tests.DiscoveryTests | `test_constraints` | Passou | Passou |
| discovery.tests.DiscoveryTests | `test_dedup` | Passou | Passou |
| discovery.tests.DiscoveryTests | `test_local` | Passou | Passou |
| discovery.tests.DiscoveryTests | `test_repository_embargo` | Passou | Passou |
| discovery.tests.DiscoveryTests | `test_sources` | Passou | Passou |
| discovery.tests.DiscoveryTests | `test_text_permissions` | Passou | Passou |
| documents.tests.LibraryTest | `test_background_checks_publish_and_replacement` | Passou | Passou |
| documents.tests.LibraryTest | `test_bad_import_is_reported_before_confirmation` | Passou | Passou |
| documents.tests.LibraryTest | `test_copy_failure_does_not_leave_partial_or_replace_original` | Passou | Passou |
| documents.tests.LibraryTest | `test_cover_is_private_and_optimized` | Passou | Passou |
| documents.tests.LibraryTest | `test_daily_cleanup_removes_expired_partial_uploads_and_counters` | Passou | Passou |
| documents.tests.LibraryTest | `test_dashboard_filters_match_lists` | Passou | Passou |
| documents.tests.LibraryTest | `test_dashboard_links_and_document_queue_respect_permissions` | Passou | Passou |
| documents.tests.LibraryTest | `test_digital_loan_limits_and_expiration` | Passou | Passou |
| documents.tests.LibraryTest | `test_download_and_byte_ranges` | Passou | Passou |
| documents.tests.LibraryTest | `test_draft_publication_requires_reviewed_version_or_physical_copy` | Passou | Passou |
| documents.tests.LibraryTest | `test_drafts_processing_unknown_and_raw_paths` | Passou | Passou |
| documents.tests.LibraryTest | `test_expired_and_suspended_accounts_cannot_read` | Passou | Passou |
| documents.tests.LibraryTest | `test_failed_docx_cannot_publish` | Passou | Passou |
| documents.tests.LibraryTest | `test_guest_catalogue_bytes_and_download` | Passou | Passou |
| documents.tests.LibraryTest | `test_import_is_idempotent_and_does_not_suspend_missing` | Passou | Passou |
| documents.tests.LibraryTest | `test_index_command_and_permission` | Passou | Passou |
| documents.tests.LibraryTest | `test_large_upload_above_100_mib_and_resume` | Passou | Passou |
| documents.tests.LibraryTest | `test_legacy_management_redirect_preserves_route_query_and_method` | Passou | Passou |
| documents.tests.LibraryTest | `test_library_name_on_portal_and_management_pages` | Passou | Passou |
| documents.tests.LibraryTest | `test_login_and_recovery_throttle` | Passou | Passou |
| documents.tests.LibraryTest | `test_management_dashboard_and_audit_scope` | Passou | Passou |
| documents.tests.LibraryTest | `test_manual_identity_activation_is_single_use` | Passou | Passou |
| documents.tests.LibraryTest | `test_new_digital_work_and_expanded_upload_formats` | Passou | Passou |
| documents.tests.LibraryTest | `test_new_digital_work_with_cover_storage_failure_preserves_form` | Passou | Passou |
| documents.tests.LibraryTest | `test_notebook_search_and_filtered_export` | Passou | Passou |
| documents.tests.LibraryTest | `test_notes_are_private_and_follow_access` | Passou | Passou |
| documents.tests.LibraryTest | `test_odt_and_text_format_validation` | Passou | Passou |
| documents.tests.LibraryTest | `test_old_admin_routes_are_unavailable` | Passou | Passou |
| documents.tests.LibraryTest | `test_page_note_validation_edit_and_delete` | Passou | Passou |
| documents.tests.LibraryTest | `test_password_recovery_changes_existing_account` | Passou | Passou |
| documents.tests.LibraryTest | `test_password_recovery_via_resend` | Passou | Passou |
| documents.tests.LibraryTest | `test_physical_inventory_uses_existing_editor_permissions` | Passou | Passou |
| documents.tests.LibraryTest | `test_physical_location_and_native_search` | Passou | Passou |
| documents.tests.LibraryTest | `test_portal_and_management_have_distinct_navigation_and_permissions` | Passou | Passou |
| documents.tests.LibraryTest | `test_profile_number_immutable` | Passou | Passou |
| documents.tests.LibraryTest | `test_progress_and_bookmarks` | Passou | Passou |
| documents.tests.LibraryTest | `test_published_catalogue_and_all_digital_works` | Passou | Passou |
| documents.tests.LibraryTest | `test_search_text_respects_lending_and_publication` | Passou | Passou |
| documents.tests.LibraryTest | `test_suspend_invalidates_open_and_reactivated_session` | Passou | Passou |
| documents.tests.LibraryTest | `test_technical_profile_has_no_editorial_access` | Passou | Passou |
| documents.tests.LibraryTest | `test_upload_without_hard_links_preserves_source_for_retry` | Passou | Passou |
| lab.tests.LabTests | `test_bibliography` | Passou | Passou |
| lab.tests.LabTests | `test_document` | Passou | Passou |
| lab.tests.LabTests | `test_doi_and_edit` | Passou | Passou |
| lab.tests.LabTests | `test_history_and_preparation` | Passou | Passou |
| lab.tests.LabTests | `test_import_and_dedup` | Passou | Passou |
| lab.tests.LabTests | `test_private` | Passou | Passou |
| lab.tests.LabTests | `test_scanned_document` | Passou | Passou |
| learning.tests.CourseTests | `test_catalogue_and_scope` | Passou | Passou |
| learning.tests.CourseTests | `test_dashboard_privacy` | Passou | Passou |
| learning.tests.CourseTests | `test_manage_content` | Passou | Passou |
| learning.tests.CourseTests | `test_progress_and_authorization` | Passou | Passou |
| office.tests.OfficeTests | `test_access` | Passou | Passou |
| office.tests.OfficeTests | `test_once` | Passou | Passou |
| office.tests.OfficeTests | `test_register` | Passou | Passou |
| office.tests.OfficeTests | `test_report` | Passou | Passou |
| repository.tests.Deposits | `test_author_and_faculty` | Passou | Passou |
| repository.tests.Deposits | `test_embargo_and_exports` | Passou | Passou |
| repository.tests.Deposits | `test_invalid_upload_review_and_feedback` | Passou | Passou |
| repository.tests.Deposits | `test_oai` | Passou | Passou |
| repository.tests.Deposits | `test_quarantine_and_campus` | Passou | Passou |
| repository.tests.Deposits | `test_roles_and_no_self_approval` | Passou | Passou |
| repository.tests.Deposits | `test_workflow_and_preservation` | Passou | Passou |
| catalog.test_availability.ConcurrentConsultationTests | `test_two_desks_request_the_last_copy` | Passou | Ignorado |
| circulation.test_reservations.RaceTests | `test_two_readers_and_one_free_copy` | Passou | Ignorado |
| circulation.tests.ConcurrentTests | `test_consultation_and_external_loan_cannot_overlap` | Passou | Ignorado |
| circulation.tests.ConcurrentTests | `test_last_place_is_locked_across_different_works` | Passou | Ignorado |
| lab.test_processing.Processing | `test_keywords` | Passou | Passou |
| lab.test_processing.Processing | `test_ocr` | Passou | Passou |
| documents.test_remote_processor.PrivateTransportTests | `test_authorization_and_converted_formats_round_trip` | Passou | Passou |
| documents.test_remote_processor.PrivateTransportTests | `test_isolated_worker_result_and_cleanup` | Passou | Passou |
| documents.test_remote_processor.PrivateTransportTests | `test_rejects_insecure_external_origin` | Passou | Passou |
| documents.test_remote_processor.PrivateTransportTests | `test_remote_origin_uses_https` | Passou | Passou |
