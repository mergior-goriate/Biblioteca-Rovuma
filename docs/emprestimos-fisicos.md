# Empréstimos físicos · Fase 1C

## Estado e limites

As saídas e renovações estão **desactivadas** em `rovuma/settings.py`. Não há activação por formulário ou variável de ambiente. Não existem regras iniciais, balcões autorizados por omissão ou prazos institucionais predefinidos. O painel só permite registar uma devolução já devida a um operador habilitado. A consulta presencial e o empréstimo digital continuam independentes.

A definição e a autorização de um piloto pertencem à Universidade. O desenvolvimento simula regras com dados fictícios. O exemplo de sete dias dos testes não é uma recomendação. A entrega não inclui reservas, avisos automáticos, multas, sanções, reconhecimento de feriados ou gestão de políticas pela interface.

## Balcão

A conta precisa de estar activa e reunir as permissões `catalog.manage_collection` e `circulation.manage_physical_loans`. A função adicional `circulacao` concede apenas a segunda. As contas actuais não a recebem automaticamente. A participação no grupo de operadores da regra delimita os registos do balcão. Atribuir uma função geral não substitui essa participação.

1. No painel, abra **Empréstimos físicos**. Confirme a situação do serviço. Use **Consultas locais** para leitura dentro do recinto.
2. Num ensaio autorizado, confirme a identidade do leitor e o inventário. Preencha os dois números e registe a entrega. Entregue o exemplar apenas após a confirmação e indique o prazo devolvido pelo sistema. Uma pesquisa de disponibilidade não reserva a cópia.
3. Consulte **Em curso**, **Em atraso** ou **Devolvidos**. A pesquisa usa inventário ou título. O detalhe expõe o número institucional ao balcão respectivo. Não o inclua nos campos de pesquisa ou em mensagens livres.
4. A renovação usa o prazo apresentado no formulário. Se outro funcionário já tiver alterado a data, actualize a página antes de decidir se há novo pedido.
5. Na recepção do exemplar, confirme o inventário e seleccione **Registar devolução**. Confirme a recepção. Repetir a operação para o mesmo contrato preserva a primeira data e o operador. Uma devolução não depende da validade actual da credencial, da regra activa nem da aceitação de novas saídas.
6. Uma suspensão do serviço deve preservar as permissões e os grupos necessários à recolha dos exemplares. Não remova o módulo ou as regras para interromper saídas.

## Estudante

Em **Minhas leituras**, a ligação **Empréstimos físicos** aparece quando existe histórico na sua conta. Pode consultar a entrega, o prazo, as alterações de data, o atraso e a devolução. Apenas o balcão regista a renovação. O catálogo indica a ocupação sem identificar o leitor. O histórico próprio requer sessão e credencial válidas.

## Dados e protecções

- `LendingRule` identifica a referência aprovada, localização, tipo documental, conjunto explícito de cópias, grupos de leitores e operadores, limite de contratos abertos, dias e máximo de renovações. O código do tipo é o de `Work.kind`. Só se admite uma regra activa aplicável. Ausência, ambiguidade ou referência vazia impedem entregas. Para uma nova política use uma nova referência. Preserve as regras e grupos associados ao histórico.
- `PhysicalLoan` liga cópia, leitor, regra e operadores. Preserva título, inventário, referência, duração, limite de renovações e prazo inicial. A data de devolução e o operador são gravados juntos. Uma restrição parcial impede dois contratos abertos para a mesma cópia.
- `Renewal` conserva o operador, o instante e as duas datas. O mesmo prazo não pode ser renovado duas vezes no contrato. Uma alteração da referência, duração, limite de renovações ou elegibilidade interrompe a renovação.
- Em PostgreSQL, a entrega bloqueia a obra e o exemplar, volta a ler a ocupação e bloqueia o leitor antes de contar os contratos abertos. O limite aplicado é o da regra seleccionada e a contagem abrange todas as unidades. A consulta presencial verifica a mesma ocupação com o mesmo bloqueio de exemplar. O empréstimo não muda o estado editorial. O inventário, a localização e o estado administrativo ficam protegidos durante a ocupação.
- Em simulação, contam-se dias corridos em Africa/Maputo. A entrega soma os dias à data local e a renovação ao prazo anterior. Um contrato começa a estar em atraso no dia seguinte ao prazo. A renovação de um contrato atrasado é recusada. Estes critérios têm de ser validados antes do piloto.
- Entrega, renovação e devolução gravam eventos de auditoria na transacção. O evento inclui a referência interna do contrato e as datas aplicáveis. Os leitores não recebem os nomes dos operadores. A retenção do histórico carece de decisão institucional.

## Rotas e validação

| Método | Endereço | Âmbito |
| --- | --- | --- |
| GET | `/gestao-biblioteca/emprestimos-fisicos/` | Operador, registos dos seus grupos |
| POST | `/gestao-biblioteca/emprestimos-fisicos/entregar/` | Inventário e número institucional, serviço activo |
| POST | `/gestao-biblioteca/emprestimos-fisicos/<pk>/renovar/` | Contrato autorizado e prazo esperado, serviço activo |
| POST | `/gestao-biblioteca/emprestimos-fisicos/<pk>/devolver/` | Operador autorizado, inclusive durante suspensão |
| GET | `/leituras/emprestimos-fisicos/` | Apenas o próprio leitor |

Os formulários usam sessão e CSRF. Execute `python manage.py test circulation catalog.test_availability` numa base descartável, em SQLite e PostgreSQL. Só o segundo exercita bloqueios de linha. Teste a recusa de entrega com a configuração normal, a concorrência com consultas, a repetição de devoluções e o isolamento entre leitores e balcões.

## Recuperação e aceitação

Antes de qualquer migração institucional, siga o [guia de operações](operacoes.md), valide uma cópia da base e dos volumes por restauro isolado e confira `python manage.py migrate --plan`. A migração `circulation.0001_initial` cria tabelas de regras, associação de exemplares, contratos e renovações. Não altera as migrações do catálogo.

Em caso de anomalia, suspenda as saídas, identifique os contratos abertos e reconcilie-os com o balcão. Voltar a uma aplicação que desconhece empréstimos abertos pode expor cópias ocupadas como livres. Não reverta a migração com dados reais, pois a reversão elimina estas tabelas. Preserve os dados, ensaie a recuperação num ambiente isolado e confirme a disponibilidade antes de reabrir.

A [matriz institucional](circulacao.md) continua pendente. Antes da activação, é necessária revisão das regras e do calendário, validação do âmbito dos grupos e da retenção, homologação com os operadores, revisão do código de activação e autorização expressa para publicação.
