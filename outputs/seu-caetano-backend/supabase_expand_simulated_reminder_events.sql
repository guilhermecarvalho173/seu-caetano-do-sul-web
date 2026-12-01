-- Amplia tipo_evento para registrar todas as janelas da cadência demonstrativa.
-- Preserva a expressão já existente do check e acrescenta os seis novos eventos.
-- Execute no SQL Editor do Supabase antes da próxima execução do workflow n8n.

begin;

do $$
declare
    existing_definition text;
    existing_expression text;
begin
    select pg_get_constraintdef(oid)
      into existing_definition
    from pg_constraint
    where conname = 'logs_eventos_tipo_evento_check'
      and conrelid = 'public.logs_eventos'::regclass;

    if existing_definition is null then
        raise exception 'A restrição logs_eventos_tipo_evento_check não foi encontrada';
    end if;

    existing_expression := substring(existing_definition from '^CHECK \((.*)\)$');
    if existing_expression is null then
        raise exception 'Não foi possível preservar a definição atual da restrição: %', existing_definition;
    end if;

    alter table public.logs_eventos
        drop constraint logs_eventos_tipo_evento_check;

    execute format(
        'alter table public.logs_eventos add constraint logs_eventos_tipo_evento_check check ((%s) or tipo_evento::text = any (%L::text[]))',
        existing_expression,
        array[
            'lembrete_d21_simulado',
            'lembrete_d14_simulado',
            'lembrete_d10_simulado',
            'lembrete_d5_simulado',
            'lembrete_d3_simulado',
            'lembrete_d2_simulado'
        ]::text
    );
end $$;

commit;
