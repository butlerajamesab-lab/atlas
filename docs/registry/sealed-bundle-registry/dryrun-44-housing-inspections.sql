begin;
do $$ begin
  if (select md5(string_agg(bundle_name||'|'||seal_sha256||'|'||coalesce(supersedes_seal,'')||'|'||coalesce(file_count,0)||'|'||coalesce(total_bytes,0)||'|'||status, ',' order by bundle_name)) from atlas.sealed_bundle_registry where lane='housing') <> 'fc4402fd0d4dd8d69d1e42c697f766b1' or (select count(*) from atlas.sealed_bundle_registry where lane='housing') <> 231
  then raise exception 'the housing rows are not the rows read before this file was written'; end if;
end $$;
create temp table _new on commit drop as
select case v.j when 'WA' then 'wa-housing-2026-12-v' else lower(v.j)||'-housing-federal-2026-12-v' end||v.n n, v.j, 'v'||v.n ver, v.seal, o.bundle_name sup, o.seal_sha256 sups, case v.j when 'US' then 'export.key.us-housing-federal-slices-2026-12 v0.13, rollup block (atlas 703d66d); grades 111/111' else 'export.key.us-housing-inspection-history-2026-12 v0.2 (atlas 703d66d), committed before this build; grades 16/16' end ak, case v.j when 'US' then 'export.bundle_builder.housing_federal_rollup 0.8.0' else 'export.bundle_builder.housing 0.12.0 (module housing_inspection_history.py)' end b, v.fc, v.tb::bigint tb,
 case v.j when 'US' then 'Pins 52 member seals, each with HUD''s December 1, 2026 inspection file. Counts only, members in alphabetical order. U01 to U15 equal the seventh roll-up.' else 'Holds '||v.p||' multifamily properties on HUD''s file of December 1, 2026, up to three inspections each, HUD''s published score with its date and letters. Whether HUD referred any is not in the file. A score with no letter does not say whether hazards were found. Everything outside this layer equals the version before. Never used to rank.' end notes
