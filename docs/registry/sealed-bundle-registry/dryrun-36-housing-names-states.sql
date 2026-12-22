begin;
do $$ begin
  if (select md5(string_agg(bundle_name||'|'||seal_sha256||'|'||coalesce(supersedes_seal,'')||'|'||coalesce(file_count,0)||'|'||coalesce(total_bytes,0)||'|'||status, ',' order by bundle_name)) from atlas.sealed_bundle_registry where lane='housing') <> '635bd3ccd0ee2ec2d8c70825dd336e3d' or (select count(*) from atlas.sealed_bundle_registry where lane='housing') <> 162
  then raise exception 'the housing rows are not the rows read before this file was written'; end if;
end $$;
create temp table _rest on commit drop as select md5(string_agg(t::text, ',' order by lane, bundle_name)) as h from atlas.sealed_bundle_registry t where not (lane='housing' and bundle_name ~ '^[a-z]{2}-housing-federal-2026-12-v4$' and bundle_name !~ '^us-') and not (lane='housing' and bundle_name ~ '^[a-z]{2}-housing-federal-2026-12-v3$' and bundle_name !~ '^us-');
insert into atlas.sealed_bundle_registry (bundle_name,lane,jurisdiction,version_label,seal_sha256,supersedes_bundle,supersedes_seal,status,answer_key,builder,storage_project,storage_bucket,storage_prefix,file_count,total_bytes,read_back_at,read_back_note,notes)
select v.st||'-housing-federal-2026-12-v4','housing',upper(v.st),'v4',v.seal,o.bundle_name,o.seal_sha256,'current','export.key.us-housing-federal-slices-2026-12 v0.9 (atlas 141bf03), committed before any v4 slice; every graded item passes','export.bundle_builder.housing 0.9.0 51fdb5cc (names module housing_names.py)','wepxlinwbjrkqdzkqpar','luminari-project-archive','files/export-format/bundles/'||v.st||'-housing-federal-2026-12-v4/',7,v.bytes,'2026-12-22T18:02:00Z'::timestamptz,'Archive thread stored and downloaded again all 357 files on 2026-12-22; 357 of 357 equal project files by sha256 and 51 of 51 seals recomputed. Housing lane rechecked names and sizes in storage.objects. Record: archive-readback/housing-v4-51-states-readback-2026-12-22.tsv','Federal slice, the people the records name: individuals HUD lists beside an owner or agent, individuals HUD excluded (by SAM Number), and first-listed defendants in United States Fair Housing Act cases (admin edition). Tenants, residents, complainants and applicants are never named. Every v3 total unchanged, except that HUD participant ID 0 (HUD lists none) is no longer counted as an owner or agent. County and city names records and board members are named gaps.'
from (values
('ak','f3d36a997e55f0141a7727f8ef98d893f4c55b2cea77f9999ae7b2b6cbe49d8e',1199143),
('al','3158c83b8d69fe7f1cae2f287fae7dd7620561d36d14cc28fef721c93c43b869',3888585),
('ar','b97d523c28856482083b197525fd4b772b6fec57733fdb1d3554fb308ab32d5b',2966097),
('az','5a5f9fbebd22523588ef83c342e0539a7c7834dd3807a7f3201332e9335ac271',3835543),
('ca','299122d3b59aabdf686bd8c74a2906febb2936ff0bec7b15ed3bacea1fbb9377',24210945),
('co','c0352e52786b2a4e1594ad5bcfd813b852ebbbad4c464ddeced5cc05453878d5',4352700),
('ct','5b22c47a1c4c468cef7fb9f5a1fbd16d72a39af3f8741ae21532eb945ded8703',3797133),
('dc','e8ce53cff32312ae3b274dbcae0e0f6ac8647b68c191ab78e38c8bf0190f0d63',1918047),
('de','c4bf55fb86551fdd9486318d4bda10d581342efa80dc5bda9181525d872cacee',1745162),
('fl','ce522c62b78c7306dab2aaf0c23ccdbe55fd59be979f50606b7a80305c734529',15058853),
('ga','c308032af25bd1f3a49dcf3b042ce01f908dd6e50d60e896d45995f16ec74d52',8662093),
('hi','3a965afe2a3be5f01d8b63134bd6e4ef1352ee79732891ad63dda9d1e40b2fd8',1489115),
('ia','757c7faf051bd53ce85c8f6c38b2e872ebd6de81bd85cb91c0ce7a90416d008a',2429637),
('id','928971849c47279692a954063953d3a46f76c268d3967d49855fda478e31f91b',1683653),
('il','7f6b89ba825d9b4395ed6bd09474c17ce34fd953e90fb9a28be3ac44d628832c',8944021),
('in','0828e3754db816a7354cf4f7e00d182de63f47f7ddb5aa628e062674003363fe',4368008),
('ks','e18d7c6c7ff421a8fc713f0c5dde49dfbf121a778fa77e9a3e3fb33d2bb082bf',2702601),
('ky','2943bcfe6a0214b6712fd0530aa5adefa2d1912e4cff103a740c1de6cf8605c6',3629636),
('la','3031ac20498845256977a39ef144325c28d8eb17be92bd9fe2325cad809464cc',3721812),
('ma','e7cac8a53d4c0cf04ea07ee3dd474be1190afc39bdf23cd36d51d687ddaad59c',6462786),
('md','feb3b853084dabb139e594ce19ea9d7c73dc934961ded1073147aa002fed220c',6566755),
('me','da961fef84ac49ffe4aef132d7544ebf529631a198ac5a3e44fc9830afc30bb3',2262818),
('mi','9148db84204d7b4e33b36609ed1baf38d40c6b0b9326f4da8d8b6fcc5e7458ba',6562697),
('mn','2f146c55a80f92e97e24707a5dfc72173a3369e1137735a45432491a68d4fbe0',5063911),
('mo','4e0f16097be4080b0b8be146dfa78876009f1504c5ce31839d000f05e84ee181',4897817),
('ms','dedea08ccd622e9135815faab37a8e252329a7225cd73126ad6ef72f90202f83',2988873),
('mt','628fd2627eccb337dce4422df88105549843798f7d6d5ad042d98cd4fd661e16',1486746),
('nc','35189255c1f5dec760adef326a602ea482bb897e0ef199aea3ad87dfb7bfe9fe',7859059),
('nd','9ca451bd7aeb9ec7aa4eb6948f8eeaa03d53dba3d80e0a114dcac3444c3ce1f6',1294807),
('ne','e97ba40fd250dd8591d826c32e20d55ddfedd3ff0fef6f69feaf2b7ee2f63a74',2131062),
('nh','6452b5bf2b26852cdd5bdca8e2ef8e35dbcce01238845b5ec64fd878dab22dc7',2151818),
('nj','872cb6930b03933d0568fe78682e143381634d6fd0fad521c7afb5abad37cc9b',8133051),
('nm','bc0f86a53b8ccf532efb38a07db822998e26064a13f8a85d24f5e137f4d8c00a',1835604),
('nv','8762b97d73a42ec27e1ee7b740bd3c3c42aca0878074d62be01d520b7779d71d',2219859),
('ny','225d903585a24a0b226e0deecf4ae87e1302f78f30ea3627b8c3b6f7821839c9',13579972),
('oh','530ed604002a65017a27af34af27ae136327a1a095749ddff1ebf20a98caea30',9623588),
('ok','400c1b590a7308fe2f19a163f550ad3772cc19686078b5733ead83ae4703d816',2787870),
('or','553659d669db4d39558338c1da4a19be105b63c82a1db335c16e06a228f98471',3419954),
('pa','0f137ff5b69a1e3f22a81d815a7381790c60d7c95959fd755df3dd44d626459c',9307057),
('pr','140e77624c3a6f7ae5709e995a8f453718fa48edcd8743224b50433aec3584a5',1696059),
('ri','467280b4093ab9e5e2d33351ebe397c7d7bb475a1b88a9b0e8c49a0987ca7cde',2078437),
('sc','064564a087dee385814ce7a52e35abace53bf6b65e1895efeeffce6e0ca4c29b',4079018),
('sd','689f299f136ada3eaf032a82c507a176746a97029a417f553819656024ca0d29',1669846),
('tn','27e05d69c9d9d48fd4046915b004f68a71d9c933efff83df3d724c8d5b70a9ad',5200846),
('tx','eea9f345e873d5eedddb30bf2f294d3250be5177437fb6c89a2e835d7db7da26',12203434),
('ut','d4c18dcd3ed7080ebd8b18d85384b8fed50c9ffe196ee141befac9b6962365e7',1960339),
('va','a1a8dc3b993c61fe4864695305b6d22e23c3830aa840f65a7d420c12c388ad46',6168629),
('vt','14b3fde310a5b10914b76a0f41ef5d99dba20b546dd097e02a05642855416b0d',1490086),
('wi','f9a818053e6a0ef87930297f18212765f2c6b86a42550c522b6abf8040d237d0',4783948),
('wv','0aabcfa7590c58063195d198217c75033a67f0c125dbc3f6ba2908995cd8c6ff',2026526),
('wy','5dc602fe1a3f8b1264782c05fab99195e532c7d79214962211c9fab2fa4f1dec',1076797)) v(st,seal,bytes) join atlas.sealed_bundle_registry o on o.bundle_name=v.st||'-housing-federal-2026-12-v3' and o.lane='housing' and o.status='current';
update atlas.sealed_bundle_registry set status='superseded' where (lane='housing' and bundle_name ~ '^[a-z]{2}-housing-federal-2026-12-v3$' and bundle_name !~ '^us-') and status='current';
do $$ begin
  if (select md5(string_agg(bundle_name||'|'||seal_sha256||'|'||supersedes_bundle||'|'||supersedes_seal||'|'||file_count||'|'||total_bytes||'|'||status, ',' order by bundle_name)) from atlas.sealed_bundle_registry where (lane='housing' and bundle_name ~ '^[a-z]{2}-housing-federal-2026-12-v4$' and bundle_name !~ '^us-')) is distinct from 'c4a2e7d9cd2508ba2e660b5792b98e5f'
     or (select md5(string_agg(bundle_name||'|'||seal_sha256||'|'||status, ',' order by bundle_name)) from atlas.sealed_bundle_registry where (lane='housing' and bundle_name ~ '^[a-z]{2}-housing-federal-2026-12-v3$' and bundle_name !~ '^us-')) is distinct from '21d48d1ad494e75534d655c132e6ef8a'
     or (select h from _rest) is distinct from (select md5(string_agg(t::text, ',' order by lane, bundle_name)) from atlas.sealed_bundle_registry t where not (lane='housing' and bundle_name ~ '^[a-z]{2}-housing-federal-2026-12-v4$' and bundle_name !~ '^us-') and not (lane='housing' and bundle_name ~ '^[a-z]{2}-housing-federal-2026-12-v3$' and bundle_name !~ '^us-'))
     or (select count(*) from atlas.sealed_bundle_registry where lane='housing') <> 213 or (select count(*) from atlas.sealed_bundle_registry where lane='housing' and status='current') <> 53
  then raise exception 'housing registry rows do not match the intended rows'; end if;
end $$;
select count(*) n, count(*) filter (where status='current') cur, md5(string_agg(bundle_name||'|'||seal_sha256||'|'||coalesce(supersedes_seal,'')||'|'||coalesce(file_count,0)||'|'||coalesce(total_bytes,0)||'|'||status, ',' order by bundle_name)) fp from atlas.sealed_bundle_registry where lane='housing';
rollback;
