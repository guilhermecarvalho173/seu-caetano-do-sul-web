import asyncio
import json
import logging
import os
import unicodedata
from datetime import datetime, timedelta, timezone
from typing import Literal

import httpx

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from app.supabase_client import get_supabase_client, supabase

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Seu Caetano do Sul API",
    description="API demonstrativa com dados fictícios. Não altera agendamentos reais.",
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
    {"id": "clinica-geral", "name": "Clínica geral", "description": "Atendimento inicial para orientações e cuidados de saúde."},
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

class AssistantMessage(BaseModel):
    text: str = Field(min_length=1, max_length=1000)

class AssistantReply(BaseModel):
    intent: Literal["services", "reschedule", "cancel", "confirm", "other"]
    reply: str
    actions: list[str] = []
    demo: bool = True


N8N_CHAT_WEBHOOK_URL = os.getenv("N8N_CHAT_WEBHOOK_URL", "").strip()
N8N_CHAT_WEBHOOK_TOKEN = os.getenv("N8N_CHAT_WEBHOOK_TOKEN", "").strip()
N8N_CHAT_HEADER_NAME = os.getenv("N8N_CHAT_HEADER_NAME", "x-chat-token").strip()
N8N_CHAT_TEST_PATIENT_CODE = os.getenv(
    "CHAT_TEST_PATIENT_CODE",
    os.getenv("N8N_CHAT_TEST_PATIENT_CODE", "TESTE-SCS-001"),
).strip()
CHAT_USE_N8N_WEBHOOK = os.getenv("CHAT_USE_N8N_WEBHOOK", "false").strip().lower() == "true"

@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "demo": True,
        "supabase_configured": supabase is not None,
        "n8n_chat_configured": bool(N8N_CHAT_WEBHOOK_URL and N8N_CHAT_WEBHOOK_TOKEN),
        "chat_data_source": "n8n" if CHAT_USE_N8N_WEBHOOK else "supabase",
    }

@app.get("/api/supabase/check")
def check_supabase_read_access():
    """Check the exact read path used by the demo chat without returning records."""
    try:
        appointments = _get_demo_appointments(N8N_CHAT_TEST_PATIENT_CODE)
    except Exception:
        # Details go only to the backend console; never return credentials or records.
        logger.exception("Falha no diagnóstico de leitura do Supabase para o chat")
        raise HTTPException(
            status_code=503,
            detail="Não foi possível validar as tabelas usadas pelo chat no Supabase. Veja o erro no terminal do backend.",
        ) from None
    return {
        "status": "ok",
        "tables_readable": ["agendamentos", "pacientes"],
        "demo_appointments_found": len(appointments),
    }

@app.get("/api/services")
def get_services():
    return {"items": SERVICES, "demo": True}

