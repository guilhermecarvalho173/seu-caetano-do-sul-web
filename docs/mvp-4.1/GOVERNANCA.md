# Minuta — Relatório de Impacto Ético e LGPD
**Não é parecer jurídico, RIPD aprovado ou homologação.** A Secretaria de Saúde deve validar finalidade, necessidade, base legal, compartilhamento e prazos de retenção com seu encarregado e assessoria jurídica. Referência: https://www.gov.br/anpd/pt-br/centrais-de-conteudo/materiais-educativos-e-publicacoes/guia_orientativo_tratamento_de_dados_pessoais_pelo_poder_publico e https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709compilado.htm.

## Finalidade, agentes e fluxo
Finalidade proposta: organizar vagas e oferecer apoio a cidadãos, sem excluir pessoas ou substituir triagem clínica. Controlador a definir institucionalmente; operadores e suboperadores a contratar com atribuições, locais de tratamento e incidentes documentados. Dados de saúde são sensíveis. Autorização de WhatsApp é preferência de canal, não base legal genérica para todo tratamento. Não exigir WhatsApp para atendimento.

Inventário mínimo: identificador autenticado, unidade, vaga, horário, situação; idade/vínculo/antecedência/faltas apenas se necessidade demonstrada. Contato verificado separado, acesso restrito ao worker. Modelo recebe dados pseudonimizados, sem nome, CPF, diagnóstico ou telefone. Indicadores agregados com limiar de publicação definido pelo controlador, evitando grupos pequenos. Mensagem não deve revelar diagnóstico ou especialidade. Navegador demo guarda apenas registros fictícios. VLibras, voz e fontes externas exigem análise de privacidade; não encaminhar conteúdo sensível a terceiros sem autorização institucional. Em produção preferir Inter hospedada institucionalmente e síntese de voz local quando disponível.

## Riscos e controles
| Risco | Controle proposto | Estado |
|---|---|---|
| Vazamento por acesso cruzado | SSO/MFA para gestores, RLS, escopo por UBS, negação por padrão, teste de IDOR | SQL inicial, API e testes de autorização pendentes |
| Reserva duplicada | Transação, índice único parcial, idempotência e controle de concorrência | SQL inicial não executado |
| Mensagem indevida | Número verificado, opt-out, mínimo de conteúdo, assinatura webhook, reconciliação de envio | Demo local; produção pendente |
| Discriminação por idade ou trabalho | Comparar recall/FPR/FNR por grupo, intervalos e tamanhos de amostra; revisão humana, risco nunca reduz prioridade | Métricas sintéticas disponíveis; validação real pendente |
| Dados externos incompletos | Proveniência, validação de semanas, rejeição explícita de lacunas, revisão epidemiológica | ETL sintético testado |
| Falhas de disponibilidade | Limites, monitoramento, redundância, backups e restauração, canal presencial alternativo | Plano de implantação |
| Exclusão digital | Libras, áudio, contraste, teclado, linguagem simples e atendimento presencial/telefônico | Recursos do MVP; testes com usuários e WCAG pendentes |

## Modelo
Regressão logística em dados sintéticos. `modelo.json` contém matriz de confusão e grupos. Recall = TP/(TP+FN); FPR = FP/(FP+TN); FNR = FN/(FN+TP). Definir tolerância com governança, não afirmar ausência de viés. Antes de implantação, validar em amostra local autorizada, separar temporalmente treino/teste, calibrar, comparar modelos e monitorar deriva. Não usar pickle de origem não confiável. Suspender predição se desempenho/viés se deteriorar. Epidemiologia usa referência sazonal e MAE, não diagnóstico individual. Não publicar alerta sem validação da vigilância.

## Direitos, incidentes e auditoria
Definir canal oficial para direitos dos titulares, transparência e contestação; não criar canais fictícios. Procedimento de incidente: detectar, conter, preservar evidência, avaliar risco, acionar encarregado e cumprir obrigações aplicáveis. Auditoria mínima de ator, operação, objeto pseudonimizado e instante; evitar log de conteúdo sensível. Retenção conforme finalidade, tabela temporal oficial e obrigações legais; eliminação documentada, backups com expiração. Relatório deve ser validado pela equipe de segurança e encarregado.

## Impacto extensionista
Taxa de absenteísmo = faltas / (faltas + atendimentos realizados), excluindo cancelamentos e remarcações antes da data. Comparar janelas equivalentes e unidades/especialidades semelhantes, registrando mix e volume. Redução relativa = (taxa basal − taxa após piloto)/taxa basal. Meta 15% relativa: 22% → 18,7% em primeiras consultas; 20% → 17% em exames, tomando como referência os valores relatados pela equipe (maio/2026). Confirmar definição da meta com banca; não confundir redução relativa com pontos percentuais. Medir tempo de espera, vagas reaproveitadas/total liberado, confirmações, entrega de mensagens e satisfação. Fazer piloto controlado antes de expansão.


### Acessibilidade cognitiva (v4.1)
Preferências locais de leitura, sem cadastro de deficiência, transmissão ao servidor ou uso no modelo de risco. Avaliar com usuários com dislexia antes da homologação municipal.