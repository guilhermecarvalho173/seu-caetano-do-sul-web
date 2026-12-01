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
  reply: "Início do atendimento. Escreva o que você precisa no campo abaixo.",
  actions: [],
};
let currentAssistantMenu = rootMenu;
let requestInFlight = false;
let pendingCodeAction = null;
let pendingAppointmentType = null;
let bookingContext = null;
let rescheduleAwaitingCode = false;
let standardKindOptions = [];

function setBookingProfileFields(isRescheduling) {
  const form = document.getElementById("booking-form");
  if (!form) return;
  const occupation = form.elements.vinculo_trabalho;
  const occupationLabel = document.getElementById("booking-occupation-label");
  const workHours = form.elements.works_business_hours;
  const workHoursLabel = document.getElementById("booking-work-hours-label");
  occupationLabel.hidden = isRescheduling;
  occupation.disabled = isRescheduling;
  occupation.required = !isRescheduling;
  const asksWorkHours = !isRescheduling && ["CLT", "Autônomo/Informal"].includes(occupation.value);
  workHoursLabel.hidden = !asksWorkHours;
  workHours.disabled = !asksWorkHours;
  workHours.required = asksWorkHours;
  if (!asksWorkHours) workHours.value = "";
}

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
    .replace(/\s*\[{1,2}(?:ctx|slot|type|cancel(?:-code)?|confirm|reschedule(?:-code)?)\|[^\]]*\]{1,2}/gi, "")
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
    if (tab.id === "tab-risco") void loadRiskPanel();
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
    if (tabs[next].id === "tab-risco") void loadRiskPanel();
    if (tabs[next].id === "tab-gestao") void loadDashboard();
  });
});

