# Backend Seu Caetano do Sul

API FastAPI demonstrativa. O chat, o painel e a lista de risco leem somente pacientes e agendamentos sintéticos permitidos no Supabase. As ações de marcar, remarcar e cancelar alteram somente esses registros demonstrativos por funções SQL transacionais; nenhum dado real é consultado.

## Iniciar no Windows PowerShell

```powershell
cd "C:\Users\NVME 512GB\Documents\Codex\2026-11-24\pr\outputs\seu-caetano-backend"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Configure `SUPABASE_URL` com a URL do projeto (`https://<ref>.supabase.co`) e `SUPABASE_SECRET_KEY` ou `SUPABASE_SERVICE_KEY` no `.env`. Nunca use a chave secreta no frontend.

O arquivo `supabase_seed_pitch_demo.sql` gera até 100 pacientes e cerca de 1.200 agendamentos, além de registros na grade, fila de espera e logs compatíveis com o schema. Ele não apaga tabelas e evita duplicar registros. O backend carrega o modelo de regressão logística da pipeline e calcula probabilidades para as páginas de demonstração. As dependências do modelo estão em `requirements.txt`.

Para reproduzir o atendimento da pipeline no frontend atual, execute `supabase_chat_demo_actions.sql` (caso ainda não tenha executado) e depois `supabase_pipeline_atendimento.sql`. A migração é aditiva: registra vínculo de trabalho e opção de lembrete familiar por agendamento e amplia a grade fictícia com horários de manhã, tarde, após as 17h e aos sábados pelos próximos 18 dias. Não altera os registros existentes nem envia WhatsApp. O formulário de marcação usa Clínico geral, Retorno e Exames Laboratoriais, como a página Streamlit original. O painel “Risco de faltas” reproduz os campos do simulador original e calcula o plano de lembretes a partir do mesmo modelo.

`models/pipeline_dashboard.json` contém somente agregações da simulação sintética do ZIP original. A comparação “sem/com sistema” e os motivos de falta são resultados históricos de uma simulação independente; não são misturados com os indicadores operacionais consultados no Supabase nem representam efeito medido em campo. O banco SQLite do ZIP não substitui a base Supabase.

## Rotas

- `GET /api/health`
- `GET /api/supabase/check` valida a leitura necessária ao chat
- `GET /api/services` lista serviços de demonstração
- `POST /api/assistant/message` interpreta pedidos pela pipeline, roteia emergências para a orientação 192, consulta agendamentos futuros do paciente sintético definido em `CHAT_TEST_PATIENT_CODE` (padrão `TESTE-SCS-001`) e oferece confirmação, cancelamento e remarcação demonstrativos
- `GET /api/booking/units` e `GET /api/booking/slots` consultam a disponibilidade sintética por tipo, unidade e período
- `POST /api/booking` registra uma marcação sintética e retorna a probabilidade e o plano demonstrativo de lembretes
- `GET /api/no-show/model` informa as métricas e variáveis do modelo; `POST /api/no-show/predict` reproduz o simulador de risco da pipeline
- `GET /api/dashboard/summary` calcula indicadores agregados dos últimos 12 meses e dos próximos 30 dias, incluindo vagas realocadas
- `GET /api/dashboard/pipeline` devolve agregações do cenário comparativo da simulação sintética
- `GET /api/no-show/demo` lista agendamentos sintéticos futuros com probabilidade calculada pelo modelo

O modelo foi avaliado em outra amostra sintética da pipeline (AUC-ROC 0,711). Isso não valida o desempenho em dados reais nem deve orientar acesso a atendimento; o risco serve somente para priorizar apoio e lembretes. O CORS permite as origens locais padrão do Vite; restrinja-o ao domínio final ao publicar.
