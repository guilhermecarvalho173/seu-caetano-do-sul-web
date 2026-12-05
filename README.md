# Seu Caetano do Sul

Protótipo demonstrativo de atendimento digital em saúde. O repositório reúne uma interface web em JavaScript/Vite, uma API Python/FastAPI, scripts SQL complementares para Supabase e um workflow n8n que simula lembretes. Os dados usados na demonstração são sintéticos. O workflow deste repositório não envia mensagens pelo WhatsApp.

> **Uso demonstrativo:** não use esta aplicação para decisões clínicas ou para administrar atendimentos reais. Não coloque dados pessoais ou de saúde reais no banco demonstrativo, nos logs, no n8n ou em issues/commits do GitHub.

## Conteúdo do repositório

```text
outputs/
├── seu-caetano-frontend/       # SPA/PWA demonstrativa em JavaScript e Vite
├── seu-caetano-backend/        # API FastAPI, modelo de risco, migrações e seed SQL
└── n8n/                        # Workflow para simular lembretes D-1/D-7
```

### Como as partes se comunicam

```text
Navegador (Vercel)
   │ HTTP/JSON; VITE_API_BASE_URL
   ▼
API FastAPI (Render)
   │ SUPABASE_URL + chave secreta no servidor
   ▼
Supabase (Postgres)

n8n ── credencial Supabase ──► lê agendamentos/logs e grava lembretes simulados em logs_eventos
```

O frontend não acessa o Supabase diretamente e não deve conter chaves secretas. O backend fornece as rotas para chat, agendamento demonstrativo, risco e painel. As ações do chat são limitadas aos registros sintéticos e às funções SQL de demonstração. O n8n é uma trilha independente, usada para simular a cadência e registrar mensagens no histórico; ele não é necessário para iniciar o frontend ou a API.

## Pré-requisitos

- Git e acesso de colaborador ao repositório GitHub.
- Python 3.13.5 para desenvolvimento local (indicado em `outputs/seu-caetano-backend/.python-version`).
- Node.js com npm, para o frontend.
- Projeto Supabase de **demonstração/desenvolvimento**, com o schema base instalado.
- Opcional: conta n8n com acesso ao projeto Supabase para importar e executar o workflow.
- Para publicar: contas autorizadas nos projetos Render, Vercel e Supabase.

## Clonar e colaborar pelo GitHub

O proprietário do repositório deve adicionar o colaborador em **GitHub → Settings → Collaborators**. A pessoa precisa aceitar o convite. Para apenas baixar e executar, acesso de leitura basta; para enviar branches diretamente, precisa de permissão de escrita.

Clone o repositório e crie uma branch própria:

```powershell
git clone https://github.com/guilhermecarvalho173/seu-caetano-do-sul-web.git
cd seu-caetano-do-sul-web
git switch -c feat/minha-alteracao
```

Antes de começar, atualize a branch principal:

```powershell
git switch main
git pull origin main
git switch -c feat/minha-alteracao
```

Após editar, confira e envie somente os arquivos da tarefa:

```powershell
git status
git add caminho/do/arquivo
git commit -m "feat: descreve a alteracao"
git push -u origin feat/minha-alteracao
```

No GitHub, abra um **Pull Request** da branch para `main`, explique a alteração e aguarde a revisão. Não faça `git push --force` em `main`. Não compartilhe senha, token ou chave em chat, commit, arquivo JSON exportado ou screenshot.

### Arquivos locais e segredos

Cada pessoa cria seus próprios `.env` a partir dos exemplos. Os arquivos `.env` contêm credenciais locais e não devem ser enviados ao GitHub. Confira `git status` antes de `git add`; se um segredo já tiver sido publicado, revogue/rotacione a chave no serviço e remova-a também do histórico conforme necessário. As credenciais do Supabase dentro do n8n são gerenciadas na própria instância e não vêm no JSON exportado.

## Supabase: banco, schema e dados sintéticos

