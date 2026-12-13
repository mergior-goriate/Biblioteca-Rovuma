# Catalogação e intercâmbio de metadados

## Percurso do bibliotecário

1. Abra **Localizações, autores e assuntos**. Procure pelo nome, forma APA, ORCID ou afiliação antes de criar um autor. Um autor pode representar uma entidade. Use apenas dados bibliográficos cuja divulgação seja autorizada. O nome mantém a unicidade anterior. Em caso de homónimos, confirme a forma de autoridade com a equipa antes de associar obras.
2. Em **Obras e edições**, escolha a categoria da obra e, se conhecido, o sistema e o código de classificação. O sistema pode ser CDU, CDD, LCC ou local. Os dois campos são opcionais e devem ser preenchidos em conjunto. O sistema verifica a presença do par. A interpretação do código cabe ao catalogador.
3. Associe os autores, assuntos e colecções. O tipo «Colecção especial» descreve um recurso. Os agrupamentos editoriais do catálogo continuam em **Colecções**. A categoria não altera a licença, o estado de publicação nem a disponibilidade.
4. Crie ou edite uma edição. A secção correspondente ao material fica aberta. As restantes continuam acessíveis e os campos com valores ou erros ficam visíveis. A editora e a instituição aceitam texto e sugerem até 200 nomes existentes por campo. A correcção de um nome numa edição não altera as outras.
5. Use **Novo identificador** para associar cada número à edição correcta. Aplique a revisão de direitos e a publicação já usadas na biblioteca. Não registe URLs confidenciais, chaves nem ligações privadas no campo de fonte pública.

| Material | Dados que ajudam a identificá-lo |
| --- | --- |
| Livros, e-books, manuais, enciclopédias e dicionários | Editora, ano, número da edição, ISBN e suporte |
| Revistas, periódicos, jornais e artigos | Revista, volume, número, páginas ou número de artigo, ISSN ou DOI |
| Teses, dissertações, monografias e materiais didácticos | Instituição, programa, orientação, natureza do trabalho e Handle |
| Actas, relatórios e documentos institucionais | Congresso, instituição responsável, série e fonte pública |
| Mapas e atlas | Escala e descrição física |
| Multimédia | Duração positiva e suporte |
| Manuscritos, arquivos e colecções especiais | Fundo, descrição física e identificador local |

Uma categoria multimédia permite catalogar a obra. Os formatos de carregamento e leitura existentes mantêm-se. Os e-books com política de empréstimo seguem a exclusividade por obra dos livros e manuais. Durante um empréstimo activo, uma alteração de tipo que mude a regra de simultaneidade é recusada. Não se activam empréstimos físicos externos.

## Identificadores

- A entrada de um [ORCID](https://support.orcid.org/hc/en-us/articles/360006897674-Structure-of-the-ORCID-Identifier) aceita o endereço ou os 16 caracteres e verifica o dígito de controlo. A forma normalizada é única quando preenchida.
- São aceites [ISBN](https://www.isbn-international.org/index.php/node/10) com 10 ou 13 caracteres e [ISSN](https://www.issn.org/wp-content/uploads/2025/05/Manual-ISSN_ENG-marc21_May2025.pdf#page=59) com oito. A validação inclui o dígito de controlo. O ISBN é guardado sem separadores e o ISSN em dois grupos.
- DOI e Handle aceitam também os endereços dos respectivos resolvedores. URI exige um esquema. Outros sistemas locais permanecem disponíveis. A validação é local e não comprova registo, autoria ou licença. Não há emissão de identificadores nem consulta externa.
- Os identificadores antigos mantêm a grafia original. A unicidade da base continua a incidir sobre o par sistema e valor. Procure variantes antigas antes de criar um identificador. Registos equivalentes com grafias legadas diferentes exigem revisão humana.

## Importação

O CSV UTF-8 de oito colunas continua válido. Pode acrescentar qualquer subconjunto das seis colunas opcionais abaixo. O formulário mostra os códigos de tipo. A localização deve existir e o inventário deve ser novo.

```csv
titulo,idioma,edicao,ano,editora,autores,inventario,localizacao,tipo,sistema,classificacao,instituicao,esquema,identificador
Obra de demonstração,Português,Original,2026,,Autora de teste,TESTE-01,Sala A,masters,CDU,574,Entidade de teste,Local,DEMO-01
```

Cada linha regista um exemplar. Separe autores com ponto e vírgula. Use uma linha por inventário. A importação aceita um identificador por linha. Acrescente os restantes na edição. Para reutilizar uma edição em rascunho com identificador já registado, confirme os dados e omita o par esquema/identificador. Os rascunhos são procurados por título e idioma. Uma divergência nos metadados opcionais protegidos ou um conflito de unicidade cancela o lote. Não se publicam obras por CSV.

## Pesquisa e exportação

Na pesquisa do catálogo pode indicar o código de classificação, autor, forma APA, ORCID, instituição, editora, revista, programa, orientador, congresso, série ou identificador. Combine com o filtro **Tipo**. A ficha apresenta a classificação e os dados preenchidos da edição.

O endereço autenticado `GET /obra/<pk>/edicao/<edition_pk>/exportar/json/` devolve metadados de uma edição de obra publicada. A edição deve pertencer à obra. O JSON inclui autores com ORCID, assuntos, termos de utilização, identificadores e duração em formato ISO 8601 quando disponível. Exclui afiliações dos autores, consultas, credenciais, ficheiros, inventário e licenças internas. A exportação administrativa em lote preserva as chaves anteriores e acrescenta `rovuma:metadata`. APA, RIS e BibTeX continuam a exigir revisão bibliográfica. Dados ausentes não são completados por inferência.

## Actualização e recuperação

As migrações independentes de dados de demonstração e de metadados convergem em `0012_merge_brand_and_metadata`, sem operações adicionais. Use os nomes completos das migrações para identificar os dois ramos de 0011. Recuar até 0010 também desfaz a actualização FC dos dados de demonstração. Para manter FC ao retirar apenas os novos campos, valide primeiro o plano para `0011_demo_library_name` e a lista de operações no ambiente isolado. Não presuma que apontar para um dos ramos remove o outro.

A migração `catalog.0011_bibliographic_metadata` acrescenta campos opcionais a Author, Work e Edition e expande as opções de tipo. Preserva os seis códigos existentes. O registo de auditoria de edições manuais inclui os nomes dos campos alterados. Não constitui uma cópia de versões anteriores.

Antes de intervir em dados institucionais, valide uma cópia da base e dos volumes com um restauro isolado, conforme o [guia de operações](operacoes.md). Ensaie a actualização em homologação. Execute `python manage.py migrate --plan`, aplique a migração no ambiente autorizado e confira as obras, autores, identificadores e exemplares. Execute `python manage.py test catalog.test_metadata catalog.tests.CatalogueTest` numa base de testes separada.

Se for necessário recuar, suspenda escritas e preserve todas as alterações posteriores à cópia. A reversão para 0010 remove os campos novos e não converte categorias novas em categorias antigas. Não a execute sobre dados novos sem exportação, reconciliação e decisão explícita. Para recuperar a versão anterior, restaure a cópia validada juntamente com o código correspondente e confirme as contagens e ligações antes de reabrir.
