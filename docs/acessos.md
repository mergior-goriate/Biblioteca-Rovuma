# Entradas da Biblioteca Rovuma FC

| Área | Endereço | Regra |
|---|---|---|
| Estudantes | /entrar/ | Conta com número institucional, sem privilégios administrativos |
| Administração | /gestao-biblioteca/entrar/ | Permissão de gestão do acervo, credenciamento, correcção ou auditoria |
| Equipa académica | /equipa/entrar/ | Conta local sem número de estudante nem estatuto administrativo |

A entrada de estudante conduz sempre ao portal e ignora destinos indicados no pedido. A autenticação institucional opcional aplica a mesma restrição. A validade do credenciamento continua a controlar a consulta do acervo. Uma conta com estatuto de funcionário Django ou superutilizador também fica excluída da entrada de estudante. Esses indicadores isolados não concedem permissões de gestão.

O navegador mantém uma sessão de cada vez. Termine a sessão antes de mudar de conta. Uma alteração de categoria administrativa exige nova autenticação. Sessões administrativas anteriores à actualização precisam de nova entrada. O preenchimento automático do navegador pode sugerir contas guardadas, mas a validação é feita pelo servidor.

Mantenha os endereços separados nas comunicações com estudantes e funcionários. Não há migrações. Valide com manage.py test accounts bridge e ops/browser_smoke.py em ambiente isolado.
