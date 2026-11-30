import { apiRequest } from "./api.js";

const tabs = [...document.querySelectorAll('[role="tab"]')];
const panels = [...document.querySelectorAll('[role="tabpanel"]')];
const chat = document.getElementById("chat");
const input = document.getElementById("msg");
const menuHistory = [];
let sessionNumber = 1;
let activeSession = document.createElement("div");
activeSession.className = "chat-session";
activeSession.dataset.session = String(sessionNumber);
for (const initialMessage of [...chat.children]) activeSession.append(initialMessage);
chat.append(activeSession);
const rootMenu = {
  reply: "Menu principal. Escolha como quer continuar:",
  actions: [
    "Serviços disponíveis",
    "Quero marcar uma consulta",
    "Preciso remarcar uma consulta",
    "Quero cancelar uma consulta",
    "Quero cancelar um exame",
    "Preciso remarcar um exame",
  ],
};
let currentAssistantMenu = rootMenu;
let requestInFlight = false;

function setChatBusy(busy) {
  requestInFlight = busy;
  document.getElementById("send").disabled = busy;
  document.getElementById("voice").disabled = busy;
  input.disabled = busy;
  document.querySelectorAll(".example, .bubble .chip").forEach((button) => {
    button.disabled = busy;
  });
  chat.setAttribute("aria-busy", String(busy));
}

function beginChatSession() {
  activeSession.hidden = true;
  sessionNumber += 1;
  activeSession = document.createElement("div");
  activeSession.className = "chat-session";
  activeSession.dataset.session = String(sessionNumber);
  chat.append(activeSession);
}

function visibleChatText(value) {
  return String(value)
    .replace(/\s*\[{1,2}(?:ctx|slot|type|cancel|reschedule)\|[^\]]*\]{1,2}/gi, "")
    .replace(/\s*\[{1,2}back\]{1,2}/gi, "")
    .trim();
}

function normalizeAction(item) {
  if (typeof item === "string") {
    const label = visibleChatText(item);
    return label ? { label, value: item } : null;
  }
  if (!item || typeof item !== "object") return null;

  const labelValue = [item.label, item.title, item.text]
    .find((value) => typeof value === "string");
  const actionValue = [item.value, item.payload, item.data]
    .find((value) => typeof value === "string");
  const label = visibleChatText(labelValue || actionValue || "");
  if (!label) return null;
  return { label, value: actionValue || label };
}

function activate(tab, focus = false) {
  tabs.forEach((item, index) => {
    const selected = item === tab;
    item.setAttribute("aria-selected", String(selected));
    item.tabIndex = selected ? 0 : -1;
    panels[index].hidden = !selected;
    panels[index].classList.toggle("active", selected);
  });
  if (focus) tab.focus();
}

tabs.forEach((tab, index) => {
  const refreshPanel = () => {
    if (tab.id === "tab-risco") void loadRiskRows();
    if (tab.id === "tab-gestao") void loadDashboard();
  };
  tab.addEventListener("click", () => {
    activate(tab);
    refreshPanel();
  });
  tab.addEventListener("keydown", (event) => {
    let next = index;
    if (event.key === "ArrowRight") next = (index + 1) % tabs.length;
    else if (event.key === "ArrowLeft") next = (index - 1 + tabs.length) % tabs.length;
    else if (event.key === "Home") next = 0;
    else if (event.key === "End") next = tabs.length - 1;
    else return;
    event.preventDefault();
    activate(tabs[next], true);
    if (tabs[next].id === "tab-risco") void loadRiskRows();
    if (tabs[next].id === "tab-gestao") void loadDashboard();
  });
});

function bubble(text, who = "assistant", actions = [], includeBack = true) {
  const message = document.createElement("div");
  message.className = `bubble ${who}`;
  message.textContent = visibleChatText(text);
  const menuActions = [...actions];
  if (includeBack && who === "assistant" && menuHistory.length && !menuActions.some((item) => normalizeAction(item)?.label === "Voltar ao menu anterior")) {
    menuActions.push({ label: "Voltar ao menu anterior", value: "[[back]]" });
  }
  if (menuActions.length) {
    const group = document.createElement("div");
    group.className = "chat-actions message-actions";
    menuActions.forEach((item) => {
      const action = normalizeAction(item);
      if (!action) return;
      const button = document.createElement("button");
      button.className = "chip";
      button.textContent = action.label;
      button.disabled = requestInFlight;
      button.addEventListener("click", () => handleAction(action));
      group.append(button);
    });
    message.append(group);
  }
  activeSession.append(message);
  chat.scrollTop = chat.scrollHeight;
}

