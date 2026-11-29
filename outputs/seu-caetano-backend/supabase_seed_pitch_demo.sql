-- Base sintética ampliada para demonstração do MVP Seu Caetano do Sul.
-- Cria 100 pacientes de teste, cerca de 1.200 agendamentos, vagas, fila e logs.
-- Não apaga tabelas nem altera registros fora dos códigos TESTE-SCS-001 a 100.
-- IMPORTANTE: telefones são marcadores inválidos. NÃO execute workflows que
-- enviem mensagens Z-API/WhatsApp enquanto esta base estiver carregada.
-- Execute apenas no projeto Supabase de desenvolvimento.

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

update public.grade_horarios_livres
set is_demo = true,
    unidade_saude = regexp_replace(unidade_saude, '^TESTE - ', '')
where unidade_saude like 'TESTE - UBS %';

update public.grade_horarios_livres
set tipo_atendimento = case
    when especialidade like 'Exames - %' then 'exame'
    else 'primeira_consulta'
end
where tipo_atendimento is null
  and is_demo is true;

-- 1. Pacientes totalmente fictícios. Os códigos existentes 001-007 são preservados.
insert into public.pacientes
    (codigo_sintetico, nome_primeiro, telefone, faixa_etaria, ocupacao,
     bairro, aceita_vaga_antecipada)
select
    'TESTE-SCS-' || lpad(n::text, 3, '0'),
    'Paciente Demo ' || lpad(n::text, 3, '0'),
    'NAO-ENVIAR-' || lpad(n::text, 4, '0'),
    (array['18-29', '30-44', '45-59', '60+'])[(n * 7 % 4) + 1],
    (array['clt', 'autonomo', 'aposentado', 'outra'])[(n * 5 % 4) + 1],
    (array['Centro', 'Fundacao', 'Nova Gerty', 'Barcelona', 'Prosperidade',
           'Sao Jose', 'Santa Paula', 'Boa Vista', 'Olimpico', 'Ceramica'])[(n * 3 % 10) + 1],
    n % 5 <> 0
from generate_series(1, 100) as series(n)
where not exists (
    select 1 from public.pacientes p
    where p.codigo_sintetico = 'TESTE-SCS-' || lpad(n::text, 3, '0')
);

