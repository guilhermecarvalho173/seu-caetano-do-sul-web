-- Migração do chat demonstrativo: unidades limpas, segmentação por tipo e mutações transacionais.
-- Execute no Supabase SQL Editor. Dados sintéticos são marcados com is_demo;
-- RPCs só permitem pacientes TESTE-SCS-001..100 e vagas is_demo=true.

begin;

alter table public.grade_horarios_livres
    add column if not exists tipo_atendimento varchar(20);
alter table public.grade_horarios_livres
    add column if not exists is_demo boolean not null default false;

do $$
begin
    if not exists (
        select 1 from pg_constraint
        where conname = 'grade_horarios_livres_tipo_atendimento_check'
          and conrelid = 'public.grade_horarios_livres'::regclass
    ) then
        alter table public.grade_horarios_livres
            add constraint grade_horarios_livres_tipo_atendimento_check
            check (tipo_atendimento is null or tipo_atendimento in
                   ('primeira_consulta', 'retorno', 'exame'));
    end if;
end $$;

-- Marca e renomeia apenas as unidades sintéticas antigas com prefixo TESTE.
update public.grade_horarios_livres
set is_demo = true,
    unidade_saude = regexp_replace(unidade_saude, '^TESTE - ', '')
where unidade_saude like 'TESTE - UBS %';

update public.agendamentos a
set unidade_saude = regexp_replace(a.unidade_saude, '^TESTE - ', '')
from public.pacientes p
where p.id = a.paciente_id
  and p.codigo_sintetico ~ '^TESTE-SCS-[0-9]{3}$'
  and substring(p.codigo_sintetico from 11)::integer between 1 and 100
  and a.unidade_saude like 'TESTE - UBS %';

update public.fila_espera f
set unidade_saude = regexp_replace(f.unidade_saude, '^TESTE - ', '')
from public.pacientes p
where p.id = f.paciente_id
  and p.codigo_sintetico ~ '^TESTE-SCS-[0-9]{3}$'
  and substring(p.codigo_sintetico from 11)::integer between 1 and 100
  and f.unidade_saude like 'TESTE - UBS %';

update public.logs_eventos
set unidade_saude = regexp_replace(unidade_saude, '^TESTE - ', '')
where codigo_sintetico_paciente ~ '^TESTE-SCS-[0-9]{3}$'
  and substring(codigo_sintetico_paciente from 11)::integer between 1 and 100
  and unidade_saude like 'TESTE - UBS %';

-- Classifica horários sintéticos antigos. Horários reais permanecem intocados.
update public.grade_horarios_livres
set tipo_atendimento = case
    when especialidade like 'Exames - %' then 'exame'
    else 'primeira_consulta'
end
where tipo_atendimento is null
  and is_demo is true;

