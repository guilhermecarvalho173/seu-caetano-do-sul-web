# Seu Caetano do Sul

Projeto de Extensão Integrador — Tecnologia em Inteligência Artificial  
Universidade Municipal de São Caetano do Sul (USCS) | 2º semestre de 2026

## Sobre o projeto

O Seu Caetano do Sul é uma proposta voltada à saúde pública do município. Escolhemos trabalhar com o absenteísmo em consultas e exames, pois uma falta representa uma vaga que poderia ser aproveitada por outra pessoa que está aguardando atendimento.

Nossa proposta é utilizar inteligência artificial para identificar o risco de faltas, facilitar a comunicação com os pacientes e ajudar a rede de saúde a organizar melhor seus atendimentos. Além dos lembretes, queremos simplificar a confirmação, o cancelamento e a remarcação de consultas.

Também buscamos oferecer uma experiência acessível, considerando as diferentes necessidades dos moradores e seus níveis de familiaridade com a tecnologia.

## Acesse o projeto

- [Plataforma — versão 4.1](https://seu-caetano-do-sul-web.vercel.app/v4.1/index.html)
- [Versão integrada ao backend demonstrativo](https://seu-caetano-do-sul-web.vercel.app/)

O projeto está em fase de MVP acadêmico. Utilizamos dados fictícios e não realizamos atendimentos reais.

## Funcionalidades

### Área do cidadão

- Agendamento, confirmação, cancelamento e remarcação de consultas.
- Histórico de atendimentos e fila de espera.
- Assistente de atendimento por texto e voz.
- Acompanhamento de notificações.

### Área de gestão

- Indicadores de atendimentos e absenteísmo.
- Previsão do risco de faltas.
- Acompanhamento da fila de espera e reaproveitamento de vagas.
- Visualização de lembretes simulados.
- Análise epidemiológica experimental na versão 4.1, com dados sintéticos.

### Acessibilidade

A versão 4.1 conta com leitura em áudio, integração com o VLibras, ajuste do tamanho do texto, alto contraste, navegação por teclado e um modo de leitura para pessoas com dislexia. Nesse modo, é possível personalizar a fonte, os espaçamentos e a cor de fundo.

## Como funciona

A aplicação original utiliza um frontend em JavaScript conectado a uma API Python. O backend se comunica com o Supabase, que armazena os registros demonstrativos. O fluxo n8n consulta os agendamentos e registra lembretes simulados conforme os critérios de risco.

A ideia do modelo preditivo é identificar quem pode precisar de mais apoio para comparecer ao atendimento. O risco estimado não deve ser usado para retirar vagas ou alterar a prioridade dos pacientes.

A versão 4.1 reúne as melhorias de interface e acessibilidade em uma demonstração independente. Nessa versão, os dados ficam no navegador e não são enviados à API original.

## Tecnologias utilizadas

| Tecnologia | Aplicação no projeto |
| --- | --- |
| HTML, CSS e JavaScript | Interface web |
| Vite | Desenvolvimento e build do frontend |
| Python e FastAPI | Backend e serviços da aplicação |
| Supabase / PostgreSQL | Banco de dados demonstrativo |
| Machine Learning | Previsão de faltas |
| n8n | Automação de lembretes simulados |
| Web Speech API e VLibras | Recursos de acessibilidade |
| Vercel e Render | Hospedagem |

## Estrutura do repositório

```text
outputs/
  seu-caetano-frontend/
    public/v4.1/
  seu-caetano-backend/
  n8n/
docs/
  mvp-4.1/
README.md
README-MVP-4.1.md
MANUAL-TECNICO.md
```

## Executando o projeto

Clone o repositório:

```bash
git clone https://github.com/guilhermecarvalho173/seu-caetano-do-sul-web.git
cd seu-caetano-do-sul-web
```

Para iniciar o frontend, com Node.js e npm instalados:

```bash
cd outputs/seu-caetano-frontend
npm install
npm run dev
```

A versão 4.1 pode ser acessada acrescentando `/v4.1/index.html` ao endereço local apresentado pelo Vite.

Para executar a aplicação original com o backend, configurar o Supabase, importar o workflow n8n ou publicar os serviços, consulte o [manual técnico](MANUAL-TECNICO.md). Ele reúne as instruções completas para a equipe.

## Documentação acadêmica

- [Aderência aos requisitos do projeto](docs/mvp-4.1/ADERENCIA.md)
- [Governança em IA e LGPD](docs/mvp-4.1/GOVERNANCA.md)
- [Backlog e Kanban](docs/mvp-4.1/KANBAN.md)
- [Roteiro do pitch](docs/mvp-4.1/PITCH.md)
- [Documentação da versão 4.1](README-MVP-4.1.md)

## Próximas etapas

Nossa meta é contribuir para uma redução de pelo menos 15% no absenteísmo, resultado que ainda precisa ser avaliado em um piloto autorizado.

Entre os próximos passos estão a integração da nova interface ao backend, a homologação do envio de mensagens pelo WhatsApp, a utilização de dados epidemiológicos oficiais, a autenticação de usuários e os testes de segurança, acessibilidade e desempenho.

Por enquanto, o workflow simula o envio de lembretes e os dados utilizados são fictícios. Não devem ser inseridos dados reais de pacientes, credenciais ou informações sensíveis no ambiente de demonstração ou no GitHub.

---

Projeto acadêmico da USCS, desenvolvido no contexto do Projeto de Extensão Integrador de 2026, com foco em IA aplicada à saúde pública, inclusão e impacto social. A proposta se relaciona aos ODS 9 e 11.
