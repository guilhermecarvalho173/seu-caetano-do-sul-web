-- Complemento aditivo para reproduzir o fluxo de atendimento da pipeline.
-- Execute no SQL Editor do projeto Supabase de demonstração. Não apaga dados.
-- A função só pode marcar horários is_demo e usa o paciente configurado no backend.

begin;

alter table public.agendamentos
    add column if not exists vinculo_trabalho varchar(40);
alter table public.agendamentos
    add column if not exists contato_familiar boolean not null default false;

do $$
begin
    if not exists (
        select 1 from pg_constraint
        where conname = 'agendamentos_vinculo_trabalho_check'
          and conrelid = 'public.agendamentos'::regclass
    ) then
        alter table public.agendamentos
            add constraint agendamentos_vinculo_trabalho_check
            check (vinculo_trabalho is null or vinculo_trabalho in
                   ('CLT', 'Autônomo/Informal', 'Desempregado', 'Aposentado', 'Estudante', 'Outra'));
    end if;
end $$;

-- Amplia a grade para horários de manhã, tarde, após as 17h e sábado.
-- São horários sintéticos para os próximos 18 dias, como na pipeline; sem domingos e sem duplicatas.
with catalogs as (
    select
        array['UBS Centro', 'UBS Fundacao', 'UBS Nova Gerty', 'UBS Barcelona',
              'UBS Prosperidade', 'UBS Sao Jose', 'UBS Santa Paula', 'UBS Boa Vista',
              'UBS Olimpico', 'UBS Ceramica']::text[] as units,
        array['Clinica geral', 'Pediatria', 'Ginecologia', 'Cardiologia',
              'Ortopedia', 'Oftalmologia', 'Dermatologia', 'Odontologia',
              'Fisioterapia', 'Exames - Laboratorio', 'Exames - Ultrassonografia',
              'Exames - Radiologia', 'Exames - Mamografia',
              'Exames - Eletrocardiograma']::text[] as specialties
), combos as (
    select u.unit, s.specialty, t.appointment_type
    from catalogs c
    cross join lateral unnest(c.units) as u(unit)
    cross join lateral unnest(c.specialties) as s(specialty)
    cross join lateral unnest(
        case when s.specialty like 'Exames - %'
             then array['exame']::text[]
             else array['primeira_consulta', 'retorno']::text[] end
    ) as t(appointment_type)
), days as (
    select current_date + day_no as slot_day
    from generate_series(2, 19) as d(day_no)
), schedule as (
    select c.unit, c.specialty, c.appointment_type,
           timezone('America/Sao_Paulo',
               d.slot_day::timestamp + make_interval(hours => times.hour, mins => times.minute)
           ) as slot_at
    from combos c
    cross join days d
    cross join lateral (
        select * from (values (8, 30), (10, 30), (14, 0), (17, 30)) as weekday_slots(hour, minute)
        where extract(isodow from d.slot_day) between 1 and 5
        union all
        select * from (values (9, 0), (11, 0)) as saturday_slots(hour, minute)
        where extract(isodow from d.slot_day) = 6
    ) as times
)
insert into public.grade_horarios_livres
    (unidade_saude, especialidade, tipo_atendimento, data_hora_slot,
     disponivel, origem_vaga, is_demo)
select s.unit, s.specialty, s.appointment_type, s.slot_at,
       true, 'grade_regular', true
from schedule s
where s.slot_at > now()
  and not exists (
      select 1 from public.grade_horarios_livres h
      where h.unidade_saude = s.unit
        and h.especialidade = s.specialty
        and h.tipo_atendimento = s.appointment_type
        and h.data_hora_slot = s.slot_at
        and h.is_demo is true
  )
on conflict do nothing;

create or replace function public.demo_book_slot_pipeline(
    p_patient_code text,
    p_slot_id bigint,
    p_previous_appointment_id bigint,
    p_work_link text,
    p_family_reminders boolean,
    p_expected_specialty text,
    p_expected_type text,
    p_expected_unit text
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
begin
    if p_previous_appointment_id is null and p_work_link is null then
        raise exception 'Informe o vínculo de trabalho do novo agendamento';
    end if;
    if p_work_link is not null and p_work_link not in ('CLT', 'Autônomo/Informal', 'Desempregado', 'Aposentado', 'Estudante', 'Outra') then
        raise exception 'Vínculo de trabalho inválido';
    end if;

    -- A função original valida paciente, vaga livre e transaciona o agendamento.
    v_result := public.demo_book_slot(p_patient_code, p_slot_id, p_previous_appointment_id);
    if v_result->>'specialty' <> p_expected_specialty
       or v_result->>'appointment_type' <> p_expected_type
       or v_result->>'unit' <> p_expected_unit then
        raise exception 'Os filtros escolhidos não correspondem ao horário selecionado';
    end if;

    v_appointment_id := (v_result->>'appointment_id')::bigint;
    if p_previous_appointment_id is not null then
        select * into v_previous
        from public.agendamentos
        where id = p_previous_appointment_id;
        if not found then
            raise exception 'Agendamento anterior não encontrado';
        end if;
    end if;
    v_work_link := coalesce(p_work_link, v_previous.vinculo_trabalho, 'Outra');
    v_family_reminders := coalesce(p_family_reminders, v_previous.contato_familiar, false);
    update public.agendamentos
    set vinculo_trabalho = v_work_link,
        contato_familiar = v_family_reminders,
        updated_at = now()
    where id = v_appointment_id;

    return v_result || jsonb_build_object(
        'vinculo_trabalho', v_work_link,
        'contato_familiar', v_family_reminders
    );
end;
$$;

create or replace function public.demo_confirm_appointment(
    p_patient_code text,
    p_appointment_id bigint
)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
    v_patient_id bigint;
    v_appointment public.agendamentos%rowtype;
begin
    if p_patient_code !~ '^TESTE-SCS-[0-9]{3}$'
       or substring(p_patient_code from 11)::integer not between 1 and 100 then
        raise exception 'Código de paciente sintético inválido';
    end if;

    select id into v_patient_id
    from public.pacientes
    where codigo_sintetico = p_patient_code
    for update;
    if v_patient_id is null then
        raise exception 'Paciente sintético não encontrado';
    end if;

    update public.agendamentos
    set status = 'confirmado', updated_at = now()
    where id = p_appointment_id
      and paciente_id = v_patient_id
      and status in ('pendente', 'aguardando_resposta')
    returning * into v_appointment;
    if not found then
        raise exception 'Agendamento sintético não encontrado ou já encerrado';
    end if;

    return jsonb_build_object('appointment_id', v_appointment.id, 'status', v_appointment.status);
end;
$$;

revoke all on function public.demo_book_slot_pipeline(text, bigint, bigint, text, boolean, text, text, text) from public;
revoke all on function public.demo_confirm_appointment(text, bigint) from public;
grant execute on function public.demo_book_slot_pipeline(text, bigint, bigint, text, boolean, text, text, text) to service_role;
grant execute on function public.demo_confirm_appointment(text, bigint) to service_role;

commit;