-- 2. Agendamentos distribuídos por dez unidades, catorze especialidades e
--    aproximadamente nove meses de histórico. Cada paciente recebe dois
--    próximos horários em D-1 e D-7 para a demonstração visual do lembrete.
with catalogs as (
    select
        array['UBS Centro', 'UBS Fundacao',
              'UBS Nova Gerty', 'UBS Barcelona',
              'UBS Prosperidade', 'UBS Sao Jose',
              'UBS Santa Paula', 'UBS Boa Vista',
              'UBS Olimpico', 'UBS Ceramica']::text[] as units,
        array['Clinica geral', 'Pediatria', 'Ginecologia', 'Cardiologia',
              'Ortopedia', 'Oftalmologia', 'Dermatologia', 'Odontologia',
              'Fisioterapia', 'Exames - Laboratorio',
              'Exames - Ultrassonografia', 'Exames - Radiologia',
              'Exames - Mamografia', 'Exames - Eletrocardiograma']::text[] as specialties
), raw as (
    select
        p.id as paciente_id,
        p.codigo_sintetico,
        substring(p.codigo_sintetico from 11)::integer as patient_no,
        p.faixa_etaria,
        p.ocupacao,
        g.i as appointment_no,
        ((substring(p.codigo_sintetico from 11)::integer * 37 + g.i * 53) % 100) as roll,
        (5 + ((substring(p.codigo_sintetico from 11)::integer * 13 + g.i * 17) % 50))::integer as lead_days,
        c.units[((substring(p.codigo_sintetico from 11)::integer + g.i * 3) % 10) + 1] as unidade_saude,
        c.specialties[((substring(p.codigo_sintetico from 11)::integer * 2 + g.i * 5) % 14) + 1] as especialidade,
        case
            when ((substring(p.codigo_sintetico from 11)::integer * 2 + g.i * 5) % 14) + 1 >= 10
                then 'exame'
            when g.i % 3 = 0 then 'retorno'
            else 'primeira_consulta'
        end as tipo_atendimento,
        case
            when g.i < 10 then date_trunc('day', current_timestamp)
                + make_interval(days => -270 + g.i * 30,
                                hours => 8 + (substring(p.codigo_sintetico from 11)::integer % 9))
            when g.i = 10 then current_timestamp + interval '1 day'
                - make_interval(hours => substring(p.codigo_sintetico from 11)::integer % 10)
            else current_timestamp + interval '7 days'
                - make_interval(hours => substring(p.codigo_sintetico from 11)::integer % 10)
        end as data_hora_consulta
    from public.pacientes p
    cross join generate_series(0, 11) as g(i)
    cross join catalogs c
    where p.codigo_sintetico ~ '^TESTE-SCS-[0-9]{3}$'
      and substring(p.codigo_sintetico from 11)::integer between 1 and 100
), scored as (
    select raw.*,
        least(0.950::numeric, greatest(0.050::numeric,
            0.18::numeric
            + case faixa_etaria
                when '18-29' then 0.05::numeric
                when '30-44' then 0.09::numeric
                when '45-59' then 0.14::numeric
                else 0.20::numeric
              end
            + case ocupacao
                when 'clt' then 0.10::numeric
                when 'autonomo' then 0.17::numeric
                when 'aposentado' then 0.04::numeric
                else 0.08::numeric
              end
            + case when lead_days > 30 then 0.12::numeric else 0.03::numeric end
            + (((patient_no * 11 + appointment_no * 7) % 11)::numeric / 100)
        )) as score
    from raw
), labeled as (
    select scored.*,
        case
            when appointment_no >= 10 then
                case when roll < 10 then 'cancelado'
                     when roll < 52 then 'confirmado'
                     else 'pendente' end
            when roll < 8 then 'cancelado'
            when roll < 8 + round(score * 50)::integer then 'falta'
            when roll >= 91 then 'remarcado'
            else 'realizado'
        end as status_demo,
        case when score >= 0.65 then 'alto'
             when score >= 0.42 then 'medio'
             else 'baixo' end as nivel_demo
    from scored
)
insert into public.agendamentos
    (paciente_id, unidade_saude, especialidade, tipo_atendimento,
     data_hora_consulta, data_criacao_agendamento, risco_noshow_score,
     risco_noshow_nivel, status, updated_at)
select
    paciente_id, unidade_saude, especialidade, tipo_atendimento,
    data_hora_consulta,
    data_hora_consulta - make_interval(days => lead_days),
    score, nivel_demo, status_demo, current_timestamp
from labeled l
where not exists (
    select 1 from public.agendamentos a
    where a.paciente_id = l.paciente_id
      and a.unidade_saude = l.unidade_saude
      and a.especialidade = l.especialidade
);

-- 3. Grade demonstrativa: três horários futuros para cada combinação de
--    unidade e especialidade. Algumas vagas representam liberação fictícia.
with catalogs as (
    select
        array['UBS Centro', 'UBS Fundacao',
              'UBS Nova Gerty', 'UBS Barcelona',
              'UBS Prosperidade', 'UBS Sao Jose',
              'UBS Santa Paula', 'UBS Boa Vista',
              'UBS Olimpico', 'UBS Ceramica']::text[] as units,
        array['Clinica geral', 'Pediatria', 'Ginecologia', 'Cardiologia',
              'Ortopedia', 'Oftalmologia', 'Dermatologia', 'Odontologia',
              'Fisioterapia', 'Exames - Laboratorio',
              'Exames - Ultrassonografia', 'Exames - Radiologia',
              'Exames - Mamografia', 'Exames - Eletrocardiograma']::text[] as specialties
), slots as (
    select
        u.unit as unidade_saude,
        s.specialty as especialidade,
        t.appointment_type as tipo_atendimento,
        date_trunc('day', current_timestamp)
            + make_interval(days => (3 + g.slot_no * 3)::integer,
                            hours => (9 + g.slot_no * 2 + t.type_no - 1)::integer) as data_hora_slot,
        case when (u.unit_no + s.specialty_no + g.slot_no) % 5 = 0
             then 'liberada_cancelamento' else 'grade_regular' end as origem_vaga
    from catalogs c
    cross join lateral unnest(c.units) with ordinality as u(unit, unit_no)
    cross join lateral unnest(c.specialties) with ordinality as s(specialty, specialty_no)
    cross join lateral unnest(
        case when s.specialty like 'Exames - %'
             then array['exame']::text[]
             else array['primeira_consulta', 'retorno']::text[]
        end
    ) with ordinality as t(appointment_type, type_no)
    cross join generate_series(0, 2) as g(slot_no)
)
insert into public.grade_horarios_livres
    (unidade_saude, especialidade, tipo_atendimento, data_hora_slot, disponivel, origem_vaga, is_demo)
