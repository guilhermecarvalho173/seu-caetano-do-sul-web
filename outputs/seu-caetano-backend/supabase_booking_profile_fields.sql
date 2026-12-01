-- Campos de perfil do formulário de marcação do protótipo.
-- Execute no SQL Editor do Supabase antes de publicar o backend atualizado.
-- Mantém apenas opções sintéticas e permite repetir a migração com segurança.

begin;

alter table public.agendamentos
    add column if not exists trabalha_horario_comercial varchar(25);

alter table public.agendamentos
    drop constraint if exists agendamentos_vinculo_trabalho_check;
alter table public.agendamentos
    add constraint agendamentos_vinculo_trabalho_check
    check (vinculo_trabalho is null or vinculo_trabalho in (
        'CLT', 'Autônomo/Informal', 'Desempregado', 'Aposentado',
        'Estudante', 'Outra', 'Prefiro não informar'
    ));

alter table public.agendamentos
    drop constraint if exists agendamentos_horario_comercial_check;
alter table public.agendamentos
    add constraint agendamentos_horario_comercial_check
    check (trabalha_horario_comercial is null or trabalha_horario_comercial in (
        'Sim', 'Não', 'Prefiro não informar'
    ));

create or replace function public.demo_book_slot_pipeline(
    p_patient_code text,
    p_slot_id bigint,
    p_previous_appointment_id bigint,
    p_work_link text,
    p_family_reminders boolean,
    p_expected_specialty text,
    p_expected_type text,
    p_expected_unit text,
    p_trabalha_horario_comercial text
)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
    v_result jsonb;
    v_appointment_id bigint;
    v_previous public.agendamentos%rowtype;
    v_work_link text;
    v_family_reminders boolean;
    v_commercial_schedule text;
begin
    if p_previous_appointment_id is null and p_work_link is null then
        raise exception 'Informe a ocupação do novo agendamento';
    end if;
    if p_work_link is not null and p_work_link not in (
        'CLT', 'Autônomo/Informal', 'Desempregado', 'Aposentado',
        'Estudante', 'Outra', 'Prefiro não informar'
    ) then
        raise exception 'Ocupação inválida';
    end if;
    if p_trabalha_horario_comercial is not null and p_trabalha_horario_comercial not in (
        'Sim', 'Não', 'Prefiro não informar'
    ) then
        raise exception 'Resposta de horário comercial inválida';
    end if;
    if p_previous_appointment_id is null
       and p_work_link in ('CLT', 'Autônomo/Informal')
       and p_trabalha_horario_comercial is null then
        raise exception 'Informe se trabalha em horário comercial';
    end if;

    if p_previous_appointment_id is not null then
        select * into v_previous
        from public.agendamentos
        where id = p_previous_appointment_id;
        if not found then
            raise exception 'Agendamento anterior não encontrado';
        end if;
    end if;

    -- A função original valida paciente, vaga livre e transaciona o agendamento.
    v_result := public.demo_book_slot(p_patient_code, p_slot_id, p_previous_appointment_id);
    if v_result->>'specialty' <> p_expected_specialty
       or v_result->>'appointment_type' <> p_expected_type
       or v_result->>'unit' <> p_expected_unit then
        raise exception 'Os filtros escolhidos não correspondem ao horário selecionado';
    end if;

    v_appointment_id := (v_result->>'appointment_id')::bigint;
    v_work_link := coalesce(p_work_link, v_previous.vinculo_trabalho, 'Outra');
    v_family_reminders := coalesce(p_family_reminders, v_previous.contato_familiar, false);
    v_commercial_schedule := coalesce(
        p_trabalha_horario_comercial,
        v_previous.trabalha_horario_comercial
    );
    update public.agendamentos
    set vinculo_trabalho = v_work_link,
        contato_familiar = v_family_reminders,
        trabalha_horario_comercial = v_commercial_schedule,
        updated_at = now()
    where id = v_appointment_id;

    return v_result || jsonb_build_object(
        'vinculo_trabalho', v_work_link,
        'contato_familiar', v_family_reminders,
        'trabalha_horario_comercial', v_commercial_schedule
    );
end;
$$;

revoke all on function public.demo_book_slot_pipeline(
    text, bigint, bigint, text, boolean, text, text, text, text
) from public;
grant execute on function public.demo_book_slot_pipeline(
    text, bigint, bigint, text, boolean, text, text, text, text
) to service_role;

commit;
