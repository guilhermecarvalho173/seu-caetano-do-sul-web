# Workflows do n8n

Os três workflows usam o mesmo Supabase demonstrativo do projeto e trabalham apenas com pacientes sintéticos (`TESTE-SCS-001` a `TESTE-SCS-100`). Nenhum deles envia mensagem real pelo WhatsApp: as mensagens são simuladas e registradas.

| Workflow | Gatilho | O que faz | Imagem |
| --- | --- | --- | --- |
| `SCS - 01 Simulação de Lembretes (Automático + Manual).json` | Todo dia às 9h ou manual | Lê agendamentos, pacientes sintéticos e histórico; decide quem recebe lembrete no dia conforme o risco de falta e grava o lembrete simulado em `logs_eventos` | [fluxo-01-lembretes.png](imagens/fluxo-01-lembretes.png) |
| `SCS - 02 Respostas do Paciente (Webhook).json` | Webhook `POST /webhook/scs-resposta-paciente` | Interpreta a resposta ao lembrete; confirma ou cancela pelo Supabase, orienta a remarcação, libera a vaga cancelada para a fila e, diante de palavras de urgência, orienta SAMU 192 / UPA e avisa a equipe (simulado) | [fluxo-02-respostas-do-paciente.png](imagens/fluxo-02-respostas-do-paciente.png) |
| `SCS - 03 Aceite de Vaga pela Fila (Webhook).json` | Webhook `POST /webhook/scs-resposta-oferta` | Registra se quem recebeu a oferta aceitou a vaga ou recusou; na recusa, oferece a vaga ao próximo da fila na mesma unidade e especialidade | [fluxo-03-aceite-de-vaga-pela-fila.png](imagens/fluxo-03-aceite-de-vaga-pela-fila.png) |

## O que cada workflow usa no Supabase

- **01:** tabelas `agendamentos` e `logs_eventos` e a view `v_n8n_pacientes_sinteticos`.
- **02:** funções `demo_confirm_appointment` e `demo_cancel_appointment` (de `supabase_pipeline_atendimento.sql` e `supabase_chat_demo_actions.sql`) e as tabelas `agendamentos`, `fila_espera` e `logs_eventos`. A função de cancelamento já libera a vaga e marca o próximo da fila como `oferta_enviada`.
- **03:** tabelas `fila_espera`, `pacientes` e `logs_eventos`. Usa os status de fila já existentes: `aguardando`, `oferta_enviada`, `realocado` e `expirado_ou_recusado`.

Os eventos gravados usam tipos que o banco já aceita: `confirmado_whatsapp`, `cancelado_whatsapp` e `vaga_realocada_sucesso`.

## Importar e configurar

1. No n8n, importe cada arquivo em **⋯ → Import from File**.
2. Crie uma credencial **Supabase** com a URL do projeto e a chave `service_role`. A chave nunca vai no arquivo.
3. No workflow 01, selecione essa credencial nos nós do Supabase.
4. Nos workflows 02 e 03, abra o nó **Configuração** e troque `https://SEU-PROJETO.supabase.co` pela URL do projeto. Depois selecione a mesma credencial em todos os nós HTTP.

## Testar na demonstração

Workflow 02: clique em **Execute workflow** (o n8n fica esperando) e envie a resposta de um paciente sintético. Use um `agendamento_id` que pertença ao código informado e esteja `pendente`, `aguardando_resposta` ou `confirmado`.

```bash
curl -X POST "https://SEU-N8N/webhook-test/scs-resposta-paciente" \
  -H "Content-Type: application/json" \
  -d '{"codigo_paciente":"TESTE-SCS-001","agendamento_id":123,"texto":"3"}'
```

A resposta traz a mensagem que o paciente receberia e, se a vaga foi para a fila, o `oferta_fila_id`.

Workflow 03: use o `oferta_fila_id` devolvido pelo workflow 02.

```bash
curl -X POST "https://SEU-N8N/webhook-test/scs-resposta-oferta" \
  -H "Content-Type: application/json" \
  -d '{"fila_id":45,"texto":"sim"}'
```

Com os workflows ativados, troque `webhook-test` por `webhook`.

## Limites

- A remarcação pelo WhatsApp devolve uma orientação; a escolha da nova data é feita no portal ou no atendimento digital.
- O aceite da vaga muda a inscrição para `realocado`, mas não cria o novo agendamento; a unidade confirma a data em seguida.
- O alerta de urgência é simulado e não é triagem clínica.
- Em produção, a entrada dos webhooks viria da API oficial do WhatsApp Business, com assinatura verificada.
