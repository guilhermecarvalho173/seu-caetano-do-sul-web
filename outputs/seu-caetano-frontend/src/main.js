import { apiRequest } from "./api.js";

const tabs = [...document.querySelectorAll('[role="tab"]')];
const panels = [...document.querySelectorAll('[role="tabpanel"]')];
const chat = document.getElementById("chat");
const input = document.getElementById("msg");

function visibleChatText(value) {
  return String(value)
    .replace(/\s*\[{1,2}(?:ctx|slot|type|cancel|reschedule)\|[^\]]*\]{1,2}/gi, "")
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
  tab.addEventListener("click", () => activate(tab));
  tab.addEventListener("keydown", (event) => {
    let next = index;
    if (event.key === "ArrowRight") next = (index + 1) % tabs.length;
    else if (event.key === "ArrowLeft") next = (index - 1 + tabs.length) % tabs.length;
    else if (event.key === "Home") next = 0;
    else if (event.key === "End") next = tabs.length - 1;
    else return;
    event.preventDefault();
    activate(tabs[next], true);
  });
});

function bubble(text, who = "assistant", actions = []) {
  const message = document.createElement("div");
  message.className = `bubble ${who}`;
  message.textContent = visibleChatText(text);
  if (actions.length) {
    const group = document.createElement("div");
    group.className = "chat-actions";
    actions.forEach((item) => {
      const action = normalizeAction(item);
      if (!action) return;
      const button = document.createElement("button");
      button.className = "chip";
      button.textContent = action.label;
      button.addEventListener("click", () => handleAction(action));
      group.append(button);
    });
    message.append(group);
  }
  chat.append(message);
  chat.scrollTop = chat.scrollHeight;
}

async function requestAssistant(text, displayText = text) {
  const cleanText = text.trim();
  if (!cleanText) return;
  bubble(displayText, "user");
  try {
    const result = await apiRequest("/api/assistant/message", {
      method: "POST",
      body: JSON.stringify({ text: cleanText }),
    });
    bubble(result.reply, "assistant", result.actions || []);
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    bubble(`Não consegui concluir a solicitação: ${message}`);
    console.error(error);
  }
}

async function handle(text) {
  await requestAssistant(text, visibleChatText(text));
}

async function handleAction(label) {
  if (typeof label === "string") {
    await requestAssistant(label, visibleChatText(label));
    return;
  }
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
  try {
    const { items } = await apiRequest("/api/no-show/demo");
    body.replaceChildren(...items.map((item) => {
      const row = document.createElement("tr");
      const riskClass = item.risk_band === "elevada" ? "high" : item.risk_band === "moderada" ? "med" : item.risk_band === "baixa" ? "low" : "pending";
      const suggestion = item.risk_band === "elevada" ? "Priorizar lembrete (demo)" : item.risk_band === "moderada" ? "Lembrete simples (demo)" : item.risk_band === "baixa" ? "Sem prioridade adicional" : "Aguardando classificação";
      const values = [item.appointment_code, `${item.unit} · ${item.specialty}`, `${item.days_before} dia${item.days_before === 1 ? "" : "s"}`];
      values.forEach((value) => {
        const cell = document.createElement("td");
        cell.textContent = value;
        row.append(cell);
      });
      const riskCell = document.createElement("td");
      const badge = document.createElement("span");
      badge.className = `tag ${riskClass}`;
      badge.textContent = item.risk_band[0].toLocaleUpperCase("pt-BR") + item.risk_band.slice(1);
      riskCell.append(badge);
      row.append(riskCell);
      const actionCell = document.createElement("td");
      actionCell.textContent = suggestion;
      row.append(actionCell);
      return row;
    }));
    status.textContent = `${items.length} agendamentos sintéticos carregados do Supabase. Faixas apenas demonstrativas.`;
  } catch (error) {
    status.textContent = "Não foi possível carregar a demonstração de risco. Verifique o backend.";
    console.error(error);
  }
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
    const deltas = document.querySelectorAll("#view-gestao .kpi .delta");
    deltas[0].textContent = summary.period.label;
    deltas[1].textContent = summary.indicators.appointments
      ? `${Math.round(summary.indicators.confirmations / summary.indicators.appointments * 100)}% da janela`
      : "Sem agendamentos na janela";
    deltas[2].textContent = "Registros sintéticos";
    deltas[3].textContent = "Fila de espera sintética";

    const bars = document.getElementById("absence-bars");
    bars.replaceChildren(...summary.absence_by_unit.map((unit) => {
      const row = document.createElement("div");
      row.className = "barrow";
      const name = document.createElement("span");
      name.textContent = unit.unit;
      const track = document.createElement("div");
      track.className = "track";
      track.setAttribute("role", "img");
      track.setAttribute("aria-label", `${unit.unit}: ${unit.rate_percent}% de faltas`);
      const fill = document.createElement("div");
      fill.className = "fill";
      fill.style.width = `${Math.max(0, Math.min(100, unit.rate_percent))}%`;
      track.append(fill);
      const metric = document.createElement("span");
      metric.className = "metric";
      metric.textContent = `${unit.rate_percent}%`;
      row.append(name, track, metric);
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
      [item.specialty, `${item.absence_percent}%`, `${item.cancellation_percent}%`, String(item.completed), String(item.reused_slots)].forEach((value) => {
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
      cell.colSpan = 5;
      cell.textContent = "Nenhum agendamento sintético encontrado nesta janela.";
      row.append(cell);
      specialtyRows.append(row);
    }
    status.textContent = `${summary.warning} Janela: ${summary.period.label}.`;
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
void loadRiskRows();
void loadDashboard();

