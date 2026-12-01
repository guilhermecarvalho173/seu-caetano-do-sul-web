import asyncio
import json
import logging
import os
import re
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from app.supabase_client import get_supabase_client, supabase
from app.no_show_model import get_model_metrics, predict_probabilities, risk_band
from app.text_intent import classify_request

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Seu Caetano do Sul API",
    description="API demonstrativa; mutações são limitadas aos registros sintéticos TESTE-SCS.",
    version="0.1.0",
)

DEFAULT_CORS_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173"
CORS_ORIGINS = [
    origin.strip().rstrip("/")
    for origin in os.getenv("CORS_ORIGINS", DEFAULT_CORS_ORIGINS).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

SERVICES = [
    {"id": "clinica-geral", "name": "Clínico geral", "description": "Atendimento inicial para orientações e cuidados de saúde."},
    {"id": "pediatria", "name": "Pediatria", "description": "Atendimento de saúde para crianças e adolescentes."},
    {"id": "ginecologia", "name": "Ginecologia", "description": "Cuidados de saúde ginecológica e acompanhamento."},
    {"id": "cardiologia", "name": "Cardiologia", "description": "Avaliação e acompanhamento da saúde do coração."},
    {"id": "ortopedia", "name": "Ortopedia", "description": "Avaliação de ossos, articulações e movimento."},
    {"id": "oftalmologia", "name": "Oftalmologia", "description": "Avaliação da visão e saúde dos olhos."},
    {"id": "dermatologia", "name": "Dermatologia", "description": "Avaliação da pele, cabelos e unhas."},
    {"id": "odontologia", "name": "Odontologia", "description": "Cuidados e avaliação da saúde bucal."},
    {"id": "fisioterapia", "name": "Fisioterapia", "description": "Apoio à mobilidade, reabilitação e movimento."},
    {"id": "laboratorio", "name": "Exames de laboratório", "description": "Coleta e análise de exames laboratoriais."},
    {"id": "ultrassonografia", "name": "Ultrassonografia", "description": "Exames de imagem por ultrassom."},
    {"id": "radiologia", "name": "Radiologia", "description": "Exames de imagem radiológica."},
    {"id": "mamografia", "name": "Mamografia", "description": "Exame de imagem das mamas."},
    {"id": "eletrocardiograma", "name": "Eletrocardiograma", "description": "Exame para registrar a atividade elétrica do coração."},
]

SERVICE_ALIASES = {
    "clinica-geral": ("clinica geral", "clinico geral", "clinica", "clínico"),
    "pediatria": ("pediatria", "pediatra", "pediatrico", "crianca", "infantil"),
    "ginecologia": ("ginecologia", "ginecologista", "gineco"),
    "cardiologia": ("cardiologia", "cardiologista", "cardio", "coracao"),
    "ortopedia": ("ortopedia", "ortopedista", "osso", "articulacao"),
    "oftalmologia": ("oftalmologia", "oftalmologista", "oculista", "vista", "visao"),
    "dermatologia": ("dermatologia", "dermatologista", "dermato", "pele"),
    "odontologia": ("odontologia", "dentista", "dente", "saude bucal"),
    "fisioterapia": ("fisioterapia", "fisioterapeuta", "reabilitacao", "fisioterapico"),
    "laboratorio": ("laboratorio", "exame de sangue", "coleta", "analise clinica"),
    "ultrassonografia": ("ultrassonografia", "ultrassom", "ecografia"),
    "radiologia": ("radiologia", "raio x", "raio-x", "radiografia"),
    "mamografia": ("mamografia", "mamograma"),
    "eletrocardiograma": ("eletrocardiograma", "ecg", "eletrocardiografia"),
}

SERVICE_CATEGORIES = {
    "consultas": ("clinica-geral", "pediatria", "ginecologia", "cardiologia", "ortopedia", "oftalmologia", "dermatologia", "odontologia"),
    "reabilitacao": ("fisioterapia",),
    "exames": ("laboratorio", "ultrassonografia", "radiologia", "mamografia", "eletrocardiograma"),
}

SERVICE_DATABASE_NAMES = {
    "clinica-geral": "Clinica geral",
    "pediatria": "Pediatria",
    "ginecologia": "Ginecologia",
    "cardiologia": "Cardiologia",
    "ortopedia": "Ortopedia",
    "oftalmologia": "Oftalmologia",
    "dermatologia": "Dermatologia",
    "odontologia": "Odontologia",
    "fisioterapia": "Fisioterapia",
    "laboratorio": "Exames - Laboratorio",
    "ultrassonografia": "Exames - Ultrassonografia",
    "radiologia": "Exames - Radiologia",
    "mamografia": "Exames - Mamografia",
    "eletrocardiograma": "Exames - Eletrocardiograma",
}

DEMO_UNITS = (
    "UBS Centro", "UBS Fundacao", "UBS Nova Gerty", "UBS Barcelona",
    "UBS Prosperidade", "UBS Sao Jose", "UBS Santa Paula", "UBS Boa Vista",
    "UBS Olimpico", "UBS Ceramica",
)

class AssistantMessage(BaseModel):
    text: str = Field(min_length=1, max_length=1000)

class NoShowPredictionRequest(BaseModel):
    vinculo_trabalho: Literal["CLT", "Autônomo/Informal", "Desempregado", "Aposentado", "Estudante"]
    tipo_atendimento: Literal["primeira_consulta", "retorno", "exame"]
    especialidade: str = Field(min_length=2, max_length=80)
    turno: Literal["Manhã", "Tarde"]
    dia_semana: Literal["Seg", "Ter", "Qua", "Qui", "Sex"]
    antecedencia_dias: int = Field(ge=1, le=120)
    agendamentos_anteriores: int = Field(ge=0, le=50)
    faltas_anteriores: int = Field(ge=0, le=50)

class DemoBookingRequest(BaseModel):
    service_id: str = Field(min_length=1, max_length=60)
    appointment_type: Literal["primeira_consulta", "retorno", "exame"]
    unit: str = Field(min_length=2, max_length=100)
    slot_id: int = Field(gt=0)
    period: Literal["Manhã", "Tarde", "Depois das 17h ou sábado"]
    vinculo_trabalho: Literal["CLT", "Autônomo/Informal", "Desempregado", "Aposentado", "Estudante", "Prefiro não informar"] | None = None
    works_business_hours: Literal["Sim", "Não", "Prefiro não informar"] | None = None
    family_reminders: bool | None = None
    previous_appointment_id: int | None = Field(default=None, gt=0)

class AssistantAction(BaseModel):
    label: str
    value: str

class AssistantReply(BaseModel):
    intent: Literal["services", "booking", "reschedule", "cancel", "confirm", "other"]
    reply: str
    actions: list[str | AssistantAction] = []
    context: dict | None = None
    demo: bool = True


N8N_CHAT_TEST_PATIENT_CODE = os.getenv(
    "CHAT_TEST_PATIENT_CODE",
    os.getenv("N8N_CHAT_TEST_PATIENT_CODE", "TESTE-SCS-001"),
).strip()

@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "demo": True,
        "supabase_configured": supabase is not None,
        "n8n_chat_configured": False,
        "chat_data_source": "pipeline-supabase",
    }

@app.get("/api/supabase/check")
def check_supabase_read_access():
    """Check the exact read path used by the demo chat without returning records."""
    try:
        appointments = _get_demo_appointments(N8N_CHAT_TEST_PATIENT_CODE)
        slots = _get_demo_service_slots("Cardiologia", "primeira_consulta")
    except Exception:
        # Details go only to the backend console; never return credentials or records.
        logger.exception("Falha no diagnóstico de leitura do Supabase para o chat")
        raise HTTPException(
            status_code=503,
            detail="Não foi possível validar as tabelas usadas pelo chat no Supabase. Veja o erro no terminal do backend.",
        ) from None
    return {
        "status": "ok",
        "tables_readable": ["agendamentos", "pacientes", "grade_horarios_livres"],
        "demo_appointments_found": len(appointments),
        "demo_slots_found": len(slots),
    }

@app.get("/api/demo/appointments")
def list_demo_appointment_codes():
    """List safe, synthetic appointment details and chat codes for the demo patient."""
    now = datetime.now(timezone.utc)
    try:
        rows = _load_demo_appointments(
            now - timedelta(days=1), now + timedelta(days=365),
            N8N_CHAT_TEST_PATIENT_CODE,
        )
    except Exception:
        logger.exception("Falha ao listar códigos sintéticos de agendamento")
        raise HTTPException(
            status_code=503,
            detail="Não foi possível consultar os agendamentos fictícios no Supabase.",
        ) from None
    closed_statuses = {"cancelado", "remarcado", "realizado", "falta"}
    items = []
    for row in rows:
        if row.get("status") in closed_statuses:
            continue
        appointment_id = int(row["id"])
        items.append({
            "code": f"F{appointment_id:04d}",
            "appointment_type": row.get("tipo_atendimento"),
            "specialty": _display_specialty(row.get("especialidade")),
            "unit": row.get("unidade_saude"),
            "appointment_at": row.get("data_hora_consulta"),
            "status": row.get("status") or "pendente",
        })
    items.sort(key=lambda item: item["appointment_at"] or "")
    return {"items": items, "demo": True}

