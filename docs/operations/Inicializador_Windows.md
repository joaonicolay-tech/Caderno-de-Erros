# Inicializador Windows da Mesa de Estudos

## Experimentar a prévia

Na cópia sintética, conclua a preparação e o bootstrap descritos no
[README](../../README.md). Abra **Abrir CEI.cmd** nessa cópia ou use o atalho
**CEI - Mesa de Estudos (previa sintetica)** depois de criá-lo.
O painel abre no Chrome em `http://127.0.0.1:8765/` quando o servidor da prévia
está pronto. O modo aplicativo abre uma janela dedicada sem a barra de abas
ou endereços. Use somente conteúdo fictício.

- **Abrir CEI** traz a janela dedicada de volta ou abre outra se ela foi fechada. Fechar essa janela mantém o servidor ativo.
- Minimize a janela normalmente. A barra de tarefas ou uma nova abertura do atalho recupera o inicializador.
- **Encerrar aplicativo** e o X pedem confirmação. Após **Sim**, o inicializador aguarda o servidor parar, fecha a janela dedicada do CEI e se fecha. A Área de Trabalho permite iniciar novamente.
- Se a porta estiver ocupada, feche a outra prévia somente se a reconhecer. O botão **Iniciar CEI** permite tentar novamente depois de corrigir o problema.

O atalho usa `.venv/Scripts/pythonw.exe` com `-I -B` e o caminho absoluto de
`scripts/mesa.pyw`. Para recriá-lo na cópia de demonstração, execute
`scripts/criar-atalho-previa.ps1` a partir do candidate já preparado. Um atalho
com o mesmo nome e outro destino é preservado. A cópia depende das pastas da
prévia, inclusive da venv e dos recursos em `scripts/marca`.

## Operação e diagnóstico

A interface usa Tk 8.6 do Python 3.13.15 qualificado. O worker usa o mesmo
Django, banco e validação nativa da instância sintética. O servidor escuta
exclusivamente no loopback. Um evento Win32 por instalação e sessão de Windows
permite chamar a janela existente. O vínculo exclusivo da porta protege também
contra uma segunda execução fora dessa sessão.

A janela recebe a identidade do worker por um pipe privado. Antes de abrir o
Chrome, confere PID, instante de criação, raiz do código, origem sintética,
dono da porta e a resposta HTTP do painel. O perfil do Chrome fica em
`validation/chrome-mesa`. O inicializador retém o processo que criou e
identifica a janela por seu identificador nativo e PID. Depois da parada
confirmada do servidor, solicita ao Windows o fechamento daquela janela
([WM_CLOSE](https://learn.microsoft.com/en-us/windows/win32/winmsg/wm-close)).
Se a identidade da janela ou seu fechamento não puderem ser confirmados,
o inicializador informa que o servidor parou e permite o fechamento manual.
Uma janela da prévia aberta por uma versão anterior pode precisar ser fechada
manualmente antes de usar o novo atalho.

O registro `validation/inicializador.log` contém data, hora e código de estado.
Por exemplo, `occupied` indica porta ocupada, `unready` indica falha de prontidão,
`browser_error` indica falha ao abrir o Chrome e `lost` indica saída inesperada.
Falhas de admissão são apresentadas antes de abrir o registro. O log do
inicializador não inclui argumentos, conteúdo HTTP, caminhos pessoais ou segredos.

A parada solicita `stop` pelo pipe do próprio worker e aguarda sua saída.
A perda do supervisor fecha o pipe e também provoca a parada cooperativa.
Uma operação demorada pode prolongar o encerramento. As operações offline de
recuperação seguem o procedimento abaixo.
Os scripts provisórios anteriores continuam aplicáveis às sessões que eles próprios iniciaram.

## Restauração offline

Prepare e valide o ticket e o pré-backup de retorno com o fluxo de recuperação
do CEI. Antes de aplicar o ticket, confirme todas estas condições:

1. Encerre cooperativamente pelo inicializador da instalação correspondente.
   Aguarde a confirmação de parada e confira a saída do servidor e dos demais
   processos locais do CEI daquela sessão. Fechar a janela do Chrome, por si
   só, mantém o servidor ativo.
2. Confirme que a porta da instalação ficou sem escuta, usando
   `Get-NetTCPConnection -State Listen -LocalPort <porta>` ou o Monitor de
   Recursos. Use 8765 para a demonstração padrão e 8000 para a instalação pessoal
   padrão. Uma falha na consulta deixa a condição sem confirmação.
3. Confirme que nenhum processo conhecido, como outro servidor do CEI, um
   comando de manutenção ou uma ferramenta SQLite, está usando o banco.
   Mantenha o CEI e esses processos parados até concluir a verificação final.
4. Preserve o pré-backup de retorno e seu manifesto em local admitido. Confira
   sua integridade e possibilidade de recuperação antes de aplicar o ticket.

Execute a aplicação offline somente depois dessas verificações.
Confira o resultado do comando, a integridade do SQLite, as chaves estrangeiras
e o verificador de integridade do CEI. Compare o banco com os dados esperados
do backup antes de retomar o uso. Diante de dúvida sobre processos ou de falha
de integridade, mantenha o servidor parado e siga o procedimento de retorno
com o pré-backup preservado. [Operação local e recuperação](../V1.0_Local_r1_Operacao.md)

A verificação é operacional. Outro processo ainda pode abrir o banco entre a
conferência e a substituição. Uma melhoria futura é coordenar a exclusão entre
o servidor e a restauração.

## Instalação pessoal qualificada

Os parâmetros reservados estão em `desktop-pessoal.example.toml`. O modelo
está inativo e não é carregado pela prévia. A rota pessoal usa
`127.0.0.1:8000`, o ambiente da instalação admitida e o perfil
`production_local`, com autorização vinculada ao ZIP, manifesto e raiz.
O [plano de integração](Integracao_V1.1.0.md) descreve a atualização e o retorno.

Depois da avaliação prática, qualificar o pacote exato em uma instalação
de ensaio com o layout instalado e suas proteções. Incluir janela, supervisor,
worker e recursos no manifesto. Vincular a autorização ao pacote correto conforme
`local_activation`. Manter a origem e os diretórios de diagnóstico do modo
pessoal separados dos sintéticos. Validar parada, reinício e recuperação antes
de oferecer um atalho pessoal separado.

## Verificação focal

Na cópia sintética, com a porta 8765 livre, executar:

```powershell
.\.venv\Scripts\python.exe -I -B tests\desktop_preview.py
```

Esse teste abre uma janela Tk temporária e verifica o ciclo completo com
workers reais. A abertura do Chrome também foi conferida diretamente pelo atalho.