@app.post("/api/assistant/message", response_model=AssistantReply)
async def assistant_message(payload: AssistantMessage):
    # Optional n8n path. The default chat path reads demo appointments directly
    # through the backend's existing Supabase client and does not consume n8n runs.
    if CHAT_USE_N8N_WEBHOOK:
        if not N8N_CHAT_WEBHOOK_URL:
            raise HTTPException(
                status_code=503,
                detail="CHAT_USE_N8N_WEBHOOK está ativo, mas falta N8N_CHAT_WEBHOOK_URL.",
            )
        if not N8N_CHAT_WEBHOOK_TOKEN:
            raise HTTPException(
                status_code=503,
                detail="O webhook do n8n está configurado, mas falta o token de autenticação.",
            )
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                response = await client.post(
                    N8N_CHAT_WEBHOOK_URL,
                    headers={N8N_CHAT_HEADER_NAME: N8N_CHAT_WEBHOOK_TOKEN},
                    json={
                        "codigo_sintetico": N8N_CHAT_TEST_PATIENT_CODE,
                        "texto": payload.text,
                    },
                )
                response.raise_for_status()
                return AssistantReply(**response.json())
        except httpx.HTTPStatusError as exc:
            raise HTTPException(
                status_code=502,
                detail=(
                    f"O n8n respondeu com HTTP {exc.response.status_code}. "
                    "Confira autenticação, URL do webhook, execução e o nó que falhou no n8n."
                ),
            ) from None
        except (httpx.RequestError, ValueError, TypeError):
            raise HTTPException(
                status_code=502,
                detail="Não foi possível obter uma resposta válida do workflow n8n.",
            ) from None

    text = _normalize_text(payload.text)
    if text.startswith("escolher "):
        return AssistantReply(
            intent="reschedule",
            reply="Opção fictícia selecionada. Nenhum agendamento foi alterado ou reservado.",
            actions=[],
        )
    if any(word in text for word in ("remarcar", "remarca", "trocar horario", "mudar horario", "ver opcoes de horario")):
        options = _demo_reschedule_options()
        return AssistantReply(
            intent="reschedule",
            reply="Estas são opções fictícias para demonstrar a remarcação. Nenhum horário foi consultado ou reservado:",
            actions=options,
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
            reply="Posso explicar o cancelamento. Esta demonstração não cancela agendamentos reais.",
            actions=["Simular cancelamento"],
        )
    if "simular confirmacao" in text:
        return AssistantReply(
            intent="confirm",
            reply="Confirmação simulada. Nenhum agendamento foi alterado.",
            actions=[],
        )
    if any(word in text for word in ("confirmar", "presenca", "vou comparecer")):
        return AssistantReply(
            intent="confirm",
            reply="Posso ajudar com a confirmação. Esta demonstração não consulta nem altera agendamentos reais.",
            actions=["Simular confirmação"],
        )

    appointment_lookup_terms = (
        "agendamento", "minha agenda", "meus horarios", "meu horario",
        "proxima consulta", "proximas consultas", "minha consulta marcada",
        "minhas consultas marcadas", "consulta marcada", "consultas marcadas",
        "meu atendimento", "meus atendimentos",
    )
    is_appointment_lookup = any(term in text for term in appointment_lookup_terms)

    selected_service = _match_service(text)
    if selected_service and not is_appointment_lookup:
        if any(term in text for term in ("marcar", "agendar", "vaga", "horario", "disponibilidade", "consulta")):
            try:
                slots = await asyncio.to_thread(_get_demo_service_slots, selected_service["name"])
            except Exception:
                logger.exception("Falha ao consultar horários fictícios da especialidade %s", selected_service["name"])
                raise HTTPException(
                    status_code=503,
                    detail="Não foi possível consultar os horários fictícios. Verifique a tabela grade_horarios_livres no Supabase.",
                ) from None
            if not slots:
                return AssistantReply(
                    intent="services",
                    reply=(f"Encontrei {selected_service['name']}, mas não há horários fictícios livres para ela na base agora. "
                           "Você pode escolher outra especialidade ou unidade. Nenhum agendamento foi criado."),
                    actions=["Consultas", "Exames", "Reabilitação"],
                )
            options = [
                f"Escolher { _format_appointment_datetime(row['data_hora_slot']) } — {row['unidade_saude']}"
                for row in slots
            ]
            return AssistantReply(
                intent="services",
                reply=(f"Horários fictícios encontrados para {selected_service['name']}. Escolha uma opção para simular a seleção; "
                       "isso não reserva nem cria um agendamento real:"),
                actions=options,
            )
        return AssistantReply(
            intent="services",
            reply=(f"{selected_service['name']}: {selected_service['description']} "
                   "Posso mostrar horários fictícios para esta especialidade."),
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

    if not is_appointment_lookup and any(term in text for term in ("ver servico", "quais servicos", "servicos disponiveis", "especialidades disponiveis", "listar servicos")):
        return AssistantReply(
            intent="services",
            reply="Posso filtrar o catálogo por tipo. Qual grupo você quer consultar?",
            actions=["Consultas", "Exames", "Reabilitação"],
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
            f"• {_format_appointment_datetime(row['data_hora_consulta'])} — "
            f"{row['especialidade']}, {row['unidade_saude']} (status: {row['status']})"
            for row in appointments
        ]
        return AssistantReply(
            intent="other",
            reply=f"Encontrei {len(appointments)} agendamento(s) fictício(s):\n" + "\n".join(lines),
            actions=[],
        )
    if any(word in text for word in ("servico", "servicos", "especialidade", "ubs", "unidade de saude", "exame", "agendar", "consulta")):
        return AssistantReply(
            intent="services",
            reply="Para eu filtrar, diga a especialidade ou escolha um grupo de serviços.",
            actions=["Consultas", "Exames", "Reabilitação"],
        )
    return AssistantReply(
        intent="other",
        reply="Posso ajudar a encontrar serviços ou orientar sobre confirmação, cancelamento e remarcação.",
        actions=["Ver serviços", "Remarcar", "Cancelar"],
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


def _demo_patient_codes() -> set[str]:
    return {f"TESTE-SCS-{number:03d}" for number in range(1, 101)}


def _load_demo_appointments(
    start: datetime, end: datetime, patient_code: str | None = None
) -> list[dict]:
    """Load appointments belonging only to the allow-listed synthetic patients."""
    client = get_supabase_client()
    patient_query = client.table("pacientes").select("id,codigo_sintetico")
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

    response = (
        client.table("agendamentos")
        .select(
            "id,paciente_id,unidade_saude,especialidade,tipo_atendimento,"
            "data_hora_consulta,status,risco_noshow_score,risco_noshow_nivel,antecedencia_dias"
        )
        .in_("paciente_id", patient_ids)
        .gte("data_hora_consulta", start.astimezone(timezone.utc).isoformat())
        .lte("data_hora_consulta", end.astimezone(timezone.utc).isoformat())
        .order("data_hora_consulta")
        .limit(1000)
        .execute()
    )
    return _normalize_supabase_rows(response.data, "agendamentos")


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
        "reabilitacao": ("reabilitacao", "fisioterapia", "terapia"),
    }
    for category, terms in category_terms.items():
        if any(_normalize_text(term) in text for term in terms):
            label = {"consultas": "Consultas", "exames": "Exames", "reabilitacao": "Reabilitação"}[category]
            return label, SERVICE_CATEGORIES[category]
    return None


def _get_demo_service_slots(specialty: str) -> list[dict]:
    """Return upcoming slots from synthetic UBS rows only; never reserve them."""
    client = get_supabase_client()
    now = datetime.now(timezone.utc)
    response = (
        client.table("grade_horarios_livres")
        .select("unidade_saude,especialidade,data_hora_slot,origem_vaga")
        .eq("especialidade", specialty)
        .eq("disponivel", True)
        .like("unidade_saude", "TESTE - UBS %")
        .gte("data_hora_slot", now.isoformat())
        .lte("data_hora_slot", (now + timedelta(days=90)).isoformat())
        .order("data_hora_slot")
        .limit(3)
        .execute()
    )
    return _normalize_supabase_rows(response.data, "grade_horarios_livres")


def _demo_reschedule_options() -> list[str]:
    sao_paulo = timezone(timedelta(hours=-3))
    today = datetime.now(sao_paulo).date()
    options: list[str] = []
    cursor = today + timedelta(days=1)
    while len(options) < 2:
        if cursor.weekday() in {1, 3}:  # terça e quinta, somente opções demonstrativas
            weekday = "Terça-feira" if cursor.weekday() == 1 else "Quinta-feira"
            hour = "14h" if not options else "9h"
            options.append(f"Escolher {weekday}, {cursor:%d/%m} às {hour}")
        cursor += timedelta(days=1)
    return options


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
    by_unit: dict[str, dict[str, int]] = {}
    by_specialty: dict[str, dict[str, int]] = {}
    reused_by_specialty: dict[str, int] = {}
    for row in rows:
        unit_stats = by_unit.setdefault(row["unidade_saude"], {"realizado": 0, "falta": 0})
        specialty_stats = by_specialty.setdefault(
            row["especialidade"], {"realizado": 0, "falta": 0, "cancelado": 0, "total": 0}
        )
        specialty_stats["total"] += 1
        status = row.get("status")
        if status in completed_statuses:
            unit_stats[status] += 1
            specialty_stats[status] += 1
        if status == "cancelado":
            specialty_stats["cancelado"] += 1

    for queue_row in queue_rows:
        if queue_row.get("status_fila") == "realocado":
            specialty = queue_row["especialidade"]
            reused_by_specialty[specialty] = reused_by_specialty.get(specialty, 0) + 1

    absence_by_unit = []
    for unit, counts in sorted(by_unit.items()):
        outcomes = counts["realizado"] + counts["falta"]
        if outcomes:
            absence_by_unit.append({
                "unit": unit,
                "rate_percent": round(counts["falta"] / outcomes * 100, 1),
            })

    by_specialty_rows = []
    for specialty in sorted(set(by_specialty) | set(reused_by_specialty)):
        counts = by_specialty.get(specialty, {"realizado": 0, "falta": 0, "cancelado": 0, "total": 0})
        outcomes = counts["realizado"] + counts["falta"]
        by_specialty_rows.append({
            "specialty": specialty,
            "absence_percent": round(counts["falta"] / outcomes * 100, 1) if outcomes else 0,
            "cancellation_percent": round(counts["cancelado"] / counts["total"] * 100, 1) if counts["total"] else 0,
            "completed": counts["realizado"],
            "reused_slots": reused_by_specialty.get(specialty, 0),
        })

    return {
        "period": {"label": "12 meses anteriores e próximos 30 dias"},
        "indicators": {
            "appointments": len(rows),
            "confirmations": sum(1 for row in rows if row.get("status") == "confirmado"),
            "cancellations": sum(1 for row in rows if row.get("status") == "cancelado"),
            "reused_slots": sum(1 for row in queue_rows if row.get("status_fila") == "realocado"),
        },
        "absence_by_unit": absence_by_unit,
        "by_specialty": by_specialty_rows,
        "demo": True,
        "warning": "Indicadores calculados apenas com os registros sintéticos TESTE-SCS.",
    }

@app.get("/api/no-show/demo")
def demo_no_show_scores():
    now = datetime.now(timezone.utc)
    try:
        rows = _load_demo_appointments(now, now + timedelta(days=90))
    except Exception:
        logger.exception("Falha ao carregar dados fictícios de risco do Supabase")
        raise HTTPException(
            status_code=503,
            detail="Não foi possível carregar os registros fictícios de risco do Supabase.",
        ) from None

    excluded_statuses = {"cancelado", "remarcado", "realizado", "falta"}
    risk_labels = {"alto": "elevada", "medio": "moderada", "médio": "moderada", "baixo": "baixa"}
    items = []
    for row in rows:
        status = row.get("status")
        if status in excluded_statuses:
            continue
        score = row.get("risco_noshow_score")
        band = risk_labels.get(str(row.get("risco_noshow_nivel", "")).casefold())
        if not band and score is not None:
            numeric_score = float(score)
            band = "elevada" if numeric_score >= 0.7 else "moderada" if numeric_score >= 0.4 else "baixa"
        if not band:
            band = "pendente"
        appointment_date = _parse_datetime(row["data_hora_consulta"]).astimezone(timezone(timedelta(hours=-3))).date()
        today = now.astimezone(timezone(timedelta(hours=-3))).date()
        items.append({
            "appointment_code": f"AG-{row['id']}",
            "unit": row["unidade_saude"],
            "specialty": row["especialidade"],
            "days_before": max(0, (appointment_date - today).days),
            "risk_band": band,
            "demo": True,
        })
    items.sort(key=lambda item: (item["risk_band"] != "elevada", item["days_before"]))
    return {
        "items": items[:100],
        "demo": True,
        "warning": "Somente dados sintéticos TESTE-SCS. As faixas são demonstrativas, não previsões validadas.",
    }


def _parse_datetime(value: str | datetime) -> datetime:
    if isinstance(value, datetime):
        parsed = value
    else:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)

