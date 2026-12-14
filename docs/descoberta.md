# Pesquisa científica · Fase 3

Abra **Pesquisa unificada** no início ou em Bases de dados. Em `/descoberta/`, consulte o catálogo autorizado e o repositório publicado. Para incluir fontes externas seleccione as caixas correspondentes. Só o termo principal ou o primeiro filtro textual preenchido é enviado. Não use dados privados. Ano, tipo, instituição, área, identificadores e restantes filtros refinam os resultados recebidos. Campos desconhecidos não satisfazem um filtro específico. A consulta de bioRxiv e medRxiv requer DOI ou intervalo AAAA-MM-DD/AAAA-MM-DD até 31 dias.

## Arquitectura e limites

As páginas de pesquisa unificada e de bases de dados omitem as notas técnicas no fim do formulário e da lista de fontes. Os filtros e as ligações oficiais continuam disponíveis.

A aplicação consulta até cinco APIs escolhidas em paralelo, com até oito resultados por API e até 200 candidatos por conjunto local. A ordenação é aplicada a essa amostra. A relevância dá prioridade ao título e aos autores. A contagem de citações depende da fonte. O DOI normalizado agrupa duplicados e conserva ligações de proveniência. Texto integral significa ligação indicada ou documento local livre de empréstimo digital. Uma ligação não autoriza redistribuição. Os metadados, resumos e ligações externas são distinguidos no portal. Não há transferência de PDF externo para o acervo.

O limite de consultas federadas é de 30 por endereço em 15 minutos. O cache de API dura cinco minutos, ou 30 segundos após falha. O intervalo local entre consultas é de pelo menos um segundo por conector. Os registos de erro indicam fonte e classe da falha sem termos ou credenciais. O cache Django local não coordena processos distintos. Antes de escalar, configure cache partilhado com add atómico e confirme as quotas da instituição em conjunto com os outros consumidores. Respeite os avisos de licença das fontes.

| Fonte e documentação | Operação e restrições |
| --- | --- |
| [AfricArXiv](https://zenodo.org/communities/africarxiv/) e [Zenodo](https://developers.zenodo.org/) | Comunidade e índice geral via REST. Limite de pesquisa de 30 pedidos por minuto, intervalo local partilhado de dois segundos. |
| [bioRxiv e medRxiv](https://api.biorxiv.org/) | API details, primeira página, sem consulta genérica de texto. |
| [CORE](https://core.ac.uk/services/api) | API v3 com CORE_API_KEY. Quota do plano, intervalo local de dez segundos. |
| [SciELO Preprints](https://preprints.scielo.org/index.php/scielo/oai/), [OAPEN](https://library.oapen.org/oai/request) e [DOAB](https://directory.doabooks.org/oai/request) | OAI-PMH, apenas pesquisa no índice local. Limite por execução configurável em páginas. |
| [PubMed](https://www.ncbi.nlm.nih.gov/books/NBK25497/) | E-utilities, pesquisa e resumo. Três pedidos por segundo sem chave, dez com NCBI_API_KEY. |
| [Europe PMC](https://europepmc.org/RestfulWebService) | REST, primeira página com ligação a texto aberto quando indicado. |
| [Crossref](https://www.crossref.org/documentation/retrieve-metadata/rest-api/access-and-authentication/) | REST, consulta exacta por DOI ou bibliográfica. Uma lista por segundo no acesso público. RESEARCH_CONTACT_EMAIL opcional. |
| [OpenAlex](https://developers.openalex.org/) | Works. Exige OPENALEX_API_KEY nesta instalação e consome a quota da conta. |
| [OpenAIRE](https://graph.openaire.eu/docs/access/quickstart/) | Graph v4, research-products. Intervalo local de dois segundos. |
| [DOAJ](https://doaj.org/api/) | API de artigos. Metadados disponíveis segundo a política do directório. |
| [Semantic Scholar](https://api.semanticscholar.org/api-docs) | Graph v1, chave SEMANTIC_SCHOLAR_API_KEY opcional. Acesso partilhado sujeito a bloqueio e quota inicial de um pedido por segundo com chave. |
| [arXiv](https://info.arxiv.org/help/api/user-manual.html) | Atom, intervalo de três segundos. |
| [BASE](https://api.base-search.net/) | PerformSearch JSON. Autorização prévia e BASE_API_KEY obrigatórias, um pedido por segundo. |

Onde o fornecedor não apresenta um limite inequívoco, o intervalo local é uma precaução. Reconfirme quotas e autorização no piloto. Nenhuma chave é criada pelo sistema.

## Indexação, segurança e recuperação

Antes de intervir em dados existentes, valide uma cópia da base e dos volumes por restauro isolado. Confira migrate --plan e aplique migrate no ambiente autorizado. A migração discovery.0001 acrescenta RepositoryText, associado à revisão, com texto, data, opção de OCR e autorização. Restringir o acesso à base e às suas cópias.

- Execute `python manage.py sync_scientific_sources --max-pages 1` para avançar os índices OAI-PMH. Verifique o progresso antes de agendar novas páginas.
- Para o catálogo use `python manage.py index_document UUID --authorization REFERENCIA`. Para o repositório use `python manage.py index_repository ID_DA_VERSAO --authorization REFERENCIA`. Acrescente `--ocr` para reconhecer páginas sem texto com Tesseract por+eng e Poppler instalados. Máximo de 50 páginas para OCR. Execute com limites de recursos.
- A pesquisa em texto volta a verificar publicação, acesso, embargo, autorização e ausência de política de empréstimo. Suspenda a indexação e remova índices cuja autorização tenha caducado. A reversão elimina o índice do repositório. Reconstrua apenas a partir dos originais verificados e com nova confirmação de direitos.
- Execute `python manage.py test discovery catalog.test_scientific_sources`. Teste indisponibilidade externa, cache, credenciais e pesquisa restrita antes da homologação.
