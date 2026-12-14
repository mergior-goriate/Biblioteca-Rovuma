# Aprendizagem e painel pessoal

Em Cursos, seleccione uma oferta e consulte o programa antes de se inscrever. Abra cada aula, confirme a leitura ou responda correctamente a todas as questões. Pode repetir o questionário. O painel reúne o progresso e os atalhos para o acervo pessoal. Nas preferências, escolha o zoom do leitor, avisos por correio electrónico, histórico e recomendações. Desligar o histórico preserva os registos anteriores.

## Operação e permissões

O coordenador de cursos cria a oferta, indica a unidade académica e associa instrutores. O papel de instrutor só permite gerir ofertas atribuídas. Prepare módulos, aulas e perguntas antes de publicar. Verifique as licenças e os destinos HTTPS de áudio e vídeo antes de os incluir. A reprodução contacta o alojamento externo. Os materiais do catálogo mantêm as permissões originais. Para alterar um programa com inscrições, crie uma nova oferta.

Na gestão de participantes, suspenda ou reactive inscrições. A conclusão não emite certificados. Registe a autorização institucional e use uma conta com coordenação e certificação para emitir ou revogar o PDF. A referência e o identificador não concedem acesso público.

## Integração e recuperação

As rotas de learning/urls.py servem HTML autenticado. Inscrição, gestão, submissão de respostas e preferências usam POST com CSRF. A migração learning 0001 cria tabelas próprias de cursos, módulos, aulas, perguntas, inscrições, conclusão, certificação e preferências vinculadas à conta. Antes da instalação faça uma cópia restaurável da base e dos ficheiros privados. Execute migrate e sincronize os papéis. Valide com manage.py test learning. Em caso de falha, suspenda escritas, preserve os dados novos e restaure a versão anterior e a cópia correspondente. Reverter a migração elimina as tabelas de aprendizagem.
