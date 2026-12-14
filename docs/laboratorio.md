# Laboratório académico · Fase 4

## Guia de utilização

Abra **Laboratório** no portal ou **Laboratório académico** na pesquisa unificada. O acesso em `/laboratorio/` requer uma conta de estudante com credencial válida, docente, investigador ou editor autorizado. Só o titular tem acesso ao conteúdo do projecto, mesmo quando outra conta tem permissões de gestão do acervo.

1. Crie um projecto com nome e notas. Registe uma referência manualmente ou pesquise o DOI na Crossref. A consulta externa envia o DOI e só preenche o formulário se o identificador devolvido coincidir. Confira os campos antes de guardar.
2. Em **Pesquisa unificada**, seleccione o projecto junto de um resultado e use **Preparar referência**. A assinatura dos dados é válida por 30 minutos e apenas para a conta que fez a consulta. Confirme a separação e a ordem dos autores, o tipo, o ano e o endereço da fonte.
3. Use uma linha por autor. Para nomes pessoais use Apelido, Nome. Um nome sem vírgula fica literal. Identifique a pasta e marque o estado **Por ler**, **Em leitura** ou **Lido**. Pode editar os dados, mudar a pasta, escrever notas e filtrar por pasta ou estado. O campo de pesquisa do projecto inclui títulos, autores, DOI, notas, anotações e texto extraído de documentos disponíveis.
4. No formulário de pesquisa unificada, seleccione **Guardar consulta** nos filtros avançados para manter um histórico privado. No laboratório consulte as últimas 50 pesquisas guardadas ou limpe todo o histórico. Repetir uma pesquisa volta a consultar as fontes seleccionadas.
5. Abra a referência para comparar as cinco versões da citação. O gerador usa estilos CSL com citeproc-py. APA é a 7.ª edição, Vancouver é a variante Elsevier, Harvard é Cite Them Right, IEEE usa numeração e Chicago é autor-data. A saída é texto simples. Confirme capitalização, pontuação, abreviaturas, ordem e requisitos da faculdade antes de entregar.
6. As referências sem autor ou ano ficam assinaladas e fora da bibliografia formatada. Não são criados dados para preencher lacunas. A exportação TXT usa o estilo seleccionado. BibTeX, RIS e JSON preservam referências incompletas e excluem notas privadas, ficheiros e anotações. Tipos sem correspondência segura em BibTeX usam misc.
7. Para importar, seleccione um ficheiro UTF-8 com até 100 referências e 256 KiB. São aceites RIS simples, BibTeX sem macros ou preâmbulos e JSON na estrutura exportada. Reveja os dados após a operação. Verifique em particular os tipos, os nomes de entidades e os caracteres especiais. DOI repetidos no mesmo projecto são ignorados.

## Documentos autorizados

Cada referência pode ter um anexo PDF, DOCX, ODT ou TXT até 10 MiB. Indique a autorização para processamento e conversão. Não carregue documentos cuja licença não o permita. Seleccione OCR para PDF sem camada de texto. Os originais ficam em PRIVATE_ROOT/lab com nomes gerados pelo servidor. A leitura, descarga e indexação são privadas. Um ficheiro em quarentena não é servido.

O comando `python manage.py process_lab` verifica SHA-256, exige análise ClamAV, valida o formato e converte DOCX, ODT e TXT para PDF via LibreOffice. Valida o PDF e extrai texto com pypdf. O OCR usa Poppler e Tesseract por+eng em documentos com até 50 páginas, apenas nas páginas sem texto. Os campos incorporados são exibidos como metadados do PDF, incluindo quando o PDF resulta de conversão. As palavras-chave são sugestões por frequência. Não substituem a revisão bibliográfica.

Depois do processamento, abra o PDF, descarregue o texto em TXT ou adicione anotações com números de página válidos. Remover a referência elimina também as anotações e o anexo após confirmação. A pasta pode ficar vazia no servidor. O caderno de notas do leitor do catálogo continua a usar as regras de acesso originais.

## Instalação, operação e segurança

- Antes de qualquer alteração em dados existentes, ensaie o restauro da base e do volume privado numa instalação isolada. Instale as versões de requirements.txt. Em Windows utilize um directório curto com suporte a caminhos longos para a colecção de estilos. Confira `python manage.py migrate --plan` e aplique `python manage.py migrate` no ambiente autorizado.
- O alvo processor do Dockerfile inclui as ferramentas de conversão e OCR. Durante a construção, `python -m ops.verify_ocr` confirma a presença dos dois idiomas e o reconhecimento de um PDF de ensaio. A fila normal do catálogo não executa process_lab.
- Configure uma execução periódica separada e sem sobreposição para process_lab. Use utilizador sem privilégios, acesso mínimo à base e ao volume privado, sem saída para a Internet, limites de CPU, memória e disco e assinaturas ClamAV actualizadas. Não use assinaturas de demonstração em serviço real. Não exponha a pasta privada por HTTP. Não dê ao processador isolado do catálogo acesso geral à base.
- Verifique erros e espaço em disco. Qualquer falha conserva o documento na quarentena. Corrija dependências, direitos ou ficheiros antes de repetir. Não altere ready manualmente. Se o original não permitir extracção de texto, volte a submeter com OCR quando adequado.
- Os formulários de escrita exigem sessão e CSRF. A preparação a partir da pesquisa usa POST em `/laboratorio/guardar/`. As exportações GET em `/laboratorio/projecto/<id>/` usam export=bib, ris, json ou txt e os filtros aplicados. A consulta de DOI é opcional. A análise do documento não usa APIs externas.
- Execute `python manage.py test discovery lab` e a bateria completa. Valide também os conversores com dados fictícios em homologação. A reversão de lab.0001 elimina as tabelas privadas. Pare escritas e processamento, preserve eventuais dados posteriores e restaure base, ficheiros e código correspondentes em isolamento. Confira hashes, vínculos, quotas e permissões antes da reabertura.

Este desenvolvimento não configura tarefas no Railway. A homologação requer validação da retenção de dados, privacidade das pesquisas e direitos de tratamento.
