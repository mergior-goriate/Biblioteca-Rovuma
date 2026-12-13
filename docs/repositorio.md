# Repositório institucional da Biblioteca Rovuma FC

## Acesso e depósito

A pesquisa pública fica em `/repositorio/` e tem ligação no portal e no painel. Filtre por tipo ou pesquise título, autor, assunto, resumo, unidade ou identificador. Na ficha, siga a faculdade ou o ORCID para consultar trabalhos associados. Os trabalhos em avaliação só estão disponíveis ao titular habilitado e à equipa de revisão.

Um estudante com credencial válida pode depositar. As funções adicionais `docente` e `investigador` concedem `repository.submit_research`. Um revisor precisa de `catalog.manage_collection` e `repository.review_research` (função adicional `revisor`). Use o mecanismo institucional de grupos com `accounts.roles.ensure_role`. Registe quem autorizou cada atribuição. As migrações não atribuem funções.

1. Escolha **Depositar trabalho**. Seleccione monografia, dissertação, tese, artigo científico, preprint, relatório de investigação, trabalho de conferência, publicação institucional ou documento de projecto científico.
2. Indique título, ano, autores na ordem de autoria, faculdade, departamento do directório académico, idioma, resumo e palavras-chave. A faculdade é um nome declarado. Para associar autoridades existentes, indique os ORCID com os nomes exactos do catálogo. Os nomes escritos ficam na versão mesmo quando não existe uma autoridade associada.
3. Indique um DOI, Handle ou URI HTTPS existente, se aplicável. A aplicação atribui um URN UUID local estável e uma rota permanente. Não solicita nem valida registos de DOI junto de terceiros.
4. Escolha licença, acesso ao original e data de levantamento do embargo. Confirme os direitos. Os metadados são públicos após publicação, mesmo durante o embargo. Retire dados confidenciais do resumo. O original pode ser público, limitado à comunidade académica ou restrito ao depositante e revisores. A data liberta o acesso previsto a partir desse dia em Africa/Maputo.
5. Submeta um PDF até 50 MiB ou o limite global inferior. Acompanhe em **Os meus depósitos**. Uma devolução inclui o motivo. Submeta outra versão com o PDF corrigido. Uma versão publicada permanece disponível enquanto a substituta é analisada.

## Biblioteca e preservação

O percurso é recepção, quarentena, revisão, aprovação e publicação. O revisor abre **Fila de revisão** e examina o original após análise técnica, confirma autoria, unidade, licença, embargo e direitos, depois aprova e publica em operações distintas. Pode devolver com uma justificação. Não pode decidir sobre trabalho próprio.

`Deposit` conserva titular e UUID. `Revision` mantém metadados, vínculos a autores e departamento, número, datas, páginas, estado, motivo e SHA-256. Cada PDF ocupa um ficheiro próprio em `PRIVATE_ROOT/repository`. A base impede versões simultâneas em avaliação ou duas publicadas no mesmo depósito. A substituição e os eventos de auditoria são transaccionais. A versão anterior permanece no histórico privado. Os ficheiros devolvidos ou ainda em quarentena não são descarregáveis. O servidor verifica a integridade antes da publicação e de cada descarga.

## Instalação e operação

- Valide a recuperação de uma cópia da base e do volume privado num ambiente isolado antes de qualquer alteração. Siga [operações](operacoes.md). Instale as dependências, confirme `python manage.py migrate --plan` e aplique `python manage.py migrate` no ambiente autorizado. Verifique as migrações repository.0001 e 0002, permissões e ficheiros estáticos.
- Configure um processo restrito com acesso à base e ao volume privado, ClamAV actualizado e limites de memória e CPU. Execute periodicamente `python manage.py check_deposits`. Nunca sirva a pasta privada directamente. O comando verifica o hash, exige clamscan e valida a estrutura do PDF antes de libertar para revisão. Se a análise falhar, o ficheiro fica bloqueado. Examine os registos e as assinaturas, volte a executar ou devolva a submissão. O comando precisa de instalação independente do processador do catálogo.
- Execute `python manage.py check_deposits --verify` regularmente e após um restauro. Se um original faltar ou divergir, interrompa a publicação, isole a cópia e recupere da salvaguarda validada. Preserve a base e os ficheiros do mesmo instante. Teste os vínculos, contagens e embargos antes de reabrir. A reversão das migrações elimina associações e tabelas. Ensaie apenas em cópias descartáveis.
- Valide `python manage.py test repository` e a bateria completa com PostgreSQL. Os testes simulam a etapa externa do antivírus e exercitam a validação real da estrutura PDF. A homologação deve verificar ClamAV com assinaturas válidas, recuperação dos originais, políticas, consentimento, disponibilidade de espaço e monitorização.

## Integrações de leitura

| Rota | Finalidade |
| --- | --- |
| `/repositorio/registo/<uuid>/` | Ficha pública da versão actual |
| `/repositorio/registo/<uuid>/json/` | Dublin Core em JSON com listas de valores |
| `/repositorio/registo/<uuid>/xml/` | XML oai_dc com autores repetidos |
| `/repositorio/oai/?verb=Identify` | Identificação do serviço |
| `/repositorio/oai/?verb=ListRecords&metadataPrefix=oai_dc` | Colheita pública de registos |

A interface segue o [protocolo OAI-PMH 2.0](https://www.openarchives.org/OAI/openarchivesprotocol.html). Aceita GET e POST de leitura com Identify, ListMetadataFormats, ListIdentifiers, ListRecords, GetRecord e ListSets. Não há conjuntos nem registos de eliminação. ListSets devolve noSetHierarchy. Datas inclusivas em UTC no formato AAAA-MM-DD. As páginas têm até 50 entradas. Continue com o mesmo verbo e apenas o resumptionToken assinado, válido durante uma hora. A colheita não é uma fotografia imutável. Repita a janela mais recente se houver actualizações concorrentes. Configure OAI_ADMIN_EMAIL com uma caixa institucional autorizada e teste o endereço HTTPS canónico antes de anunciar a integração. Não foram registados serviços externos.
