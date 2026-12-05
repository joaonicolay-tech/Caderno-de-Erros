<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/mesa-de-estudos/cei-horizontal-escuro.svg">
    <img src="docs/assets/mesa-de-estudos/cei-horizontal-claro.svg" width="510" alt="CEI — Caderno de Erros Inteligente, Mesa de Estudos">
  </picture>
</p>

<p align="center">
  <img src="docs/assets/mesa-de-estudos/versao.svg" alt="Versão 1.1.0">
  <img src="docs/assets/mesa-de-estudos/plataforma.svg" alt="Windows, execução local">
</p>

# Caderno de Erros Inteligente

O **CEI** é um caderno de erros digital para quem estuda resolvendo questões. Cadastre os exercícios que merecem atenção, registre onde errou e volte a eles pela fila de revisões. O histórico reúne suas respostas, e os indicadores mostram como você se saiu por disciplina e assunto.

A ideia é dar continuidade à correção. Quando uma questão volta à fila, o enunciado, a explicação e o registro do erro ficam no mesmo lugar.

Foi pensado para o estudo individual de estudantes e pessoas que se preparam para provas, vestibulares ou concursos. A versão **1.1.0, Mesa de Estudos**, reúne o painel de estudo, a resolução de questões e o acompanhamento em uma interface com temas claro e escuro.