select unidade_saude, especialidade, tipo_atendimento, data_hora_slot, true, origem_vaga, true
from slots s
where not exists (
    select 1 from public.grade_horarios_livres h
    where h.unidade_saude = s.unidade_saude
      and h.especialidade = s.especialidade
      and h.tipo_atendimento = s.tipo_atendimento
      and h.is_demo is true
      and h.data_hora_slot between current_timestamp - interval '30 days'
                               and current_timestamp + interval '30 days'
);

-- 4. Fila de espera associada a vagas fictícias canceladas, com estados variados
--    para que a visão de ofertas e reaproveitamento tenha exemplos.
with canceled as (
    select a.unidade_saude, a.especialidade,
           row_number() over (order by a.id) as rn
    from public.agendamentos a
    join public.pacientes p on p.id = a.paciente_id
    where p.codigo_sintetico ~ '^TESTE-SCS-[0-9]{3}$'
      and a.status = 'cancelado'
), queue_seed as (
    select
        recipient.id as paciente_id,
        c.unidade_saude,
        c.especialidade,
        c.rn,
        case when c.rn % 20 < 12 then 'aguardando'
             when c.rn % 20 < 15 then 'oferta_enviada'
             when c.rn % 20 < 18 then 'realocado'
             else 'expirado_ou_recusado' end as status_fila,
        case when c.rn % 3 = 0 then 'manha'
             when c.rn % 3 = 1 then 'tarde'
             else 'qualquer' end as preferencia_turno
    from canceled c
    join public.pacientes recipient
      on recipient.codigo_sintetico = 'TESTE-SCS-' ||
         lpad((((c.rn::integer + 36 - 1) % 100) + 1)::text, 3, '0')
)
insert into public.fila_espera
    (paciente_id, unidade_saude, especialidade, prioridade,
     preferencia_turno, status_fila, oferta_enviada_at, created_at)
select
    q.paciente_id, q.unidade_saude, q.especialidade,
    (1 + (q.rn % 5))::integer, q.preferencia_turno, q.status_fila,
    case when q.status_fila in ('oferta_enviada', 'realocado')
         then current_timestamp - make_interval(days => (q.rn % 25)::integer)
         else null end,
    current_timestamp - make_interval(days => (q.rn % 60)::integer)
from queue_seed q
where not exists (
    select 1 from public.fila_espera f
    where f.paciente_id = q.paciente_id
      and f.unidade_saude = q.unidade_saude
      and f.especialidade = q.especialidade
);