### Tabelas e finalidade

O projeto utiliza principalmente estas relações no schema `public`:

| Relação | Uso |
| --- | --- |
| `pacientes` | Cadastro sintético e `codigo_sintetico` que identifica a persona de demonstração. |
| `agendamentos` | Consultas/exames, data, unidade, especialidade, status e atributos usados no risco. |
| `grade_horarios_livres` | Vagas sintéticas disponíveis, tipo de atendimento, horário e marcação `is_demo`. |
| `fila_espera` | Pessoas sintéticas aguardando vagas liberadas. |
| `logs_eventos` | Eventos de confirmação, cancelamento, remarcação, risco, fila e lembretes simulados. |
| `v_n8n_pacientes_sinteticos` | View de leitura usada pelo workflow para obter códigos/destinatários sintéticos. |

O repositório **não contém o DDL completo do schema inicial**. Ele pressupõe que essas tabelas (e a view usada pelo fluxo) já existam com as colunas compatíveis. Se estiver criando um Supabase do zero, primeiro obtenha/aplique o schema base mantido pelo projeto; os arquivos listados abaixo são migrações e carga de dados, não substitutos do schema base.

### Ordem recomendada para preparar o banco

Faça isso no **projeto Supabase de demonstração**, no **SQL Editor**. Antes, confirme o projeto e faça backup se houver dados que queira preservar.

1. Instale o schema base com as tabelas `pacientes`, `agendamentos`, `grade_horarios_livres`, `fila_espera`, `logs_eventos` e a view `v_n8n_pacientes_sinteticos`.
2. Execute `outputs/seu-caetano-backend/supabase_seed_pitch_demo.sql` para gerar a base sintética ampliada. É idempotente para a população identificada pelos códigos sintéticos documentados no script; não é um script para limpar/substituir toda a base.
3. Execute `outputs/seu-caetano-backend/supabase_chat_demo_actions.sql` para habilitar ações transacionais demonstrativas de marcar/cancelar e realocar vagas.
4. Execute `outputs/seu-caetano-backend/supabase_pipeline_atendimento.sql` para complementar o fluxo de atendimento, campos e horários usados pela interface.
5. Execute `outputs/seu-caetano-backend/supabase_booking_profile_fields.sql` para os campos de perfil do formulário e a função de marcação correspondente.
6. Se for usar o workflow n8n deste repositório, execute também `outputs/seu-caetano-backend/supabase_expand_simulated_reminder_events.sql` antes de rodá-lo, para permitir os tipos adicionais de evento de lembrete.

Leia os comentários no início e no corpo de cada SQL antes de executá-lo. Os scripts de atendimento são complementares e dependem das funções/tabelas preparadas nas etapas anteriores. Não execute novamente uma migração sem entender seu efeito, embora várias operações sejam idempotentes. A carga de demonstração pode criar centenas de pacientes sintéticos e milhares de registros associados. Não rode o seed em banco de produção.

### Chaves e acesso

1. No Supabase, abra **Project Settings → API** (ou a área equivalente de API/Keys da interface atual).
2. Copie a **Project URL** para `SUPABASE_URL`.
3. Para o backend privado, use uma chave secreta adequada ao projeto, como `service_role`/secret key, em `SUPABASE_SERVICE_KEY` (o backend também reconhece `SUPABASE_SECRET_KEY`). Essa chave concede acesso privilegiado: mantenha-a apenas no `.env` do backend ou no painel de variáveis do Render.
4. Para o n8n, crie uma credencial Supabase com a URL e a chave que o node exige, restrita ao projeto demonstrativo. Não coloque essa chave no frontend ou no JSON exportado.

Confira o nível de acesso das tabelas/policies/RPCs no projeto antes de disponibilizá-lo. O backend usa a chave do servidor e as funções demonstrativas; o frontend não recebe essa chave.

## Backend Python / FastAPI

