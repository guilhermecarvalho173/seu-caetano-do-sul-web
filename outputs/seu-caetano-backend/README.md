# Backend Seu Caetano do Sul

API FastAPI demonstrativa. O chat, o painel e a lista de risco leem somente os pacientes sintéticos `TESTE-SCS-001` a `TESTE-SCS-007` e seus agendamentos no Supabase. Nenhuma rota confirma, cancela ou remarca consultas no banco.

## Iniciar no Windows PowerShell

```powershell
cd "C:\Users\NVME 512GB\Documents\Codex\2026-11-24\pr\outputs\seu-caetano-backend"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Configure `SUPABASE_URL` com a URL do projeto (`https://<ref>.supabase.co`) e `SUPABASE_SECRET_KEY` ou `SUPABASE_SERVICE_KEY` no `.env`. Nunca use a chave secreta no frontend.

O arquivo `supabase_seed_demo.sql` cria a amostra inicial. Para a demonstração ampliada, use `supabase_seed_pitch_demo.sql`: ele gera até 100 pacientes e cerca de 1.200 agendamentos, além de registros na grade, fila de espera e logs compatíveis com o schema. O script ampliado não apaga tabelas e evita duplicar os registros gerados. Execute-o no SQL Editor do projeto de desenvolvimento. Os telefones são marcadores inválidos; não execute workflows n8n de envio de WhatsApp com esses registros.

## Rotas

- `GET /api/health`
- `GET /api/supabase/check` valida a leitura necessária ao chat
- `GET /api/services` lista serviços de demonstração
- `POST /api/assistant/message` responde a solicitações de serviço, consulta agendamentos futuros do paciente sintético definido em `CHAT_TEST_PATIENT_CODE` (padrão `TESTE-SCS-001`) e oferece simulações de confirmação, cancelamento e remarcação
- `GET /api/dashboard/summary` calcula indicadores agregados dos últimos 12 meses e dos próximos 30 dias, incluindo vagas realocadas
- `GET /api/no-show/demo` lista agendamentos sintéticos futuros e suas faixas demonstrativas

As faixas de risco não são um modelo treinado. O CORS permite as origens locais padrão do Vite; restrinja-o ao domínio final ao publicar.
