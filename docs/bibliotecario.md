# Manual breve do bibliotecário

## Pesquisa e investigação

Consulte as [fontes e respectivos limites](descoberta.md) e o [guia do laboratório académico](laboratorio.md). Os projectos, as referências e as anotações pertencem ao utilizador. As permissões do acervo não permitem abrir projectos de terceiros.

## Produção científica e circulação

Consulte o [fluxo de revisão e publicação](repositorio.md) e as [políticas, comprovativos e relatórios](operacoes-circulacao.md).

## Consulta presencial

Para saídas e levantamentos, consulte o [balcão de empréstimos físicos](emprestimos-fisicos.md) e o [guia de reservas e relatórios](reservas-e-relatorios.md). Uma reserva atribuída ocupa o exemplar até ao levantamento ou libertação do pedido.

1. No painel, abra **Exemplares livres agora**. A lista exclui manutenção, indisponibilidade, retirada e consultas em curso. O filtro **Consulta local** inclui todos os exemplares destinados a essa modalidade.
2. Em **Consultas locais**, confirme o inventário e o número institucional. Registe a consulta antes da entrega. Se o registo for recusado, confirme a credencial e procure o exemplar em **Em consulta**. A pesquisa anterior não garante a entrega.
3. Registe a devolução ao receber o exemplar. Enquanto a consulta estiver aberta, pode anotar a conservação, mas deve aguardar a devolução para mudar o inventário, a localização ou o estado. O leitor vê apenas a disponibilidade e os dados do exemplar.

Consulte as [regras e decisões pendentes da circulação](circulacao.md) antes de preparar um piloto.

## Empréstimos físicos

O [balcão de empréstimos físicos](emprestimos-fisicos.md) é separado das consultas presenciais. As saídas e renovações estão desactivadas. Se existirem empréstimos em curso quando o serviço for suspenso, os operadores autorizados continuam a poder confirmar a devolução no painel.

## Gestão do acervo e das contas

Abra `/gestao-biblioteca/` e entre com a sua conta individual. Se perder a palavra-passe, utilize a recuperação com o endereço previamente validado. Quando a conta ainda não tiver um endereço validado, solicite ao responsável pela instalação uma ligação de recuperação individual e receba-a por um canal reservado. Em computador, use a barra lateral. Em telemóvel, abra **Menu administrativo**. O painel apresenta contagens por estado e liga directamente às listas filtradas. Em **Fila de documentos**, procure por obra ou ficheiro, filtre por processamento, revisão ou falha e seleccione **Gerir documento** para abrir a versão correspondente. Em **Obras e edições**, crie a obra e uma edição. Registe autores e assuntos em **Localizações, autores e assuntos** e seleccione-os na ficha da obra. Pode carregar uma capa em JPEG, PNG ou WebP, até 5 MiB. Acrescente identificadores bibliográficos quando disponíveis.

O menu **Exemplares físicos** permite procurar por inventário, obra ou localização e abrir um exemplar para edição. Para livros físicos, crie primeiro a localização em **Localizações, autores e assuntos**. Na edição, escolha **Novo exemplar**, registe o inventário e seleccione a situação administrativa. Publique a obra. A ficha apresenta a localização e a situação registada para consulta local.

Em **Obras e edições**, use **Carregar nova obra** para registar uma obra digital e carregar um ficheiro na primeira edição. Para uma obra já registada, escolha **Carregar documento** na edição pretendida. São aceites PDF, Word (DOCX), OpenDocument (ODT) e texto (TXT em UTF-8). Registe a licença ou a referência da autorização e seleccione a modalidade. Pode retomar a transferência seleccionando o mesmo ficheiro, no mesmo navegador, com os mesmos dados. Assim que a análise terminar, abra **Pré-visualizar**. Confirme as páginas e a legibilidade e seleccione **Publicar versão**. Em caso de falha, o histórico indica o motivo e permite reagendar. Para substituir o conteúdo, carregue um novo ficheiro na mesma edição. A versão publicada é mantida até à publicação da substituta, quando passa ao histórico.

Consulte o [guia de catalogação](catalogacao.md) para gerir autores, classificações, identificadores e metadados por tipo de material.

Em **Estudantes → Importar estudantes**, seleccione uma lista institucional validada e confirme a origem. O cabeçalho CSV é `numero,validade,email_validado`. A validade usa `AAAA-MM-DD`. O endereço pode ficar vazio. Reveja os erros por linha antes de confirmar. Uma lista com erros deve ser corrigida e carregada novamente. A ausência de uma conta na lista não provoca suspensão. Se importar novamente um número existente, a validade e o endereço validado são actualizados.

Abra a conta pendente depois de confirmar a identidade por um canal independente. Registe como confirmou a identidade, sem incluir dados pessoais desnecessários. Emita a ligação e entregue-a pelo canal validado ou presencialmente. A ligação dura 30 minutos e só pode ser utilizada uma vez. A ligação mais recente substitui as anteriores. Em caso de suspensão, indique a referência da decisão. A reactivação preserva os marcadores, desde que o credenciamento esteja válido. A correcção de número usa uma permissão excepcional, a página indicada no registo da conta e uma justificação auditada.

## Cursos e assistente académico

Em Cursos, a coordenação atribui instrutores e gere participantes. A autorização de certificados exige o papel adicional de certificação. Para activar fontes no assistente, o gestor do acervo precisa de curador_assistente e de uma referência de autorização para cada versão. Confirme as licenças antes de divulgar materiais.

Consulte [Aprendizagem e painel pessoal](aprendizagem.md) e [Assistente académico](assistente.md).

Em Indicadores e operações, registe aquisições, doações e verificações de exemplares. Consulte [o manual de gestão](gestao.md).

No painel de indicadores, escolha API do catálogo para consultar exemplos em JSON e Dublin Core XML. [Guia de acesso](integracao.md).
