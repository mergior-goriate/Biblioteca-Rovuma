# Modelo de dados

A migração discovery.0001 liga RepositoryText a uma versão do repositório. A migração lab.0001 cria Project, Reference, Attachment, Annotation e SearchHistory. A pasta é uma etiqueta da referência dentro do projecto. A anotação aponta para uma página do documento associado. O [guia do laboratório](laboratorio.md) descreve privacidade e recuperação.

O [repositório institucional](repositorio.md) liga cada depósito a um titular e cada versão a um departamento, autores opcionais do catálogo e um original privado com hash. As migrações não convertem automaticamente obras do catálogo em depósitos públicos.

```mermaid
erDiagram
    USER ||--o{ IMPORT_BATCH : confirma
    USER ||--o{ EVENT : executa
    USER ||--o{ PROGRESS : guarda
    USER ||--o{ BOOKMARK : guarda
    USER }o--o{ GROUP : integra
    GROUP }o--o{ PERMISSION : concede
    WORK }o--o{ AUTHOR : inclui
    WORK }o--o{ SUBJECT : classifica
    WORK ||--o{ EDITION : possui
    EDITION ||--o{ IDENTIFIER : identifica
    EDITION ||--o{ COPY : possui
    LOCATION ||--o{ COPY : recebe
    COPY ||--o{ LOCAL_CONSULTATION : regista
    USER ||--o{ LOCAL_CONSULTATION : consulta
    COPY ||--o{ PHYSICAL_LOAN : sai
    USER ||--o{ PHYSICAL_LOAN : requisita
    LENDING_RULE }o--o{ COPY : autoriza
    LENDING_RULE ||--o{ PHYSICAL_LOAN : rege
    PHYSICAL_LOAN ||--o{ RENEWAL : prolonga
    EDITION ||--o| DOCUMENT : possui
    DOCUMENT ||--o{ VERSION : versiona
    VERSION ||--|| LICENCE : autoriza
    VERSION ||--|| JOB : verifica
    VERSION ||--o{ BOOKMARK : ancora
    VERSION ||--o{ PROGRESS : ancora
    EDITION ||--o{ UPLOAD : recebe
    UPLOAD o|--o| VERSION : origina
```

- `LocalConsultation` relaciona o exemplar e o leitor. A restrição `one_open_local_consultation` permite uma única consulta sem devolução por exemplar. A disponibilidade é calculada com `EXISTS`. Um exemplar está livre se o estado for `local` e não houver consulta aberta. A ocupação temporária preserva a publicação. A abertura e a devolução bloqueiam a linha de `Copy` no PostgreSQL antes de alterar a consulta. A edição administrativa bloqueia a obra, depois o exemplar, e volta a verificar a ocupação. Não há novas tabelas ou migrações.
- `User` conserva o número institucional em texto, único e igual ao nome de utilizador. O identificador opaco do futuro fornecedor de identidade é independente do número. `ImportBatch` conserva a referência de origem, o operador e a confirmação. `Attempt` limita tentativas por âmbito e endereço pseudonimizado.
- `Work` guarda metadados comuns. `Edition` agrupa identificadores, exemplares e o documento digital de uma edição. Cada `Copy` tem inventário único e uma `Location`, uma situação administrativa e uma condição de conservação. A localização discrimina unidade, sala, estante e prateleira. As capas são guardadas como WebP no volume privado, com uma chave derivada do identificador da obra.
- `Version` tem UUID, modalidade, referência de autorização, hash, total de páginas e estado editorial. Uma restrição só permite uma versão publicada por documento. `Licence` regista quem documentou a autorização. O original e a cópia de leitura usam chaves derivadas do UUID em armazenamento privado.
- `Job` regista execução, estado e erro. `Upload` conserva o último byte confirmado e o dono da transferência. Os marcadores e os progressos pertencem a um utilizador e a uma versão. `Event` regista actor, área, acção e referência.
- `Reservation` associa o leitor a uma edição, localização e regra de circulação. A cópia é atribuída ao preparar o levantamento. O empréstimo fica ligado à reserva no acto da entrega. `Notice` guarda texto, instante de criação e leitura, com chave única por destinatário e evento. Consulte as [restrições e os estados](reservas-e-relatorios.md).

## Cursos e assistente académico

Course agrupa Module, Lesson e Question. Enrollment liga conta e curso. Completion regista progresso por inscrição e aula. Certificate identifica a emissão e eventual revogação. Preferences é opcional por conta. Source refere exactamente uma Version ou Revision e a data do índice aprovado. Usage contém contagens e custo externo sem consulta nem identificador do leitor.

Consulte [Aprendizagem e painel pessoal](aprendizagem.md) e [Assistente académico](assistente.md).

Operation associa cada operação ao funcionário e à unidade. Activity agrega eventos diários por versão e visitante pseudonimizado. Consulte [Gestão](gestao.md).

ApiKey mantém apenas o resumo SHA-256 da chave aleatória, conta, versão de sessão e validade. O índice work_public_cursor_idx cobre estado e identificador de obra.
