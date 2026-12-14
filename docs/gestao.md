# Gestão da Biblioteca Rovuma FC

## Painel e relatórios

Com gestão do acervo, abra Indicadores e operações. O intervalo inclusivo, por omissão 30 dias, limita os eventos e não altera a situação actual. GET /gestao-biblioteca/indicadores/ aceita start e end em AAAA-MM-DD, format csv ou pdf. As exportações são auditadas. O CSV mantém os títulos completos.

O gráfico de utilização atribui a cada unidade as aberturas das obras associadas, incluindo descendentes sem duplicação dentro da unidade. Os totais das unidades não são aditivos. A procura física usa reservas. O crescimento usa entradas digitais, publicações e operações concluídas. As séries digitais começam com esta instalação. Uma abertura não comprova leitura. GET de PDF inclui pedidos parciais bem sucedidos. Um descarregamento conta autorizações e não transferências completas. A contagem distinta usa um pseudónimo derivado da chave da aplicação que muda ao rodar essa chave.

## Trabalho diário

Na Área académica, crie uma faculdade e associe departamentos, cursos, graus, anos e disciplinas. Atribua funções em Responsáveis. A coordenação de unidade gere as obras do seu ramo em Minha área académica. Os ficheiros acompanham a obra. Cursos online e publicações usam departamento. A atribuição académica não concede gestão global.

Em Nova operação, indique unidade, custo em meticais e descrição. Inventário e conservação exigem número de exemplar e observação. Conclua ou cancele uma vez. O registo não altera automaticamente disponibilidade, não efectua pagamentos e não cria exemplares. Catalogue entradas e actualize a condição na ficha do exemplar. Em Auditoria filtre por conta, acção, referência e datas.

## Estudante e avisos

No painel pessoal active as novidades ou o correio. Marque avisos como lidos. A equipa pode activar CIRCULATION_NOTICES_ENABLED=1 e executar manage.py process_circulation periodicamente. A fila privada usa uma chave por evento. Inclui circulação, validade próxima, alterações de estado, convites sem o segredo de activação, decisões de depósito e novidades dos últimos sete dias. O envio de correio a estudantes com endereço verificado e preferência activa exige também CIRCULATION_EMAIL_ENABLED=1 e SMTP configurado.

## Instalação e recuperação

Valide cópia restaurável da base e ficheiros privados. Execute migrate em homologação, collectstatic e manage.py test office circulation learning. Valide relatórios com dois acessos da mesma conta. Se necessário, suspenda escritas, preserve operações recentes e restaure base, aplicação e ficheiros anteriores em conjunto. Reverter office elimina as séries e operações.
