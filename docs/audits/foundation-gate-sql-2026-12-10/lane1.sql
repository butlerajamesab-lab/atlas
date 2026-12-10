
with r as (
 select stream_id, "offset", 'cms_fire_safety_deficiency|'||coalesce(btrim(payload->>'cms_certification_number_ccn'),'')||'|'||coalesce(btrim(payload->>'survey_date'),'')||'|'||coalesce(btrim(payload->>'deficiency_prefix'),'')||'|'||coalesce(btrim(payload->>'deficiency_tag_number'),'') k, btrim(payload->>'survey_date') d, btrim(payload->>'state') p, (coalesce(btrim(payload->>'cms_certification_number_ccn'),'')='' or coalesce(btrim(payload->>'survey_date'),'')='' or coalesce(btrim(payload->>'deficiency_prefix'),'')='' or coalesce(btrim(payload->>'deficiency_tag_number'),'')='') or (coalesce(btrim(payload->>'cms_certification_number_ccn'),'')='' and coalesce(btrim(payload->>'survey_date'),'')='' and coalesce(btrim(payload->>'deficiency_prefix'),'')='' and coalesce(btrim(payload->>'deficiency_tag_number'),'')='') kmiss
 from public.signal_events where stream_id in ('cms_nh_fire_safety_deficiencies_national','cms_nh_fire_safety_deficiencies') 
), c as (
 select *, case when d is null or d='' then null when d ~ '^\d{4}-\d{2}-\d{2}([T ][0-9:.]+(Z|[+-]\d{2}:?\d{2})?)?$' then left(d,10) end d10,
   upper(substring(p from '^(?:us_state_)?([A-Za-z]{2})$')) pc from r
), v as (
 select *, case when d10 is not null
   and substr(d10,1,4)::int >= 1 and substr(d10,6,2)::int between 1 and 12
   and substr(d10,9,2)::int between 1 and extract(day from (make_date(greatest(substr(d10,1,4)::int,1), least(greatest(substr(d10,6,2)::int,1),12), 1) + interval '1 month' - interval '1 day'))::int
   then d10 end dv from c
), g as (
 select *, case
   when kmiss then 'record_key_incomplete'
   when d is null or d='' then 'no_source_date'
   when dv is null then 'source_date_invalid'
   when dv > '2026-12-10' then 'source_date_after_as_of'
   when p is null or p='' then 'no_place'
   when pc is null or pc not in ('AL','AK','AZ','AR','CA','CO','CT','DE','FL','GA','HI','ID','IL','IN','IA','KS','KY','LA','ME','MD','MA','MI','MN','MS','MO','MT','NE','NV','NH','NJ','NM','NY','NC','ND','OH','OK','OR','PA','RI','SC','SD','TN','TX','UT','VT','VA','WA','WV','WI','WY','DC','PR','GU','VI','AS','MP') then 'place_not_in_registry'
   end hold from v
), dd as (
 select *, case when hold is null and row_number() over (partition by (hold is null), k order by stream_id, "offset") > 1 then 'duplicate' else hold end final from g
)

select json_build_object(
 'lane', 'cms_fire_safety_deficiency',
 'by_stream_final', (select json_object_agg(x, n) from (select stream_id||':'||coalesce(final,'admitted') x, count(*) n from dd group by 1) q),
 'admitted_by_place', (select json_object_agg(pc, n) from (select pc, count(*) n from dd where final is null group by 1 order by 1) q),
 'admitted_date_min', (select min(dv) from dd where final is null),
 'admitted_date_max', (select max(dv) from dd where final is null),
 'place_not_in_registry_values', (select json_object_agg(coalesce(p,'(null)'), n) from (select p, count(*) n from dd where final='place_not_in_registry' group by 1 order by 2 desc limit 15) q),
 'invalid_date_examples', (select json_agg(d) from (select distinct d from dd where final='source_date_invalid' limit 5) q)
) j