from (values
('AK',5,'a85fde855979b1f30844d17dfa09df62fa2b49ab7b0b562bba64ee6875e7dab8',8,1256538,'67'),
('AL',5,'4e6b57fc29bfd1d504625e510547c842828ebd22f3a10f887e503afd240e951d',9,4153204,'463'),
('AR',5,'340e4cc3c3aefc9e141714ea483e0d2f4bf06de2044057b2cad22ca1cbc03014',8,3195490,'371'),
('AZ',5,'8793d7bd46b1d7450948138bfd46cd2e68c758a8ad2af6c95eba5bef17ddf746',8,4012414,'240'),
('CA',6,'dab757612454f4d968116b00eb4cf2e43ed74f5435ddb0b368a3d2ffa0660c83',9,26540287,'2,083'),
('CO',5,'9e3207f58821f61e1e391ec5c23ac5a3dcbabd870ff44717eeaa8851f79af3b4',8,4563622,'448'),
('CT',5,'2eb6360fd9fec16c800600e6182ef2e1c404c7f0a9583a12fc5176acc1884842',8,4053566,'424'),
('DC',5,'e8e8968be37f0a826bf7e8c92524661d03f82f956729aca3b4569d3982a614ac',8,2070020,'136'),
('DE',5,'f5d2472a09ceb37a17815f8768c37c43482d34cb3e0e38a8e44f8e8ee9fd3f19',8,1840771,'108'),
('FL',5,'420129fc19bd352e4c6f101656501c1b2c9f5c6b471a9a3d8e3978a2c5751337',8,15523452,'858'),
('GA',5,'1df705821b8a41440f862f99404e6438784ba66dff0ba09a1fb57ca557c802b6',8,9071450,'700'),
('HI',5,'efb26581e9981a26650259b2b37b7dd91c4c4bcd5dc61c4e1595c10bc7e3fb9a',8,1563872,'108'),
('IA',5,'3fa7f772c1aedd6d144cd40ad1b0a68c349f24feb1265911e1d2681be177dcda',8,2625228,'326'),
('ID',5,'4a3470c52329414e94c2cdf5b35d99c9a16771b985f00f0b153946fa13192b95',8,1771551,'151'),
('IL',6,'2321eb00b66357522105ef8ef601a57eaeafd27f50a401fa3778ea21984cc0c8',9,13510787,'1,050'),
('IN',6,'117bac8850fe65445333b1b56d05acaef16a9de437dda925c8b149be9dfb5480',9,4961786,'684'),
('KS',5,'a29b099132dbbac8cd932af54ed13ae399e1a47628e172a0b50643a03238967f',8,2892624,'301'),
('KY',6,'9ebced99083e905ea26081d880074778ffbeb7139651e2edca256a45ca2f9274',9,4041816,'535'),
('LA',5,'0ec713132e2a1adf4db4b06bc772a4a94a2b3e97a3d61a7a4a5898e2895ee190',8,3969233,'412'),
('MA',6,'3d66edbfa8ff76cb9d607fc0bfe671d605a9e0aa1f14506605098adccc11c7bb',9,7086856,'1,088'),
('MD',5,'6cb7c4b3bf06387bc31d51970fefcf4d1934e536c4bcc30bb494b6640fc1edf2',8,6926754,'722'),
('ME',5,'78e0bcfafa9eb7947ddd25e0babdc67491b08af44ae533bd721a64448d3805a8',8,2410996,'271'),
('MI',6,'2fcfe565cd3afaffb4eac2c4d7717bb572125c1ad8bfd9d748115211c5c2ef19',9,7609361,'909'),
('MN',5,'7a0965fc81478828ccc093c00386af58405f3b9201613270478c6a0a39f0bf01',8,5479457,'957'),
('MO',6,'d7ef8b2166f283b854b86995c9f658a3c521cde15e9b36814fa62bacdfba16df',9,5371094,'573'),
('MS',5,'d902132757c768aaa56d67d7a22a13a0bf7466463ddf91fea1b4786fadbc1d4c',8,3221225,'370'),
('MT',5,'17cf34d8876ae9bf08263dcd7a366f86447c359e675a3b344d2b1f307ba143cf',8,1585707,'118'),
('NC',5,'271613f10e211d2f6596db5075385f2ca22e67e6b07aa2723c85af817db7e718',8,8318375,'1,064'),
('ND',5,'aafdd60d884fd7c17c8ec3d3167c279910795d60e58155a4a0484a757673f263',8,1413069,'109'),
('NE',5,'b5a0f8e69c68f39c1c32b16e5a1b6e19615e48aa26591695a9acf7ae4985157d',8,2267704,'239'),
('NH',5,'b11cac1192c39002cbcbb4920042242e9ab2ca34ac6e800cca517f4f574aa7ef',8,2266480,'232'),
('NJ',5,'06e03718a65f7ade772e48d7394cd2691214e2b7fa1f87acb45994e22abf3660',8,8489527,'685'),
('NM',5,'17bff62f0d9bedb2f07c6f313fe6d54110527f2a13ae764152ff7bfd9d6f894a',8,1948336,'163'),
('NV',5,'26fc51e43c6ea1d9d560e3a18ddf2db8b4918b5a2b77148d6620ba091fa50a8e',8,2311176,'106'),
('NY',6,'318600e71673830e4ec7c44b1f5cfe16bbfc2b4a7450f9f10d7fcf58245a2b68',9,31267154,'1,425'),
('OH',7,'6af6d6c5c7d2ff75395dbf6d3608fff7abe163c8bdf77ee6e25716946e1e9a82',10,12083531,'1,445'),
('OK',5,'b9c56e53c027ce81d9deafb01bfcfdb0dfa6d488f3e75da6d6f4a1fd54e94cde',8,3004416,'304'),
('OR',5,'965b026004bcc3b1fbaf28745236241a75bcad4350969c5b7703e7370527f971',8,3622299,'407'),
('PA',7,'8f74fc000eb48a1a17a8c6688ced4da713c33e896120d647b7afb3c641fe6718',9,12191807,'1,013'),
('PR',5,'0262cf9f68745755e62e9a745b0562772d1a1bdb2b57ee6dddff288c52f3b94e',8,1796781,'196'),
('RI',5,'555b80c5807df7da1ca99d7080fac2c802a214c4b8fad8fb0d10a3da10731ac0',8,2232639,'248'),
('SC',5,'e0762d746526bf3729296a8938357ba876565c7fcab149bc8f25d1e3e2f04f92',8,4367349,'472'),
('SD',5,'2a2d1da456ab8112e31a8bf9789c6c55775aad21f0ae27a568f2e7e131c34497',8,1791497,'189'),
('TN',5,'431df1d4f0101b347d3ea7b64092f139633af59c2be4bf1ef1075cbc330253c4',8,5548661,'683'),
('TX',6,'bffcff8f22d9ff029275d3fed4c53bf4d92c737d55499487f5e45700c506dcaf',9,13341648,'1,501'),
('UT',5,'97a74aca43a3bc8a218d7a1be324a6cb3cec63c3ccbc1c1394a4fd2098dce985',8,2103139,'173'),
('VA',5,'a6bccde888ce2028880f7ff2ce25bf107f494cd734f9d55758ce44fa56cdcedf',8,6522804,'656'),
('VT',5,'840e42e6b201fdc0c7dc3f0b9e98d21ec99d07bde88ff745ba301fd3eca6a22a',8,1575253,'150'),
('WI',5,'8c4c2a6412c782708fa6b4d4981becf315560bf7db466cabe3b3b32a845b8ff0',8,5128746,'731'),
('WV',5,'935dd466d3dd1f827eb3ebd16a48e4d3bca327e722ea3134041d7b00637c37da',8,2180167,'222'),
('WY',5,'cd4fb39136566c8d440865b8fe951173d44bd978eaf7980882e698943ee6f3f9',8,1133001,'71'),
('WA',8,'1cc178961402c4b451f85dc15dffce2084701220d71d6b7a43e7d8b2abb57d7f',31,294532542,'520'),
('US',8,'9c24b79d5a0c9d8c32d11be5f06dcf8bf3f2e30beb80dc25649d9c71af0dd07d',24,461871,'')) v(j,n,seal,fc,tb,p) join atlas.sealed_bundle_registry o on o.bundle_name=case v.j when 'WA' then 'wa-housing-2026-12-v' else lower(v.j)||'-housing-federal-2026-12-v' end||(v.n-1) and o.status='current' and o.lane='housing';
create temp table _rest on commit drop as select (select md5(string_agg(t::text, ',' order by lane, bundle_name)) from atlas.sealed_bundle_registry t where (lane='housing') is not true or bundle_name not in (select n from _new union select sup from _new)) as h;
update atlas.sealed_bundle_registry o set status='superseded' from _new v where o.bundle_name=v.sup and o.seal_sha256=v.sups and o.status='current' and o.lane='housing';
insert into atlas.sealed_bundle_registry (bundle_name,lane,jurisdiction,version_label,seal_sha256,supersedes_bundle,supersedes_seal,status,answer_key,builder,storage_project,storage_bucket,storage_prefix,file_count,total_bytes,read_back_at,read_back_note,notes)
select n,'housing',j,ver,seal,sup,sups,'current',ak,b,'wepxlinwbjrkqdzkqpar','luminari-project-archive','files/export-format/bundles/'||n||'/',fc,tb,'2026-12-23T07:53:09Z'::timestamptz,'Archive thread stored and downloaded again every file; all sha256 equal and seals recomputed. Housing lane rechecked names and sizes in the bucket listing.',notes from _new;
do $$ begin
  if (select md5(string_agg(concat_ws('|',bundle_name,jurisdiction,version_label,seal_sha256,supersedes_bundle,supersedes_seal,answer_key,builder,file_count,total_bytes,read_back_note,notes), E'\n' order by bundle_name collate "C")) from atlas.sealed_bundle_registry where bundle_name in (select n from _new) and status='current') is distinct from '71329017559d7a6394ac426ca9c29ca8'
     or (select count(*) from atlas.sealed_bundle_registry o join _new v on o.bundle_name=v.sup and o.seal_sha256=v.sups and o.status='superseded') <> 53
     or (select h from _rest) is distinct from (select md5(string_agg(t::text, ',' order by lane, bundle_name)) from atlas.sealed_bundle_registry t where (lane='housing') is not true or bundle_name not in (select n from _new union select sup from _new))
     or (select count(*) from atlas.sealed_bundle_registry where lane='housing') <> 284 or (select count(*) from atlas.sealed_bundle_registry where lane='housing' and status='current') <> 53
  then raise exception 'housing registry rows do not match the intended rows'; end if;
end $$;
select count(*) n, count(*) filter (where status='current') cur, md5(string_agg(bundle_name||'|'||seal_sha256||'|'||coalesce(supersedes_seal,'')||'|'||coalesce(file_count,0)||'|'||coalesce(total_bytes,0)||'|'||status, ',' order by bundle_name)) fp from atlas.sealed_bundle_registry where lane='housing';
rollback;
