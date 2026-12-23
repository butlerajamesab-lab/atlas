#!/usr/bin/env python3
"""Writes US_HOUSING_CITY_CODE_KEY_v0.4.json from city_code_rows_recount.json (record level) and city_code_recount_v4_output.json (ties). v0.3 stays as it is.
Usage: make_city_code_key_v0_4.py [folder holding both recount files] [output folder]"""
import hashlib,json,os,sys
H=os.path.dirname(os.path.abspath(__file__)); I=sys.argv[1] if len(sys.argv)>1 else H; OUTD=sys.argv[2] if len(sys.argv)>2 else H
sha=lambda f:hashlib.sha256(open(f,'rb').read()).hexdigest(); ld=lambda f:json.load(open(f))
rp,tp=os.path.join(I,'city_code_rows_recount.json'),os.path.join(I,'city_code_recount_v4_output.json'); R,O=ld(rp),ld(tp); C=R['counts']; K3=ld(os.path.join(H,'US_HOUSING_CITY_CODE_KEY_v0.3.json'))
S={'NY':['nyc'],'IL':['chi'],'CA':['la','sf'],'MA':['bos'],'PA':['phl'],'TX':['aus'],'OH':['cin']}
def side(c,l):
    x=C[f'{c}|{l}']; t=O['counts'][f'{c}|{l}']
    return dict(tested=t['hud_units_tested'],how_each_was_tested=t['match_ways'],held_ranges=t['held_ranges'],**x)
K=dict(key_id=K3['key_id'],key_version='0.4',written=R['pulled'],status='DRAFT for Alexander. Not frozen. Written and committed before any builder code for this layer. Alexander said "Go." to the build on 2026-12-23 03:47 UTC.',written_before_run=True,
 carries_forward='Every rule of v0.3 stands (link_rule, must_appear, must_not_appear, privacy) unless a line below restates it. v0.3 is kept unchanged.',
 link_rule=K3['link_rule'],must_appear=K3['must_appear'],
 must_not_appear=K3['must_not_appear']+[
  'a Los Angeles case called a violation: Building and Safety also closes a case "when no Code violation is found", and the Housing Department says its file "does not indicate ... that a violation was found by LAHD"',
  'a Chicago row with status No Entry counted as a violation: the city defines it as "Inspector could not gain access to the premise to conduct an inspection"',
  'a NYCHA row marked issued in error counted as a violation: the city says "These violation are not considered on record"',
  'a Philadelphia row with status ERROR counted as a violation',
  'an open count for Boston, Cincinnati, Austin or the NYCHA file: none of them prints an open or closed column this layer can rest on',
  'the word "immediately hazardous" without its source: it is the city\'s own definition of class C, quoted from its column description of the NYCHA violations file'],
 privacy=K3['privacy'][:3]+['Philadelphia prints an owner name with each row. It is the parcel owner today, not the owner on the violation date, so it is not carried in this layer; the owner HUD lists is already in the bundle.','an Austin address text can end in a unit number: the bundle carries HUD\'s address and the city case number, never the city\'s address text','free-text fields (New York notice wording, San Francisco item text, Chicago inspector comments, Austin descriptions) were never downloaded'],
 restated_from_v0_3=[
  'Fresh copy of every file on 2026-12-23. For seven of the eight cities every count is the same as on 2026-12-22.',
  'Cincinnati: the city\'s file fell from 774,879 rows to 627,696 on 2026-12-22 at 19:03 UTC and is the same nine hours later, so the current file is used. City records at the matched addresses fell from 5,304 to 3,569. All but 0.7 percent of the address, type and status combinations of the first file are still there. The city does not say why. The first copy is kept.',
  'Counted by the city\'s own record, one line each. San Francisco prints 29 lines twice, identical in every field; each is one record (1,218 and 118, where v0.3 counted 1,243 and 122 lines).',
  'What each row is, taken from each city\'s own description of its file: only rows a city itself calls a violation are counted as violations. Everything else is shown and counted apart.',
  'Violations still open, by the city\'s own status word, for New York, Chicago, Philadelphia and San Francisco.',
  'The NYCHA file is tied by its own building IDs and coordinates and counted apart from the main New York file.',
  'Public housing counts name developments (HUD development code) as well as addresses. 15 of the developments are not on HUD\'s inspection file, so they are new to the bundles.'],
 inputs=dict(rows_recount=dict(file='city_code_rows_recount.json',sha256=sha(rp)),ties_recount=dict(file='city_code_recount_v4_output.json',sha256=sha(tp)),raw='project files housing-lane/city-code-2026-12-23/raw/',scripts=['pull.py','pull_extra.py','geo.py','check_complete.py','match.py','coord.py','coord2.py','final.py','pull_rows.py','final_rows.py']),
 expected={s:{c:{'assisted':side(c,'assisted'),'public housing':side(c,'public housing')} for c in cs} for s,cs in S.items()},
 builder_output=dict(
  streams={'city_code_record':'one per city record at a tied place: city, dataset, the city\'s record ID, what the city calls it (kind), date, status word, status date, code or class, wording where the city prints a fixed title, and the HUD property IDs or development codes it is tied to. Public at two details, admin at address only.',
   'city_code_place_match':'one per HUD address tied at two details: HUD address, how it matched, metres between the two map points, counts by kind and by status. Public. Label "address and map location match, not an official ID".',
   'city_code_address_only':'the same for address-only ties. Admin, label shared_detail_not_identity, reason address_only.',
   'city_code_coverage':'one per city and HUD list: addresses tested, tied, and not tied by reason. Public.'},
  findings=['properties with a city violation still open (New York, Chicago, Philadelphia, San Francisco), one finding per city','New York properties with an open class C violation','properties with a city record at two details, one finding per city','public housing developments with a city record at two details, one finding per city','address-only ties, admin'],
  entity_ids='hud_property:<id> and hud_development:<code>, unchanged; city records sit under city_place:<city>:<hash of the place key>, left out of the slim entity list',
  explorer='the compact cut carries one row per matched property, never one per city record',
  other_states='every jurisdiction without a city file keeps its named gap; a build without city inputs must be byte for byte what builder 0.9.0 writes, apart from the builder\'s own fingerprint and version'),
 grid='cross-vector view: one public cell per property with its city record counts, one admin cell for address-only',
 gaps=[g for g in K3['gaps'] if not g.startswith('Cincinnati')]+['Cincinnati: why the city took 147,183 rows out of its file is not stated','the unit, the tenant and the inspector\'s words are left out on purpose, so a reader who needs them has to open the city\'s own record by its ID'],
 end_condition=K3['end_condition'])
t=lambda f:sum(f(C[f'{c}|{l}']) for cs in S.values() for c in cs for l in('assisted','public housing'))
K['totals']=dict(records_two_details=t(lambda x:x['two_detail']['records'])+C['nyc|public housing']['nycha_file']['two_detail']['records'],records_address_only=t(lambda x:x['address_only']['records'])+C['nyc|public housing']['nycha_file']['address_only']['records'],
 assisted_properties_two_details=sum(C[f'{c}|assisted']['units_two_details'] for cs in S.values() for c in cs),assisted_with_an_open_violation=sum(C[f'{c}|assisted']['places_of'].get('with_an_open_violation',0) for cs in S.values() for c in cs),
 note='totals are for checking the build, not a comparison of cities')
open(os.path.join(OUTD,'US_HOUSING_CITY_CODE_KEY_v0.4.json'),'w').write(json.dumps(K,indent=1,ensure_ascii=False)+'\n'); print(json.dumps(K['totals'],indent=1))
