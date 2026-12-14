# Integração e operação

## Estudante e bibliotecário

No portal use Tab e a ligação Saltar para o conteúdo. O leitor anuncia a página e oferece uma transcrição quando o PDF contém texto. Os filtros indicam o total de resultados. As preferências de redução de movimento e alto contraste do sistema são respeitadas. A entrada local mantém-se disponível. A opção institucional depende de configuração e de vínculo prévio da conta.

## API v1

Consulte /api/v1/ e /api/v1/openapi.json. GET /api/v1/obras/ devolve results e next. Mantenha os filtros e use next como after até obter null. O servidor usa ordem crescente do identificador e não conta todas as linhas. GET /api/v1/obras/42/ consulta uma obra. Use q (150 caracteres), limit (1 a 50) e format=json ou format=dc. O XML agrupa elementos Dublin Core em records/record e fornece o cursor no atributo next. As respostas só incluem metadados de obras publicadas, sem ficheiros, pesquisa no texto integral ou dados pessoais de leitores.

Use sessão autenticada ou Authorization Bearer em HTTPS. No terminal protegido, manage.py api_key UTILIZADOR emite uma chave por 30 dias para uma conta com acesso ao catálogo. Guarde-a num cofre. Não envie a chave por URL ou correio. Use manage.py api_key UTILIZADOR --revoke para revogar todas. As permissões e a versão da sessão são reavaliadas por pedido. Códigos 400, 401, 403, 404 e 429 indicam parâmetros inválidos, falta de autenticação, acesso recusado, obra indisponível e limite de 120 pedidos por endereço em 15 minutos. A especificação pública admite cache de uma hora. As respostas com dados não usam cache partilhada.

## Entrada institucional condicional

A Universidade ainda deve confirmar o protocolo. O adaptador opcional pressupõe OAuth 2.0 com código de autorização, PKCE S256, autenticação do cliente por Basic e perfil JSON com sub estável. Não trata tokens de identidade como prova de autenticação. Apenas o perfil consultado pelo servidor no fornecedor configurado identifica a conta. Não active se o fornecedor exigir outro contrato. Não associe utilizadores por nome ou email.

Após confirmação, configure em homologação INSTITUTION_AUTHORIZE, INSTITUTION_TOKEN, INSTITUTION_PROFILE e INSTITUTION_CALLBACK com URLs HTTPS fixos sem parâmetros, o último em /institucional/retorno/. Defina INSTITUTION_CLIENT, INSTITUTION_SECRET por cofre e INSTITUTION_SCOPE com o âmbito mínimo de perfil. Provisione uma única conta institucional activa com identity_source institutional, identity_subject igual ao sub confirmado e senha local inutilizável. Só então use INSTITUTION_ENABLED=1. Nunca reutilize vínculos entre fornecedores. O estado de sessão expira em cinco minutos. O sistema não cria contas nem guarda tokens do fornecedor. Desligue a opção e reinicie para interromper novas entradas. Invalide sessões existentes por alteração da versão da sessão se necessário. Exclua parâmetros, cabeçalhos e segredos dos registos do proxy.

## Instalação, segurança e recuperação

Faça e valide cópia da base e originais antes da migração. Execute migrate e collectstatic em homologação. Confirme manage.py check, manage.py makemigrations --check --dry-run e manage.py test. Verifique duração da criação do índice em réplica de dimensão semelhante antes de agendar a actualização. Em falha, suspenda escritas, revogue chaves expostas e restaure a versão anterior com a cópia compatível. A reversão de bridge elimina chaves.

O registo rovuma.performance assinala erros 5xx e respostas a partir de um segundo sem texto de pesquisa nem identificadores. O tempo mede preparação da resposta e exclui transferência posterior. O catálogo não depende das APIs externas. As capas usam descodificação assíncrona. O processamento e a validação de ficheiros continuam nos processos dedicados. A autorização dos originais continua por pedido.

A política proposta usa 366 dias de actividade pseudonimizada, um dia para contadores inactivos e remove chaves expiradas. Simule com manage.py retention. Só execute com --apply após aprovação institucional e cópia verificada. Não elimina registos de auditoria ou empréstimos.
