# Consulta local e preparação da circulação

## Regra em vigor na aplicação

A entrega é presencial e destina-se à consulta dentro da biblioteca. Só um funcionário autorizado a gerir o acervo pode registar a entrega e a devolução. O leitor deve estar activo e ter uma credencial válida, incluindo o dia de validade em Africa/Maputo. As regras de empréstimo digital mantêm-se independentes.

| Situação do exemplar | No catálogo de consulta local | No filtro de livres | Pode iniciar consulta |
| --- | --- | --- | --- |
| Consulta local, sem consulta aberta | Sim, se a obra estiver publicada | Sim, se publicada | Sim, após validação |
| Consulta local, com consulta aberta | Sim, como ocupado, se publicada | Não | Não |
| Exemplar com empréstimo externo aberto | Sim, como emprestado, se publicado para consulta | Não | Não |
| Exemplar atribuído para levantamento | Sim, como reservado, se publicado | Não | Não |
| Manutenção, indisponível ou retirado | Não | Não | Não |

O portal não identifica o leitor que ocupa o exemplar. O estado é o observado quando a página é carregada. O balcão confirma de novo a situação dentro da transacção. Se o exemplar estiver ocupado, a ficha da obra continua acessível. O filtro de ano aplica-se à edição que satisfaz o formato escolhido. No inventário, uma consulta aberta continua visível para regularização mesmo que o estado de registos antigos seja inconsistente.

## Decisões a registar antes de qualquer saída física

O [módulo de empréstimos](emprestimos-fisicos.md) está implementado com as saídas e renovações desactivadas. A existência das tabelas e do balcão não vale como autorização. Todas as decisões abaixo continuam pendentes.

Não há reserva, empréstimo externo ou multa activados por esta entrega. Os responsáveis abaixo são propostos. A universidade deve registar a decisão, a data de entrada em vigor e quem a aprovou.

| Decisão | Responsável proposto | Estado |
| --- | --- | --- |
| Unidade-piloto, balcões, funcionários habilitados e substituição | Direcção da biblioteca | Pendente |
| Tipos de material elegíveis, exclusões e regras por exemplar | Equipa do acervo | Pendente |
| Perfis de estudante, docente e investigador, validade e limites simultâneos | Serviços académicos e biblioteca | Pendente |
| Prazo, horários, feriados, fuso e devolução em dia de encerramento | Biblioteca | Pendente |
| Renovações, ordem da fila, prioridade, expiração e prazo de levantamento | Biblioteca | Pendente |
| Atraso, perda, dano, contestação e autorização de excepções | Direcção | Pendente |
| Canais de aviso, consentimento, acesso ao histórico, retenção e eliminação | Responsáveis institucionais por dados e comunicação | Pendente |

## Validação e recuperação

Esta secção cobre a consulta local da fase 1A. Consulte também as migrações e os procedimentos de recuperação dos [empréstimos](emprestimos-fisicos.md) e das [reservas e avisos](reservas-e-relatorios.md).

1. Em PostgreSQL descartável, execute `python manage.py test catalog.test_availability`. O teste de concorrência usa duas ligações independentes. SQLite não testa os bloqueios de linha.
2. Em homologação, use dois balcões e dois leitores de teste para solicitar a última cópia. Confirme uma entrega, uma recusa e um único evento de abertura. Actualize a ficha, o painel e os filtros. Confirme que a obra continua publicada, que o nome do leitor não aparece no portal e que as alterações de estado ficam bloqueadas.
3. Registe a devolução. Confirme a disponibilidade nos dois perfis, teste uma credencial expirada e verifique os filtros por ano. Valide o volume de carregamentos e os procedimentos de restauro com a equipa técnica.
4. Guarde versão, ambiente, resultados, responsável e decisão de aceitação. A validação local não substitui a aprovação da biblioteca.
5. Em caso de divergência, suspenda as entregas, reconcilie os exemplares com as consultas abertas e preserve o histórico. Reponha a versão anterior conforme o [guia operacional](operacoes.md). Não há migração para reverter. Antes de qualquer intervenção nos dados, confirme uma cópia recuperável e ensaie o restauro em ambiente isolado.
