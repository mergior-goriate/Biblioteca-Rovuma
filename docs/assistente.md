# Assistente académico local

No Painel pessoal, abra Assistente académico. Seleccione uma tarefa e até doze fontes ou deixe a selecção vazia para consultar todo o conjunto disponível quando há até doze. Use termos específicos. Para resumir uma obra inteira dentro do limite, seleccione apenas essa obra e deixe o tema vazio. Para comparar, seleccione duas. Confirme os excertos nas fichas ligadas antes de citar. A numeração de excertos é interna. Só há indicação de página quando o índice inclui separadores.

## Método e limites

As palavras são normalizadas com um vocabulário português de equivalências temáticas. A pesquisa combina TF-IDF e análise semântica latente (NumPy) sobre até 160 passagens dos primeiros 60 000 caracteres de cada original, repartindo o limite de passagens entre as fontes. A ordenação reflecte afinidade estatística. Perguntas e explicações exigem a presença conjunta dos termos relevantes ou equivalentes. As explicações dão prioridade a frases de definição. O resumo selecciona até três passagens representativas. Conceitos candidatos, termos comuns e exclusivos, sugestões de leitura e expressões booleanas são inferências para explorar. Uma correspondência temática pode não responder à pergunta. Verifique o contexto e eventuais erros de OCR. Não há geração livre nem serviços externos.

## Bibliotecário e licenças

1. Confirme por escrito os direitos de indexação, análise e apresentação de excertos. Indexe apenas documentos licenciados com o procedimento habitual. O comando index_document conserva a separação de páginas em novos índices.
2. Atribua o papel curador_assistente a um gestor do acervo com manage.py set_role UTILIZADOR curador_assistente --actor RESPONSAVEL --reason MOTIVO.
3. Em Gestão de autorizações, confirme a versão e introduza a referência institucional. Uma nova indexação requer nova aprovação. Use Revogar para retirar uma autorização. Revogue antes de alterar direitos.
4. O catálogo exige credencial válida ou gestão do acervo, versão e obra publicadas, descarregamento e ausência de política de empréstimo. O repositório exige revisão publicada, acesso público e embargo levantado. Os projectos privados e originais fechados ficam excluídos.

## API, privacidade e recuperação

GET /assistente/ apresenta o formulário. POST com CSRF aceita mode, q e sources repetido, com os identificadores do formulário. A gestão utiliza grant com reference ou revoke. O serviço revalida fontes em cada pedido e limita análises por endereço a 30 em 15 minutos. As respostas são privadas sem cache. assist_source guarda original, responsável, referência e data do índice. assist_usage guarda data, modo, contagens e custo externo em USD (zero no motor local, excluindo infra-estrutura). Não regista perguntas ou excertos. Evite registar corpos POST no proxy.

Antes da instalação, copie e valide a base e os ficheiros privados. Instale requirements.txt, execute migrate e manage.py test assist learning em homologação. Comece sem fontes. Para desligar, defina ACADEMIC_ASSISTANT_ENABLED=0 e reinicie os processos web. Confirme resposta 404 com uma conta elegível. Para recuperar, suspenda escritas e restaure código, base e originais compatíveis. A reversão de assist 0001 elimina autorizações e métricas.
