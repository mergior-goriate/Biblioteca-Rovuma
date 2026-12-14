# Perfil pessoal

Em Perfil, abra Editar nome e fotografia e guarde as alterações. Para restaurar o nome da conta deixe o nome de apresentação vazio. Marque Remover fotografia para voltar à inicial. Sem nome indicado ou registado, aparece «Estudante» para evitar mostrar o número institucional no cabeçalho. O nome personalizado aparece no perfil e, para estudantes, junto ao sino no portal. Seleccione a foto ou o nome para abrir o perfil. Quando o espaço é reduzido, o nome completo permanece no título e na descrição acessível da ligação. Os registos institucionais e o acesso permanecem iguais.

A aplicação aceita JPEG e PNG fixos até 5 MB e 16 megapíxeis. Guarda uma cópia JPEG de 320 × 320 sem metadados na tabela accounts_profileappearance. O endereço /perfil/foto/ serve apenas a foto da sessão autorizada. A remoção elimina a imagem da tabela activa. As cópias de segurança mantêm a política de retenção da instituição.

Antes de aplicar accounts.0003 em qualquer base existente, valide uma cópia de segurança por restauro isolado. Execute migrate em homologação e verifique o perfil em duas contas. Reverter para accounts.0002 remove a tabela de personalização. Preserve os dados com uma cópia validada antes de reverter e restaure a tabela após reaplicar a migração, se necessário.
