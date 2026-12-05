# V1.1.0 Mesa de Estudos — atualização local no Windows

O ZIP contém o código, os recursos gráficos, o manifesto por arquivo e a trava
de dependências. Requisitos do posto: Windows x64, Chrome, Python 3.13.15
com Tk e uv 0.12.7. Django 5.2.17 e SQLite 3.53.1 permanecem fixados.
A preparação da venv pode exigir acesso ao cache ou ao índice de dependências.
O ZIP não contém banco, backups, segredo, configuração privada, runtime ou autorização.

## Produzir e conferir o ZIP

Este procedimento prepara um artefato para nova qualificação protegida. Para
experimentar a distribuição pública, consulte o [README](../../README.md).

```powershell
python scripts/source_release.py build --installed --output CEI-V1.1.0-Mesa-de-Estudos.zip
python scripts/source_release.py verify --installed CEI-V1.1.0-Mesa-de-Estudos.zip
Get-FileHash -Algorithm SHA256 CEI-V1.1.0-Mesa-de-Estudos.zip
```

O build fixa ordem, metadados e compressão. Para reproduzir os mesmos bytes,
use o mesmo Python e a mesma biblioteca zlib. Compare o hash do ZIP e do
`RELEASE-MANIFEST.json` com os valores apresentados para aprovação.

## Atualização futura, mediante autorização expressa

1. Registre os hashes exatos aprovados, a identidade da raiz, o destino novo
   sob `installed`, a identidade do titular e a autorização separada de uso real.
   Preserve os bytes e as ACLs da autorização e do marcador V1.0 para retorno.
   O marcador novo aponta para `user/cei.sqlite3` e `user/secret.txt` sob a mesma
   raiz já qualificada. Vincule a autorização nova a `code_root`, ZIP, manifesto,
   identidade da raiz e SID do titular com o esquema existente
   `CEI_LOCAL_RELEASE_AUTHORIZATION_1`. Não reaproveite os hashes anteriores.
2. Pare cooperativamente a V1.0 e confirme a saída do próprio worker e a porta
   livre. Com a V1.0, execute `backup_sqlite --output <backup-novo-absoluto>`
   em `backups`. Preserve o SQLite e seu manifesto, além dos backups anteriores.
   Confira hashes e use `restore_backup --backup <backup> --destination <novo>`
   para testar recuperação em destino protegido e isolado. Não sobrescreva o ativo.
3. Verifique o ZIP e extraia para um destino novo `installed/<versão>/code`.
   Reproduza ACLs privadas com titular, SYSTEM e Administradores. Use a venv
   de destino criada com `uv sync --locked --no-dev --link-mode copy`, sem
   reutilizar diretórios mutáveis de outra instalação. Confira o manifesto após
   provisionar e mantenha backups e dados nos diretórios existentes. Mantenha
   a versão e o atalho anteriores disponíveis até a aceitação do corte.
4. Somente com autorização efetiva, coloque o marcador e a nova autorização
   exata no perímetro protegido. Como o caminho canônico da autorização é
   compartilhado, guarde sua versão anterior em arquivo protegido para retorno
   e publique a nova atomicamente com ambos os servidores parados.
   Valide `manage.py check`, `manage.py migrate --check` e
   `manage.py check_integrity`. Se houver migração pendente, pause o corte.
5. Crie um atalho distinto que execute `.venv/Scripts/pythonw.exe -I -B
   "<código-novo>/scripts/mesa.pyw"`, diretório de trabalho no código novo,
   com `scripts/marca/CEI.ico`. Abra pelo atalho e confira painel, questão,
   revisão, backup e encerramento. O modo autorizado usa loopback 8000 e o
   perfil Chrome dedicado sob `user/chrome-mesa`. O ensaio usa 8765.

## Retorno

Depois de parar a V1.1.0 e confirmar porta livre, preserve também um snapshot
pós-atualização. Como o esquema e as migrações são os mesmos, a primeira rota
é recolocar os bytes da autorização V1.0 no caminho canônico com a ACL
aprovada, validar o código antigo e reabrir pelo atalho V1.0 com o banco atual.
Confira o checker e concilie histórico e agendamentos. Assim são preservados
registros criados após o corte. Se o banco atual não passar na validação,
use o snapshot pré-atualização já ensaiado e siga o procedimento de recuperação
offline aprovado, em nova autorização para substituição. Guarde o estado
posterior para conciliação. A recuperação do snapshot pode perder alterações
posteriores ao backup.

A exportação mantém o formato CEI 1.0 e identifica a versão produtora no
manifesto. A importação lógica permanece desabilitada no perfil Local r1.
Para retorno, use o banco compatível ou um backup físico validado.