async function requestAssistant(text, displayText = text) {
  if (requestInFlight) return;
  const cleanText = text.trim();
  if (!cleanText) return;
  setChatBusy(true);
  bubble(displayText, "user");
  try {
    const result = await apiRequest("/api/assistant/message", {
      method: "POST",
      body: JSON.stringify({ text: cleanText }),
    });
    const completedMutation = /^\[\[(?:slot|cancel)\|/i.test(cleanText);
    if (completedMutation) {
      menuHistory.splice(0, menuHistory.length, rootMenu);
    }
    currentAssistantMenu = { reply: result.reply, actions: result.actions || [] };
    const normalizedRequest = cleanText.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLocaleLowerCase("pt-BR");
    const isServicesMenu = normalizedRequest === "servicos disponiveis";
    bubble(result.reply, "assistant", result.actions || [], !isServicesMenu);
    if (completedMutation) {
      await Promise.all([loadRiskRows(), loadDashboard()]);
    }
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    bubble(`Não consegui concluir a solicitação: ${message}`);
    console.error(error);
  } finally {
    setChatBusy(false);
  }
}

async function handle(text) {
  if (text.trim().toLocaleLowerCase("pt-BR") === "voltar ao menu anterior") {
    await handleAction({ label: "Voltar ao menu anterior", value: "[[back]]" });
    return;
  }
  if (requestInFlight) return;
  if (currentAssistantMenu) menuHistory.push(currentAssistantMenu);
  beginChatSession();
  await requestAssistant(text, visibleChatText(text));
}

async function handleAction(label) {
  if (requestInFlight) return;
  const action = normalizeAction(label);
  if (action?.value === "[[back]]" || action?.label === "Voltar ao menu anterior") {
    beginChatSession();
    const previousMenu = menuHistory.pop() || rootMenu;
    bubble(action.label, "user");
    currentAssistantMenu = previousMenu;
    bubble(previousMenu.reply, "assistant", previousMenu.actions);
    return;
  }
  beginChatSession();
  if (typeof label === "string") {
    if (currentAssistantMenu) menuHistory.push(currentAssistantMenu);
    await requestAssistant(label, visibleChatText(label));
    return;
  }
  if (currentAssistantMenu) menuHistory.push(currentAssistantMenu);
  await requestAssistant(label.value, label.label);
}

async function loadServices() {
  const container = document.getElementById("service-list");
  const status = document.getElementById("services-status");
  try {
    const { items } = await apiRequest("/api/services");
    const symbols = ["＋", "⌕", "▦"];
    container.replaceChildren(...items.map((service, index) => {
      const row = document.createElement("div");
      row.className = "service";
      const icon = document.createElement("span");
      icon.className = "service-icon";
      icon.setAttribute("aria-hidden", "true");
      icon.textContent = symbols[index % symbols.length];
      const text = document.createElement("div");
      const name = document.createElement("strong");
      name.textContent = service.name;
      const description = document.createElement("small");
      description.textContent = service.description;
      text.append(name, description);
      row.append(icon, text);
      return row;
    }));
    status.textContent = `${items.length} serviços carregados da API demonstrativa.`;
  } catch (error) {
    status.textContent = "Não foi possível carregar os serviços. Verifique se o backend está ativo.";
    console.error(error);
  }
}

async function loadRiskRows() {
  const body = document.querySelector("#view-risco tbody");
  const status = document.getElementById("risk-status");
  const modelStatus = document.getElementById("risk-model-status");
  try {
    const { items, model } = await apiRequest("/api/no-show/demo");
    modelStatus.textContent = `Modelo ${model.name.replaceAll("_", " ")} · AUC-ROC ${Number(model.auc_roc).toLocaleString("pt-BR", { maximumFractionDigits: 3 })} · amostra de teste: ${model.test_size.toLocaleString("pt-BR")}. Métricas da amostra sintética da pipeline, não validação clínica.`;
    body.replaceChildren(...items.map((item) => {
      const row = document.createElement("tr");
      const riskClass = item.status === "cancelado" ? "cancelled" : item.risk_band === "elevada" ? "high" : item.risk_band === "moderada" ? "med" : item.risk_band === "baixa" ? "low" : "pending";
      const suggestion = item.status === "cancelado" ? "Cancelado · sem lembrete" : item.risk_band === "elevada" ? "Priorizar lembrete (demo)" : item.risk_band === "moderada" ? "Lembrete simples (demo)" : item.risk_band === "baixa" ? "Sem prioridade adicional" : "Aguardando classificação";
      const typeLabels = { primeira_consulta: "Primeira consulta", retorno: "Retorno", exame: "Exame" };
      const values = [item.appointment_code, `${item.unit} · ${item.specialty}`, typeLabels[item.appointment_type] || item.appointment_type || "—", item.appointment_at || "—"];
      values.forEach((value) => {
        const cell = document.createElement("td");
        cell.textContent = value;
        row.append(cell);
      });
      const badgeCell = (text, className) => {
        const cell = document.createElement("td");
        const badge = document.createElement("span");
        badge.className = `tag ${className}`;
        badge.textContent = text;
        cell.append(badge);
        return cell;
      };
      row.append(badgeCell(item.status_label || "Marcado", item.status === "cancelado" ? "cancelled" : "pending"));
      const priority = item.risk_probability == null
        ? item.priority_label || "A classificar"
        : `${item.priority_label} · ${(item.risk_probability * 100).toLocaleString("pt-BR", { maximumFractionDigits: 1 })}%`;
      row.append(badgeCell(priority, riskClass));
      const actionCell = document.createElement("td");
      actionCell.textContent = suggestion;
      row.append(actionCell);
      return row;
    }));
    status.textContent = `${items.length} agendamentos sintéticos ativos ou cancelados, ordenados pelo risco calculado; cancelados ficam ao final.`;
  } catch (error) {
    status.textContent = "Não foi possível carregar a demonstração de risco. Verifique o backend.";
    modelStatus.textContent = "O modelo não foi carregado. Confira se as dependências de Machine Learning foram instaladas no backend.";
    console.error(error);
  }
}

function renderComparisonChart(container, entries, labelKey) {
  const values = entries.flatMap((entry) => [entry.absence_without_system_percent, entry.absence_with_system_percent]);
  const max = Math.max(1, ...values);
  container.replaceChildren(...entries.map((entry) => {
    const row = document.createElement("div");
    row.className = "sim-row";
    const label = document.createElement("span");
    label.className = "sim-label";
    label.textContent = `${entry[labelKey]} · n=${entry.appointments.toLocaleString("pt-BR")}`;
    const pair = document.createElement("div");
    pair.className = "sim-pair";
    [["Sem sistema", entry.absence_without_system_percent, "without"], ["Com sistema", entry.absence_with_system_percent, "with"]].forEach(([caption, value, color]) => {
      const line = document.createElement("div");
      line.className = "sim-line";
      const name = document.createElement("span");
      name.textContent = caption;
      const track = document.createElement("div");
      track.className = "sim-track";
      track.setAttribute("role", "img");
      track.setAttribute("aria-label", `${caption}: ${value}% de faltas`);
      const fill = document.createElement("div");
      fill.className = `sim-fill ${color}`;
      fill.style.width = `${Math.max(0, Math.min(100, value / max * 100))}%`;
      track.append(fill);
      const metric = document.createElement("span");
      metric.className = "sim-value";
      metric.textContent = `${value}%`;
      line.append(name, track, metric);
      pair.append(line);
    });
    row.append(label, pair);
    return row;
  }));
  if (!entries.length) {
    const empty = document.createElement("p");
    empty.className = "smallprint";
    empty.textContent = "Sem linhas disponíveis na simulação.";
    container.append(empty);
  }
}

function renderPipelineDashboard(data) {
  document.getElementById("sim-no-system").textContent = `${data.overall.absence_without_system_percent}%`;
  document.getElementById("sim-with-system").textContent = `${data.overall.absence_with_system_percent}%`;
  document.getElementById("sim-reduction").textContent = `${data.overall.relative_reduction_percent}%`;
  document.getElementById("sim-reused").textContent = data.overall.reused_slots.toLocaleString("pt-BR");
  renderComparisonChart(document.getElementById("pipeline-units-chart"), data.by_unit, "unit");
  renderComparisonChart(document.getElementById("pipeline-specialties-chart"), data.by_specialty, "specialty");

  const riskChart = document.getElementById("pipeline-risk-chart");
  const maxRiskRate = Math.max(1, ...data.by_risk_band.map((item) => item.observed_absence_percent));
  const riskLabels = { baixo: "Baixo", medio: "Médio", alto: "Alto" };
  riskChart.replaceChildren(...data.by_risk_band.map((item) => {
    const row = document.createElement("div");
    row.className = "risk-band-row";
    const label = document.createElement("span");
    label.textContent = `${riskLabels[item.band] || item.band} · n=${item.appointments.toLocaleString("pt-BR")}`;
    const track = document.createElement("div");
    track.className = "sim-track";
    const fill = document.createElement("div");
    fill.className = "sim-fill without";
    fill.style.width = `${Math.max(0, Math.min(100, item.observed_absence_percent / maxRiskRate * 100))}%`;
    track.append(fill);
    const value = document.createElement("strong");
    value.textContent = `${item.observed_absence_percent}%`;
    row.append(label, track, value);
    return row;
  }));

  const reasons = document.getElementById("pipeline-reasons-chart");
  const maxReason = Math.max(1, ...data.absence_reasons.map((item) => item.percent));
  reasons.replaceChildren(...data.absence_reasons.map((item) => {
    const row = document.createElement("div");
    row.className = "reason-row";
    const label = document.createElement("span");
    label.textContent = `${item.reason} · n=${item.count.toLocaleString("pt-BR")}`;
    const track = document.createElement("div");
    track.className = "sim-track";
    const fill = document.createElement("div");
    fill.className = "sim-fill reason";
    fill.style.width = `${Math.max(0, Math.min(100, item.percent / maxReason * 100))}%`;
    track.append(fill);
    const value = document.createElement("strong");
    value.textContent = `${item.percent}%`;
    row.append(label, track, value);
    return row;
  }));
  document.getElementById("pipeline-status").textContent = `${data.source}. Período: ${data.simulation_period.join(" a ")}. ${data.overall.appointments.toLocaleString("pt-BR")} agendamentos simulados. ${data.warning}`;
}

async function loadDashboard() {
  const status = document.getElementById("dashboard-status");
  try {
    const summary = await apiRequest("/api/dashboard/summary");
    const kpis = document.querySelectorAll("#view-gestao .kpi .num");
    kpis[0].textContent = summary.indicators.appointments.toLocaleString("pt-BR");
    kpis[1].textContent = summary.indicators.confirmations.toLocaleString("pt-BR");
    kpis[2].textContent = summary.indicators.cancellations.toLocaleString("pt-BR");
    kpis[3].textContent = summary.indicators.reused_slots.toLocaleString("pt-BR");
    kpis[4].textContent = `${summary.indicators.attendance_percent}%`;
    kpis[5].textContent = summary.indicators.absences.toLocaleString("pt-BR");
    const deltas = document.querySelectorAll("#view-gestao .kpi .delta");
    deltas[0].textContent = summary.period.label;
    deltas[1].textContent = summary.indicators.appointments
      ? `${Math.round(summary.indicators.confirmations / summary.indicators.appointments * 100)}% da janela`
      : "Sem agendamentos na janela";
    deltas[2].textContent = "Registros sintéticos";
    deltas[3].textContent = "Fila de espera sintética";
    deltas[4].textContent = `${summary.indicators.attended} consultas realizadas`;
    deltas[5].textContent = `${summary.indicators.absence_percent}% dos resultados`;

    const bars = document.getElementById("absence-bars");
    bars.replaceChildren(...summary.absence_by_unit.map((unit) => {
      const row = document.createElement("div");
      row.className = "barrow";
      const name = document.createElement("span");
      name.textContent = unit.unit;
      const track = document.createElement("div");
      track.className = "track";
      track.setAttribute("role", "img");
      track.setAttribute("aria-label", `${unit.unit}: ${unit.attendance_percent}% de comparecimento e ${unit.rate_percent}% de faltas`);
      const fill = document.createElement("div");
      fill.className = "fill";
      fill.style.width = `${Math.max(0, Math.min(100, unit.attendance_percent))}%`;
      track.append(fill);
      const metric = document.createElement("span");
      metric.className = "metric";
      metric.textContent = `${unit.attendance_percent}%`;
      const detail = document.createElement("small");
      detail.className = "bar-detail";
      detail.textContent = `Faltas ${unit.rate_percent}% · ${unit.absences} falta(s) / ${unit.attended} realizada(s)`;
      const content = document.createElement("div");
      content.append(track, detail);
      row.append(name, content, metric);
      return row;
    }));
    if (!summary.absence_by_unit.length) {
      const empty = document.createElement("p");
      empty.className = "smallprint";
      empty.textContent = "Ainda não há consultas realizadas ou faltas sintéticas suficientes para calcular este indicador.";
      bars.append(empty);
    }
    const specialtyRows = document.getElementById("specialty-rows");
    const specialtyEntries = summary.by_specialty.map((item) => {
      const row = document.createElement("tr");
      [item.specialty, `${item.attendance_percent}% (${item.completed})`, `${item.absence_percent}% (${item.absences})`, `${item.cancellation_percent}% (${item.cancellations})`, String(item.scheduled), String(item.reused_slots)].forEach((value) => {
        const cell = document.createElement("td");
        cell.textContent = value;
        row.append(cell);
      });
      return row;
    });
    specialtyRows.replaceChildren(...specialtyEntries);
    if (!specialtyEntries.length) {
      const row = document.createElement("tr");
      const cell = document.createElement("td");
      cell.colSpan = 6;
      cell.textContent = "Nenhum agendamento sintético encontrado nesta janela.";
      row.append(cell);
      specialtyRows.append(row);
    }
    status.textContent = `${summary.warning} Janela: ${summary.period.label}.`;
    try {
      const pipeline = await apiRequest("/api/dashboard/pipeline");
      renderPipelineDashboard(pipeline);
    } catch (error) {
      document.getElementById("pipeline-status").textContent = "Não foi possível carregar o cenário de impacto da pipeline.";
      console.error(error);
    }
  } catch (error) {
    status.textContent = "Não foi possível carregar os indicadores. Verifique se o backend está ativo.";
    console.error(error);
  }
}

document.getElementById("send").addEventListener("click", () => {
  const text = input.value;
  input.value = "";
  void handle(text);
});
input.addEventListener("keydown", (event) => {
  if (event.key === "Enter") {
    event.preventDefault();
    document.getElementById("send").click();
  }
});
document.querySelectorAll(".example").forEach((button) => button.addEventListener("click", () => void handle(button.textContent)));

document.getElementById("voice").addEventListener("click", () => {
  const status = document.getElementById("voice-status");
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!Recognition) {
    status.textContent = "Reconhecimento de voz indisponível neste navegador. Digite sua solicitação no campo de texto.";
    input.focus();
    return;
  }
  const recognition = new Recognition();
  recognition.lang = "pt-BR";
  recognition.onstart = () => { status.textContent = "Ouvindo. Fale sua solicitação."; };
  recognition.onresult = (event) => {
    input.value = event.results[0][0].transcript;
    status.textContent = "Texto reconhecido. Revise e envie quando quiser.";
    input.focus();
  };
  recognition.onerror = () => { status.textContent = "Não foi possível reconhecer a fala. Você pode digitar sua solicitação."; };
  recognition.onend = () => {
    if (status.textContent === "Ouvindo. Fale sua solicitação.") status.textContent = "Você pode tentar novamente ou usar o campo de texto.";
  };
  recognition.start();
});

void loadServices();

