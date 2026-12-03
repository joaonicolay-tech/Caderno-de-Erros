# Proposta de Release — V1.1.0 Mesa de Estudos

O Caderno de Erros Inteligente ganhou uma interface para acompanhar o estudo do cadastro de questões à revisão dos erros. A Mesa de Estudos reúne a fila de revisões, o histórico e os indicadores em um painel com temas claro e escuro.

## O que mudou desde a V1.0

- **Interface de estudo.** Novo painel, navegação reorganizada e acesso direto à fila de revisões. Os gráficos detalham acertos e erros, disciplinas, assuntos e categorias de erro.
- **Resolução e feedback.** Elimine alternativas temporariamente enquanto responde. Ao avaliar, veja sua escolha, o gabarito e a explicação na mesma tela. A confirmação registra a tentativa.
- **Acompanhamento.** As recomendações por assunto mostram os motivos da prioridade. O tema escolhido fica salvo neste navegador.
- **Inicializador Windows.** Abra o CEI por uma janela gráfica que inicia o servidor e o Chrome em modo aplicativo. É possível reabrir o painel sem reiniciar o servidor. O encerramento para o serviço e fecha a janela dedicada.

## Como experimentar

A distribuição requer Windows 11 x64, Chrome e as dependências fixadas. O código-fonte pode preparar uma demonstração independente para dados fictícios. O ZIP oferece o código e o manifesto de integridade. Uma instalação protegida para uso real exige qualificação local e autorização vinculada ao artefato.

A V1.1.0 mantém o esquema de dados e as migrações da V1.0. Para atualizar uma instalação já qualificada, prepare um backup físico e verifique sua recuperação antes do corte. A exportação continua no formato CEI 1.0. A V1.1.0 aceita exportações compatíveis da V1.0. A V1.0 pode rejeitar um arquivo cujo produtor seja a V1.1.0.

- [Conheça o projeto e veja as capturas](https://github.com/joaonicolay-tech/Caderno-de-Erros)
- [Notas e limitações da V1.0](https://github.com/joaonicolay-tech/Caderno-de-Erros/blob/v1.0.0/docs/RELEASE_NOTES_V1.0_LOCAL_R1.md)
