# Seu Caetano do Sul

Projeto de Extensão Integrador — Tecnologia em Inteligência Artificial  
Universidade Municipal de São Caetano do Sul (USCS) · 2º semestre de 2026

## Sobre o projeto

O Seu Caetano do Sul é a nossa proposta para a saúde pública do município. Escolhemos trabalhar com o absenteísmo em consultas e exames, porque cada falta sem aviso é uma vaga que poderia atender outra pessoa da fila de espera.

Na fase de diagnóstico, partimos dos índices de falta divulgados pela Prefeitura e fizemos uma pesquisa de campo com 21 moradores. Entre os respondentes que faltaram, o motivo mais citado foi o conflito com o horário de trabalho. Por isso, além de lembrar o paciente, a plataforma precisa facilitar a confirmação, o cancelamento e a remarcação, para que a vaga liberada chegue a quem está esperando.

Usamos inteligência artificial para estimar o risco de falta e ajustar o apoio oferecido a cada paciente. Também tratamos a acessibilidade como requisito desde o início, considerando moradores com diferentes necessidades e níveis de familiaridade com a tecnologia.

## Acesse o projeto

- [Plataforma — versão 4.1](https://seu-caetano-do-sul-web.vercel.app/v4.1/index.html)
- [Versão integrada ao backend demonstrativo](https://seu-caetano-do-sul-web.vercel.app/)

Este é um MVP acadêmico. Todos os dados são fictícios e a plataforma não realiza atendimentos reais.

## Funcionalidades

### Área do cidadão

- Agendamento, confirmação, cancelamento e remarcação de consultas.
- Histórico de atendimentos e acompanhamento da fila de espera.
- Assistente de atendimento por texto e por voz, voltado a demandas administrativas.
- Central de notificações.

### Área de gestão

- Indicadores de atendimento e de absenteísmo.
- Estimativa do risco de falta por agendamento.
- Acompanhamento da fila de espera e do reaproveitamento de vagas.
- Visualização dos lembretes simulados.
- Painel experimental de vigilância epidemiológica, com séries sintéticas (versão 4.1).

### Acessibilidade

A versão 4.1 oferece leitura em áudio, integração com o VLibras, ajuste do tamanho do texto, alto contraste, navegação por teclado e um modo de leitura para pessoas com dislexia, no qual é possível ajustar a fonte, os espaçamentos e a cor de fundo. Essas preferências ficam salvas apenas no navegador e não são usadas pelo modelo de risco.

Seguimos as diretrizes da WCAG 2.2 nível AA como referência, mas a plataforma ainda não passou por auditoria formal nem por testes com usuários.

## Como funciona

A versão principal tem um frontend em JavaScript (Vite) conectado a uma API em Python com FastAPI. A API reúne as rotas de agendamento, painel de gestão, previsão de faltas e assistente, e consulta o Supabase, onde ficam os registros demonstrativos. No n8n, três workflows completam a automação: o primeiro, acionado diariamente ou de forma manual, registra os lembretes simulados de acordo com a faixa de risco de cada paciente; o segundo recebe a resposta do paciente e confirma, cancela ou orienta a remarcação, liberando a vaga para a fila; o terceiro registra se quem estava na fila aceitou a vaga ou a repassa ao próximo.

O modelo de previsão é uma regressão logística treinada com scikit-learn sobre dados sintéticos. Nós a comparamos com uma rede neural (MLP) e a escolhemos por ter obtido o melhor resultado de AUC-ROC no conjunto de teste. A variável que mais pesa na previsão é o vínculo de trabalho, seguida do histórico de faltas e da antecedência do agendamento.

O risco estimado serve para identificar quem pode precisar de mais apoio para comparecer. Ele não deve ser usado para retirar vagas nem para alterar a prioridade dos pacientes.

A versão 4.1 reúne as melhorias de interface e de acessibilidade em uma demonstração independente. Nela, os dados ficam no navegador e não são enviados à API.

## Segurança, privacidade e LGPD

Dados de saúde são dados pessoais sensíveis, por isso adotamos estes cuidados no MVP:

- Usamos apenas dados fictícios. Não devem ser inseridos dados reais de pacientes, credenciais ou informações sensíveis no ambiente de demonstração nem no GitHub.
- As chaves do Supabase ficam somente nas variáveis de ambiente do backend, nunca no frontend ou no repositório.
- O modelo recebe dados pseudonimizados, sem nome, CPF, telefone ou diagnóstico.
- As mensagens de lembrete não devem revelar diagnóstico nem especialidade.
- O assistente não faz diagnóstico nem triagem clínica.

A [minuta do Relatório de Impacto Ético e LGPD](docs/mvp-4.1/GOVERNANCA.md) detalha os riscos, os controles propostos e as validações pendentes. Ela não é um parecer jurídico: antes de qualquer uso real, a Secretaria de Saúde precisaria validar finalidade, base legal e prazos de retenção com seu encarregado de dados.

## Tecnologias utilizadas

| Tecnologia | Aplicação no projeto |
| --- | --- |
| HTML, CSS e JavaScript | Interface web |
| Vite | Desenvolvimento e build do frontend |
| Python e FastAPI | API e serviços da aplicação |
| scikit-learn | Modelo de previsão de faltas |
| Supabase (PostgreSQL) | Banco de dados demonstrativo |
| n8n | Lembretes simulados, respostas do paciente e oferta de vagas da fila |
| Web Speech API e VLibras | Recursos de acessibilidade |
| Vercel e Render | Hospedagem do frontend e da API |

## Estrutura do repositório

```text
outputs/
  seu-caetano-frontend/      interface web (Vite)
    public/v4.1/             demonstração independente da versão 4.1
  seu-caetano-backend/       API FastAPI, modelos e scripts SQL do Supabase
  n8n/                       workflows de lembretes, respostas e fila (com imagens)
docs/
  mvp-4.1/                   documentação acadêmica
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

A versão 4.1 fica disponível ao acrescentar `/v4.1/index.html` ao endereço local exibido pelo Vite.

As instruções para executar a API, configurar o Supabase, importar os workflows do n8n e publicar os serviços estão no [manual técnico](MANUAL-TECNICO.md).

## Documentação acadêmica

- [Aderência aos requisitos do edital](docs/mvp-4.1/ADERENCIA.md)
- [Governança em IA e LGPD](docs/mvp-4.1/GOVERNANCA.md)
- [Backlog e Kanban](docs/mvp-4.1/KANBAN.md)
- [Roteiro do pitch](docs/mvp-4.1/PITCH.md)
- [Documentação da versão 4.1](README-MVP-4.1.md)

A matriz de aderência relaciona cada requisito do edital da USCS às evidências deste repositório e indica o que ainda está pendente, como a validação do modelo ArchiMate e a integração com dados epidemiológicos oficiais.

## Próximas etapas

A meta do projeto é contribuir para uma redução de pelo menos 15% no absenteísmo. Esse resultado ainda precisa ser medido em um piloto autorizado.

Para chegar lá, os próximos passos são integrar a nova interface ao backend, homologar o envio de mensagens pelo WhatsApp, usar dados epidemiológicos oficiais, implementar a autenticação de usuários e realizar testes de segurança, acessibilidade e desempenho. Até lá, o workflow apenas simula o envio de lembretes.

---

Projeto acadêmico desenvolvido no Projeto de Extensão Integrador da USCS em 2026, com foco em inteligência artificial aplicada à saúde pública, à inclusão e ao impacto social. A proposta se relaciona aos ODS 9 (Indústria, Inovação e Infraestrutura) e 11 (Cidades e Comunidades Sustentáveis).