[Última Release publicada](https://github.com/joaonicolay-tech/Caderno-de-Erros/releases/latest)

![Painel de estudo no tema escuro, com revisões atrasadas, devidas hoje e futuras](docs/assets/mesa-de-estudos/painel-escuro.png)

## Como o CEI ajuda no estudo

| Etapa | O que você pode fazer |
| --- | --- |
| **Montar o acervo** | Cadastrar enunciado, alternativas, gabarito e explicação. Organizar questões por disciplinas e assuntos e salvar filtros para retomar uma busca. |
| **Responder e entender o erro** | Eliminar alternativas temporariamente, avaliar a resposta e comparar sua escolha com o gabarito. Classificar o erro, consultar o histórico e corrigir registros quando necessário. |
| **Revisar no momento certo** | Consultar as revisões atrasadas, de hoje e futuras. O ciclo passa por D1, D7, D14 e D30 e volta à etapa D1 quando há erro na revisão. |
| **Escolher o próximo assunto** | Consultar recomendações explicáveis, que consideram dificuldade, atrasos, erros repetidos e queda recente de desempenho. |
| **Consultar o desempenho** | Ver a proporção de acertos e erros nas tentativas válidas e consultar gráficos por disciplina, assunto e categoria de erro. Os números detalhados ficam disponíveis junto a cada gráfico. |
| **Cuidar dos seus dados** | Exportar o acervo no formato CEI, criar backups SQLite e conferir uma restauração em cópia isolada. A aplicação da restauração exige o encerramento do aplicativo. |

<details>
<summary>Ver a resolução de uma questão e o feedback da resposta</summary>

![Questão de probabilidade com quatro alternativas, uma delas eliminada temporariamente](docs/assets/mesa-de-estudos/resolucao.png)

![Feedback de resposta incorreta com a escolha marcada, o gabarito e a explicação da questão](docs/assets/mesa-de-estudos/feedback.png)

</details>

<details>
<summary>Ver gráficos, recomendações e tema claro</summary>

![Gráfico de acertos e erros, com os totais de tentativas e a taxa de acerto](docs/assets/mesa-de-estudos/desempenho.png)

![Recomendações de estudo com assuntos priorizados e seus motivos](docs/assets/mesa-de-estudos/recomendacoes.png)

![Painel de estudo com o tema claro ativado](docs/assets/mesa-de-estudos/painel-claro.png)

</details>

As capturas mostram o aplicativo em execução com questões e dados fictícios.

## Experimentar no Windows

O ambiente verificado é **Windows 11 de 64 bits**, em unidade local `C:`, com **Chrome**, **PowerShell**, **uv 0.12.7** e **Python 3.13.15 com Tk**. O `uv` usa o arquivo de dependências fixadas do projeto. Na primeira preparação, pode ser necessário baixar o Python ou as dependências.

### Preparar a demonstração pelo código-fonte

Na pasta do projeto, onde estão `pyproject.toml` e `uv.lock`, execute no PowerShell:

```powershell
$demo = Join-Path $env:LOCALAPPDATA 'CEI-Demonstracao'
uv sync --locked --no-dev
.\.venv\Scripts\python.exe -I -B scripts\source_release.py prepare --destination $demo

Set-Location (Join-Path $demo 'candidate')
uv sync --locked --no-dev --link-mode copy
.\.venv\Scripts\python.exe -I -B manage.py migrate --noinput
.\.venv\Scripts\python.exe -I -B manage.py bootstrap_local --timezone America/Sao_Paulo
```

Use um destino inexistente, no disco local e fora de pastas sincronizadas. Se a pasta de exemplo já existir, escolha outro nome. Ajuste o fuso do exemplo conforme seu espaço de estudo. A demonstração usa um banco separado. Preencha-o apenas com conteúdo fictício.

### Abrir e fechar no dia a dia

Na pasta `candidate`, abra **Abrir CEI.cmd** ou crie o atalho da demonstração com `.\scripts\criar-atalho-previa.ps1`. O inicializador liga o servidor local e abre o painel no Chrome, em uma janela dedicada. A demonstração usa `http://127.0.0.1:8765/`.

Fechar a janela do Chrome mantém o servidor ativo. **Abrir CEI** reabre a interface, e **Encerrar aplicativo** para o servidor e fecha a janela dedicada do CEI.

<p>
  <img src="docs/assets/mesa-de-estudos/inicializador.jpg" width="465" alt="Inicializador gráfico do CEI com os botões Abrir CEI e Encerrar aplicativo">
</p>

### Instalação local protegida

O ZIP da versão fornece código, recursos gráficos e manifesto, com dependências fixadas. A execução ainda exige o ambiente descrito acima. O modo de uso real é vinculado à instalação qualificada e ao artefato aprovado. Uma nova versão exige autorização própria e um backup físico testado antes da atualização.

Para conferir o ZIP de fonte, compare seu SHA-256 com o publicado e use
`python scripts/source_release.py verify <arquivo.zip>` a partir do código
da mesma versão. O manifesto permite conferir os arquivos do pacote.

## Tecnologias e limites

O **Django** organiza as áreas de questões, tentativas, revisões e acompanhamento. O **SQLite** guarda os dados localmente. A interface usa templates Django, CSS e JavaScript, e o inicializador Windows usa **Tkinter**. Os recursos da interface são servidos pelo próprio aplicativo.

O CEI atende a **um usuário no próprio computador**. Seus recursos atuais incluem exportação e backup locais. Sincronização em nuvem, acesso remoto e uso em celular ficam fora do escopo. As recomendações seguem regras de estudo documentadas. A importação de acervos históricos fica bloqueada na distribuição Local r1. Crie backups manuais e verifique a recuperação separadamente.

- [Formato de exportação CEI](docs/CEI_EXPORT_1_0.md)
- [Operação local, backups e recuperação](docs/V1.0_Local_r1_Operacao.md)
- [Parada verificada para restauração offline](docs/operations/Inicializador_Windows.md#restauração-offline)
- [Base técnica e limitações registradas da V1.0](docs/RELEASE_NOTES_V1.0_LOCAL_R1.md)
- [Apresentação original da distribuição V1.0](docs/V1.0_Local_r1_Apresentacao_Original.md)

## Licença

O código original e a documentação técnica original do CEI são disponibilizados
sob a [licença MIT](LICENSE). As condições sobre marca, recursos gráficos,
registros históricos e componentes de terceiros estão no
[escopo da licença](LICENSING.md).