O backend lê as credenciais e a configuração do arquivo `outputs/seu-caetano-backend/.env`. O arquivo `outputs/seu-caetano-backend/.env.example` é o modelo versionável; copie-o para `.env` e preencha localmente:

```dotenv
SUPABASE_URL=https://<project-ref>.supabase.co
SUPABASE_SERVICE_KEY=<chave-secreta-do-projeto-demo>
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
CHAT_TEST_PATIENT_CODE=TESTE-SCS-001
```

`CHAT_TEST_PATIENT_CODE` seleciona uma persona sintética padrão; escolha um código que exista no banco. Não use um nome ou telefone real. Em produção, variáveis definidas no painel do Render substituem o `.env` local.

### Executar localmente no Windows

Abra PowerShell no diretório raiz clonado. O Vite e a API rodam em terminais separados.

**Terminal 1 — API:**

```powershell
cd outputs/seu-caetano-backend
py -3.13 -m venv .venv
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Edite `outputs/seu-caetano-backend/.env` com os valores do Supabase e inicie:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Se o Python Launcher não reconhecer `-3.13`, instale Python 3.13 e confirme com `py -0p`. Evite apontar `PYTHONHOME` para a pasta do projeto.

**Terminal 2 — frontend:**

```powershell
cd outputs/seu-caetano-frontend
npm install
Copy-Item .env.example .env
npm run dev
```

O frontend local usa `VITE_API_BASE_URL=http://localhost:8000`. Abra a URL apresentada pelo Vite, normalmente `http://localhost:5173`. Para parar cada processo, use `Ctrl+C` no terminal correspondente. Para iniciar novamente, repita o comando de ativação dentro da pasta indicada.

### Rotas úteis para diagnóstico

| URL | O que verifica |
| --- | --- |
| `http://127.0.0.1:8000/api/health` | API respondendo. |
| `http://127.0.0.1:8000/api/supabase/check` | Leitura das relações sintéticas necessárias ao chat. |
| `http://127.0.0.1:8000/docs` | Documentação interativa OpenAPI da API. |

Rotas principais incluem serviços, mensagens do assistente, horários/unidades, marcação demonstrativa, cálculo de risco e agregados do painel. Consulte `outputs/seu-caetano-backend/README.md` e `/docs` para a lista atualizada de caminhos e payloads. A rota raiz `/` pode retornar 404: a aplicação é uma API, não a página web.

## Frontend JavaScript / Vite

O frontend é uma aplicação web/PWA demonstrativa, escrita em JavaScript e empacotada com Vite. Ele inclui as áreas Atendimento, Risco de faltas, Painel de gestão, acessibilidade e visualização de WhatsApp simulado. A lógica de risco e os dados vêm do backend; não configure acesso Supabase nem chaves privadas no frontend.

Arquivo `outputs/seu-caetano-frontend/.env.example`:

```dotenv
VITE_API_BASE_URL=http://localhost:8000
VITE_DEMO_MODE=true
```

`VITE_API_BASE_URL` aponta para a origem do backend, sem acrescentar `/api` ao final. Variáveis `VITE_` são incorporadas ao bundle e ficam visíveis no navegador; use-as apenas para configuração pública, nunca para segredos. Mudanças no `.env` local exigem reiniciar o Vite. Para gerar/inspecionar build local:

```powershell
npm run build
npm run preview
```

## Workflow n8n: lembretes simulados

Arquivo a importar: `outputs/n8n/SCS - 01 Simulação de Lembretes (Automático + Manual).json`.

O workflow contém acionador manual e acionador diário às 9h. Ele lê agendamentos sintéticos, códigos sintéticos e o histórico de `logs_eventos`, calcula quais lembretes demonstrativos D-1/D-7 cabem conforme os parâmetros de risco, e grava cada evento em `logs_eventos`. O painel de WhatsApp simulado lê esses registros. O workflow **não chama a Z-API e não envia WhatsApp real**. As datas/status das consultas determinam se haverá saída: uma execução bem-sucedida pode retornar zero itens quando nenhum agendamento está elegível.

