# Operações de circulação

Em **Empréstimos físicos**, use **Políticas** com as permissões de operador e as permissões globais adicionais `circulation.add_lendingrule` e `circulation.change_lendingrule`. Reserve-as à direcção. Crie uma política suspensa com uma referência aprovada, perfis, localização, exemplares e limites. Active-a após revisão. Para substituir uma regra, regularize as reservas, suspenda a anterior e crie outra. A suspensão de uma regra bloqueia também renovações. As opções gerais mantêm-se fechadas conforme o [guia](reservas-e-relatorios.md).

No balcão, leia o inventário por teclado, leitor USB ou câmara em HTTPS com BarcodeDetector compatível. Use etiquetas que codifiquem o inventário exacto. A imagem fica no dispositivo. Confirme o número antes da entrega. Imprima o comprovativo na lista de empréstimos ou de devolvidos. Proteja o papel com os dados do leitor. O relatório inclui barras proporcionais ao maior total e exporta CSV, PDF ou Excel com os filtros aplicados.

## Instalação e recuperação

Valide uma cópia restaurada da base e dos volumes em isolamento antes de alterar dados. Instale requirements.txt, confira migrate --plan e aplique migrate no ambiente autorizado. A migração circulation.0003 adiciona o estado do envio, inicialmente desligado para avisos históricos. Execute `python manage.py test circulation`.

Para processamento periódico num serviço separado, use `python manage.py process_circulation --interval 300` ou agende a execução simples. O intervalo é um exemplo. Sem autorização para activar avisos internos e sem CIRCULATION_EMAIL_ENABLED=1 não há envio. Valide previamente consentimento, endereços verificados, remetente e backend de correio. A mensagem remete ao portal sem detalhes do empréstimo. O processamento marca cada tentativa antes do envio. Reveja estados failed e sending com o fornecedor antes de qualquer reenvio para evitar duplicações. Não há repetição automática de envios incertos.

Pare o serviço antes de reverter e preserve o histórico de envios. Recuar para 0002 elimina o estado do correio. Não reverta com operações reais pendentes. Teste restauro e reconciliação em homologação. Nenhum serviço foi instalado no Railway.