function bubble(text, who = "assistant", actions = []) {
  const message = document.createElement("div");
  message.className = `bubble ${who}`;
  const cleanText = visibleChatText(text);
  cleanText.split(/(\*\*[^*]+\*\*)/g).filter(Boolean).forEach((part) => {
    if (part.startsWith("**") && part.endsWith("**")) {
      const strong = document.createElement("strong");
      strong.textContent = part.slice(2, -2);
      message.append(strong);
    } else {
      message.append(document.createTextNode(part));
    }
  });
  const menuActions = actions.filter((item) => normalizeAction(item)?.label !== "Voltar ao menu anterior");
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
    const completedMutation = /^\[\[(?:slot|cancel(?:-code)?|confirm)\|/i.test(cleanText);
    if (completedMutation) {
      menuHistory.splice(0, menuHistory.length, rootMenu);
    }
    currentAssistantMenu = { reply: result.reply, actions: result.actions || [] };
    bubble(result.reply, "assistant", result.actions || []);
    if ((result.intent === "cancel" || result.intent === "reschedule") && /código do agendamento/i.test(result.reply)) {
      pendingCodeAction = result.intent;
      const request = displayText.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLocaleLowerCase("pt-BR");
      pendingAppointmentType = request.includes("exame") ? "exame" : request.includes("consulta") ? "consulta" : null;
    }
    if (/^\[\[(?:cancel-code|reschedule-code)\|/i.test(cleanText) && !/Não encontrei um agendamento/i.test(result.reply)) {
      pendingCodeAction = null;
      pendingAppointmentType = null;
    }
    if (result.intent === "booking") {
      rescheduleAwaitingCode = false;
      bookingContext = result.context?.reschedule || result.context?.booking || null;
      const booking = document.getElementById("booking-flow");
      const bookingForm = document.getElementById("booking-form");
      const codePrompt = document.getElementById("booking-code-prompt");
      booking.classList.remove("reschedule-pending");
      codePrompt.hidden = true;
      bookingForm.hidden = false;
      const requestText = displayText.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLocaleLowerCase("pt-BR");
      const bookingKind = document.querySelector('#booking-form select[name="kind"]');
      const kindLabel = document.getElementById("booking-kind-label");
      const rescheduleSummary = document.getElementById("booking-current-summary");
      const isRescheduling = Boolean(bookingContext?.previous_appointment_id);
      setBookingProfileFields(isRescheduling);
      document.getElementById("booking-title").textContent = isRescheduling ? "Remarcar atendimento" : "Marcar atendimento";
      document.getElementById("booking-instructions").textContent = isRescheduling
        ? "Escolha a nova unidade, o melhor período e um horário disponível."
        : "Escolha o atendimento, a unidade e o período.";
      document.getElementById("booking-confirm").textContent = isRescheduling ? "Confirmar reagendamento" : "Confirmar agendamento";
      if (isRescheduling) {
        document.getElementById("booking-specialty-label").hidden = true;
        document.getElementById("booking-exam-label").hidden = true;
        document.querySelector('#booking-form select[name="return_specialty"]').disabled = true;
        document.querySelector('#booking-form select[name="exam_service"]').disabled = true;
        bookingKind.value = `${bookingContext.service_id}|${bookingContext.appointment_type}`;
        bookingKind.replaceChildren(new Option(
          bookingContext.specialty || bookingKind.selectedOptions[0]?.text || "Atendimento selecionado",
          bookingKind.value,
        ));
        kindLabel.hidden = isRescheduling;
        kindLabel.firstChild.textContent = "O que você precisa?";
        rescheduleSummary.hidden = !isRescheduling;
        rescheduleSummary.textContent = isRescheduling
          ? `Agendamento atual: ${bookingContext.specialty} (${bookingContext.appointment_type === "exame" ? "exame" : bookingContext.appointment_type === "retorno" ? "retorno" : "consulta"}) · ${bookingContext.unit} · ${bookingContext.appointment_at} · código ${bookingContext.code}.`
          : "";
        if (isRescheduling) document.querySelector('#booking-form input[name="family"]').checked = Boolean(bookingContext.family_reminders);
      } else {
        bookingKind.replaceChildren(...standardKindOptions.map((option) => option.cloneNode(true)));
        document.getElementById("booking-specialty-label").hidden = true;
        document.getElementById("booking-exam-label").hidden = true;
        if (bookingContext?.appointment_type === "exame") {
          bookingKind.value = "__exam__";
          document.querySelector('#booking-form select[name="exam_service"]').value = `${bookingContext.service_id}|exame`;
        } else if (bookingContext?.appointment_type === "retorno") {
          bookingKind.value = "__return__";
          document.querySelector('#booking-form select[name="return_specialty"]').value = `${bookingContext.service_id}|retorno`;
        } else if (requestText.includes("exame")) {
          bookingKind.value = "__exam__";
          if (["laboratorio", "ultrassonografia", "radiologia", "mamografia", "eletrocardiograma"].includes(bookingContext?.service_id)) {
            document.querySelector('#booking-form select[name="exam_service"]').value = `${bookingContext.service_id}|exame`;
          }
        } else if (requestText.includes("retorno")) {
          bookingKind.value = "__return__";
        } else {
          bookingKind.value = "clinica-geral|primeira_consulta";
        }
        kindLabel.firstChild.textContent = "O que você precisa?";
        kindLabel.hidden = false;
        rescheduleSummary.hidden = true;
      }
      bookingKind.dispatchEvent(new Event("change"));
      booking.hidden = false;
      booking.scrollIntoView({ behavior: "smooth", block: "center" });
    }
    if (result.intent === "reschedule" && /código do agendamento/i.test(result.reply)) {
      rescheduleAwaitingCode = true;
      bookingContext = null;
      const booking = document.getElementById("booking-flow");
      booking.classList.add("reschedule-pending");
      booking.hidden = true;
      document.getElementById("booking-code-prompt").hidden = true;
      document.getElementById("booking-form").hidden = false;
      document.getElementById("booking-current-summary").hidden = true;
    }
    if (completedMutation) {
      await Promise.all([loadRiskPanel(), loadDashboard()]);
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
  if (pendingCodeAction) {
    const code = text.trim().toUpperCase();
    if (!/^F\d{4,}$/.test(code)) {
      beginChatSession();
      bubble(text, "user");
      bubble("Digite o código fictício do agendamento no formato F0002.");
      return;
    }
    const marker = pendingCodeAction === "cancel" ? "cancel-code" : "reschedule-code";
    const type = pendingAppointmentType ? `|${pendingAppointmentType}` : "";
    beginChatSession();
    await requestAssistant(`[[${marker}|${code}${type}]]`, code);
    return;
  }
  if (currentAssistantMenu) menuHistory.push(currentAssistantMenu);
  beginChatSession();
  await requestAssistant(text, visibleChatText(text));
}

async function handleAction(label) {
  if (requestInFlight) return;
  const action = normalizeAction(label);
  if (action?.value === "[[back]]" || action?.label === "Voltar ao menu anterior") {
    if (rescheduleAwaitingCode) {
      document.getElementById("booking-flow").hidden = true;
      document.getElementById("booking-flow").classList.remove("reschedule-pending");
      document.getElementById("booking-code-prompt").hidden = true;
      document.getElementById("booking-form").hidden = false;
      document.getElementById("booking-title").textContent = "Marcar atendimento";
      document.getElementById("booking-instructions").textContent = "Escolha o atendimento, a unidade e o período.";
      document.getElementById("booking-current-summary").hidden = true;
      document.getElementById("booking-kind-label").hidden = false;
      rescheduleAwaitingCode = false;
      pendingCodeAction = null;
      pendingAppointmentType = null;
    }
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

let riskDetailsLoaded = false;

async function loadRiskPanel() {
  if (riskDetailsLoaded) return;
  const info = document.getElementById("risk-model-details");
  const features = document.getElementById("risk-features");
  try {
    const model = await apiRequest("/api/no-show/model");
    info.textContent = `Modelo ${model.model.replaceAll("_", " ")} · AUC-ROC ${Number(model.auc_roc).toLocaleString("pt-BR", { maximumFractionDigits: 2 })}. Treinado com ${model.train_size.toLocaleString("pt-BR")} e avaliado em ${model.test_size.toLocaleString("pt-BR")} agendamentos sintéticos. ${model.warning}`;
    const rows = Object.entries(model.features).sort((a, b) => b[1] - a[1]);
    const max = Math.max(0.001, ...rows.map(([, value]) => value));
    features.replaceChildren(...rows.map(([name, value]) => {
      const row = document.createElement("div");
      row.className = "feature-row";
      const label = document.createElement("span");
      label.textContent = name.replaceAll("_", " ");
      const track = document.createElement("div");
      track.className = "sim-track";
      const bar = document.createElement("div");
      bar.className = "sim-fill without";
      bar.style.width = `${Math.max(0, Math.min(100, value / max * 100))}%`;
      track.append(bar);
      const score = document.createElement("strong");
      score.textContent = Number(value).toLocaleString("pt-BR", { maximumFractionDigits: 3 });
      row.append(label, track, score);
      return row;
    }));
    riskDetailsLoaded = true;
  } catch (error) {
    info.textContent = "Não foi possível carregar as métricas do modelo. Confira as dependências de Machine Learning no backend.";
    console.error(error);
  }
}

function setupRiskPage() {
  const tab = document.getElementById("tab-risco");
  tab.textContent = "Risco de faltas";
  const panel = document.getElementById("view-risco");
  panel.innerHTML = `
    <div class="grid cols">
      <article class="card">
        <h3>Cálculo de risco de falta em um agendamento</h3>
        <p class="sub">Uso demonstrativo. O risco serve para oferecer mais apoio a quem tem maior chance de faltar; nunca retira vaga nem prioridade.</p>
        <form id="risk-form" class="pipeline-form">
          <label>Vínculo de trabalho<select name="vinculo_trabalho"><option>CLT</option><option>Autônomo/Informal</option><option>Desempregado</option><option>Aposentado</option><option>Estudante</option></select></label>
          <label>Tipo de atendimento<select name="tipo_atendimento"><option value="primeira_consulta">Primeira consulta</option><option value="retorno">Retorno</option><option value="exame">Exame</option></select></label>
          <label>Especialidade / exame<select name="especialidade"><option>Clínico geral</option><option>Cardiologia</option><option>Dermatologia</option><option>Ortopedia</option><option>Ginecologia</option><option>Oftalmologia</option><option>Endocrinologia</option><option>Ultrassonografia</option><option>Raio-X</option><option>Exames Laboratoriais</option><option>Eletrocardiograma</option><option>Mamografia</option></select></label>
          <label>Turno<select name="turno"><option>Manhã</option><option>Tarde</option></select></label>
          <label>Dia da semana<select name="dia_semana"><option>Seg</option><option>Ter</option><option>Qua</option><option>Qui</option><option>Sex</option></select></label>
          <label>Antecedência do agendamento (dias)<input name="antecedencia_dias" type="number" min="1" max="120" value="30" required></label>
          <label>Agendamentos anteriores<input name="agendamentos_anteriores" type="number" min="0" max="50" value="3" required></label>
          <label>Faltas anteriores<input name="faltas_anteriores" type="number" min="0" max="50" value="1" required></label>
          <button class="btn primary" type="submit">Calcular risco</button>
        </form>
        <div id="risk-result" class="risk-result" role="status" aria-live="polite" hidden></div>
      </article>
      <aside class="card">
        <h3>Como o modelo funciona</h3>
        <p id="risk-model-details" class="sub">Carregando as métricas do modelo...</p>
        <p class="smallprint">O modelo não usa idade. Faixas: baixo &lt; 20%, médio 20–35%, alto ≥ 35%.</p>
        <div id="risk-features" class="feature-list"></div>
        <div class="notice"><strong>Importante:</strong> modelo avaliado somente com dados fabricados. Não usar para decisões reais de atendimento.</div>
      </aside>
    </div>`;
  const form = document.getElementById("risk-form");
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(form));
    for (const key of ["antecedencia_dias", "agendamentos_anteriores", "faltas_anteriores"]) data[key] = Number(data[key]);
    const resultBox = document.getElementById("risk-result");
    resultBox.hidden = false;
    resultBox.textContent = "Calculando...";
    try {
      const result = await apiRequest("/api/no-show/predict", { method: "POST", body: JSON.stringify(data) });
      const bandNames = { baixa: "Baixo", moderada: "Médio", elevada: "Alto" };
      const days = result.reminders_days_before.map((day) => `${day} dia${day === 1 ? "" : "s"} antes`).join(", ");
      const planText = result.reminders_days_before.length
        ? `Plano demonstrativo: ${result.reminders_days_before.length} lembrete(s) pelo WhatsApp — ${days}.`
        : "Plano demonstrativo: sem lembretes, pois não há antecedência suficiente antes do atendimento.";
      resultBox.innerHTML = `<div class="risk-metrics"><div><span>Chance de falta</span><strong>${(result.probability * 100).toLocaleString("pt-BR", { maximumFractionDigits: 0 })}%</strong></div><div><span>Faixa de risco</span><strong>${bandNames[result.band]}</strong></div></div><p>${planText}</p><p class="smallprint">A quantidade e os dias variam conforme o risco calculado e a antecedência. Nenhuma mensagem foi enviada.</p>`;
    } catch (error) {
      resultBox.textContent = error.message || "Não foi possível calcular o risco.";
    }
  });
}

function setupPipelineAttendance() {
  const article = document.querySelector("#view-cidadao .grid.cols > article");
  article.querySelector("h3").textContent = "Atendimento";
  article.querySelector(".sub").textContent = "Descreva com suas palavras o que você precisa.";
  const initialBubble = chat.querySelector(".bubble.assistant");
  initialBubble.textContent = "Olá! Sou o atendimento automático da Saúde de São Caetano do Sul. Como posso ajudar?";
  input.placeholder = "Escreva aqui o que você precisa";
  article.querySelector(".chat-actions").replaceChildren();
  const sidebar = document.querySelector("#view-cidadao .grid.cols > aside");
  sidebar.innerHTML = `<h3>Acessibilidade</h3><ul><li>Funciona só com o teclado: <strong>Tab</strong> para navegar, <strong>Enter</strong> para enviar.</li><li>Compatível com leitores de tela (NVDA, VoiceOver, TalkBack).</li><li>Letras maiores, alto contraste e conteúdo que se reorganiza com zoom de 200% (reflow).</li><li><strong>VLibras</strong> para tradução em Libras e <strong>Ouvir resposta</strong> para escutar o texto.</li><li>Linguagem simples. A qualquer momento você pode pedir para falar com uma pessoa.</li><li>Diretrizes de referência: WCAG 2.2 nível AA e eMAG 3.1.</li></ul>`;
  const codeList = document.getElementById("demo-code-list");
  document.getElementById("load-demo-codes").addEventListener("click", async () => {
    const loadButton = document.getElementById("load-demo-codes");
    loadButton.disabled = true;
    codeList.textContent = "Carregando agendamentos...";
    try {
      const result = await apiRequest("/api/demo/appointments");
      codeList.replaceChildren();
      if (!result.items.length) {
        codeList.textContent = "Não há agendamentos fictícios ativos para este paciente de demonstração.";
        return;
      }
      const list = document.createElement("ul");
      list.className = "demo-code-items";
      for (const item of result.items) {
        const row = document.createElement("li");
        const code = document.createElement("strong");
        code.className = "demo-code";
        code.textContent = item.code;
        const date = new Date(item.appointment_at);
        const when = Number.isNaN(date.getTime()) ? item.appointment_at : new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeStyle: "short" }).format(date);
        const detail = document.createElement("span");
        detail.textContent = `${when} · ${item.specialty} · ${item.unit} · ${item.status}`;
        row.append(code, detail);
        list.append(row);
      }
      codeList.append(list);
    } catch (error) {
      codeList.textContent = error.message || "Não foi possível carregar os códigos fictícios.";
    } finally {
      loadButton.disabled = false;
    }
  });
  const toolbar = document.createElement("div");
  toolbar.className = "accessibility-tools";
  toolbar.innerHTML = `<label><input id="large-text" type="checkbox"> Letras maiores</label><label><input id="high-contrast" type="checkbox"> Alto contraste</label><button id="speak-last" class="btn secondary" type="button">🔊 Ouvir resposta</button>`;
  article.querySelector("h3").after(toolbar);
  const intro = article.querySelector(".sub");
  const emergency = document.createElement("p");
  emergency.className = "notice emergency-notice";
  emergency.textContent = "Em caso de emergência, ligue 192 (SAMU) ou vá à UPA mais próxima.";
  intro.after(emergency);
  const booking = document.createElement("section");
  booking.id = "booking-flow";
  booking.className = "booking-flow card";
  booking.hidden = true;
  booking.innerHTML = `
    <h3 id="booking-title">Marcar atendimento</h3>
    <p id="booking-instructions" class="sub">Escolha o atendimento, a unidade e o período.</p>
    <p id="booking-current-summary" class="notice" hidden></p>
    <p id="booking-code-prompt" class="notice" hidden>Digite o código do agendamento na conversa acima. Depois vou carregar as unidades e horários para esse atendimento.</p>
    <form id="booking-form" class="pipeline-form">
      <label id="booking-kind-label">O que você precisa?<select name="kind" required>
        <option value="" selected disabled>Selecione uma opção</option>
        <option value="clinica-geral|primeira_consulta">Clínico geral (primeira consulta)</option>
        <option value="__exam__">Exame (com pedido médico)</option>
        <option value="__return__">Retorno</option>
      </select></label>
      <label id="booking-specialty-label" hidden>Especialidade<select name="return_specialty" disabled>
        <option value="" selected disabled>Selecione uma especialidade</option>
        <option value="clinica-geral|retorno">Clínico geral</option>
        <option value="pediatria|retorno">Pediatria</option>
        <option value="ginecologia|retorno">Ginecologia</option>
        <option value="cardiologia|retorno">Cardiologia</option>
        <option value="ortopedia|retorno">Ortopedia</option>
        <option value="oftalmologia|retorno">Oftalmologia</option>
        <option value="dermatologia|retorno">Dermatologia</option>
        <option value="odontologia|retorno">Odontologia</option>
        <option value="fisioterapia|retorno">Fisioterapia</option>
      </select></label>
      <label id="booking-exam-label" hidden>Exame solicitado no pedido médico<select name="exam_service" disabled>
        <option value="" selected disabled>Selecione o exame</option>
        <option value="laboratorio|exame">Exames de laboratório</option>
        <option value="ultrassonografia|exame">Ultrassonografia</option>
        <option value="radiologia|exame">Radiologia</option>
        <option value="mamografia|exame">Mamografia</option>
        <option value="eletrocardiograma|exame">Eletrocardiograma</option>
      </select></label>
      <label id="booking-occupation-label">Qual a sua ocupação?<select name="vinculo_trabalho" required>
        <option value="" selected disabled>Selecione uma opção</option>
        <option value="CLT">CLT</option>
        <option value="Autônomo/Informal">Autônomo/Informal</option>
        <option value="Desempregado">Desempregado</option>
        <option value="Aposentado">Aposentado</option>
        <option value="Estudante">Estudante</option>
        <option value="Prefiro não informar">Prefiro não informar</option>
      </select></label>
      <label id="booking-work-hours-label" hidden>Você trabalha em horário comercial?<select name="works_business_hours" disabled>
        <option value="" selected disabled>Selecione uma opção</option>
        <option value="Sim">Sim</option>
        <option value="Não">Não</option>
        <option value="Prefiro não informar">Prefiro não informar</option>
      </select></label>
      <label>Unidade mais perto de você<select name="unit" required><option value="">Escolha o que você precisa primeiro</option></select></label>
      <fieldset><legend>Melhor período</legend>
        <label><input type="radio" name="period" value="Manhã"> Manhã</label>
        <label><input type="radio" name="period" value="Tarde"> Tarde</label>
        <label><input type="radio" name="period" value="Depois das 17h ou sábado" checked> Depois das 17h ou sábado</label>
      </fieldset>
      <label class="checkbox-label"><input type="checkbox" name="family"> Enviar os lembretes também para um familiar ou cuidador</label>
      <p class="smallprint">Esta demonstração apenas registra a opção. Não envia WhatsApp nem SMS.</p>
      <div class="row"><button id="booking-search" class="btn secondary" type="button">Ver horários</button></div>
      <div id="booking-slots" class="booking-slots" role="radiogroup" aria-label="Horários disponíveis"></div>
      <button id="booking-confirm" class="btn primary" type="submit" disabled>Confirmar agendamento</button>
      <p id="booking-status" class="smallprint" role="status"></p>
    </form>`;
  article.querySelector(".chat-actions").after(booking);

  const root = document.createElement("div");
  root.id = "vlibras-root";
  root.setAttribute("vw", "");
  root.className = "enabled";
  root.innerHTML = `<div vw-access-button class="active"></div><div vw-plugin-wrapper><div class="vw-plugin-top-wrapper"></div></div>`;
  document.body.append(root);
  const script = document.createElement("script");
  script.src = "https://vlibras.gov.br/app/vlibras-plugin.js";
  script.onload = () => { if (window.VLibras?.Widget) new window.VLibras.Widget("https://vlibras.gov.br/app"); };
  document.body.append(script);

  document.getElementById("large-text").addEventListener("change", (event) => document.body.classList.toggle("large-chat-text", event.target.checked));
  document.getElementById("high-contrast").addEventListener("change", (event) => document.body.classList.toggle("high-contrast", event.target.checked));
  document.getElementById("speak-last").addEventListener("click", () => {
    const last = [...chat.querySelectorAll(".bubble.assistant")].filter((item) => !item.closest(".chat-session")?.hidden).at(-1);
    if (!last || !window.speechSynthesis) return;
    window.speechSynthesis.cancel();
    const speech = new SpeechSynthesisUtterance(last.textContent);
    speech.lang = "pt-BR";
    window.speechSynthesis.speak(speech);
  });

  const form = document.getElementById("booking-form");
  const kind = form.elements.kind;
  const returnSpecialty = form.elements.return_specialty;
  const examService = form.elements.exam_service;
  const occupation = form.elements.vinculo_trabalho;
  const units = form.elements.unit;
  const searchButton = document.getElementById("booking-search");
  const period = () => form.elements.period.value;
  const serviceAndType = () => {
    const selected = kind.value === "__return__"
      ? returnSpecialty.value
      : kind.value === "__exam__"
        ? examService.value
        : kind.value;
    if (!selected || selected.startsWith("__")) return { service_id: "", appointment_type: "" };
    const [service_id, appointment_type] = selected.split("|");
    return { service_id, appointment_type };
  };
  standardKindOptions = [...kind.options].map((option) => new Option(option.text, option.value));
  let unitsRequestId = 0;
  const resetSlots = (message = "") => {
    document.getElementById("booking-slots").replaceChildren();
    document.getElementById("booking-confirm").disabled = true;
    document.getElementById("booking-status").textContent = message;
  };
  const loadUnits = async () => {
    const requestId = ++unitsRequestId;
    const selection = serviceAndType();
    if (!selection.service_id || !selection.appointment_type) {
      resetSlots();
      units.replaceChildren(new Option("Escolha o que você precisa e os detalhes do atendimento primeiro", ""));
      units.disabled = true;
      searchButton.disabled = true;
      return;
    }
    resetSlots("Carregando unidades disponíveis...");
    searchButton.disabled = true;
    units.disabled = true;
    units.replaceChildren(new Option("Carregando unidades...", ""));
    try {
      const params = new URLSearchParams(selection);
      const data = await apiRequest(`/api/booking/units?${params}`);
      if (requestId !== unitsRequestId) return;
      units.replaceChildren(new Option(data.items.length ? "Selecione uma unidade" : "Nenhuma unidade tem horários disponíveis para essa opção", ""), ...data.items.map((name) => new Option(name, name)));
      units.disabled = data.items.length === 0;
      searchButton.disabled = true;
      if (bookingContext?.unit && data.items.includes(bookingContext.unit)) {
        units.value = bookingContext.unit;
        searchButton.disabled = false;
        document.getElementById("booking-status").textContent = `Unidade ${bookingContext.unit} selecionada. Escolha Ver horários.`;
      } else {
        document.getElementById("booking-status").textContent = data.items.length
          ? "Escolha uma unidade para consultar os horários."
          : "Não há horários cadastrados para esse atendimento. Confira a grade fictícia no Supabase.";
      }
    } catch (error) {
      if (requestId !== unitsRequestId) return;
      units.replaceChildren(new Option("Erro ao carregar unidades", ""));
      units.disabled = true;
      searchButton.disabled = true;
      document.getElementById("booking-status").textContent = error.message;
    }
  };
  kind.addEventListener("change", () => {
    const isReturn = kind.value === "__return__";
    const isExam = kind.value === "__exam__";
    document.getElementById("booking-specialty-label").hidden = !isReturn;
    document.getElementById("booking-exam-label").hidden = !isExam;
    returnSpecialty.disabled = !isReturn;
    examService.disabled = !isExam;
    loadUnits();
  });
  returnSpecialty.addEventListener("change", loadUnits);
  examService.addEventListener("change", loadUnits);
  occupation.addEventListener("change", () => setBookingProfileFields(false));
  units.addEventListener("change", () => {
    resetSlots(units.value ? "Unidade selecionada. Agora escolha Ver horários." : "Escolha uma unidade para consultar os horários.");
    searchButton.disabled = !units.value;
  });
  form.querySelectorAll('input[name="period"]').forEach((radio) => radio.addEventListener("change", () => resetSlots()));
  void loadUnits();
  document.getElementById("booking-search").addEventListener("click", async () => {
    if (!units.value) {
      resetSlots("Escolha uma unidade disponível antes de buscar horários.");
      return;
    }
    resetSlots("Buscando horários disponíveis...");
    searchButton.disabled = true;
    const selection = serviceAndType();
    const params = new URLSearchParams({ ...selection, unit: units.value, period: period() });
    try {
      const data = await apiRequest(`/api/booking/slots?${params}`);
      const list = document.getElementById("booking-slots");
      if (!data.items.length) { resetSlots("Não há horários neste período. Escolha outro período ou unidade."); searchButton.disabled = false; return; }
      list.replaceChildren(...data.items.map((slot) => {
        const label = document.createElement("label");
        label.className = "slot-option";
        const radio = document.createElement("input");
        radio.type = "radio"; radio.name = "slot"; radio.value = String(slot.id); radio.required = true;
        radio.addEventListener("change", () => { document.getElementById("booking-confirm").disabled = false; });
        const text = document.createElement("span"); text.textContent = slot.label;
        label.append(radio, text);
        return label;
      }));
      document.getElementById("booking-status").textContent = `${data.items.length} horários disponíveis.`;
      searchButton.disabled = false;
    } catch (error) {
      resetSlots(error.message || "Não foi possível consultar os horários.");
      searchButton.disabled = false;
    }
  });
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const selected = form.querySelector('input[name="slot"]:checked');
    if (!selected) return;
    const selection = serviceAndType();
    document.getElementById("booking-confirm").disabled = true;
    document.getElementById("booking-status").textContent = "Salvando na base fictícia...";
    try {
      const rescheduling = Boolean(bookingContext?.previous_appointment_id);
      const booked = await apiRequest("/api/booking", { method: "POST", body: JSON.stringify({
        ...selection, unit: units.value, slot_id: Number(selected.value), period: period(),
        vinculo_trabalho: rescheduling ? null : occupation.value,
        works_business_hours: rescheduling ? null : (form.elements.works_business_hours.value || null),
        family_reminders: form.elements.family.checked,
        previous_appointment_id: bookingContext?.previous_appointment_id || null,
      }) });
      const kindText = { primeira_consulta: "Primeira consulta", retorno: "Retorno", exame: "Exame" }[booked.appointment_type];
      const riskNames = { baixa: "baixo", moderada: "médio", elevada: "alto" };
      const riskText = booked.risk
        ? ` Risco demonstrativo: ${riskNames[booked.risk.band]} (${(booked.risk.probability * 100).toLocaleString("pt-BR", { maximumFractionDigits: 0 })}%). Plano previsto: ${booked.risk.reminders_days_before.map((day) => `D-${day}`).join(", ")}.`
        : " O plano de risco não foi calculado nesta tentativa.";
      bubble(`${rescheduling ? "Remarcado" : "Agendado"}! ${booked.display_name}: ${kindText} em ${booked.appointment_at}, na ${booked.unit}. Código: ${booked.appointment_code}.${riskText}${booked.family_reminders ? " A opção de incluir familiar foi registrada." : ""} Nenhuma mensagem foi enviada.`, "assistant");
      booking.hidden = true;
      bookingContext = null;
      pendingCodeAction = null;
      pendingAppointmentType = null;
      form.reset();
      setBookingProfileFields(false);
      kind.replaceChildren(...standardKindOptions.map((option) => option.cloneNode(true)));
      document.getElementById("booking-title").textContent = "Marcar atendimento";
      document.getElementById("booking-instructions").textContent = "Escolha o atendimento, a unidade e o período.";
      document.getElementById("booking-kind-label").firstChild.textContent = "O que você precisa?";
      document.getElementById("booking-kind-label").hidden = false;
      document.getElementById("booking-confirm").textContent = "Confirmar agendamento";
      document.getElementById("booking-current-summary").hidden = true;
      resetSlots();
      kind.dispatchEvent(new Event("change"));
      await Promise.all([loadDashboard(), loadRiskPanel()]);
    } catch (error) {
      document.getElementById("booking-status").textContent = error.message || "Não foi possível salvar o agendamento.";
      document.getElementById("booking-confirm").disabled = false;
    }
  });
}