Para configurar em uma instância n8n:

1. No n8n, escolha importar workflow de arquivo e selecione o JSON acima.
2. Abra cada node Supabase e selecione/crie uma credencial apontando para o mesmo Supabase demonstrativo.
3. Confira que existem as tabelas `agendamentos`, `logs_eventos` e a view `v_n8n_pacientes_sinteticos`, e que a migração de eventos foi aplicada.
4. Salve e execute primeiro com **Acionador manual**. Veja o resultado de cada node, especialmente o node que registra em `logs_eventos`.
5. Confirme no Supabase que apareceram os tipos `lembrete_d1_simulado` ou `lembrete_d7_simulado` e a indicação `detalhes_json.simulado=true`.
6. Confira a sessão WhatsApp simulado no site. Novas execuções acrescentam registros; o painel pode limitar a exibição aos mais recentes.
7. Só depois de validar, ative/publique o workflow para habilitar o acionador diário. Considere o fuso horário configurado na instância n8n.

O fluxo consulta o histórico para evitar duplicar eventos já simulados. Para uma nova demonstração, ajuste com cuidado a data de consulta de um agendamento sintético elegível ou use outros registros sintéticos. Não use telefone real nem habilite nodes de envio Z-API neste fluxo. A execução automática grava no banco em cada rodada e pode gerar novos eventos; desative-a quando terminar a demonstração.

## Publicar a API no Render

Crie/conecte um **Web Service** ao repositório GitHub:

| Configuração | Valor |
| --- | --- |
| Root Directory | `outputs/seu-caetano-backend` |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `uvicorn app.main:app --host 0.0.0.0 --port $PORT` |
| Python | `3.13.5` (definido por `.python-version`) |

No painel **Environment** do serviço, defina `SUPABASE_URL`, `SUPABASE_SERVICE_KEY` (ou `SUPABASE_SECRET_KEY`), `CORS_ORIGINS` e, se necessário, `CHAT_TEST_PATIENT_CODE`. Exemplo depois de publicar a Vercel:

```text
CORS_ORIGINS=https://seu-dominio.vercel.app
```

Use a origem exata do navegador, protocolo `https://`, sem caminho e sem barra final. Se usar domínio de produção e preview, coloque ambos separados por vírgula. Salve as variáveis e faça redeploy. Verifique `https://<servico>.onrender.com/api/health`, `/api/supabase/check` e `/docs`. O plano gratuito pode suspender serviços sem tráfego e tornar a primeira requisição lenta; isso não equivale a erro de CORS ou de Supabase.

## Publicar o frontend na Vercel

Importe o mesmo repositório no projeto Vercel e configure:

| Configuração | Valor |
| --- | --- |
| Root Directory | `outputs/seu-caetano-frontend` |
| Framework | Vite (ou detecção automática) |
| Build Command | `npm run build` |
| Output Directory | `dist` |

Em **Settings → Environment Variables**, crie `VITE_API_BASE_URL` para Production (e também Preview se for testar previews), com a URL do Render sem `/api`, por exemplo `https://<servico>.onrender.com`. O Vite lê essa variável no build; depois de criá-la ou alterá-la, faça um novo deploy. Não use `RENDER_API_URL` a menos que o código seja alterado para lê-la: o frontend atual espera `VITE_API_BASE_URL`.

Copie a origem do domínio Vercel implantado (por exemplo `https://seu-projeto.vercel.app`) para `CORS_ORIGINS` no Render. Se trocar ou acrescentar um domínio, atualize o CORS, salve e redeploy o backend. A URL de preview pode ser diferente do domínio estável; inclua a origem exata usada para testar.

## Após integrar alterações

