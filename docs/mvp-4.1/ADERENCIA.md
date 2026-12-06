# Matriz de aderência — Edital USCS (21/09/2026)
Escopo: arquivo oficial de quatro páginas, seções 3–9, e documento específico Seu Caetano do Sul de 28/11/2026. A versão 4 é um MVP de demonstração, não homologado para uso municipal.

| Requisito oficial | Evidência e estado |
|---|---|
| Escuta ativa e diagnóstico (3.2.1, fase 1) | O documento da equipe relata 21 respondentes, 9 faltas e 5 motivos ligados ao trabalho; preservar Relatório N1 e evidências de pesquisa originais. Não foram anexados os dados brutos. |
| ArchiMate 5.9 (3.2.2 e seção 7, obrigatório) | `producao/ARQUITETURA.md` mapeia negócio, aplicação, dados e tecnologia. A equipe relata arquitetura anterior concluída; arquivo ArchiMate original não recebido. Importação e validação na ferramenta ainda necessárias. |
| Modelo preditivo (.pkl/.h5), fase 3 | `modelo.pkl`, `treinar.py`, `prever.py`, `modelo.json`; regressão logística com 2.400 registros sintéticos; recall, precisão, AUC, baseline, grupos. Redes neurais são sugestão, não exigência. |
| Pipeline ETL, fase 3–4 | `etl.py`, `agendamentos_demo.csv` e `epidemiologia.py`, execução local testada. Produção necessita fonte autorizada e orquestração. |
| Processamento de texto ou imagem | `index.html`: função intent, assistente com voz/texto; comandos exatos do WhatsApp em `server.py`. Não realiza diagnóstico. |
| n8n/Make ativo e testes, fase 4 | Três workflows importáveis em `outputs/n8n/` (lembretes, respostas do paciente e aceite de vaga), ligados ao Supabase demonstrativo; ativação em instância n8n e teste integrado externo dependem da equipe. |
| Lembretes via WhatsApp | Fila local, opt-in, deduplicação, horários por faixa de risco, webhook assinado e Cloud API preparada para número de teste. Requer token/template e homologação. |
| Vigilância epidemiológica local / DataSul (seção 6) | `epidemiologia.py`, `epidemiologia.json`, dashboard; 208 semanas sintéticas, avaliação temporal, quatro semanas previstas. Integração DataSul real pendente: exportação agregada autorizada, esquema e metadados não recebidos. Não confundir com previsão real. |
| Triagem de casos crônicos (seção 6) | Assistente direciona demandas administrativas; protocolo clínico de triagem e encaminhamento humano precisam ser definidos com profissionais da rede. Não inferir diagnóstico por IA. |
| Dashboard (3.2.6, seção 7) | Painel web interativo; `dashboard_streamlit.py` complementar, código não executado neste ambiente (dependência ausente). |
| Relatório de Impacto Ético e LGPD (fase 5) | `GOVERNANCA.md` minuta técnica e testes sintéticos; revisão e aprovação pelo controlador/encarregado necessárias. |
| Backlog e Kanban | `KANBAN.md`, plano inicial. Preservar evidência original de sprints. |
| Pitch e MVP (fase 6) | HTML navegável, servidor e `PITCH.md` roteiro. Gravação de vídeo e apresentação à banca ainda pendentes. |
| Meta de redução de 15% (seção 9) | Definição e plano de validação em GOVERNANCA.md; efeito real ainda não medido. |
| ODS 9 e 11 | Inclusão, redução do desperdício de capacidade e acesso a serviços públicos; impacto deve ser mensurado. |

Tecnologias recomendadas: n8n/Make, Miro, Python/Scikit-Learn/TensorFlow, Streamlit/Power BI. ArchiMate é explicitamente obrigatório. WCAG 2.2 AA consta do documento específico do projeto, não do edital oficial de quatro páginas. Acessibilidade não está formalmente certificada.


### Evolução v4.1
Recurso complementar de acessibilidade cognitiva: modo dislexia opcional e personalizável, com leitura em áudio existente. Não altera a situação dos requisitos externos do edital.