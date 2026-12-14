# Arquitectura da Biblioteca Rovuma FC

O [diagrama fornecido para o projecto](arquitectura-referencia.png) define a arquitectura funcional. O [diagrama técnico](arquitectura.svg) mostra os serviços, a fila e os volumes usados na instalação com Docker Compose.

| Bloco | Implementação | Operação no endereço actual |
| --- | --- | --- |
| Entrada protegida | HTTPS, autenticação Django e controlo de sessão. A consulta exige conta activa e credenciamento válido. | A entrada HTTPS e o redireccionamento de visitantes sem sessão foram verificados. |
| Contas e permissões | Número institucional guardado como texto, importação validada, activação, suspensão e permissões por função. | Autenticação própria disponível. A integração com o portal académico depende da confirmação do serviço e do protocolo pela universidade. |
| Catálogo, leitura e acervo físico | Pesquisa e filtros num catálogo único. O leitor regista progresso e marcadores. A ficha distingue exemplares catalogados e livres. A consulta de disponibilidade em `catalog/availability.py` serve o portal e a gestão. | A contagem de exemplares livres requer validação no ambiente de destino. O funcionário confirma a entrega presencial. |
| Administração | Painel de acervo, edições, licenças, revisão, publicação e auditoria. A publicação digital exige o processamento concluído e a revisão confirmada. | O bibliotecário gere o acervo com conta individual. O administrador técnico opera a infra-estrutura e só recebe permissões editoriais por atribuição explícita. |
| PostgreSQL e armazenamento privado | Metadados em PostgreSQL. Originais, PDFs de leitura e capas ficam no volume persistente, fora das rotas públicas. O servidor verifica o acesso a cada pedido, incluindo pedidos parciais. | PostgreSQL e volume persistente da aplicação configurados. |
| Processamento | O despachante prepara os trabalhos. Um processador sem rede lê a fila, analisa com ClamAV, valida o formato e converte DOCX com LibreOffice. | O ambiente actual tem aplicação Web e PostgreSQL. O processador isolado ainda precisa de ser instalado e validado. Execute a sonda indicada no [procedimento de instalação](operacoes.md#produção). |
| Cópias e recuperação | O Restic reúne a base e os ficheiros numa cópia coerente, com retenção e destino externo configuráveis. Um restauro local verificou a integridade do PDF e o acesso autorizado. | O agendamento e a cópia externa ainda dependem de um destino aprovado e de um ensaio de restauro nessa infra-estrutura. |

## Fluxos de referência

A [pesquisa unificada](descoberta.md) combina consulta local e adaptadores externos. O [laboratório académico](laboratorio.md) recebe uma selecção assinada e exige confirmação dos metadados antes de guardar a referência. O processamento de ficheiros é separado da interface web.

O [repositório institucional](repositorio.md) mantém originais privados separados do catálogo, uma fila própria de análise e um índice de metadados públicos servido pela aplicação Django. As [operações de circulação](operacoes-circulacao.md) incluem um comando periódico independente.

O módulo [circulation](reservas-e-relatorios.md) partilha o cálculo de ocupação com o catálogo. A atribuição bloqueia a obra em PostgreSQL antes de verificar os exemplares. O processamento periódico corre num comando Django independente da fila de documentos. Os avisos ficam na base da aplicação e os relatórios são calculados no âmbito do operador.

**Estudante.** Depois da autenticação e da validação do credenciamento, pesquisa no catálogo e abre a ficha da obra. Para exemplares físicos, consulta o inventário e a localização. Para documentos digitais, o servidor verifica a autorização antes de servir páginas ou descarregamentos. A modalidade da versão determina se a aplicação permite descarregar o original.

**Bibliotecário.** Cria o rascunho, regista a licença, escolhe a modalidade e carrega o PDF ou DOCX em partes. Se a análise ou a conversão falhar, a fila apresenta o motivo. Após o processamento, o bibliotecário revê o PDF e confirma a publicação. A substituição preserva a versão anterior no histórico.

## Cursos e assistente académico

Os módulos learning e assist partilham as credenciais e o catálogo. O primeiro gere programas e progresso. O segundo lê índices aprovados a cada consulta, executa análise local e descarta os vectores. O leitor aplica a ampliação pessoal. A pesquisa e os avisos de circulação consultam as preferências.

Consulte [Aprendizagem e painel pessoal](aprendizagem.md) e [Assistente académico](assistente.md).

O módulo office agrega actividade digital, circulação, catálogo e repositório. Consulte [Gestão](gestao.md).

O módulo bridge expõe metadados publicados e um adaptador institucional opcional. A monitorização usa o nome da rota sem parâmetros. Consulte [Integração](integracao.md).