@app.get("/api/services")
def get_services():
    return {"items": SERVICES, "demo": True}

@app.get("/api/booking/units")
def get_booking_units(service_id: str, appointment_type: str):
    specialty = SERVICE_DATABASE_NAMES.get(service_id)
    if not specialty or appointment_type not in {"primeira_consulta", "retorno", "exame"}:
        raise HTTPException(status_code=422, detail="Serviço ou tipo de atendimento inválido.")
    if specialty.startswith("Exames - ") and appointment_type != "exame":
        raise HTTPException(status_code=422, detail="Exames devem usar o tipo exame.")
    try:
        rows = _get_demo_service_slots(specialty, appointment_type)
    except Exception:
        logger.exception("Falha ao buscar unidades disponíveis para o agendamento demonstrativo")
        raise HTTPException(status_code=503, detail="Não foi possível consultar unidades fictícias no Supabase.") from None
    return {"items": list(dict.fromkeys(row["unidade_saude"] for row in rows)), "demo": True}

@app.get("/api/booking/slots")
def get_booking_slots(service_id: str, appointment_type: str, unit: str, period: str):
    specialty = SERVICE_DATABASE_NAMES.get(service_id)
    valid_periods = {"Manhã", "Tarde", "Depois das 17h ou sábado"}
    if not specialty or appointment_type not in {"primeira_consulta", "retorno", "exame"} or period not in valid_periods:
        raise HTTPException(status_code=422, detail="Filtros de horário inválidos.")
    try:
        rows = _get_demo_service_slots(specialty, appointment_type, unit)
    except Exception:
        logger.exception("Falha ao buscar horários demonstrativos")
        raise HTTPException(status_code=503, detail="Não foi possível consultar horários fictícios no Supabase.") from None
    slots = [row for row in rows if _slot_matches_period(row["data_hora_slot"], period)]
    return {
        "items": [{
            "id": row["id"],
            "appointment_at": row["data_hora_slot"],
            "label": _format_appointment_datetime(row["data_hora_slot"]),
        } for row in slots[:30]],
        "demo": True,
    }

