# Execução proposta e critérios de saída

[Auditoria](README.md) · [Guias](guias.md)

Estimativas em dias úteis de uma pessoa com acesso aos ambientes. Não incluem espera por decisões institucionais, fornecedores ou aquisição de espaço. As etapas abaixo são propostas posteriores às oito fases. A aprovação de uma etapa não autoriza produção.

| Ordem | Problema e intervenção | Complexidade | Dependência | Prova para encerrar |
|---|---|---|---|---|
| P0.1 | Falta de restauro verificado. Inventariar volumes, criar cópia cifrada coerente da base e originais, restaurar em isolamento. | Alta, 2–4 dias | Acesso de leitura autorizado, destino cifrado, janela sem escritas | Manifesto, contagens, hashes, leitura de PDF e tempos registados |
| P0.2 | Não se comprovou o processador no destino. Verificar fila, versões das assinaturas, isolamento e reprocessamento. | Alta, 2–3 dias | P0.1, operador e volume de teste | PDF e DOCX de demonstração disponíveis só após validação. Falha e retoma sem duplicação |
| P1.1 | Coordenação global pode ser confundida com âmbito departamental. Rever atribuições, separar papéis e testar duas unidades. | Média, 2–4 dias | Matriz aprovada pela biblioteca | Contas de departamentos distintos não alteram ofertas alheias. Coordenação central mantém acesso previsto |
| P1.2 | Cursos e assistente sem conteúdo na conta observada. Preparar oferta fictícia e dois originais licenciados. | Média, 1–3 dias | P0, autorização documental e instrutor | Inscrição, avaliação, certificado autorizado, resposta citada e revogação comprovadas |
| P1.3 | Circulação física fechada. Validar regulamento, limites, balcões, avisos e filas antes de piloto. | Alta, 3–5 dias | P0, política assinada e dados de ensaio | Corridas de reservas e entrega, devolução e prazos confirmados. Sem activar produção |
| P1.4 | Faltam evidências de notificações, retenção e relatórios no destino. Verificar agendamentos e reconciliar métricas com dados sintéticos. | Média, 2–3 dias | SMTP de ensaio, responsável de dados | Sem duplicação nem mensagens reais. CSV e PDF reconciliados. Retenção apenas simulada |
| P1.5 | Identidade institucional simulada. Confirmar protocolo e vínculo de identidade, expiração e revogação. | Alta, 3–6 dias | Fornecedor, conta fictícia, termos e credenciais oficiais | Ensaio completo, retorno inválido recusado e acesso local preservado |
| P2 | Faltam medições de acessibilidade e desempenho. Ensaiar leitor de ecrã, rede lenta, picos e falha de fornecedores. | Média, 2–4 dias | Amostra representativa e metas acordadas | Tempos por rota, consumo e barreiras registados. Catálogo local utilizável durante indisponibilidade externa |

## Sequência de recuperação proposta

1. Registar revisão, versões de esquema, origens da base, documentos e fila, espaço e responsáveis. Acordar perda máxima admissível e tempo de reposição. Não copiar credenciais para relatórios.
2. Obter autorização para a janela de teste. Suspender escritas, conversão e tarefas periódicas. Não tocar na produção. Confirmar que a origem é de homologação e que o destino cifrado é independente.
3. Criar cópia consistente da base e originais. Incluir capas, revisões, anexos e manifesto. Verificar legibilidade, dimensão e hashes. O fluxo Restic de ops/backup.sh pressupõe Docker Compose e não deve ser executado contra o Railway sem adaptação. Não eliminar gerações anteriores.
4. Restaurar numa base nova e num volume isolado da rede de produção. Usar a mesma revisão, desactivar envio de correio e integrações externas. Comparar migrações, totais por tabela, permissões e referências aos binários. Correr check_deposits --verify sobre a cópia. Abrir amostra de cada tipo documental e confirmar recusa para uma segunda conta.
5. Registar tempos, divergências e decisão assinada. Em caso de falha interromper a actualização, preservar a origem e investigar na cópia. Uma reversão de esquema pode eliminar linhas. Nunca usar a reversão isolada como substituto do restauro conjunto.

## Disciplina de alterações

Uma branch e um PR por intervenção. Antes de alterar dados persistentes exigir cópia verificada. Para cada PR incluir teste positivo, validação de dados inválidos, anónimo, conta sem autorização, regressão, comando de migração e documentação do módulo. Executar check, makemigrations --check --dry-run, test em SQLite e PostgreSQL 17, pesquisa em ordem inversa e browser_smoke. Para alterações documentais ou de fila, ensaiar envio parcial, retoma, falta de espaço, conversão, falha de serviço e leitura autorizada. Tratar a aprovação de produção como decisão separada.