1. Colaborador abre Pull Request; revise os arquivos e confirme que não há `.env`, chaves, dados pessoais ou dump sensível.
2. Integre a branch aprovada em `main`.
3. Render e Vercel podem fazer deploy automático a partir de `main`; acompanhe os logs de ambos.
4. Se mudança for só frontend, confira build e site. Se mudar API, confira `/api/health`, `/api/supabase/check`, CORS e o chat. Se mudar SQL, aplique a migração no Supabase antes ou junto do deploy que depende dela. Se mudar o workflow, importe/atualize no n8n e configure novamente as credenciais que não são parte do JSON.
5. Faça uma verificação manual das funções alteradas com dados sintéticos. Para desenvolvimento local, mantenha backend e frontend rodando em terminais separados.

## Solução rápida de problemas

| Sintoma | Verificações |
| --- | --- |
| `npm` não reconhecido | Instale Node.js LTS, feche e reabra PowerShell e confirme `node -v` e `npm -v`. |
| Python usa prefixo/pasta errada | Confirme `py -0p`, use Python 3.13 e execute o Python dentro de `.venv`; verifique se `PYTHONHOME`/`PYTHONPATH` não estão definidos incorretamente. |
| Site mostra `Failed to fetch` | API ativa; `VITE_API_BASE_URL` correta e redeploy da Vercel; CORS no Render com a origem exata; backend acessível por HTTPS. |
| `/api/supabase/check` falha | URL e chave no backend; `.env`/variáveis Render carregadas; tabelas/colunas e migrações SQL necessárias; código de paciente sintético existente. Consulte o log do backend sem divulgar chaves. |
| n8n não registra lembretes | Execução alcançou o último node? Existem agendamentos elegíveis e ainda sem lembrete? Credencial, view/tabelas e check constraint atualizados? Inspecione a mensagem do node Supabase. |
| Node n8n Supabase diz relação não suportada | Confira o schema configurado no node e se a relação existe/exposta no schema `public`; atualize a lista de relações ou reconfigure o node. |
| Render retorna 404 em `/` | Esperado para serviço de API. Teste `/api/health`. |

## Documentação específica

- Backend, rotas e modelo: `outputs/seu-caetano-backend/README.md`.
- Execução do frontend: `outputs/seu-caetano-frontend/README.md`.
- Variáveis: `outputs/seu-caetano-backend/.env.example` e `outputs/seu-caetano-frontend/.env.example`.
- SQL de demonstração: `outputs/seu-caetano-backend/supabase_*.sql`.
- Workflow n8n: `outputs/n8n/SCS - 01 Simulação de Lembretes (Automático + Manual).json`.

## Evolução MVP 4.1 — prévia de UX/UI e acessibilidade

A interface 4.1 está disponível como demonstração independente em `/v4.1/index.html` quando esta branch for implantada na Vercel. Ela preserva a aplicação original na rota principal, o backend FastAPI, Supabase e n8n.

- Portal do cidadão e do gestor, agenda, fila, assistente, indicadores e vigilância epidemiológica com dados sintéticos.
- Inter, favicon, transições com suporte a movimento reduzido, modo dislexia (fonte, espaçamento e fundo), leitura por áudio, contraste, reconhecimento de voz e integração externa VLibras.
- A prévia utiliza armazenamento local com chaves isoladas e não chama a API original. Não envia mensagens reais pelo WhatsApp. Não use dados pessoais reais.

### Testar a prévia

```bash
cd outputs/seu-caetano-frontend
npm ci
npm run dev
```

Abra a origem indicada pelo Vite seguida de `/v4.1/index.html`. Para verificar o build, execute `npm run build` e `npm run preview`. Na Vercel, mantenha o Root Directory e a configuração Vite originais; o diretório `public/v4.1` é copiado para `dist/v4.1`. Verifique o deploy de preview antes de promover a versão.

A migração da interface para os endpoints reais, o modelo de autorização, a homologação de WhatsApp, DataSul, LGPD, WCAG 2.2 AA e testes de carga permanecem pendentes. Não se trata de serviço municipal oficial ou pronto para produção. A [documentação complementar](README-MVP-4.1.md) registra requisitos e limitações.