@app.post("/api/booking")
def create_demo_booking(payload: DemoBookingRequest):
    specialty = SERVICE_DATABASE_NAMES.get(payload.service_id)
    if not specialty:
        raise HTTPException(status_code=422, detail="Serviço inválido.")
    if specialty.startswith("Exames - ") and payload.appointment_type != "exame":
        raise HTTPException(status_code=422, detail="Exames devem usar o tipo exame.")
    if not specialty.startswith("Exames - ") and payload.appointment_type == "exame":
        raise HTTPException(status_code=422, detail="Selecione um serviço de exame.")
    is_rescheduling = payload.previous_appointment_id is not None
    if not is_rescheduling and not payload.vinculo_trabalho:
        raise HTTPException(status_code=422, detail="Selecione sua ocupação.")
    if (
        not is_rescheduling
        and payload.vinculo_trabalho in {"CLT", "Autônomo/Informal"}
        and payload.works_business_hours is None
    ):
        raise HTTPException(status_code=422, detail="Informe se trabalha em horário comercial ou prefira não informar.")
    work_link = payload.vinculo_trabalho if not is_rescheduling else None
    commercial_schedule = payload.works_business_hours if not is_rescheduling else None
    try:
        previous = None
        if payload.previous_appointment_id is not None:
            now = datetime.now(timezone.utc)
            previous_rows = _load_demo_appointments(
                now - timedelta(days=1), now + timedelta(days=365),
                N8N_CHAT_TEST_PATIENT_CODE, payload.previous_appointment_id,
            )
            previous = next(
                (row for row in previous_rows
                 if int(row["id"]) == payload.previous_appointment_id),
                None,
            )
            if not previous or previous["especialidade"] != specialty or previous["tipo_atendimento"] != payload.appointment_type:
                raise ValueError("O agendamento original não corresponde ao serviço a remarcar.")
        matching_slots = _get_demo_service_slots(specialty, payload.appointment_type, payload.unit)
        selected_slot = next((row for row in matching_slots if int(row["id"]) == payload.slot_id), None)
        if not selected_slot or not _slot_matches_period(selected_slot["data_hora_slot"], payload.period):
            raise ValueError("Horário não corresponde aos filtros escolhidos ou não está mais disponível.")
        result = _demo_book_slot(
            N8N_CHAT_TEST_PATIENT_CODE,
            payload.slot_id,
            payload.previous_appointment_id,
            work_link,
            payload.family_reminders,
            specialty,
            payload.appointment_type,
            payload.unit,
            commercial_schedule,
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    except Exception:
        logger.exception("Falha ao salvar agendamento do formulário do atendimento")
        raise HTTPException(
            status_code=503,
            detail="Não foi possível salvar o agendamento no Supabase. Confira o log do backend para identificar a causa.",
        ) from None
    try:
        appointment_number = _demo_appointment_number(
            N8N_CHAT_TEST_PATIENT_CODE, int(result["appointment_id"])
        )
    except Exception:
        logger.exception("Agendamento foi salvo, mas não foi possível obter seu número de exibição")
        appointment_number = None
    risk = None
    risk_saved_to_appointment = False
    try:
        now = datetime.now(timezone.utc)
        appointment_at = _parse_datetime(result["appointment_at"]).astimezone(timezone(timedelta(hours=-3)))
        history_rows = _load_demo_appointments(
            now - timedelta(days=365), now + timedelta(days=365), N8N_CHAT_TEST_PATIENT_CODE
        )
        outcomes = [
            row for row in history_rows
            if _parse_datetime(row["data_hora_consulta"]) < now
            and row.get("status") in {"realizado", "falta", "cancelado", "remarcado"}
        ]
        misses = sum(row.get("status") == "falta" for row in outcomes)
        weekday_labels = ("Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom")
        feature = {
            "antecedencia_dias": max(0, (appointment_at.date() - now.astimezone(timezone(timedelta(hours=-3))).date()).days),
            "agendamentos_anteriores": len(outcomes),
            "faltas_anteriores": misses,
            "taxa_faltas_hist": misses / max(len(outcomes), 1),
            "vinculo_trabalho": (
                "Outra" if (result.get("vinculo_trabalho") or work_link) == "Prefiro não informar"
                else result.get("vinculo_trabalho") or work_link or "Outra"
            ),
            "tipo_atendimento": payload.appointment_type,
            "especialidade": _model_specialty(specialty),
            "turno": "Manhã" if appointment_at.hour < 12 else "Tarde",
            "dia_semana": weekday_labels[appointment_at.weekday()],
        }
        probability = predict_probabilities([feature])[0]
        band = risk_band(probability)
        reminders = _reminder_plan(probability, feature["antecedencia_dias"])
        risk = {"probability": round(probability, 3), "band": band, "reminders_days_before": reminders}
        database_band = {"elevada": "alto", "moderada": "medio", "baixa": "baixo"}.get(band)
        if database_band:
            get_supabase_client().table("agendamentos").update({
                "risco_noshow_score": round(probability, 3),
                "risco_noshow_nivel": database_band,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }).eq("id", int(result["appointment_id"])).execute()
            risk_saved_to_appointment = True
    except Exception:
        logger.exception("Não foi possível calcular ou salvar o risco demonstrativo após o agendamento")
    return {
        "appointment_code": f"F{int(result['appointment_id']):04d}",
        "display_name": f"Agendamento {appointment_number}" if appointment_number else "Agendamento registrado",
        "appointment_at": _format_appointment_datetime(result["appointment_at"]),
        "unit": result["unit"],
        "specialty": result["specialty"],
        "appointment_type": result["appointment_type"],
        "family_reminders": result.get("contato_familiar", payload.family_reminders),
        "risk": risk,
        "risk_saved_to_appointment": risk_saved_to_appointment,
        "demo": True,
    }

@app.get("/api/no-show/model")
def no_show_model_details():
    metrics = get_model_metrics()
    selected = metrics["modelo_escolhido"]
    return {
        "model": selected,
        "auc_roc": metrics["comparacao"][selected]["auc_roc"],
        "train_size": metrics["n_treino"],
        "test_size": metrics["n_teste"],
        "features": metrics["importancia_variaveis"],
        "warning": "Avaliação feita com dados sintéticos. Não representa validação clínica.",
        "demo": True,
    }

@app.post("/api/no-show/predict")
def predict_no_show(payload: NoShowPredictionRequest):
    if payload.faltas_anteriores > payload.agendamentos_anteriores:
        raise HTTPException(status_code=422, detail="Faltas anteriores não pode ser maior que agendamentos anteriores.")
    feature = {
        "antecedencia_dias": payload.antecedencia_dias,
        "agendamentos_anteriores": payload.agendamentos_anteriores,
        "faltas_anteriores": payload.faltas_anteriores,
        "taxa_faltas_hist": payload.faltas_anteriores / max(payload.agendamentos_anteriores, 1),
        "vinculo_trabalho": payload.vinculo_trabalho,
        "tipo_atendimento": payload.tipo_atendimento,
        "especialidade": _model_specialty(payload.especialidade),
        "turno": payload.turno,
        "dia_semana": payload.dia_semana,
    }
    try:
        probability = predict_probabilities([feature])[0]
        band = risk_band(probability)
    except Exception:
        logger.exception("Falha ao calcular o risco manual da demonstração")
        raise HTTPException(status_code=503, detail="Não foi possível carregar o modelo de risco.") from None
    reminders = _reminder_plan(probability, payload.antecedencia_dias)
    return {
        "probability": round(probability, 3),
        "band": band,
        "reminders_days_before": reminders,
        "demo": True,
    }

@app.post("/api/assistant/message", response_model=AssistantReply)
async def assistant_message(payload: AssistantMessage):
    if _is_urgent_request(payload.text):
        return AssistantReply(
            intent="other",
            reply=("Isso pode ser uma emergência. Ligue agora para o SAMU (192) ou procure a UPA/pronto-socorro "
                   "mais próximo. Não espere pelo agendamento."),
            actions=[],
        )
    raw_text = payload.text
    text = _normalize_text(raw_text)

    if any(term in text for term in ("atendente", "falar com alguem", "falar com uma pessoa", "pessoa da equipe", "humano")):
        return AssistantReply(
            intent="other",
            reply="Este protótipo não está conectado a uma equipe humana. Para atendimento, entre em contato com a sua UBS.",
            actions=[],
        )

    slot_action = re.search(r"\[\[slot\|(\d+)\|(\d+)\]\]", raw_text)
    if slot_action:
        previous_id = int(slot_action.group(2)) or None
        try:
            result = await asyncio.to_thread(
                _demo_book_slot,
                N8N_CHAT_TEST_PATIENT_CODE,
                int(slot_action.group(1)),
                previous_id,
            )
        except Exception:
            logger.exception("Falha ao gravar agendamento sintético no Supabase")
            raise HTTPException(
                status_code=409,
                detail="Não foi possível concluir: o horário pode ter sido ocupado ou a migração do chat ainda não foi aplicada.",
            ) from None
        action_word = "remarcado" if previous_id else "criado"
        appointment_number = await asyncio.to_thread(
            _demo_appointment_number,
            N8N_CHAT_TEST_PATIENT_CODE,
            int(result["appointment_id"]),
        )
        return AssistantReply(
            intent="reschedule" if previous_id else "services",
            reply=(f"Agendamento fictício {action_word} com sucesso: {_display_specialty(result['specialty'])}, "
                   f"{result['unit']}, {_format_appointment_datetime(result['appointment_at'])}. "
                   f"Agendamento {appointment_number} salvo somente na base de demonstração."),
            actions=[AssistantAction(label="Voltar ao menu anterior", value="[[back]]")],
        )

    cancel_action = re.search(r"\[\[cancel\|(\d+)\]\]", raw_text)
    if cancel_action:
        appointment_id = int(cancel_action.group(1))
        appointment_number = await asyncio.to_thread(
            _demo_appointment_number, N8N_CHAT_TEST_PATIENT_CODE, appointment_id
        )
        try:
            result = await asyncio.to_thread(
                _demo_cancel_appointment,
                N8N_CHAT_TEST_PATIENT_CODE,
                appointment_id,
            )
        except Exception:
            logger.exception("Falha ao cancelar agendamento sintético no Supabase")
            raise HTTPException(
                status_code=409,
                detail="Não foi possível cancelar: o agendamento pode estar encerrado ou a migração do chat ainda não foi aplicada.",
            ) from None
        queue_note = (
            " Uma oferta fictícia também foi registrada para a fila de espera."
            if result["waitlist_offer_created"] else ""
        )
        return AssistantReply(
            intent="cancel",
            reply=(f"Agendamento {appointment_number} cancelado na base fictícia. "
                   f"A vaga foi liberada.{queue_note} Nenhuma mensagem de WhatsApp foi enviada."),
            actions=[AssistantAction(label="Voltar ao menu anterior", value="[[back]]")],
        )

    cancel_code_action = re.search(r"\[\[cancel-code\|(F\d{4,})(?:\|(exame|consulta))?\]\]", raw_text, re.IGNORECASE)
    if cancel_code_action:
        fake_code, requested_type = cancel_code_action.groups()
        appointment = _find_demo_appointment_by_code(
            N8N_CHAT_TEST_PATIENT_CODE, fake_code, requested_type
        )
        if not appointment:
            return AssistantReply(
                intent="cancel",
                reply=f"Não encontrei um agendamento fictício aberto com o código {fake_code.upper()}. Confira o código enviado e tente novamente.",
                actions=[],
            )
        appointment_number = await asyncio.to_thread(
            _demo_appointment_number, N8N_CHAT_TEST_PATIENT_CODE, int(appointment["id"])
        )
        return AssistantReply(
            intent="cancel",
            reply=(f"Confirme o cancelamento de {appointment_number} (código {fake_code.upper()}): "
                   f"{_display_specialty(appointment['especialidade'])} em {_format_appointment_datetime(appointment['data_hora_consulta'])}, "
                   f"na unidade {appointment['unidade_saude']}?"),
            actions=[AssistantAction(
                label="Confirmar cancelamento",
                value=f"[[cancel|{int(appointment['id'])}]]",
            )],
        )

    confirm_action = re.search(r"\[\[confirm\|(\d+)\]\]", raw_text)
    if confirm_action:
        appointment_id = int(confirm_action.group(1))
        try:
            result = await asyncio.to_thread(
                _demo_confirm_appointment, N8N_CHAT_TEST_PATIENT_CODE, appointment_id
            )
            appointment_number = await asyncio.to_thread(
                _demo_appointment_number, N8N_CHAT_TEST_PATIENT_CODE, appointment_id
            )
        except Exception:
            logger.exception("Falha ao confirmar agendamento sintético")
            raise HTTPException(status_code=409, detail="Não foi possível confirmar esse agendamento fictício.") from None
        return AssistantReply(
            intent="confirm",
            reply=f"Presença confirmada para Agendamento {appointment_number}. A atualização ficou somente na base de demonstração.",
            actions=[AssistantAction(label="Voltar ao menu anterior", value="[[back]]")],
        )

    if _normalize_text(raw_text).strip() == "voltar ao menu anterior":
        return AssistantReply(
            intent="services",
            reply="Voltamos ao menu de serviços. O que você gostaria de consultar?",
            actions=["Consultas", "Exames"],
        )

    type_action = re.search(r"\[\[type\|([a-z0-9-]+)\|(primeira_consulta|retorno|exame)\]\]", raw_text)
    if type_action:
        service_id, appointment_type = type_action.groups()
        return await _service_unit_reply(service_id, appointment_type)

    context_action = re.search(r"\[\[ctx\|([a-z0-9-]+)\|(primeira_consulta|retorno|exame)\|(\d+)(?:\|([^\]]+))?\]\]", raw_text)
    if context_action:
        service_id, appointment_type, previous_raw, selected_unit = context_action.groups()
        # Button clicks submit the internal action value, not its visible label.
        # Carry the selected UBS in that value so the next lookup can filter slots.
        unit = selected_unit or _match_demo_unit(text)
        if unit:
            specialty = SERVICE_DATABASE_NAMES.get(service_id)
            if specialty:
                try:
                    slots = await asyncio.to_thread(
                        _get_demo_service_slots, specialty, appointment_type, unit
                    )
                except Exception:
                    logger.exception("Falha ao consultar vagas sintéticas para %s em %s", specialty, unit)
                    raise HTTPException(status_code=503, detail="Não foi possível consultar as vagas fictícias no Supabase.") from None
                return _slot_choices_reply(service_id, appointment_type, slots, int(previous_raw))

    reschedule_action = re.search(r"\[\[reschedule\|(\d+)\]\]", raw_text)
    if reschedule_action:
        appointment_id = int(reschedule_action.group(1))
        try:
            appointments = await asyncio.to_thread(
                _get_demo_appointments, N8N_CHAT_TEST_PATIENT_CODE
            )
        except Exception:
            logger.exception("Falha ao localizar agendamento fictício para remarcação")
            raise HTTPException(status_code=503, detail="Não foi possível consultar o agendamento fictício.") from None
        appointment = next((row for row in appointments if row["id"] == appointment_id), None)
        service = _service_for_database_name(appointment["especialidade"]) if appointment else None
        if not appointment or not service:
            return AssistantReply(intent="reschedule", reply="Esse agendamento fictício não está disponível para remarcação.", actions=[])
        return await _service_unit_reply(
            service["id"], appointment["tipo_atendimento"], appointment_id
        )

    reschedule_code_action = re.search(r"\[\[reschedule-code\|(F\d{4,})(?:\|(exame|consulta))?\]\]", raw_text, re.IGNORECASE)
    if reschedule_code_action:
        fake_code, requested_type = reschedule_code_action.groups()
        appointment = _find_demo_appointment_by_code(
            N8N_CHAT_TEST_PATIENT_CODE, fake_code, requested_type
        )
        if not appointment:
            return AssistantReply(
                intent="reschedule",
                reply=f"Não encontrei um agendamento fictício aberto com o código {fake_code.upper()}. Confira o código enviado e tente novamente.",
                actions=[],
            )
        service = _service_for_database_name(appointment["especialidade"])
        if not service:
            return AssistantReply(
                intent="reschedule",
                reply="Esse tipo de agendamento não está disponível para remarcação neste protótipo.",
                actions=[],
            )
        return AssistantReply(
            intent="booking",
            reply=(f"Vamos remarcar {_display_specialty(appointment['especialidade'])} ({_appointment_type_label(appointment['tipo_atendimento'])}), "
                   f"atualmente em {_format_appointment_datetime(appointment['data_hora_consulta'])} "
                   f"na unidade {appointment['unidade_saude']}. Escolha a nova unidade e o horário no formulário."),
            actions=[],
            context={"reschedule": {
                "previous_appointment_id": int(appointment["id"]),
                "service_id": service["id"],
                "appointment_type": appointment["tipo_atendimento"],
                "specialty": _display_specialty(appointment["especialidade"]),
                "unit": appointment["unidade_saude"],
                "appointment_at": _format_appointment_datetime(appointment["data_hora_consulta"]),
                "code": fake_code.upper(),
                "family_reminders": bool(appointment.get("contato_familiar")),
            }},
        )

    if text.startswith("escolher "):
        return AssistantReply(intent="reschedule", reply="Escolha uma opção exibida pelo chat para continuar.", actions=[])

    if any(word in text for word in ("remarcar", "remarca", "reagendar", "reagenda", "trocar horario", "mudar horario", "ver opcoes de horario")):
        return AssistantReply(
            intent="reschedule",
            reply="Certo, vamos remarcar. Qual é o **código do agendamento**? Ele aparece na mensagem do WhatsApp (exemplo: F0002).",
            actions=[],
        )
    if "simular cancelamento" in text:
        return AssistantReply(
            intent="cancel",
            reply="Cancelamento simulado. Nenhum agendamento foi alterado.",
            actions=[],
        )
    if any(word in text for word in ("cancelar", "cancelamento")):
        return AssistantReply(
            intent="cancel",
            reply="Certo, vamos cancelar. Qual é o **código do agendamento**? Ele aparece na mensagem do WhatsApp (exemplo: F0002).",
            actions=[],
        )
    if "simular confirmacao" in text:
        return AssistantReply(
            intent="confirm",
            reply="Confirmação simulada. Nenhum agendamento foi alterado.",
            actions=[],
        )
    if any(word in text for word in ("confirmar", "presenca", "vou comparecer")):
        try:
            appointments = await asyncio.to_thread(_get_demo_appointments, N8N_CHAT_TEST_PATIENT_CODE)
        except Exception:
            logger.exception("Falha ao carregar agendamentos para confirmação")
            raise HTTPException(status_code=503, detail="Não foi possível consultar seus agendamentos fictícios.") from None
        actions = [
            AssistantAction(
                label=f"Confirmar Agendamento {number} — {_format_appointment_datetime(row['data_hora_consulta'])}",
                value=f"[[confirm|{row['id']}]]",
            )
            for number, row in enumerate(appointments, start=1)
        ]
        return AssistantReply(
            intent="confirm",
            reply=("Selecione qual agendamento deseja confirmar. A alteração é feita apenas na base sintética."
                   if actions else "Não encontrei agendamentos futuros disponíveis para confirmação."),
            actions=actions,
        )

    appointment_lookup_terms = (
        "agendamento", "minha agenda", "meus horarios", "meu horario",
        "proxima consulta", "proximas consultas", "minha consulta marcada",
        "minhas consultas marcadas", "consulta marcada", "consultas marcadas",
        "meu atendimento", "meus atendimentos", "meus agendamentos",
        "ver meus agendamentos",
    )
    is_appointment_lookup = any(term in text for term in appointment_lookup_terms)

    # Run informational intents before catalog matching: "resultado do meu exame"
    # mentions an exam but must not be interpreted as a request to book one.
    try:
        classified_intent = classify_request(raw_text)["intent"]
    except Exception:
        logger.exception("Classificador de intenção indisponível; usando regras determinísticas")
        classified_intent = "outro"

    if not is_appointment_lookup:
        if classified_intent == "resultado_exame":
            return AssistantReply(
                intent="other",
                reply="Este protótipo não consulta laudos ou resultados clínicos. Para obter o resultado, entre em contato com a unidade onde o exame foi realizado.",
                actions=["Exames"],
            )
        if classified_intent == "fila":
            return AssistantReply(
                intent="other",
                reply="A posição individual na fila não está integrada ao protótipo. O painel mostra apenas indicadores sintéticos de vagas liberadas e reaproveitadas.",
                actions=[],
            )
        if classified_intent == "vacina":
            return AssistantReply(
                intent="other",
                reply="A disponibilidade de vacinas não está integrada a esta demonstração. Consulte sua unidade de saúde para obter a informação atualizada.",
                actions=[],
            )
        explicit_booking_request = (
            any(term in text for term in ("marcar", "agendar", "agendamento", "quero", "preciso", "gostaria"))
            and (
                any(term in text for term in ("consulta", "consultas", "exame", "exames"))
                or _match_service(raw_text) is not None
            )
        )
        if classified_intent == "marcar" or explicit_booking_request:
            requested_service = _match_service(raw_text)
            booking_context = None
            if requested_service:
                requested_type = _infer_appointment_type(text, requested_service["id"])
                booking_context = {"booking": {
                    "service_id": requested_service["id"],
                    "specialty": requested_service["name"],
                    "appointment_type": requested_type or "primeira_consulta",
                }}
            return AssistantReply(
                intent="booking",
                reply=("Vamos marcar. Preencha o formulário abaixo da conversa. "
                       "Consultas com especialista precisam de encaminhamento do clínico geral da UBS."),
                actions=[],
                context=booking_context,
            )
    selected_service = _match_service(text)
    if selected_service and not is_appointment_lookup:
        schedule_request = any(term in text for term in (
            "marcar", "agendar", "vaga", "horario", "disponibilidade", "consulta", "retorno",
            "primeira vez", "onde", "unidade", "unidades", "atende", "local"
        ))
        if schedule_request:
            appointment_type = _infer_appointment_type(text, selected_service["id"])
            if not appointment_type:
                return AssistantReply(
                    intent="services",
                    reply=(f"Para {selected_service['name']}, você procura uma primeira consulta ou um retorno? "
                           "Depois mostro as unidades e horários fictícios disponíveis."),
                    actions=[
                        AssistantAction(
                            label=f"Primeira consulta — {selected_service['name']}",
                            value=f"[[type|{selected_service['id']}|primeira_consulta]]",
                        ),
                        AssistantAction(
                            label=f"Retorno — {selected_service['name']}",
                            value=f"[[type|{selected_service['id']}|retorno]]",
                        ),
                    ],
                )
            unit = _match_demo_unit(text)
            if unit:
                try:
                    slots = await asyncio.to_thread(
                        _get_demo_service_slots,
                        SERVICE_DATABASE_NAMES[selected_service["id"]],
                        appointment_type,
                        unit,
                    )
                except Exception:
                    logger.exception("Falha ao consultar horários fictícios de %s em %s", selected_service["name"], unit)
                    raise HTTPException(status_code=503, detail="Não foi possível consultar as vagas fictícias no Supabase.") from None
                return _slot_choices_reply(selected_service["id"], appointment_type, slots, 0)
            return await _service_unit_reply(selected_service["id"], appointment_type)
        return AssistantReply(
            intent="services",
            reply=(f"{selected_service['name']}: {selected_service['description']} "
                   "Posso mostrar unidades e horários fictícios para esta especialidade."),
            actions=[f"Ver horários: {selected_service['name']}"],
        )

    selected_category = _match_service_category(text)
    if selected_category and not is_appointment_lookup:
        category_label, service_ids = selected_category
        category_services = [service for service in SERVICES if service["id"] in service_ids]
        names = ", ".join(service["name"] for service in category_services)
        return AssistantReply(
            intent="services",
            reply=f"Na categoria {category_label}, a demonstração inclui: {names}. Qual serviço você procura?",
            actions=[service["name"] for service in category_services],
        )

    if any(term in text for term in appointment_lookup_terms):
        try:
            appointments = await asyncio.to_thread(
                _get_demo_appointments, N8N_CHAT_TEST_PATIENT_CODE
            )
        except Exception:
            logger.exception("Falha ao consultar agendamentos fictícios no Supabase")
            raise HTTPException(
                status_code=503,
                detail="Não foi possível consultar os agendamentos fictícios no Supabase. Veja o erro no terminal do backend.",
            ) from None

        if not appointments:
            return AssistantReply(
                intent="other",
                reply="Não encontrei agendamentos futuros para esse paciente fictício.",
                actions=[],
            )

        lines = [
            f"• Agendamento {number}: {_format_appointment_datetime(row['data_hora_consulta'])}"
            for number, row in enumerate(appointments, start=1)
        ]
        return AssistantReply(
            intent="other",
            reply=f"Encontrei {len(appointments)} agendamento(s) fictício(s):\n" + "\n".join(lines),
            actions=[],
        )

    if classified_intent == "marcar":
        return AssistantReply(
            intent="booking",
            reply=("Vamos marcar. Preencha o formulário abaixo da conversa. "
                   "Consultas com especialista precisam de encaminhamento do clínico geral da UBS."),
            actions=[],
        )
    if classified_intent == "remarcar":
        return AssistantReply(
            intent="reschedule",
            reply="Certo, vamos remarcar. Qual é o **código do agendamento**? Ele aparece na mensagem do WhatsApp (exemplo: F0002).",
            actions=[],
        )
    if classified_intent == "cancelar":
        return AssistantReply(
            intent="cancel",
            reply="Entendi. Escreva se deseja cancelar uma consulta ou um exame.",
            actions=[],
        )
    if classified_intent == "resultado_exame":
        return AssistantReply(
            intent="other",
            reply="Este protótipo não consulta laudos ou resultados clínicos. Para obter o resultado, entre em contato com a unidade onde o exame foi realizado.",
            actions=["Exames", "Voltar ao menu anterior"],
        )
    if classified_intent == "fila":
        return AssistantReply(
            intent="other",
            reply="A posição individual na fila não está integrada ao protótipo. O painel mostra apenas indicadores sintéticos de vagas liberadas e reaproveitadas.",
            actions=["Voltar ao menu anterior"],
        )
    if classified_intent == "vacina":
        return AssistantReply(
            intent="other",
            reply="A disponibilidade de vacinas não está integrada a esta demonstração. Consulte sua unidade de saúde para obter a informação atualizada.",
            actions=["Voltar ao menu anterior"],
        )

    if any(word in text for word in ("especialidade", "ubs", "unidade de saude", "exame", "agendar", "consulta")):
        return AssistantReply(
            intent="services",
            reply="Diga com suas palavras o nome da consulta, especialidade ou exame que procura.",
            actions=[],
        )
    return AssistantReply(
        intent="other",
        reply="Não tenho certeza do que você precisa. Vou te passar para uma pessoa da equipe. Se preferir, escreva de outro jeito.",
        actions=[],
    )


def _get_demo_appointments(patient_code: str) -> list[dict]:
    """Read upcoming appointments for an allow-listed synthetic patient only."""
    if patient_code not in _demo_patient_codes():
        raise ValueError("Código de paciente fictício inválido.")
    now = datetime.now(timezone.utc)
    rows = _load_demo_appointments(now - timedelta(days=1), now + timedelta(days=365), patient_code)
    excluded_statuses = {"cancelado", "remarcado", "realizado", "falta"}
    return [
        row for row in rows
        if row.get("status") not in excluded_statuses
    ][:5]


def _find_demo_appointment_by_code(
    patient_code: str, code: str, requested_type: str | None = None
) -> dict | None:
    match = re.fullmatch(r"F(\d{4,})", code.strip().upper())
    if not match:
        return None
    appointment_id = int(match.group(1))
    now = datetime.now(timezone.utc)
    rows = _load_demo_appointments(
        now - timedelta(days=1), now + timedelta(days=365),
        patient_code, appointment_id,
    )
    for row in rows:
        if int(row["id"]) != appointment_id:
            continue
        if row.get("status") in {"cancelado", "remarcado", "realizado", "falta"}:
            return None
        if requested_type == "exame" and row.get("tipo_atendimento") != "exame":
            return None
        if requested_type == "consulta" and row.get("tipo_atendimento") == "exame":
            return None
        return row
    return None


def _demo_appointment_number(patient_code: str, appointment_id: int) -> int:
    """Return a human-facing sequence number without exposing database IDs."""
    if patient_code not in _demo_patient_codes():
        raise ValueError("Código de paciente fictício inválido.")
    now = datetime.now(timezone.utc)
    rows = _load_demo_appointments(now - timedelta(days=1), now + timedelta(days=365), patient_code)
    excluded_statuses = {"cancelado", "remarcado", "realizado", "falta"}
    active_rows = [row for row in rows if row.get("status") not in excluded_statuses]
    return next(
        (number for number, row in enumerate(active_rows, start=1) if row.get("id") == appointment_id),
        1,
    )


def _demo_patient_codes() -> set[str]:
    return {f"TESTE-SCS-{number:03d}" for number in range(1, 101)}


def _load_demo_appointments(
    start: datetime, end: datetime, patient_code: str | None = None,
    appointment_id: int | None = None,
) -> list[dict]:
    """Load appointments belonging only to the allow-listed synthetic patients."""
    client = get_supabase_client()
    patient_query = client.table("pacientes").select("id,codigo_sintetico,faixa_etaria,ocupacao")
    if patient_code:
        if patient_code not in _demo_patient_codes():
            raise ValueError("Código de paciente fictício inválido.")
        patient_query = patient_query.eq("codigo_sintetico", patient_code)
    else:
        patient_query = patient_query.in_("codigo_sintetico", sorted(_demo_patient_codes()))
    patient_rows = _normalize_supabase_rows(patient_query.execute().data, "pacientes")
    patient_ids = [row.get("id") for row in patient_rows if row.get("id") is not None]
    if not patient_ids:
        return []
    patients_by_id = {row["id"]: row for row in patient_rows}

    appointment_query = (
        client.table("agendamentos")
        .select(
            "id,paciente_id,unidade_saude,especialidade,tipo_atendimento,"
            "data_hora_consulta,data_criacao_agendamento,status,risco_noshow_score,"
            "risco_noshow_nivel,antecedencia_dias,vinculo_trabalho,contato_familiar,trabalha_horario_comercial"
        )
        .in_("paciente_id", patient_ids)
        .gte("data_hora_consulta", start.astimezone(timezone.utc).isoformat())
        .lte("data_hora_consulta", end.astimezone(timezone.utc).isoformat())
        .order("data_hora_consulta")
        .limit(1 if appointment_id is not None else 5000)
    )
    if appointment_id is not None:
        appointment_query = appointment_query.eq("id", appointment_id)
    response = appointment_query.execute()
    rows = _normalize_supabase_rows(response.data, "agendamentos")
    for row in rows:
        patient = patients_by_id.get(row.get("paciente_id"), {})
        row["codigo_sintetico"] = patient.get("codigo_sintetico")
        row["ocupacao"] = patient.get("ocupacao")
        row["faixa_etaria"] = patient.get("faixa_etaria")
    return rows


def _load_demo_waitlist() -> list[dict]:
    """Read aggregate-safe queue fields for synthetic patients only."""
    client = get_supabase_client()
    patient_rows = _normalize_supabase_rows(
        client.table("pacientes")
        .select("id")
        .in_("codigo_sintetico", sorted(_demo_patient_codes()))
        .execute()
        .data,
        "pacientes",
    )
    patient_ids = [row.get("id") for row in patient_rows if row.get("id") is not None]
    if not patient_ids:
        return []
    result = (
        client.table("fila_espera")
        .select("unidade_saude,especialidade,status_fila")
        .in_("paciente_id", patient_ids)
        .limit(1000)
        .execute()
    )
    return _normalize_supabase_rows(result.data, "fila_espera")


def _normalize_text(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value.casefold())
    return "".join(char for char in normalized if not unicodedata.combining(char))


def _is_urgent_request(value: str) -> bool:
    text = _normalize_text(value)
    urgent_terms = (
        "dor no peito", "falta de ar", "nao consigo respirar", "desmaio", "desmaiou",
        "sangramento", "sangrando", "convulsao", "avc", "derrame", "infarto",
        "boca torta", "febre muito alta", "suicid", "me matar", "envenen", "overdose",
    )
    return any(term in text for term in urgent_terms)


def _match_service(text: str) -> dict | None:
    """Match common citizen wording to one catalog service."""
    for service in SERVICES:
        aliases = SERVICE_ALIASES.get(service["id"], (service["name"],))
        if any(_normalize_text(alias) in text for alias in sorted(aliases, key=len, reverse=True)):
            return service
    return None


def _match_service_category(text: str) -> tuple[str, tuple[str, ...]] | None:
    category_terms = {
        "consultas": ("consulta", "consultas", "medico", "medica"),
        "exames": ("exame", "exames", "laboratorio", "imagem"),
    }
    for category, terms in category_terms.items():
        if any(_normalize_text(term) in text for term in terms):
            label = {"consultas": "Consultas", "exames": "Exames"}[category]
            return label, SERVICE_CATEGORIES[category]
    return None


def _service_for_database_name(specialty: str) -> dict | None:
    service_id = next(
        (service_id for service_id, db_name in SERVICE_DATABASE_NAMES.items() if db_name == specialty),
        None,
    )
    return next((service for service in SERVICES if service["id"] == service_id), None)


def _match_demo_unit(text: str) -> str | None:
    return next(
        (
            unit for unit in DEMO_UNITS
            if _normalize_text(unit) in text
            or _normalize_text(unit.replace("TESTE - ", "")) in text
        ),
        None,
    )


def _infer_appointment_type(text: str, service_id: str) -> str | None:
    specialty = SERVICE_DATABASE_NAMES.get(service_id, "")
    if specialty.startswith("Exames - "):
        return "exame"
    if "retorno" in text:
        return "retorno"
    if "primeira consulta" in text or "primeira vez" in text or "novo paciente" in text:
        return "primeira_consulta"
    return None


def _appointment_type_label(appointment_type: str) -> str:
    return {
        "primeira_consulta": "primeira consulta",
        "retorno": "retorno",
        "exame": "exame",
    }.get(appointment_type, appointment_type)


async def _service_unit_reply(
    service_id: str, appointment_type: str, previous_appointment_id: int | None = None
) -> AssistantReply:
    specialty = SERVICE_DATABASE_NAMES.get(service_id)
    service = next((item for item in SERVICES if item["id"] == service_id), None)
    if not specialty or not service or appointment_type not in {"primeira_consulta", "retorno", "exame"}:
        return AssistantReply(intent="services", reply="Não reconheci essa opção de atendimento.", actions=[])
    try:
        slots = await asyncio.to_thread(_get_demo_service_slots, specialty, appointment_type)
    except Exception:
        logger.exception("Falha ao consultar unidades fictícias para %s (%s)", specialty, appointment_type)
        raise HTTPException(
            status_code=503,
            detail="Não foi possível consultar unidades e horários fictícios. Confira a migração e a tabela grade_horarios_livres.",
        ) from None
    units = list(dict.fromkeys(row["unidade_saude"] for row in slots))
    if not units:
        return AssistantReply(
            intent="services",
            reply=(f"Não encontrei vagas fictícias para {service['name']} ({_appointment_type_label(appointment_type)}). "
                   "Tente outra especialidade ou confira se a carga sintética de horários foi executada."),
            actions=["Consultas", "Exames"],
        )
    previous_id = previous_appointment_id or 0
    actions = [
        AssistantAction(
            label=unit,
            value=f"[[ctx|{service_id}|{appointment_type}|{previous_id}|{unit}]]",
        )
        for unit in units
    ]
    return AssistantReply(
        intent="reschedule" if previous_appointment_id else "services",
        reply=(f"{service['name']} — {_appointment_type_label(appointment_type)}. "
               f"Há horários fictícios disponíveis nestas unidades: {', '.join(units)}. Escolha uma unidade para ver os horários."),
        actions=actions,
    )


def _slot_choices_reply(
    service_id: str, appointment_type: str, slots: list[dict], previous_appointment_id: int
) -> AssistantReply:
    service = next((item for item in SERVICES if item["id"] == service_id), None)
    if not service or not slots:
        return AssistantReply(
            intent="reschedule" if previous_appointment_id else "services",
            reply="Não encontrei horários fictícios livres nessa unidade e tipo de atendimento.",
            actions=["Consultas", "Exames"],
        )
    actions = [
        AssistantAction(
            label=_format_appointment_datetime(row["data_hora_slot"]),
            value=f"[[slot|{row['id']}|{previous_appointment_id}]]",
        )
        for row in slots[:8]
    ]
    return AssistantReply(
        intent="reschedule" if previous_appointment_id else "services",
        reply=(f"Horários livres para {service['name']} ({_appointment_type_label(appointment_type)}) nesta unidade. "
               "Selecione um para salvar a simulação na base fictícia:"),
        actions=actions,
    )


def _get_demo_service_slots(
    specialty: str, appointment_type: str, unit: str | None = None
) -> list[dict]:
    """Return upcoming slots from synthetic UBS rows for one service type."""
    client = get_supabase_client()
    now = datetime.now(timezone.utc)
    query = (
        client.table("grade_horarios_livres")
        .select("id,unidade_saude,especialidade,tipo_atendimento,data_hora_slot,origem_vaga")
        .eq("especialidade", specialty)
        .eq("tipo_atendimento", appointment_type)
        .eq("is_demo", True)
        .eq("disponivel", True)
        .gte("data_hora_slot", now.isoformat())
        .lte("data_hora_slot", (now + timedelta(days=90)).isoformat())
        .order("data_hora_slot")
    )
    if unit:
        query = query.eq("unidade_saude", unit)
    return _normalize_supabase_rows(query.limit(1000).execute().data, "grade_horarios_livres")


def _slot_matches_period(value: str, period: str) -> bool:
    slot_at = _parse_datetime(value).astimezone(timezone(timedelta(hours=-3)))
    if period == "Manhã":
        return slot_at.weekday() < 5 and slot_at.hour < 12
    if period == "Tarde":
        return slot_at.weekday() < 5 and 12 <= slot_at.hour < 17
    return slot_at.weekday() == 5 or (slot_at.weekday() < 5 and slot_at.hour >= 17)


def _reminder_plan(probability: float, lead_days: int) -> list[int]:
    """Choose a synthetic reminder cadence from risk score and available lead time."""
    if probability >= 0.65:
        plan = [21, 14, 7, 3, 1]
    elif probability >= 0.55:
        plan = [14, 7, 3, 1]
    elif probability >= 0.45:
        plan = [10, 5, 2, 1]
    elif probability >= 0.35:
        plan = [7, 2, 1]
    elif probability >= 0.275:
        plan = [7, 1]
    elif probability >= 0.20:
        plan = [3, 1]
    else:
        plan = [1]
    return [days for days in plan if days < lead_days]


def _rpc_result(name: str, params: dict) -> dict:
    response = get_supabase_client().rpc(name, params).execute()
    data = response.data
    if isinstance(data, list):
        data = data[0] if data else None
    if not isinstance(data, dict):
        raise RuntimeError(f"A função {name} não retornou o resultado esperado.")
    return data


def _demo_book_slot(
    patient_code: str,
    slot_id: int,
    previous_id: int | None,
    work_link: str | None = None,
    family_reminders: bool = False,
    expected_specialty: str | None = None,
    expected_type: str | None = None,
    expected_unit: str | None = None,
    commercial_schedule: str | None = None,
) -> dict:
    if patient_code not in _demo_patient_codes():
        raise ValueError("Código de paciente sintético inválido.")
    if expected_specialty is not None:
        return _rpc_result("demo_book_slot_pipeline", {
            "p_patient_code": patient_code,
            "p_slot_id": slot_id,
            "p_previous_appointment_id": previous_id,
            "p_work_link": work_link,
            "p_family_reminders": family_reminders,
            "p_expected_specialty": expected_specialty,
            "p_expected_type": expected_type,
            "p_expected_unit": expected_unit,
            "p_trabalha_horario_comercial": commercial_schedule,
        })
    return _rpc_result("demo_book_slot", {
        "p_patient_code": patient_code,
        "p_slot_id": slot_id,
        "p_previous_appointment_id": previous_id,
    })


def _demo_cancel_appointment(patient_code: str, appointment_id: int) -> dict:
    if patient_code not in _demo_patient_codes():
        raise ValueError("Código de paciente sintético inválido.")
    return _rpc_result("demo_cancel_appointment", {
        "p_patient_code": patient_code,
        "p_appointment_id": appointment_id,
    })


def _demo_confirm_appointment(patient_code: str, appointment_id: int) -> dict:
    if patient_code not in _demo_patient_codes():
        raise ValueError("Código de paciente sintético inválido.")
    return _rpc_result("demo_confirm_appointment", {
        "p_patient_code": patient_code,
        "p_appointment_id": appointment_id,
    })


def _normalize_supabase_rows(data: object, table_name: str) -> list[dict]:
    """Normalize PostgREST response data across supported client response shapes."""
    value = data
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError as exc:
            # This query selects only the patient's numeric id; a short response
            # preview helps diagnose proxy/API formatting without exposing secrets.
            logger.error(
                "Resposta não JSON da tabela %s (tipo=%s, tamanho=%s, início=%r)",
                table_name,
                type(value).__name__,
                len(value),
                value[:160],
            )
            raise RuntimeError(
                f"A resposta da tabela {table_name} não contém JSON válido."
            ) from exc

    if value is None:
        return []
    if isinstance(value, dict):
        return [value]
    if isinstance(value, list):
        rows: list[dict] = []
        for item in value:
            if isinstance(item, str):
                try:
                    item = json.loads(item)
                except json.JSONDecodeError as exc:
                    raise RuntimeError(
                        f"A resposta da tabela {table_name} contém uma linha inválida."
                    ) from exc
            if not isinstance(item, dict):
                raise RuntimeError(
                    f"A resposta da tabela {table_name} tem formato inesperado ({type(item).__name__})."
                )
            rows.append(item)
        return rows
    raise RuntimeError(
        f"A resposta da tabela {table_name} tem formato inesperado ({type(value).__name__})."
    )


def _format_appointment_datetime(value: str) -> str:
    appointment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if appointment.tzinfo is None:
        appointment = appointment.replace(tzinfo=timezone.utc)
    sao_paulo = timezone(timedelta(hours=-3))
    return appointment.astimezone(sao_paulo).strftime("%d/%m/%Y às %H:%M")


def _model_specialty(value: str) -> str:
    normalized = _normalize_text(value).replace("-", " ")
    aliases = {
        "clinica geral": "Clínica Geral",
        "clinico geral": "Clínica Geral",
        "exames laboratorio": "Exames Laboratoriais",
        "exames laboratoriais": "Exames Laboratoriais",
        "exames ultrassonografia": "Ultrassonografia",
        "exames radiologia": "Raio-X",
        "raio x": "Raio-X",
        "exames mamografia": "Mamografia",
        "exames eletrocardiograma": "Eletrocardiograma",
    }
    return aliases.get(normalized, value)


def _display_specialty(value: str | None) -> str | None:
    """Normalize specialty labels shown in the web app without changing DB values."""
    if value is None:
        return None
    if _normalize_text(value).replace("-", " ") == "clinica geral":
        return "Clínico geral"
    return value


def _model_features_for_future_appointments(rows: list[dict], now: datetime) -> tuple[list[dict], list[dict]]:
    """Build pipeline features from the existing synthetic Supabase records."""
    sao_paulo = timezone(timedelta(hours=-3))
    past_statuses = {"realizado", "falta", "cancelado", "remarcado"}
    history: dict[int, list[dict]] = {}
    future_rows = []
    for row in rows:
        appointment_at = _parse_datetime(row["data_hora_consulta"])
        if appointment_at < now and row.get("status") in past_statuses:
            history.setdefault(row["paciente_id"], []).append(row)
        elif appointment_at >= now:
            future_rows.append(row)

    feature_rows = []
    for row in future_rows:
        appointment_at = _parse_datetime(row["data_hora_consulta"]).astimezone(sao_paulo)
        lead_days = row.get("antecedencia_dias")
        if lead_days is None:
            created_value = row.get("data_criacao_agendamento")
            created_at = _parse_datetime(created_value).astimezone(sao_paulo) if created_value else appointment_at
            lead_days = max(0, (appointment_at - created_at).days)
        patient_history = history.get(row["paciente_id"], [])
        previous_misses = sum(item.get("status") == "falta" for item in patient_history)
        previous_count = len(patient_history)
        appointment_link = (row.get("vinculo_trabalho") or "").strip()
        occupation = (row.get("ocupacao") or "Outra").strip().casefold()
        occupations = {
            "clt": "CLT",
            "autonomo": "Autônomo/Informal",
            "autônomo": "Autônomo/Informal",
            "aposentado": "Aposentado",
            "desempregado": "Desempregado",
            "estudante": "Estudante",
        }
        weekday_labels = ("Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom")
        feature_rows.append({
            "antecedencia_dias": max(0, int(lead_days)),
            "agendamentos_anteriores": previous_count,
            "faltas_anteriores": previous_misses,
            "taxa_faltas_hist": previous_misses / max(previous_count, 1),
            "vinculo_trabalho": (
                "Outra" if appointment_link == "Prefiro não informar"
                else appointment_link if appointment_link in {
                    "CLT", "Autônomo/Informal", "Desempregado", "Aposentado", "Estudante"
                } else occupations.get(occupation, "Outra")
            ),
            "tipo_atendimento": row["tipo_atendimento"],
            "especialidade": _model_specialty(row["especialidade"]),
            "turno": "Manhã" if appointment_at.hour < 12 else "Tarde",
            "dia_semana": weekday_labels[appointment_at.weekday()],
        })
    return future_rows, feature_rows

@app.get("/api/dashboard/summary")
def dashboard_summary():
    now = datetime.now(timezone.utc)
    start = now - timedelta(days=365)
    end = now + timedelta(days=30)
    try:
        rows = _load_demo_appointments(start, end)
        queue_rows = _load_demo_waitlist()
    except Exception:
        logger.exception("Falha ao carregar indicadores fictícios do Supabase")
        raise HTTPException(
            status_code=503,
            detail="Não foi possível carregar os indicadores fictícios do Supabase.",
        ) from None

    completed_statuses = {"realizado", "falta"}
    scheduled_statuses = {"pendente", "aguardando_resposta", "confirmado"}
    by_unit: dict[str, dict[str, int]] = {}
    by_specialty: dict[str, dict[str, int]] = {}
    reused_by_specialty: dict[str, int] = {}
    for row in rows:
        unit_stats = by_unit.setdefault(row["unidade_saude"], {"realizado": 0, "falta": 0})
        specialty_stats = by_specialty.setdefault(
            row["especialidade"],
            {"realizado": 0, "falta": 0, "cancelado": 0, "agendado": 0, "total": 0},
        )
        specialty_stats["total"] += 1
        status = row.get("status")
        if status in completed_statuses:
            unit_stats[status] += 1
            specialty_stats[status] += 1
        if status in scheduled_statuses:
            specialty_stats["agendado"] += 1
        if status == "cancelado":
            specialty_stats["cancelado"] += 1

    for queue_row in queue_rows:
        if queue_row.get("status_fila") == "realocado":
            specialty = queue_row["especialidade"]
            reused_by_specialty[specialty] = reused_by_specialty.get(specialty, 0) + 1

    absence_by_unit = []
    for unit, counts in sorted(by_unit.items()):
        outcomes = counts["realizado"] + counts["falta"]
        absence_by_unit.append({
            "unit": unit,
            "rate_percent": round(counts["falta"] / outcomes * 100, 1) if outcomes else 0,
            "attendance_percent": round(counts["realizado"] / outcomes * 100, 1) if outcomes else 0,
            "attended": counts["realizado"],
            "absences": counts["falta"],
        })

    by_specialty_rows = []
    for specialty in sorted(set(by_specialty) | set(reused_by_specialty)):
        counts = by_specialty.get(
            specialty,
            {"realizado": 0, "falta": 0, "cancelado": 0, "agendado": 0, "total": 0},
        )
        outcomes = counts["realizado"] + counts["falta"]
        by_specialty_rows.append({
            "specialty": _display_specialty(specialty),
            "absence_percent": round(counts["falta"] / outcomes * 100, 1) if outcomes else 0,
            "attendance_percent": round(counts["realizado"] / outcomes * 100, 1) if outcomes else 0,
            "cancellation_percent": round(counts["cancelado"] / counts["total"] * 100, 1) if counts["total"] else 0,
            "completed": counts["realizado"],
            "absences": counts["falta"],
            "cancellations": counts["cancelado"],
            "scheduled": counts["agendado"],
            "reused_slots": reused_by_specialty.get(specialty, 0),
        })

    total_outcomes = sum(row.get("status") in completed_statuses for row in rows)
    attended = sum(row.get("status") == "realizado" for row in rows)
    absences = sum(row.get("status") == "falta" for row in rows)
    cancellations = sum(row.get("status") == "cancelado" for row in rows)

    return {
        "period": {"label": "12 meses anteriores e próximos 30 dias"},
        "indicators": {
            "appointments": len(rows),
            "scheduled": sum(1 for row in rows if row.get("status") in scheduled_statuses),
            "confirmations": sum(1 for row in rows if row.get("status") == "confirmado"),
            "cancellations": cancellations,
            "reschedules": sum(1 for row in rows if row.get("status") == "remarcado"),
            "waiting_in_queue": sum(1 for row in queue_rows if row.get("status_fila") == "aguardando"),
            "reused_slots": sum(1 for row in queue_rows if row.get("status_fila") == "realocado"),
            "attended": attended,
            "absences": absences,
            "attendance_percent": round(attended / total_outcomes * 100, 1) if total_outcomes else 0,
            "absence_percent": round(absences / total_outcomes * 100, 1) if total_outcomes else 0,
        },
        "absence_by_unit": absence_by_unit,
        "by_specialty": by_specialty_rows,
        "demo": True,
        "warning": "Indicadores calculados apenas com os registros sintéticos TESTE-SCS.",
    }


@app.get("/api/dashboard/simulated-reminders")
def simulated_reminder_summary():
    """Return only n8n reminder events explicitly marked as synthetic simulations."""
    try:
        client = get_supabase_client()
        patient_codes = sorted(_demo_patient_codes())
        reminder_days = (21, 14, 10, 7, 5, 3, 2, 1)
        event_types = [f"lembrete_d{day}_simulado" for day in reminder_days]
        rows: list[dict] = []
        offset = 0
        page_size = 1000

        while True:
            response = (
                client.table("logs_eventos")
                .select("codigo_sintetico_paciente,agendamento_id,tipo_evento,risco_noshow_nivel,detalhes_json,created_at")
                .in_("codigo_sintetico_paciente", patient_codes)
                .in_("tipo_evento", event_types)
                .order("created_at", desc=True)
                .range(offset, offset + page_size - 1)
                .execute()
            )
            page = _normalize_supabase_rows(response.data, "logs_eventos")
            rows.extend(page)
            if len(page) < page_size:
                break
            offset += page_size

        by_window = {f"D-{day}": 0 for day in reminder_days}
        counts = {"d1": 0, "d7": 0, "total": 0}
        by_risk = {"baixo": 0, "medio": 0, "alto": 0, "pendente": 0}
        latest_event_at = None
        messages: list[dict] = []
        for row in rows:
            details = row.get("detalhes_json")
            if isinstance(details, str):
                try:
                    details = json.loads(details)
                except json.JSONDecodeError:
                    details = {}
            if not isinstance(details, dict) or str(details.get("simulado", "")).lower() != "true":
                continue

            event_type = str(row.get("tipo_evento") or "")
            window_match = re.fullmatch(r"lembrete_d(21|14|10|7|5|3|2|1)_simulado", event_type)
            if not window_match:
                continue

            window_label = f"D-{int(window_match.group(1))}"
            by_window[window_label] += 1
            if window_label == "D-1":
                counts["d1"] += 1
            elif window_label == "D-7":
                counts["d7"] += 1
            counts["total"] += 1
            risk = str(row.get("risco_noshow_nivel") or "pendente").lower()
            if risk == "médio":
                risk = "medio"
            by_risk[risk if risk in by_risk else "pendente"] += 1
            event_at = row.get("created_at")
            if event_at and (latest_event_at is None or str(event_at) > str(latest_event_at)):
                latest_event_at = event_at
            message = details.get("mensagem_simulada")
            recipient = row.get("codigo_sintetico_paciente")
            if isinstance(message, str) and message.strip() and recipient in patient_codes:
                messages.append({
                    "recipient": recipient,
                    "message": message.strip(),
                    "created_at": event_at,
                    "window": details.get("janela") or window_label,
                    "risk": row.get("risco_noshow_nivel") or "pendente",
                })

        return {
            "counts": counts,
            "by_window": by_window,
            "by_risk": by_risk,
            "messages": messages[:30],
            "latest_event_at": latest_event_at,
            "refreshed_at": datetime.now(timezone.utc).isoformat(),
            "demo": True,
            "messages_sent": False,
        }
    except Exception:
        logger.exception("Falha ao carregar os lembretes simulados do Supabase")
        raise HTTPException(
            status_code=503,
            detail="Não foi possível carregar os lembretes simulados do Supabase.",
        ) from None

@app.get("/api/no-show/demo")
def demo_no_show_scores():
    now = datetime.now(timezone.utc)
    try:
        rows = _load_demo_appointments(now - timedelta(days=365), now + timedelta(days=90))
        future_rows, model_features = _model_features_for_future_appointments(rows, now)
        active_indexes = [
            index for index, row in enumerate(future_rows)
            if row.get("status") not in {"cancelado", "remarcado", "realizado", "falta"}
        ]
        active_features = [model_features[index] for index in active_indexes]
        probabilities = predict_probabilities(active_features)
        probability_by_index = dict(zip(active_indexes, probabilities))
    except Exception:
        logger.exception("Falha ao carregar dados fictícios de risco do Supabase")
        raise HTTPException(
            status_code=503,
            detail="Não foi possível calcular o risco da demonstração. Confira as dependências do modelo e os dados do Supabase.",
        ) from None

    excluded_statuses = {"remarcado", "realizado", "falta"}
    risk_labels = {"alto": "elevada", "medio": "moderada", "médio": "moderada", "baixo": "baixa"}
    status_labels = {
        "pendente": "Marcado · pendente",
        "aguardando_resposta": "Aguardando resposta",
        "confirmado": "Confirmado",
        "cancelado": "Cancelado",
    }
    items = []
    for index, row in enumerate(future_rows):
        status = row.get("status")
        if status in excluded_statuses:
            continue
        probability = probability_by_index.get(index)
        band = risk_band(probability) if probability is not None else None
        if status == "cancelado":
            band = "não aplicável"
        elif not band:
            band = "pendente"
        appointment_date = _parse_datetime(row["data_hora_consulta"]).astimezone(timezone(timedelta(hours=-3))).date()
        today = now.astimezone(timezone(timedelta(hours=-3))).date()
        items.append({
            "appointment_code": "",
            "unit": row["unidade_saude"],
            "specialty": _display_specialty(row["especialidade"]),
            "appointment_type": row["tipo_atendimento"],
            "appointment_at": _format_appointment_datetime(row["data_hora_consulta"]),
            "days_before": max(0, (appointment_date - today).days),
            "risk_band": band,
            "risk_probability": round(probability, 3) if probability is not None else None,
            "status": status or "pendente",
            "status_label": status_labels.get(status, "Marcado · pendente"),
            "demo": True,
        })
    priority_order = {"elevada": 0, "moderada": 1, "baixa": 2, "pendente": 3, "não aplicável": 4}
    items.sort(key=lambda item: (item["status"] == "cancelado", priority_order.get(item["risk_band"], 5), item["days_before"]))
    for number, item in enumerate(items, start=1):
        item["appointment_code"] = f"Agendamento {number}"
        item["priority_label"] = {
            "elevada": "Alta",
            "moderada": "Média",
            "baixa": "Baixa",
            "pendente": "A classificar",
            "não aplicável": "Sem prioridade",
        }.get(item["risk_band"], "A classificar")
    return {
        "items": items[:100],
        "model": {
            "name": get_model_metrics()["modelo_escolhido"],
            "auc_roc": get_model_metrics()["comparacao"][get_model_metrics()["modelo_escolhido"]]["auc_roc"],
            "test_size": get_model_metrics()["n_teste"],
            "validation_warning": "Métricas medidas na amostra sintética da pipeline; não validam desempenho em atendimentos reais.",
        },
        "demo": True,
        "warning": "Risco calculado pelo modelo treinado com dados sintéticos. Não usar para decisões de atendimento real.",
    }


@app.get("/api/dashboard/pipeline")
def pipeline_dashboard_summary():
    backend_root = Path(__file__).resolve().parents[1]
    snapshot_path = backend_root / "models" / "pipeline_dashboard.json"
    try:
        return json.loads(snapshot_path.read_text(encoding="utf-8"))
    except Exception:
        logger.exception("Falha ao carregar o resumo da simulação da pipeline")
        raise HTTPException(
            status_code=503,
            detail="Não foi possível carregar o resumo sintético da simulação da pipeline.",
        ) from None


def _parse_datetime(value: str | datetime) -> datetime:
    if isinstance(value, datetime):
        parsed = value
    else:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)

