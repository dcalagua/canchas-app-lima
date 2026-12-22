-- FOTOS DE EJEMPLO para las canchas de DEMOSTRACIÓN de QAS (ronda web v4.3).
--
-- SOLO QAS: Supabase "Pichangol" (iuwnpjbxsltgmsybooeg). NUNCA en PCG-PRD.
-- Lo corre el director a mano en el SQL Editor, después del despliegue de v4.3
-- (las fotos las sirve el propio backend en https://pg.ebim.pe/static/brand/fotos/).
--
-- Qué hace: da una galería de 4 fotos a cada cancha `demo_*` según su deporte.
-- En la web salen con la etiqueta "Foto referencial".
--
-- Seguro e IDEMPOTENTE: solo toca ids `demo_%` SIN ninguna foto propia (portada y
-- galería vacías, o con fotos de ejemplo de la marca puestas antes por este script
-- o por la semilla). Una cancha con una foto subida de verdad no se modifica.

begin;

with base as (
  select 'https://pg.ebim.pe/static/brand/fotos/'::text as u
),
galerias (deporte, fotos) as (
  values
    ('futbol',     array['futbol', 'clubhouse', 'recepcion', 'terraza']),
    ('futsal',     array['futbol_2', 'clubhouse', 'recepcion', 'terraza']),
    -- `terraza` tiene un campo de fútbol: en los demás deportes va otra foto en su lugar.
    ('tenis',      array['tenis', 'tenis_2', 'clubhouse', 'recepcion']),
    ('padel',      array['padel', 'padel_2', 'clubhouse', 'recepcion']),
    ('pickleball', array['pickleball', 'clubhouse', 'recepcion']),
    ('basquet',    array['basquet', 'clubhouse', 'recepcion']),
    ('voley',      array['voley', 'clubhouse', 'recepcion'])
),
nuevas as (
  select c.id,
         (select jsonb_agg(b.u || f.nombre || '.webp' order by f.orden)
            from unnest(case c.id
                          -- la segunda cancha de fútbol del mismo local no repite portada
                          when 'demo_arena_f5' then array['futbol_2', 'clubhouse', 'recepcion', 'terraza']
                          when 'demo_bombo_f1' then array['futbol_noche', 'clubhouse', 'recepcion', 'terraza']
                          else g.fotos
                        end) with ordinality as f (nombre, orden)) as fotos
    from public.pichangol_canchas c
    join galerias g on g.deporte = lower(c.deporte)
    cross join base b
   where c.id like 'demo\_%'
     and (coalesce(c.foto_url, '') = '' or c.foto_url like '%/static/brand/%')
     and (c.fotos is null
          or c.fotos::text in ('[]', '', 'null', '""')
          or (jsonb_typeof(c.fotos) = 'array'
              and not exists (select 1
                                from jsonb_array_elements_text(
                                       case when jsonb_typeof(c.fotos) = 'array' then c.fotos else '[]'::jsonb end) as x (url)
                               where x.url not like '%/static/brand/%')))
)
update public.pichangol_canchas c
   set foto_url = n.fotos ->> 0,
       fotos    = n.fotos
  from nuevas n
 where c.id = n.id
   and (c.foto_url is distinct from n.fotos ->> 0 or c.fotos is distinct from n.fotos);

commit;

-- Comprobación: cada cancha demo con su número de fotos y su portada.
select id, deporte, jsonb_array_length(case when jsonb_typeof(fotos) = 'array' then fotos else '[]'::jsonb end) as n_fotos, foto_url
  from public.pichangol_canchas
 where id like 'demo\_%'
 order by id;