create or replace function public.demo_book_slot(
    p_patient_code text,
    p_slot_id bigint,
    p_previous_appointment_id bigint default null
)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
    v_patient_id bigint;
    v_slot public.grade_horarios_livres%rowtype;
    v_previous public.agendamentos%rowtype;
    v_new_appointment_id bigint;
    v_waitlist_id bigint;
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

    select * into v_slot
    from public.grade_horarios_livres
    where id = p_slot_id
      and is_demo is true
      and tipo_atendimento in ('primeira_consulta', 'retorno', 'exame')
      and disponivel is true
      and data_hora_slot > now()
    for update;
    if not found then
        raise exception 'Horário sintético indisponível';
    end if;

    if p_previous_appointment_id is not null then
        select * into v_previous
        from public.agendamentos
        where id = p_previous_appointment_id
          and paciente_id = v_patient_id
          and status in ('pendente', 'aguardando_resposta', 'confirmado')
        for update;
        if not found then
            raise exception 'Agendamento sintético não encontrado ou não pode ser remarcado';
        end if;
        if v_previous.especialidade <> v_slot.especialidade
           or v_previous.tipo_atendimento <> v_slot.tipo_atendimento then
            raise exception 'A remarcação deve manter especialidade e tipo de atendimento';
        end if;
    end if;

    update public.grade_horarios_livres
    set disponivel = false
    where id = p_slot_id and disponivel is true;
    if not found then
        raise exception 'Horário sintético acabou de ser ocupado';
    end if;

    if p_previous_appointment_id is not null then
        update public.agendamentos
        set status = 'remarcado', updated_at = now()
        where id = v_previous.id;

        update public.grade_horarios_livres
        set disponivel = true, origem_vaga = 'liberada_cancelamento'
        where unidade_saude = v_previous.unidade_saude
          and especialidade = v_previous.especialidade
          and tipo_atendimento = v_previous.tipo_atendimento
          and data_hora_slot = v_previous.data_hora_consulta;
        if not found then
            insert into public.grade_horarios_livres
                (unidade_saude, especialidade, tipo_atendimento,
                 data_hora_slot, disponivel, origem_vaga, is_demo)
            values
                (v_previous.unidade_saude, v_previous.especialidade,
                 v_previous.tipo_atendimento, v_previous.data_hora_consulta,
                 true, 'liberada_cancelamento', true);
        end if;

        with next_waiter as (
            select f.id
            from public.fila_espera f
            join public.pacientes p on p.id = f.paciente_id
            where p.codigo_sintetico ~ '^TESTE-SCS-[0-9]{3}$'
              and substring(p.codigo_sintetico from 11)::integer between 1 and 100
              and f.unidade_saude = v_previous.unidade_saude
              and f.especialidade = v_previous.especialidade
              and f.status_fila = 'aguardando'
            order by f.prioridade desc, f.created_at asc
            limit 1
            for update of f
        )
        update public.fila_espera f
        set status_fila = 'oferta_enviada', oferta_enviada_at = now()
        from next_waiter w
        where f.id = w.id
        returning f.id into v_waitlist_id;
    end if;

    insert into public.agendamentos
        (paciente_id, unidade_saude, especialidade, tipo_atendimento,
         data_hora_consulta, data_criacao_agendamento, status, updated_at)
    values
        (v_patient_id, v_slot.unidade_saude, v_slot.especialidade,
         v_slot.tipo_atendimento, v_slot.data_hora_slot, now(), 'pendente', now())
    returning id into v_new_appointment_id;

    return jsonb_build_object(
        'appointment_id', v_new_appointment_id,
        'previous_appointment_id', p_previous_appointment_id,
        'unit', v_slot.unidade_saude,
        'specialty', v_slot.especialidade,
        'appointment_type', v_slot.tipo_atendimento,
        'appointment_at', v_slot.data_hora_slot,
        'waitlist_offer_created', v_waitlist_id is not null
    );
end;
$$;

create or replace function public.demo_cancel_appointment(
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
    v_waitlist_id bigint;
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

    select * into v_appointment
    from public.agendamentos
    where id = p_appointment_id
      and paciente_id = v_patient_id
      and status in ('pendente', 'aguardando_resposta', 'confirmado')
    for update;
    if not found then
        raise exception 'Agendamento sintético não encontrado ou já encerrado';
    end if;

    update public.agendamentos
    set status = 'cancelado', updated_at = now()
    where id = v_appointment.id;

    update public.grade_horarios_livres
    set disponivel = true, origem_vaga = 'liberada_cancelamento'
    where unidade_saude = v_appointment.unidade_saude
      and especialidade = v_appointment.especialidade
      and tipo_atendimento = v_appointment.tipo_atendimento
      and data_hora_slot = v_appointment.data_hora_consulta;
    if not found then
        insert into public.grade_horarios_livres
            (unidade_saude, especialidade, tipo_atendimento,
             data_hora_slot, disponivel, origem_vaga, is_demo)
        values
            (v_appointment.unidade_saude, v_appointment.especialidade,
             v_appointment.tipo_atendimento, v_appointment.data_hora_consulta,
             true, 'liberada_cancelamento', true);
    end if;

    with next_waiter as (
        select f.id
        from public.fila_espera f
        join public.pacientes p on p.id = f.paciente_id
        where p.codigo_sintetico ~ '^TESTE-SCS-[0-9]{3}$'
          and substring(p.codigo_sintetico from 11)::integer between 1 and 100
          and f.unidade_saude = v_appointment.unidade_saude
          and f.especialidade = v_appointment.especialidade
          and f.status_fila = 'aguardando'
        order by f.prioridade desc, f.created_at asc
        limit 1
        for update of f
    )
    update public.fila_espera f
    set status_fila = 'oferta_enviada', oferta_enviada_at = now()
    from next_waiter w
    where f.id = w.id
    returning f.id into v_waitlist_id;

    return jsonb_build_object(
        'appointment_id', v_appointment.id,
        'status', 'cancelado',
        'released_slot', true,
        'waitlist_offer_created', v_waitlist_id is not null
    );
end;
$$;

revoke all on function public.demo_book_slot(text, bigint, bigint) from public;
revoke all on function public.demo_cancel_appointment(text, bigint) from public;
grant execute on function public.demo_book_slot(text, bigint, bigint) to service_role;
grant execute on function public.demo_cancel_appointment(text, bigint) to service_role;

commit;