-- 5. Eventos anonimizados para confirmação, cancelamento, remarcação,
--    lembretes e predição. Somente os tipos permitidos pelo schema são usados.
with demo_patients as (
    select id, codigo_sintetico
    from public.pacientes
    where codigo_sintetico ~ '^TESTE-SCS-[0-9]{3}$'
), appointment_events as (
    select a.id as agendamento_id, p.codigo_sintetico_paciente,
           a.unidade_saude, a.especialidade, a.risco_noshow_nivel,
           'predicao_calculada'::varchar(40) as tipo_evento,
           a.data_criacao_agendamento as created_at,
           jsonb_build_object('origem', 'seed_pitch_demo',
                              'score', a.risco_noshow_score) as detalhes_json
    from public.agendamentos a
    join (select id, codigo_sintetico as codigo_sintetico_paciente from demo_patients) p
      on p.id = a.paciente_id
    union all
    select a.id, p.codigo_sintetico as codigo_sintetico_paciente,
           a.unidade_saude, a.especialidade, a.risco_noshow_nivel,
           case a.status
             when 'confirmado' then 'confirmado_whatsapp'
             when 'cancelado' then 'cancelado_whatsapp'
             when 'remarcado' then 'remarcado_whatsapp'
           end::varchar(40),
           coalesce(a.updated_at, current_timestamp),
           jsonb_build_object('origem', 'seed_pitch_demo')
    from public.agendamentos a
    join demo_patients p on p.id = a.paciente_id
    where a.status in ('confirmado', 'cancelado', 'remarcado')
    union all
    select a.id, p.codigo_sintetico,
           a.unidade_saude, a.especialidade, a.risco_noshow_nivel,
           case when a.id % 2 = 0 then 'lembrete_d7_enviado'
                else 'lembrete_d1_enviado' end::varchar(40),
           greatest(a.data_criacao_agendamento,
                    a.data_hora_consulta - interval '7 days'),
           jsonb_build_object('origem', 'seed_pitch_demo')
    from public.agendamentos a
    join demo_patients p on p.id = a.paciente_id
    where a.data_hora_consulta < current_timestamp
      and a.status in ('realizado', 'falta')
      and a.id % 3 = 0
), queue_events as (
    select null::bigint as agendamento_id,
           p.codigo_sintetico as codigo_sintetico_paciente,
           f.unidade_saude, f.especialidade, null::varchar(15) as risco_noshow_nivel,
           case f.status_fila
             when 'oferta_enviada' then 'vaga_ofertada_fila'
             when 'realocado' then 'vaga_realocada_sucesso'
           end::varchar(40) as tipo_evento,
           coalesce(f.oferta_enviada_at, f.created_at) as created_at,
           jsonb_build_object('origem', 'seed_pitch_demo') as detalhes_json
    from public.fila_espera f
    join demo_patients p on p.id = f.paciente_id
    where f.status_fila in ('oferta_enviada', 'realocado')
), all_events as (
    select * from appointment_events
    union all
    select * from queue_events
)
insert into public.logs_eventos
    (agendamento_id, codigo_sintetico_paciente, unidade_saude,
     especialidade, tipo_evento, risco_noshow_nivel, detalhes_json, created_at)
select e.agendamento_id, e.codigo_sintetico_paciente, e.unidade_saude,
       e.especialidade, e.tipo_evento, e.risco_noshow_nivel,
       e.detalhes_json, e.created_at
from all_events e
where e.tipo_evento is not null
  and not exists (
      select 1 from public.logs_eventos l
      where l.tipo_evento = e.tipo_evento
        and l.unidade_saude = e.unidade_saude
        and l.especialidade = e.especialidade
        and l.codigo_sintetico_paciente = e.codigo_sintetico_paciente
        and l.agendamento_id is not distinct from e.agendamento_id
  );

commit;

-- Ao terminar, confira as quantidades no SQL Editor:
-- select count(*) from public.pacientes where codigo_sintetico like 'TESTE-SCS-%';
-- select count(*) from public.agendamentos a join public.pacientes p on p.id=a.paciente_id where p.codigo_sintetico like 'TESTE-SCS-%';
-- select status_fila, count(*) from public.fila_espera group by status_fila order by status_fila;
-- select tipo_evento, count(*) from public.logs_eventos where codigo_sintetico_paciente like 'TESTE-SCS-%' group by tipo_evento order by tipo_evento;
select
    (select count(*) from public.pacientes
      where codigo_sintetico ~ '^TESTE-SCS-[0-9]{3}$') as pacientes_sinteticos,
    (select count(*) from public.agendamentos a
      join public.pacientes p on p.id = a.paciente_id
      where p.codigo_sintetico ~ '^TESTE-SCS-[0-9]{3}$') as agendamentos_sinteticos,
    (select count(*) from public.fila_espera f
      join public.pacientes p on p.id = f.paciente_id
      where p.codigo_sintetico ~ '^TESTE-SCS-[0-9]{3}$') as registros_fila,
    (select count(*) from public.grade_horarios_livres
      where unidade_saude like 'TESTE - %') as horarios_demo,
    (select count(*) from public.logs_eventos
      where codigo_sintetico_paciente ~ '^TESTE-SCS-[0-9]{3}$') as eventos_sinteticos;