function renderComparisonChart(container, entries, labelKey) {
  const values = entries.flatMap((entry) => [entry.absence_without_system_percent, entry.absence_with_system_percent]);
  const max = Math.max(1, ...values);
  container.replaceChildren(...entries.map((entry) => {
    const row = document.createElement("div");
    row.className = "sim-row";
    const label = document.createElement("span");
    label.className = "sim-label";
    label.textContent = entry[labelKey];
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
  const unitFilter = document.getElementById("pipeline-unit-filter");
  const typeFilter = document.getElementById("pipeline-type-filter");
  const visibleUnits = data.by_unit.filter((item) => item.unit.startsWith("UBS "));
  if (!unitFilter.options.length || unitFilter.options.length === 1) {
    [...new Set(visibleUnits.map((item) => item.unit))].sort((a, b) => a.localeCompare(b, "pt-BR")).forEach((unit) => {
      const option = document.createElement("option");
      option.value = unit;
      option.textContent = unit;
      unitFilter.append(option);
    });
  }
  document.getElementById("sim-with-system").textContent = `${data.overall.absence_with_system_percent}%`;
  document.getElementById("sim-reduction").textContent = `${data.overall.relative_reduction_percent}%`;
  document.getElementById("sim-reused").textContent = data.overall.reused_slots.toLocaleString("pt-BR");
  document.getElementById("sim-reminders").textContent = data.overall.reminders.toLocaleString("pt-BR");
  document.getElementById("sim-confirmations").textContent = data.overall.confirmations.toLocaleString("pt-BR");
  const selectedUnit = unitFilter.value;
  const selectedType = typeFilter.value;
  const unitRows = selectedUnit ? visibleUnits.filter((item) => item.unit === selectedUnit) : visibleUnits;
  const examSpecialties = new Set(["Eletrocardiograma", "Exames Laboratoriais", "Mamografia", "Raio-X", "Ultrassonografia"]);
  const specialtyRows = selectedType
    ? data.by_specialty.filter((item) => (examSpecialties.has(item.specialty) ? "exame" : "consulta") === selectedType)
    : data.by_specialty;
  renderComparisonChart(document.getElementById("pipeline-units-chart"), unitRows, "unit");
  renderComparisonChart(document.getElementById("pipeline-specialties-chart"), specialtyRows, "specialty");
  document.getElementById("pipeline-status").textContent = `${data.source}. Período: ${data.simulation_period.join(" a ")}. ${data.overall.appointments.toLocaleString("pt-BR")} agendamentos simulados. ${data.warning}`;
}

document.getElementById("pipeline-unit-filter").addEventListener("change", () => {
  if (window.pipelineDashboardData) renderPipelineDashboard(window.pipelineDashboardData);
});
document.getElementById("pipeline-type-filter").addEventListener("change", () => {
  if (window.pipelineDashboardData) renderPipelineDashboard(window.pipelineDashboardData);
});

async function loadDashboard() {
  const status = document.getElementById("pipeline-status");
  status.textContent = "Carregando cenário e gráficos...";
  try {
    const pipeline = await apiRequest("/api/dashboard/pipeline");
    window.pipelineDashboardData = pipeline;
    renderPipelineDashboard(pipeline);
    try {
      const operational = await apiRequest("/api/dashboard/summary");
      const indicators = operational.indicators;
      document.getElementById("sim-waiting").textContent = indicators.waiting_in_queue.toLocaleString("pt-BR");
      document.getElementById("sim-reschedules").textContent = indicators.reschedules.toLocaleString("pt-BR");
      document.getElementById("sim-cancellations").textContent = indicators.cancellations.toLocaleString("pt-BR");
    } catch (error) {
      ["sim-waiting", "sim-reschedules", "sim-cancellations"].forEach((id) => {
        document.getElementById(id).textContent = "—";
      });
      console.error("Não foi possível carregar os indicadores operacionais do Supabase", error);
    }
  } catch (error) {
    status.textContent = "Não foi possível carregar o cenário. Verifique se o backend está ativo.";
    console.error(error);
  }
  await loadSimulatedReminderMetrics();
}

async function loadSimulatedReminderMetrics(silent = false) {
  const status = document.getElementById("sim-reminders-live-status");
  if (!silent) status.textContent = "Atualizando os eventos simulados...";
  try {
    const data = await apiRequest("/api/dashboard/simulated-reminders");
    document.getElementById("sim-reminder-risk-low").textContent = (data.by_risk?.baixo || 0).toLocaleString("pt-BR");
    document.getElementById("sim-reminder-risk-moderate").textContent = (data.by_risk?.medio || 0).toLocaleString("pt-BR");
    document.getElementById("sim-reminder-risk-high").textContent = (data.by_risk?.alto || 0).toLocaleString("pt-BR");
    document.getElementById("sim-reminder-total").textContent = data.counts.total.toLocaleString("pt-BR");
    const feed = document.getElementById("sim-reminder-messages");
    feed.replaceChildren();
    for (const item of (data.messages || []).slice(0, 30)) {
      const card = document.createElement("article");
      card.className = "sim-message-card";
      const recipient = document.createElement("div");
      recipient.className = "sim-message-recipient";
      recipient.textContent = `Para: ${item.recipient}`;
      const message = document.createElement("p");
      message.className = "sim-message-body";
      message.textContent = item.message;
      const meta = document.createElement("div");
      meta.className = "sim-message-meta";
      const timestamp = item.created_at
        ? new Date(item.created_at).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" })
        : "Horário indisponível";
      const riskLabel = { baixo: "Risco baixo", medio: "Risco moderado", médio: "Risco moderado", alto: "Risco alto", elevada: "Risco alto", moderada: "Risco moderado", baixa: "Risco baixo" }[String(item.risk || "").toLowerCase()] || "Risco não classificado";
      meta.textContent = `${riskLabel} · ${timestamp}`;
      card.append(recipient, message, meta);
      feed.append(card);
    }
    if (!feed.childElementCount) {
      const empty = document.createElement("p");
      empty.className = "smallprint";
      empty.textContent = "Nenhuma mensagem simulada com texto registrado. Execute o fluxo atualizado do n8n para gerar as próximas.";
      feed.append(empty);
    }
    feed.setAttribute("aria-busy", "false");
    const lastEvent = data.latest_event_at
      ? new Date(data.latest_event_at).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" })
      : "nenhum evento registrado ainda";
    status.textContent = `Último evento: ${lastEvent}. Atualização automática a cada 5 segundos. Nenhuma mensagem real foi enviada.`;
  } catch (error) {
    status.textContent = "Não foi possível carregar os lembretes simulados. Confira o backend e a tabela logs_eventos.";
    console.error("Não foi possível carregar os lembretes simulados", error);
  }
}

document.getElementById("refresh-sim-reminders").addEventListener("click", () => {
  void loadSimulatedReminderMetrics();
});

window.setInterval(() => {
  if (document.getElementById("view-gestao").classList.contains("active")) {
    void loadSimulatedReminderMetrics(true);
  }
}, 5000);

setupPipelineAttendance();
setupRiskPage();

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
  recognition.continuous = false;
  recognition.interimResults = false;
  let submitted = false;
  recognition.onstart = () => { status.textContent = "Ouvindo. Fale sua solicitação."; };
  recognition.onresult = (event) => {
    if (submitted || !event.results[0].isFinal) return;
    const transcript = event.results[0][0].transcript.trim();
    if (!transcript) return;
    submitted = true;
    input.value = transcript;
    status.textContent = "Enviando sua solicitação...";
    document.getElementById("send").click();
  };
  recognition.onerror = () => { status.textContent = "Não foi possível reconhecer a fala. Você pode digitar sua solicitação."; };
  recognition.onend = () => {
    if (status.textContent === "Ouvindo. Fale sua solicitação.") status.textContent = "Você pode tentar novamente ou usar o campo de texto.";
  };
  recognition.start();
});

void loadDashboard();

