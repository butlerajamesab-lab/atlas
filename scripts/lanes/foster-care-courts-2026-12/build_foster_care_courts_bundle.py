#!/usr/bin/env python3
"""Sealed bundle for the foster care lane, first part: Washington courts, guardians ad litem and mandated reporting.

Built on the shared core (export-format/tools/bundle_core.py), in the shape of the elder-care v24 packet: cover, cited
synopsis, one section per finding with the law, public and admin editions. Nothing in the shared tools is changed.

It reads the 114 pinned files (each checked against its sha256), the receipt of where each came from, and one part of
the answer key file: its list of press and watchdog leads, which it carries word for word as admin records. It reads no
total, finding, gap or trap from the key. Every number below is counted here from the pinned files.

No child, parent, foster parent, family member or reporter is named. The campaign contribution file holds contributors'
names, addresses, employers and occupations: this builder counts its rows and writes none of those values anywhere.

Usage: python3 -I build_foster_care_courts_bundle.py WA <pinned_inputs_dir> <export-format tools dir> <bundle_dir> <key.json>
Needs poppler's pdftotext on PATH.
"""
import collections, csv, html, json, os, re, subprocess, sys, zipfile

STATE, IN, TOOLS, OUT, KEYP = sys.argv[1:6]
assert STATE == 'WA', 'only Washington has a source table so far'
sys.path.insert(0, TOOLS)
import bundle_core as bc   # noqa: E402

BUILDER_VERSION = '0.1.0'
NAME = 'wa-foster-care-courts-2026-12-v1'
KEY_NAME = 'WA_FOSTER_CARE_COURTS_KEY_v0.2.json'
KEY_SHA = 'b1e8342c0aaa66f05b6b6b1ceb02aeab6e2ccafc8d50808e3e6c9aeaeceec57d'
RECEIPT_SHA = 'e0a488a5b2e88b541c56e63402864a71446e234c1537759194abed2a00598fc8'
READ = '2026-12-23'
P = lambda *a: os.path.join(IN, *a)
S = bc.S

# PINNED-BEGIN (the 114 input files and their sha256, as in docs/keys/foster-care/pinned_inputs_sha256.txt)
PINNED = {
    'aoc/2021-dependent-children-annual-report.pdf': '415aebac4201c7f3bc43c336e86841bc81af8b877109abc01421f8c47f5057d0',
    'aoc/ResidentialTimeSummaryReport2016.pdf': '937f7bc5d44700d8aec1e1920e9855c9f1f236c2d6737b36d15a179e634d8b6c',
    'aoc/caseload_superior_annual_filyr.pdf': 'd371ba5e26fb7595a1ac7596e9cc664fc135b5ece799ba006fbf734cd79e3a69',
    'aoc/caseload_superior_annual_jdpfilyr.pdf': '95207c1f9a34be4876c09f57edf4965920dc738a30ad6c998c2306f804d2e685',
    'aoc/caseload_superior_annual_jdpfilyrAnnual.xlsx': '1aa096c3c5d731d1d50fd2854c889ee4fba9abe1a2ad2aaa5204b3ce71b8a0cf',
    'aoc/caseload_superior_annual_jdppccyr.pdf': 'c709bf01d6d010ab927c26d63c2bacab04f6643f4c72ba5a2abdf606a1a88fd1',
    'aoc/caseload_superior_annual_jdpproyr.pdf': '54cebee8ce68a21f07c44dce874ea2b50194d824de9e4f99e9af02345a8fcefa',
    'aoc/dependency_dashboard_about_page.html': '5873aa998a3e6e03fbffad5316b1a775081b976d9ab5028e328de5596f04113f',
    'aoc/dependency_dashboard_v4_page.html': 'ed2e886f50dfdcbf196ffdf7d920a7b2d88af326ad702b1f72fbb9a5dc425b53',
    'aoc/staffing_superiorCourtStaffing.pdf': '313984866f3fcf3070d8d9e2023f47ed97e9913b424cebfa09c127acab1aca91',
    'aoc/staffing_superiorCourtStaffing.xlsx': '4abab8a8e6c6e6bb45c1b3b6e54abeb3979703a46fda903826bc1610311160fd',
    'cjc/cjc_dispositions.html': '5c5823ceaa839770442e1fd05b66db163b6388342d1a4f2b0e0a105a54e2321c',
    'cjc/cjc_docket.html': '0e5c4b0d8eec3a1c8106b8de447b3dcb63c82102cea287c700771871cd91d6fa',
    'cjc/cjc_faqs.html': '358e9b9774066476d26a7af6df9d3a9484fed53e874fb7354f60e992538974a4',
    'cjc/cjc_jurisdiction.html': 'fdc1fedd1d4c8ff11f4f611a42ff83cac5d44fb402417629811d6028e4c99b2e',
    'cjc/cjc_statistics.html': '5eea809049ec0bf530332207251c9de2ee53c214cbfdab629735e9fc247e82b4',
    'federal/USCODE-2023-title42-sec5106a.htm': '1660e5d26a904e9eadf6454c1f482a926971b51568dd4852b9071959be4deba0',
    'federal/USCODE-2023-title42-sec622.htm': '4c831d0a4be7cd17bd34812e50076555ae94a2783feae82a5fc15fff8af40605',
    'federal/USCODE-2023-title42-sec671.htm': 'c6e634404232ff3fcfe027a81b30a8306a25d1bfd22208afca6357fb13c8efe5',
    'gjc/20_GJS_Chapter7.pdf': '7f2d3bf2401b245960dc2755374251cdf6b097b20cf97a4fd23ed01e5489c016',
    'gjc/21_GJS_Chapter7Recommendations.pdf': '4728f215b08af339733cedfd1b8679dc24e1f4a7726182be356fba3f80c34458',
    'law/rcw/RCW_13.04.021.htm': '811e8eba8942496ec738163a103ccf2ff5cee65c62def1d6479e2ee146d9a44c',
    'law/rcw/RCW_13.34.065.htm': '7839495d0856da285eb6a0d5d8c723317d6da98cab9da026654da79ec01f5bfe',
    'law/rcw/RCW_13.34.070.htm': 'dbb2ad840a0458adaa868d7f24c0e424342dd17989bbedf822d3d94a104ce777',
    'law/rcw/RCW_13.34.090.htm': '761d2f28cd0200b89b24b36f1dc65991267740c8da230e3db393d91ec4e996b3',
    'law/rcw/RCW_13.34.092.htm': '71c3bcb2a35ab8112d368d4ff6696b6accbdd63cc03df1118154684d88cc30d3',
    'law/rcw/RCW_13.34.100.htm': '198d78b16c300480d18d6e2a1308d0b5ad5739427225dc955af21e3322fb99a0',
    'law/rcw/RCW_13.34.102.htm': 'a01c288246aadb16a0c16726a250e74d185f8728c61cad7548b55117cd5be22b',
    'law/rcw/RCW_13.34.105.htm': 'c8846267dcc49799b4f5499ef9e057e9c124a54e90ebd96099f56a43982f0264',
    'law/rcw/RCW_13.34.107.htm': '3c50a6743947ee3829bba9af1ef805d1fcdaf07d5e09333d3604a55add4d964b',
    'law/rcw/RCW_13.34.108.htm': '0bdac91fc5d84b48244dbc2d6b71bb866096a7017cf6232c6f85b55e3a08171d',
    'law/rcw/RCW_13.34.115.htm': '37299aa552ceeed400a5b85720eda2d061ad51b8dac158f7c107fe2181982a9d',
    'law/rcw/RCW_13.34.212.htm': 'b13d7fb6fe8aab91b747bd284a260bc90bbe9be96b67a795ad530719cb0f05ee',
    'law/rcw/RCW_13.34.820.htm': 'b9ee67f7f81f56dbadb1a502942d42bc676cfdf142a2ed1fa29447f31f63f30a',
    'law/rcw/RCW_13.50.100.htm': '2c1e867e20ff002fc148824b0c3d415b621f1869ab97b4ecde98f27a3807648f',
    'law/rcw/RCW_2.56.030.htm': '99a248acb89512f057e000c6fef22d75cabe96c98885d2e5fb817e109d0a7ff3',
    'law/rcw/RCW_2.56.150.htm': 'd6e6f128824cb558716135597c16d29e4ad05a996ab07148b187a56d159346f9',
    'law/rcw/RCW_2.56.230.htm': 'fc0ad789c2166e44b2ef4d4aa3f3f63076b6428db493f58a00a2570b35494f12',
    'law/rcw/RCW_2.64.010.htm': 'fe799caf769a6e5c81790f0defd25a2900ad5b044ac07508cb2ef22e137e0a74',
    'law/rcw/RCW_2.64.020.htm': '3f002ff7f0a6b4e1f3ced33c734cef890b2034252ea4885e671968352413b1fc',
    'law/rcw/RCW_2.64.111.htm': 'e15c3fbc9a8bcc31318c0cb708e40f0eb2ae453f0e652c2d2d313895b1be057f',
    'law/rcw/RCW_2.64.113.htm': '5b5802996beb804d1a21584bb7b6408306609dead6670d56d3c95445c1b62650',
    'law/rcw/RCW_26.09.140.htm': 'e538ee691b7dce18193ffa0f53eef91374131954181a5ab1c4b4fd96982e3df7',
    'law/rcw/RCW_26.09.220.htm': '880ce65e581b526af057d74c8dfb761a6cb9270f86c6aa04d30f0610e4394557',
    'law/rcw/RCW_26.09.231.htm': '29e7296a7a1d76e0f5f1505e08e538d432be3939e25c867d188046de6c14f204',
    'law/rcw/RCW_26.12.175.htm': 'a8e7287f111bd95fd6ffbc2619a51e996fe7a964c191ecd4670c76bb1987b07d',
    'law/rcw/RCW_26.12.177.htm': 'd2f96a744eaa535156c499ce829d805ff5bdad733c13378543f79dbf7d89ba59',
    'law/rcw/RCW_26.12.183.htm': 'b7a59ef8a601189a0687d135dda9b5d5b312aec8f235f1be063644fd04c8bb10',
    'law/rcw/RCW_26.12.185.htm': '8884ee8231bce620bc09ac6505feef8e3b35263edd0b575edeee9feb41538aa3',
    'law/rcw/RCW_26.12.187.htm': 'b883ea7263ce431d14d6a5d3fad69f5cf8d737fd5536eaf5fc7e17f3b95077c3',
    'law/rcw/RCW_26.18.230.htm': 'aba48f1929c159fbf5862696edf4c164544b66ed1b10ba4cc424c9810e78e804',
    'law/rcw/RCW_26.44.030.htm': '287a35265e903700a3b09fbc119fd6ce5871e295d85aa95863f0fee2c44423c0',
    'law/rcw/RCW_26.44.060.htm': '32d92ef5f935065e31df580976264a0e91e8edd72fc73728ee29caf069df2d09',
    'law/rcw/RCW_26.44.080.htm': '6acb85876cb98bf52b8beef3f56df75d7d6389091e9c20fba42c21e48eb84181',
    'law/rcw/RCW_4.12.050.htm': 'af649777a98942b625354df9fdff66259508b0066a3477a60ed089b8129cb12b',
    'law/rcw/RCW_43.06A.030.htm': '0d65cf598c601a94351a276327611c5e33f185251a2dd515e72d1f78afd677e0',
    'law/rcw/RCW_43.06A.100.htm': '6dafcaac9e06bd1a80479ffb5cc959964090532c10b81a044845f5d6a6ed1301',
    'law/rcw/RCW_74.13.640.htm': 'd5cef26e56ff85a4759beb0c708ddcfb779368e08aec0a2ac71611a4db0c3841',
    'law/rcw/RCW_9.94A.030.htm': '6a61691d2698f95eaa1cf1a58007587498df9c178d170455201eab4a90fc1efa',
    'lcr/LCR_01_Adams_SUP.pdf': 'cafc1c72560617df413bac049c09997917a5b071b92fefe45ec6c324208dd2e7',
    'lcr/LCR_02_Asotin_Garfield_Columbia_SUP.pdf': '8c42766eda2362594d6b39a7647ed243d1bac1c91a2cb858868a41d095b28e77',
    'lcr/LCR_04_Chelan_SUP.pdf': '94defca5345edadf8bace204ecaf6fa234ffbb359189ee4b7cccd0adbb1ce2a5',
    'lcr/LCR_05_Clallam_SUP.pdf': '0a2c6b6dd163656446686f0204925cd60eb6a730c5f08a67a88d2b0f857c8aff',
    'lcr/LCR_06_Clark_SUP.pdf': '1e6fe3dd4517e7c17232721d2708aa7f5f2599bc12afbcc1a2e2ca0c22d94146',
    'lcr/LCR_08_Cowlitz_SUP.pdf': '73b0002370340571e095ed9e1e4c0ab63041b5450293df54df80b207d29a9ad2',
    'lcr/LCR_09_Douglas_SUP.pdf': 'ef1e487359275b86f58ffad69e5ef728d80b8b85dd8379273947dbe72309d603',
    'lcr/LCR_10_Ferry_Pend_Oreille_Stevens_SUP.pdf': 'd30066a3a0e2dff0d6c22c8d8ebba2703baaab581787f94c34cb9bec5ff461cb',
    'lcr/LCR_13_Grant_SUP.pdf': 'd0966877abc278564ab2e1546e92ed9436d8fd387a4a2870d004a97a1031f77d',
    'lcr/LCR_14_Grays_Harbor_SUP.pdf': '480cbd037ed94a930e085622e0b9ef3ab3534eb65683077534c8f122cc5166e2',
    'lcr/LCR_15_Island_SUP.pdf': '6a452bc523dee7d9f117a1cb85c8d80d984ee52c931133eaf78815056bdbb319',
    'lcr/LCR_16_Jefferson_SUP.pdf': '8f7319317c36b36bb465ac8ddf24521cf8ef134ad537fd9075e00d74adf2721d',
    'lcr/LCR_17_King_SUP.pdf': 'f73561c06efd7906f041374da4fc3b19e39444ad048cbac89a2ad8313579290e',
    'lcr/LCR_18_Kitsap_SUP.pdf': 'a66cc2cff4074005c3022dda96a7061b38e90cc3c9b7fab887e1cd256b759d7a',
    'lcr/LCR_19_Kittitas_SUP.pdf': '9b2e860ad6cad074a910ddc2e60d8bd3e61500997263bcd34e3e39f38b729baf',
    'lcr/LCR_20_Klickitat_Skamania_SUP.pdf': 'db237dd9aaf4a42660259a4505f7f690b23a5989316106a4315e36d2b2fa0677',
    'lcr/LCR_22_Lincoln_SUP.pdf': 'fca3fb6c7fdafcf61146f6a34bcb469bd52d4ae10601843b73b9d817d5fa9527',
    'lcr/LCR_23_Mason_SUP.pdf': 'd6b024ffc572a3470c95d6a116583fcf5517a2fe0a65b32c4fbe1468ff30b0c7',
    'lcr/LCR_24_Okanogan_SUP.pdf': '016011cc72bf2153f50c742039b999674af613e615e39de64e3bf6561b7e3dcd',
    'lcr/LCR_25_Pacific_Wahkiakum_SUP.pdf': '9a316944ed0462e370efe9c0abc1fc43ad6995feb02841ee8a46abdc01d92de2',
    'lcr/LCR_27_Pierce_SUP.pdf': '48a7de35581e0bc5c781b0f42814422b28d7450fcbffea00dab5f5c7c78e936a',
    'lcr/LCR_28_San_Juan_SUP.pdf': '492ba65dc7055caa492aa2d3f15739c81e70e792d0b34f9ec7112ad8a80c1fa8',
    'lcr/LCR_29_Skagit_SUP.pdf': '815520f6034206327bbe7694830c1bf09c1a8154a21d4cb394ca18e1b48e28cf',
    'lcr/LCR_31_Snohomish_SUP.pdf': 'b5e3d8bef91a44c538435fd1cd7b61e54d6146650882c034b1a558c03bcaf418',
    'lcr/LCR_36_Walla_Walla_SUP.pdf': '35cfce6125b929194d4080938c68fcf1b0106dd4ebe6f8fda1661f3b22dc680a',
    'lcr/LCR_39_Yakima_SUP.pdf': 'c4b55ac140399ac4eba4fc89dca4ffcae5fc6829c7971b65a3fd2f1184edd898',
    'lcr/local_superior_court_rules_index_page.html': '7b30294fb7fab155c1611762820c8a483571cb4cb79f4b0070d0189a6d85c839',
    'ofco/OFCO_Annual_Report_2025.pdf': 'b985b44fb53cd2e1a10d69d1e819667bbb172bafe0ea3a2b3f685a56d2364404',
    'ofco/OFCO_Annual_Report_2026.pdf': 'e1fe96342724cfd37dd1c9f9f398f7c71cc82e829adbb4c255ea4a5a954cb5e5',
    'ofco/OFCO_Critical_Incident_Report_2026.pdf': '14021c9947f33ef77fa5a71165532e3d818097c6e55af2dc99123783eef4dd9d',
    'ofco/Placement_Exceptions_Dashboard_August_2026.pdf': '2f8e7afb3e1a9a04f876cce4e73ba3f4d56c63c1fd094dec6d42e2c8634b92de',
    'ofco/Placement_Exceptions_Dashboard_September_2026.pdf': 'ebc5a30afc4f2e5221081d0031821e38618cc6e042073ec81caa94e846576de6',
    'ofco/reports-and-data_page.html': 'a0ddd1a8dca0e12d1d7c2d773ac7f1b875aaf991c514c931325da4e3144b47d9',
    'pdc/pdc_contributions_judge_offices_kv7h-kjye.csv': 'c7e69c46e08dce248e384ce6d792e637aa825c15596dca6a57be08ef14ea4e6f',
    'pdc/pdc_dataset_metadata_kv7h-kjye.json': 'c0f7e6085678c683c4c3d447983b0a1d8de78bf3918602c8268e79fcdbf1cfad',
    'rules/CJC_canon2.pdf': 'f88d5544cc1b607c8e957f8a212faa2bd6f84c54e7b3abe18cb2366e7a28abaa',
    'rules/CR_63.pdf': '65e8e58f15324045e002eff54765568b70c82913980993838a57c5bbf9fde291',
    'rules/CR_71.pdf': '586b920bf27e61acedc96f0919fce68a5148d233a2ae554a1c087b96bd8992e4',
    'rules/ELC_3.1.pdf': '44afd098e90378a1a1ae5394f006ad7de4186778782392f3eec7e9c4456ff8ef',
    'rules/ELC_5.1.pdf': 'bb0fde09c4d50117fe40f75fa91a691bf25e044c9282ffdd959307761fd56a7f',
    'rules/ER_103.pdf': '389f7a3f9664d3237a34580c105f552af0e33b3c1c911511102c18a88a4c82ca',
    'rules/GALR_1.pdf': '6d55be63056cdf656f0827dc7041ebc9c440311ca1bf48c3c3857082c8e2797c',
    'rules/GALR_2.pdf': 'b9d92bfbc4383d55b749c3373a03532cf95d2cd400efce8bd4845bc806b5a5d3',
    'rules/GALR_3.pdf': 'fb6c0b6e9927c466ac923f81d7eb38d3fc23ff28ebdd20012a58e997ebcd3ba0',
    'rules/GALR_4.pdf': 'b7cf6a493cab0b073199f868b27b6335d9d6050569e814d264f0a2318c4d7052',
    'rules/GALR_5.pdf': '2e96248b0b8c5df578dc0ea9b59722161c70a6f793811e7283df08c4f6aa97c4',
    'rules/GALR_6.pdf': '8d4427420e2ea78b59b106831b1a9f0e12e187fa122b2baca0c60fe4faa192dc',
    'rules/GALR_7.pdf': '263b306c544a8780c7c2754032bbe38d696a0dfae75ed111576babfe9fec2887',
    'rules/GR_15.pdf': '16e101e5956e0365130cc2a5ffbacf848054bc1fedbef4fe31fd1086bcf0b610',
    'rules/GR_22.pdf': 'e58af2741ef903118340c52d498a5bbdb65b5aa8c265345bee6eed8aafab6f76',
    'rules/GR_29.pdf': '9f6cce56cf6fafe200ac6c24d7b9d9ac52b4938ded9c9364ba46148aaabf0f62',
    'rules/GR_31.pdf': '68ea076d6b28de987041b2758401bfdbe35f6aa35d4673c34f6e1ab83302ced5',
    'rules/JuCR_9.2.pdf': 'a73027f9ec12e7b5ffbc00c3b5f0b3afed5e2443dc39511497738d3f7666c0b7',
    'rules/RPC_1.16.pdf': '5cc3c4d78b7579136935acc790c798d3e1046136ccac28b2074ae36e2108637f',
    'rules/RPC_1.5.pdf': '4807d27f8b14907db527ba15119aa7f5162c50338c05cff1b0f435feefa6c5cb',
}
# PINNED-END

b = bc.Bundle(NAME, os.path.abspath(__file__), 'foster_care_courts_lane_builder', BUILDER_VERSION,
              {'state': STATE, 'lane': 'foster care and child welfare', 'part': 'courts, guardians ad litem and mandated reporting',
               'not_in_this_part': ['facilities, child placing agencies, owners and federal dollars', 'DCYF timeliness records', 'every other state'],
               'sources_pinned_on': READ})

# documents ------------------------------------------------------------------------------------------------
LANE = 'Luminari, foster care lane (not a government file)'
PARTY = {'law/rcw': ('statute', 'Washington State Legislature, Office of the Code Reviser', 'Revised Code of Washington, as published on the read date'),
         'rules': ('court_rule', 'Washington Courts (state court rules)', 'Washington court rules, as published on the read date'),
         'federal': ('federal_statute', 'U.S. Government Publishing Office', 'United States Code, 2023 edition'),
         'aoc': ('court_administration_record', 'Washington State Administrative Office of the Courts', 'as published on the read date'),
         'gjc': ('court_commission_study', 'Washington State Supreme Court Gender and Justice Commission', '2021 Gender Justice Study, chapter 7'),
         'ofco': ('ombuds_report', "Washington State Office of the Family and Children's Ombuds", 'as published on the read date'),
         'cjc': ('conduct_commission_page', 'Washington State Commission on Judicial Conduct', 'page as shown on the read date'),
         'pdc': ('campaign_finance_data', 'Washington State Public Disclosure Commission, on data.wa.gov', 'dataset kv7h-kjye, rows whose office holds the word JUDGE, as served on the read date'),
         'lcr': ('local_court_rule', 'Washington Courts (local superior court rules, as filed with the state)', 'as published on the read date')}
receipt = list(csv.DictReader(open(P('RECEIPT.tsv'), encoding='utf-8'), delimiter='\t'))
if bc.sha_f(P('RECEIPT.tsv')) != RECEIPT_SHA:
    raise bc.BuildError('the receipt is not the pinned receipt')
if sorted(r['file'] for r in receipt) != sorted(PINNED):
    raise bc.BuildError('the receipt and the pinned list do not name the same files')
INPUT_BYTES = 0
for r in sorted(receipt, key=lambda r: r['file']):
    rel = r['file']
    folder = os.path.dirname(rel)
    if os.path.getsize(P(rel)) != int(r['bytes']) or r['sha256'] != PINNED[rel]:
        raise bc.BuildError('receipt row differs from the pinned file: ' + rel)
    typ, party, release = PARTY[folder]
    b.doc(rel, P(rel), typ, party, r['url'], release, r['fetched_utc'][:10], expect_sha=PINNED[rel])
    INPUT_BYTES += int(r['bytes'])
FETCHED = sorted(r['fetched_utc'] for r in receipt)
b.doc('receipt', P('RECEIPT.tsv'), 'download_receipt', LANE, 'project files, foster-care-lane/wa-courts-2026-12-v1/inputs/RECEIPT.tsv (not published)',
      'written while the inputs were fetched, 2026-12-23', READ, expect_sha=RECEIPT_SHA)
b.doc('key', KEYP, 'answer_key', LANE, 'Atlas repository, docs/keys/foster-care/' + KEY_NAME, 'answer key v0.2, 2026-12-23', READ, expect_sha=KEY_SHA)
D = lambda k: f'[D:{S(b.doc_by_key[k])}]'
R = lambda rid: f'[R:{S(rid)}]'


# source texts -----------------------------------------------------------------------------------------------
def squash(t):
    t = t.replace('\xa0', ' ').replace('\u2019', "'").replace('\u2018', "'").replace('\u201c', '"').replace('\u201d', '"')
    return re.sub(r'\s+', ' ', t).strip()


RULES = {'htm': "text of the saved page: script and style blocks dropped, tags replaced by a space, entities unescaped, curly quotes and non-breaking spaces made plain, "
                "whitespace collapsed, and a space left before a comma, semicolon or period (where a link tag stood) removed; the quote must be in that text, character for character",
         'pdf': 'text of the saved PDF from pdftotext -layout, curly quotes and non-breaking spaces made plain, whitespace collapsed; the quote must be in that text, character for character'}
_text = {}


def text(rel):
    if rel not in _text:
        if rel.endswith('.pdf'):
            t = squash(subprocess.run(['pdftotext', '-layout', P(rel), '-'], check=True, capture_output=True, text=True).stdout)
        else:
            t = open(P(rel), encoding='utf-8-sig', errors='replace').read()
            t = re.sub(r'<(script|style).*?</\1>', ' ', t, flags=re.S | re.I)
            t = re.sub(r' ([,;.])', r'\1', squash(html.unescape(re.sub(r'<[^>]+>', ' ', t))))
        _text[rel] = t
    return _text[rel]


rule_of = lambda rel: RULES['pdf' if rel.endswith('.pdf') else 'htm']
RCWF = lambda c: f'law/rcw/RCW_{c}.htm'


def rcw(c):
    """One RCW section as pinned: from its own heading to the end of the page (its history note and notes included)."""
    t = text(RCWF(c))
    i = t.find('RCW ' + c)
    return t[i:] if i >= 0 else t


def body(c):
    """The section's own words: from its heading to the bracketed history note that closes it."""
    t = rcw(c)
    m = re.search(r'\[ ?(?:19|20)\d\d ', t)
    return t[:m.start()] if m else t


def take(src, phrase):
    """The source's own characters where the phrase stands (found without regard to case)."""
    p = squash(phrase)
    i = src.lower().find(p.lower())
    if i < 0:
        raise bc.BuildError('phrase not in its source: ' + p[:90])
    return src[i:i + len(p)]


n = lambda t, pat: len(re.findall(pat, t, re.I))
LAWTXT = {}


def law(cite, rel, loc, phrase):
    src = text(rel)
    q = take(src, phrase)
    LAWTXT[cite] = q
    return b.law_row(cite, rel, loc, q, src, READ, rule_of(rel))


def dq(rel, loc, phrase):
    src = text(rel)
    return b.quote(rel, loc, take(src, phrase), 'document_text', src, rule_of(rel))


Q = lambda cite: f'[Q:{S(b.law_qid(cite))}]'
Qd = lambda qid: f'[Q:{S(qid)}]'
LQ = lambda cite: f'{cite}: "{LAWTXT[cite]}" {Q(cite)}'     # a law line: the cite, the words, the token

# law ---------------------------------------------------------------------------------------------------------
NODISC = ('The portion of the background information record containing the results of the criminal background check and the criminal history '
          'shall not be disclosed to the parties or their attorneys.')
DEP, FAM, MR = RCWF('13.34.100'), RCWF('26.12.175'), RCWF('26.44.030')
law('RCW 13.34.100(3)', DEP, 'subsection (3), first sentence', 'Each guardian ad litem program shall maintain a background information record for each guardian ad litem in the program.')
law('RCW 13.34.100(3)(g)', DEP, 'subsection (3)(g)', 'The names of any counties in which the person was removed from a guardian ad litem registry pursuant to a grievance action, and the name of the court and the cause number of any case in which the court has removed the person for cause;')
law('RCW 13.34.100(3)(h)', DEP, 'subsection (3)(h)', 'Founded allegations of abuse or neglect as defined in RCW 26.44.020;')
law('RCW 13.34.100(3)(i)', DEP, 'subsection (3)(i), last sentence', 'The background check shall be done through the Washington state patrol criminal identification section and must include a national check from the federal bureau of investigation based on the submission of fingerprints;')
law('RCW 13.34.100(3)(j)', DEP, 'subsection (3)(j)', 'Criminal history, as defined in RCW 9.94A.030, for the period covering 10 years prior to the appointment.')
law('RCW 13.34.100(3), updates', DEP, 'subsection (3), after (j)', 'The background information record shall be updated annually and fingerprint-based background checks shall be updated every three years.')
law('RCW 13.34.100(3), to the court', DEP, 'subsection (3), after (j)', "As a condition of appointment, the guardian ad litem's background information record shall be made available to the court.")
law('RCW 13.34.100(3), copy to the parties', DEP, 'subsection (3), after (j)', 'Upon appointment, the guardian ad litem, or guardian ad litem program, shall provide the parties or their attorneys with a copy of the background information record.')
law('RCW 13.34.100(3), criminal part withheld', DEP, 'subsection (3), after (j)', NODISC)
law('RCW 13.34.100(8)', DEP, 'subsection (8), second sentence', 'The program must complete the review within five judicial days and remove any appointee for good cause.')
law('RCW 13.34.100(9)', DEP, 'subsection (9)', "The court shall remove any person from serving as a court-appointed special advocate or volunteer guardian ad litem if the court is notified that the person has been removed from another county's registry pursuant to the disposition of a grievance or if the court is otherwise made aware that the individual was found by a court to have made a materially false statement that he or she knows to be false during an official proceeding under oath.")
law('RCW 13.34.100, finding of 2017 c 99 s 1', DEP, 'notes under the section: Finding, Intent, 2017 c 99', "Although courts must be notified regarding the removal of a guardian ad litem from a county's registry pursuant to a grievance, there is no requirement that a county must act on that information.")
law('RCW 13.34.108', RCWF('13.34.108'), 'first sentence', 'The court shall specify the hourly rate the guardian ad litem may charge for his or her services, and shall specify the maximum amount the guardian ad litem may charge without additional court review and approval.')
law('RCW 26.12.175(3)', FAM, 'subsection (3), first sentence', 'Each guardian ad litem program for compensated guardians ad litem and each court-appointed special advocate program shall maintain a background information record for each guardian ad litem in the program.')
law('RCW 26.12.175(3)(i)', FAM, 'subsection (3)(i)', 'The results of an examination that shall consist of a background check as allowed through the Washington state criminal records privacy act under RCW 10.97.050 and the Washington state patrol criminal identification system under RCW 43.43.832 through 43.43.834. This background check shall be done through the Washington state patrol criminal identification section;')
law('RCW 26.12.175(3)(j)', FAM, 'subsection (3)(j)', 'Criminal history, as defined in RCW 9.94A.030, for the period covering ten years prior to the appointment.')
law('RCW 26.12.175(3), updates', FAM, 'subsection (3), after (j)', 'The background information record shall be updated annually.')
law('RCW 26.12.175(3), to the court', FAM, 'subsection (3), after (j)', "As a condition of appointment, the guardian ad litem's background information record shall be made available to the court.")
law('RCW 26.12.175(3), copy to the parties', FAM, 'subsection (3), after (j)', 'Upon appointment, the guardian ad litem, court-appointed special advocate program or guardian ad litem program, shall provide the parties or their attorneys with a copy of the background information record.')
law('RCW 26.12.175(3), criminal part withheld', FAM, 'subsection (3), after (j)', NODISC)
law('RCW 26.12.175(1)(d)', FAM, 'subsection (1)(d), first three sentences', "The court shall enter an order for costs, fees, and disbursements to cover the costs of the guardian ad litem. The court may order either or both parents to pay for the costs of the guardian ad litem, according to their ability to pay. If both parents are indigent, the county shall bear the cost of the guardian, subject to appropriation for guardians' ad litem services by the county legislative authority.")
law('RCW 26.12.175(1)(d), monthly accounting', FAM, 'subsection (1)(d), last sentence', 'Guardians ad litem who are not volunteers shall provide the parties with an itemized accounting of their time and billing for services each month.')
law('RCW 26.12.175(5)', FAM, 'subsection (5), second sentence', 'The program must complete the review within five judicial days and remove any appointee for good cause.')
G7 = 'rules/GALR_7.pdf'
law('GALR 7', G7, 'opening sentence', 'Each court shall promulgate rules that set out or refer to policies and procedures establishing and governing the filing, investigating, and adjudicating grievances made by or against guardians ad litem or court visitors under Titles, 11, 13, and 26 RCW.')
law('GALR 7(e)', G7, 'paragraph (e)', 'The rules shall provide for confidentiality of complaints until merit has been found.')
law('GALR 7(g)', G7, 'paragraph (g), second sentence', 'The limit shall not be longer than 25 days for complaints filed while a case is pending or 60 days for complaints filed subsequent to the conclusion of a case.')
law('GALR 7(h)', G7, 'paragraph (h)', 'For its own reference purposes, the court shall maintain a record of grievances filed and of any sanctions issued pursuant to local court grievance procedure.')
law('GALR 7(i)', G7, 'paragraph (i)', "When a guardian ad litem or court visitor is removed from a county's registry pursuant to the disposition of a grievance, the court of that county shall send notice of such removal to the Office of the Administrator of the Courts, who shall on a regular basis, but not less than biannually, forward the information to the superior courts of each county in the state of Washington.")
law('GALR 7(j)', G7, 'paragraph (j)', 'Local court rules establishing a grievance procedure shall be filed in the manner provided in GR 7.')
CJ = 'rules/CJC_canon2.pdf'
CJC = 'Code of Judicial Conduct '
law(CJC + 'Rule 2.15(A)', CJ, 'Rule 2.15, paragraph (A)', "(A) A judge having knowledge* that another judge has committed a violation of this Code that raises a substantial question regarding the judge's honesty, trustworthiness, or fitness as a judge in other respects should inform the appropriate authority.*")
law(CJC + 'Rule 2.15(B)', CJ, 'Rule 2.15, paragraph (B)', "(B) A judge having knowledge that a lawyer has committed a violation of the Rules of Professional Conduct that raises a substantial question regarding the lawyer's honesty, trustworthiness, or fitness as a lawyer in other respects should inform the appropriate authority.")
law(CJC + 'Rule 2.15(C)', CJ, 'Rule 2.15, paragraph (C)', '(C) A judge who receives credible information indicating a substantial likelihood that another judge has committed a violation of this Code should take appropriate action.')
law(CJC + 'Rule 2.15(D)', CJ, 'Rule 2.15, paragraph (D)', '(D) A judge who receives credible information indicating a substantial likelihood that a lawyer has committed a violation of the Rules of Professional Conduct should take appropriate action.')
law(CJC + 'Rule 2.15, comment [1]', CJ, 'Rule 2.15, comment [1], first sentence', 'Judges are not required to report the misconduct of other judges or lawyers.')
law(CJC + 'Rule 2.12(A)', CJ, 'Rule 2.12, paragraph (A)', "(A) A judge shall require court staff, court officials, and others subject to the judge's direction and control to act with fidelity and in a diligent manner consistent with the judge's obligations under this Code.")
law(CJC + 'Rule 2.11(A)', CJ, 'Rule 2.11, paragraph (A), opening words', "(A) A judge shall self-disqualify in any proceeding in which the judge's impartiality* might reasonably be questioned, including but not limited to the following circumstances:")
law(CJC + 'Rule 2.11(A)(4)', CJ, 'Rule 2.11, paragraph (A)(4)', '(4) [Reserved.]')
law(CJC + 'Rule 2.11(D)', CJ, 'Rule 2.11, paragraph (D), first sentence', "(D) A judge may self-disqualify if the judge learns by means of a timely motion by a party that an adverse party has provided financial support for any of the judge's judicial election campaigns within the last six years in an amount that causes the judge to conclude that their impartiality might reasonably be questioned.")
law('RCW 26.44.030(1)(e)', MR, 'subsection (1)(e)', 'The reporting requirement also applies to guardians ad litem, including court-appointed special advocates, appointed under Titles 11 and 13 RCW and this title, who in the course of their representation of children in these actions have reasonable cause to believe a child has been abused or neglected.')
law('RCW 26.44.030(1)(h)', MR, 'subsection (1)(h), first sentence', 'The report must be made at the first opportunity, but in no case longer than 48 hours after there is reasonable cause to believe that the child has suffered abuse or neglect.')
law('RCW 26.44.030(4), emergency cases', MR, 'subsection (4)', "In emergency cases, where the child's welfare is endangered, the department shall notify the proper law enforcement agency within 24 hours after a report is received by the department.")
law('RCW 26.44.030(4), all other cases', MR, 'subsection (4)', 'In all other cases, the department shall notify the law enforcement agency within 72 hours after a report is received by the department.')
law('RCW 26.44.030(11)', MR, 'subsection (11), second sentence', 'The department shall provide assurances of appropriate confidentiality of the identification of persons reporting under this section.')
law('RCW 26.44.030(13)(a)', MR, 'subsection (13)(a), second sentence', 'In no case shall the investigation extend longer than 90 days from the date the report is received, unless the investigation is being conducted under a written protocol pursuant to RCW 26.44.180 and a law enforcement agency or prosecuting attorney has determined that a longer investigation period is necessary.')
law('RCW 26.44.080', RCWF('26.44.080'), 'the section', 'Every person who is required to make, or to cause to be made, a report pursuant to RCW 26.44.030 and 26.44.040, and who knowingly fails to make, or fails to cause to be made, such report, shall be guilty of a gross misdemeanor.')
law('RCW 13.34.065(1)(a)', RCWF('13.34.065'), 'subsection (1)(a), first sentence', 'the court shall hold a shelter care hearing within 72 hours, excluding Saturdays, Sundays, and holidays.')
law('RCW 13.34.070(1)', RCWF('13.34.070'), 'subsection (1)', 'The fact-finding hearing on the petition shall be held no later than seventy-five days after the filing of the petition, unless exceptional reasons for a continuance are found.')
law('RCW 13.34.070(1), who must prove it', RCWF('13.34.070'), 'subsection (1)', 'The party requesting the continuance shall have the burden of proving by a preponderance of the evidence that exceptional circumstances exist.')
law('RCW 13.34.090(2)', RCWF('13.34.090'), 'subsection (2), first sentence', "At all stages of a proceeding in which a child is alleged to be dependent, the child's parent, guardian, or legal custodian has the right to be represented by counsel, and if indigent, to have counsel appointed for him or her by the court.")
law('RCW 26.09.140', RCWF('26.09.140'), 'first sentence', "The court from time to time after considering the financial resources of both parties may order a party to pay a reasonable amount for the cost to the other party of maintaining or defending any proceeding under this chapter and for reasonable attorneys' fees or other professional fees in connection therewith, including sums for legal services rendered and costs incurred prior to the commencement of the proceeding or enforcement or modification proceedings after entry of judgment.")
law('RCW 26.09.231', RCWF('26.09.231'), 'first sentence', 'The parties to dissolution matters shall file with the clerk of the court the residential time summary report.')
law('RCW 26.18.230(1)', RCWF('26.18.230'), 'subsection (1)', 'The administrative office of the courts in consultation with the department of social and health services, division of child support, shall develop a residential time summary report form to provide for the reporting of summary information in every case in which residential time with children is to be established or modified.')
law('RCW 26.18.230(2)', RCWF('26.18.230'), 'subsection (2)', 'The residential time summary report must include at a minimum: A breakdown of residential schedules with a reasonable degree of specificity regarding actual time with each parent, including enforcement practices, representation status of the parties, whether domestic violence, child abuse, chemical dependency, or mental health issues exist, and whether the matter was agreed or contested.')
law('RPC 1.5(b)', 'rules/RPC_1.5.pdf', 'paragraph (b), first sentence', 'The scope of the representation and the basis or rate of the fee and expenses for which the client will be responsible shall be communicated to the client, preferably in writing, before or within a reasonable time after commencing the representation, except when the lawyer will charge a regularly represented client on the same basis or rate.')
law('RPC 1.5(b), changes', 'rules/RPC_1.5.pdf', 'paragraph (b), second sentence', 'Any changes in the basis or rate of the fee or expenses shall also be communicated to the client.')
law('RPC 1.5(d)(1)', 'rules/RPC_1.5.pdf', 'paragraph (d)(1), opening words', 'any fee in a domestic relations matter, the payment or amount of which is contingent upon the securing of a dissolution or annulment of marriage')
law('RPC 1.16(b)(5)', 'rules/RPC_1.16.pdf', 'paragraph (b)(5)', "the client fails substantially to fulfill an obligation to the lawyer regarding the lawyer's services and has been given reasonable warning that the lawyer will withdraw unless the obligation is fulfilled;")
law('RPC 1.16(c)', 'rules/RPC_1.16.pdf', 'paragraph (c), second sentence', 'When ordered to do so by a tribunal, a lawyer shall continue representation notwithstanding good cause for terminating the representation.')
law('RPC 1.16(d)', 'rules/RPC_1.16.pdf', 'paragraph (d), closing words of the first sentence', 'refunding any advance payment of fee or expense that has not been earned or incurred.')
law('CR 71(c)(1)', 'rules/CR_71.pdf', 'section (c)(1), second sentence', 'The notice shall specify a date when the attorney intends to withdraw, which date shall be at least 10 days after the service of the Notice of Intent To Withdraw.')
law('CR 71(c)(4)', 'rules/CR_71.pdf', 'section (c)(4)', 'If a timely written objection is served, withdrawal may be obtained only by order of the court.')
law('CR 71(a)', 'rules/CR_71.pdf', 'section (a), last sentence', 'Nothing in this rule defines the circumstances under which a withdrawal might be denied by the court.')
law('CR 63(b)', 'rules/CR_63.pdf', 'section (b)', 'If by reason of death, sickness, or other disability, a judge before whom an action has been tried is unable to perform the duties to be performed by the court under these rules after a verdict is returned or findings of fact and conclusions of law are filed, then any other judge regularly sitting in or assigned to the court in which the action was tried may perform those duties; but if a new judge cannot perform those duties, the new judge has the discretion to grant a new trial.')
law('ER 103(b)', 'rules/ER_103.pdf', 'section (b), first sentence', 'The court may add any other or further statement which shows the character of the evidence, the form in which it was offered, the objection made, and the ruling thereon.')
law('RCW 4.12.050(1)(a)', RCWF('4.12.050'), 'subsection (1)(a)', 'Notice of disqualification must be filed and called to the attention of the judge before the judge has made any discretionary ruling in the case.')
law('RCW 4.12.050(1)(b)', RCWF('4.12.050'), 'subsection (1)(b)', 'In counties with only one resident judge, the notice of disqualification must be filed not later than the day on which the case is called to be set for trial.')
law('RCW 13.34.115(1)', RCWF('13.34.115'), 'subsection (1)', 'All hearings shall be public, and conducted at any time or place within the limits of the county, except if the judge finds that excluding the public is in the best interests of the child.')
law('RCW 13.34.115(2)', RCWF('13.34.115'), 'subsection (2)', "Either parent, or the child's attorney or guardian ad litem, may move to close a hearing at any time. If the judge finds that it is in the best interests of the child the court shall exclude the public.")
law('RCW 13.50.100(2)', RCWF('13.50.100'), 'subsection (2)', 'Records covered by this section shall be confidential and shall be released only pursuant to this section and RCW 13.50.010.')
law('RCW 2.56.230(1)(a)', RCWF('2.56.230'), 'subsection (1)(a) and (b)', 'Commit to a chief judge assignment to the family and juvenile court for a minimum of two years; (b) Implementation of the principle of one judicial team hearing all of the proceedings in a case involving one family, especially in dependency cases;')
law('RCW 2.64.111', RCWF('2.64.111'), 'first sentence', 'All pleadings, papers, evidence records, and files of the commission, including complaints and the identity of complainants, compiled or obtained during the course of an investigation or initial proceeding involving the discipline or retirement of a judge or justice, are exempt from the public disclosure requirements of chapter 42.56 RCW during such investigation or initial proceeding.')
law('RCW 43.06A.030(1)(b)', RCWF('43.06A.030'), 'subsection (1)(b), opening words', "Investigate, upon the ombud's own initiative or upon receipt of a complaint, an administrative act by the department of children, youth, and families alleged to be contrary to law, rule, or policy, imposed without an adequate statement of reason, or based on irrelevant, immaterial, or erroneous grounds;")
law('42 U.S.C. 5106a(b)(2)(B)(xiii)', 'federal/USCODE-2023-title42-sec5106a.htm', 'subsection (b)(2)(B)(xiii), opening words', 'in every case involving a victim of child abuse or neglect which results in a judicial proceeding, a guardian ad litem')
law('42 U.S.C. 671(a)(35)(B)', 'federal/USCODE-2023-title42-sec671.htm', 'subsection (a)(35)(B), opening words', 'the State agency shall report immediately, and in no case later than 24 hours after receiving, information on missing or abducted children or youth to the law enforcement authorities')

# what the pinned files say, counted here ---------------------------------------------------------------------
dep, fam = rcw('13.34.100'), rcw('26.12.175')
GAL_SECTIONS = ['13.34.100', '13.34.102', '13.34.105', '13.34.107', '13.34.108', '26.12.175', '26.12.177', '26.12.183', '26.12.185', '26.12.187']
BAR_RULE = ("sentences of the saved page (split after a period, semicolon or colon) that hold 'criminal' or 'convict' and also one of: disqualif, ineligib, "
            "not be appointed, not serve, not eligible, shall be removed, shall remove")
PUB_RULE = "times 'public record', 'publicly', 'posted' or 'published' appear in the saved page"
BAR, PUB = {}, {}
for c in GAL_SECTIONS:
    t = rcw(c)
    BAR[c] = sum(1 for s in re.split(r'(?<=[.;:])\s+', t) if re.search(r'criminal|convict', s, re.I)
                 and re.search(r'disqualif|ineligib|not be appointed|not serve|not eligible|shall be removed|shall remove', s, re.I))
    PUB[c] = n(t, r'public record|publicly|posted|published')
FAM_FBI = n(fam, r'federal bureau|fingerprint')
g7 = text(G7)
G7_PUBLIC = n(g7, r'\bpublic')
cj = text(CJ)
_i = cj.find('RULE 2.15. Responding to Judicial and Lawyer Misconduct')
r215 = cj[_i:cj.find('Comments', _i)]
R215 = {'paragraphs': n(r215, r'\([A-D]\) A judge'), 'should': n(r215, r'\bshould\b'), 'shall': n(r215, r'\bshall\b'), 'guardian': n(r215, r'guardian')}
APPOINT_140 = n(rcw('26.09.140'), r'appoint')
c63 = text('rules/CR_63.pdf')
C63 = {'reassign': n(c63, r'reassign'), 'notice': n(c63, r'\bnotice\b'), 'disab': n(c63, r'disab')}
RTS_WORDS = n(body('26.09.231') + ' ' + body('26.18.230'), r'annual|publish|legislature|compile|transmit')
RCW_2_56_230_CHARS = len(rcw('2.56.230'))

# the courts' own measure of the 75-day rule (2021 yearly report)
A21 = 'aoc/2021-dependent-children-annual-report.pdf'
d21 = text(A21)
m53 = re.search(r'The rate of compliance for 2021 increased (\d+)% from the previous reporting year to (\d+)%\.', d21)
m69 = re.search(r'The median number of days from the date the dependency petition is filed to the fact-finding dropped to (\d+) days in 2021\.', d21)
PCT75, RISE75, MEDIAN75 = int(m53.group(2)), int(m53.group(1)), int(m69.group(1))
# the sentence prints the change with a percent sign ("increased 6%"); the chart above it prints the two years' figures, and they differ by that many points
mex2 = re.search(r'Exhibit 2\. Percent of Cases with Fact-Finding within 75 Days of Petition(.*?)2017 2018 2019 2020 2021', d21)
EX2 = [int(x) for x in re.findall(r'\b\d{2}\b', mex2.group(1)) if int(x) not in (80, 60, 40, 20)] if mex2 else []
if PCT75 not in EX2 or PCT75 - RISE75 not in EX2:
    raise bc.BuildError('the chart above the sentence does not print both years of the 75-day figure')
Q_A21_PCT = dq(A21, 'under Exhibit 2', m53.group(0))
Q_A21_MED = dq(A21, 'under Exhibit 3', m69.group(0))
Q_A21_RULE = dq(A21, "the report's own statement of the rule", 'RCW 13.34.070(1): The fact-finding hearing on the petition shall be held no later than seventy- five days after the filing of the petition, unless exceptional reasons for a continuance are found.')
Q_A21_IMP = dq(A21, 'before Exhibit 2', 'In such cases where a fact-finding hearing is not documented in the CMS, the length of time from the petition to the first order of dependency or an order of dismissal was used as an imputed time to fact-finding interval.')
DASH_TABLEAU = 'public.tableau.com/views/DependencyDashboard' in open(P('aoc/dependency_dashboard_v4_page.html'), encoding='utf-8', errors='replace').read()
ARCHIVED = sorted(set(re.findall(r'archived-report/(\d{4})-dependent-children-annual-report\.pdf', open(P('aoc/dependency_dashboard_about_page.html'), encoding='utf-8', errors='replace').read())))


def xlsx_rows(rel):
    z = zipfile.ZipFile(P(rel))
    ss = []
    if 'xl/sharedStrings.xml' in z.namelist():
        for si in re.findall(r'<si>(.*?)</si>', z.read('xl/sharedStrings.xml').decode('utf-8'), re.S):
            ss.append(html.unescape(''.join(re.findall(r'<t[^>]*>(.*?)</t>', si, re.S))))
    rows = []
    for r in re.findall(r'<row[^>]*>(.*?)</row>', z.read('xl/worksheets/sheet1.xml').decode('utf-8'), re.S):
        cells = {}
        for m in re.finditer(r'<c r="([A-Z]+)\d+"([^>]*?)(?:/>|>(.*?)</c>)', r, re.S):
            col, attr, inner = m.groups()
            v = ''
            if inner:
                mv, mi = re.search(r'<v>(.*?)</v>', inner, re.S), re.search(r'<t[^>]*>(.*?)</t>', inner, re.S)
                v = (ss[int(mv.group(1))] if 't="s"' in attr else mv.group(1)) if mv else (html.unescape(mi.group(1)) if mi else '')
            cells[col] = v
        rows.append(cells)
    return rows, ss


# dependency filings by county, 2025
JDP = 'aoc/caseload_superior_annual_jdpfilyrAnnual.xlsx'
jrows, jss = xlsx_rows(JDP)
JDP_TITLE = squash([s for s in jss if 'Juvenile Dependency Cases Filed' in s][0])
jhead = [r for r in jrows if r.get('C') == 'Dependency'][0]
if (jhead.get('C'), jhead.get('E'), jhead.get('L')) != ('Dependency', 'Termination', 'Total Filings'):
    raise bc.BuildError('the filings table columns are not where they were')
JCOURTS = [r for r in jrows if r.get('A', '').endswith('SUPERIOR COURT')]
JTOT = [r for r in jrows if r.get('A', '') == 'Statewide Total'][0]
JSUM = sum(int(r['C']) for r in JCOURTS) == int(JTOT['C']) and sum(int(r['L']) for r in JCOURTS) == int(JTOT['L'])
JOTHER = [squash(jhead[c]) for c in 'BDFGHIJK']

# how each superior court is staffed
STF = 'aoc/staffing_superiorCourtStaffing.xlsx'
srows, sss = xlsx_rows(STF)
STF_ASOF = squash([s for s in sss if 'Staffing As of' in s][0])
shead = [r for r in srows if r.get('B') == 'Judges (FTE)'][0]
SCOLS = [('B', 'Judges (FTE)'), ('C', 'Authorized but Unfilled Judge Positions'), ('D', 'Full-Time Commissioners'), ('E', 'Part-Time Commissioners (Equivalent FTE)'),
         ('F', 'Authorized but Unfilled Commissioner Positions')]
if [squash(shead.get(c, '')) for c, _ in SCOLS] != [x for _, x in SCOLS]:
    raise bc.BuildError('the staffing table columns are not where they were')
num = lambda v: float(v) if re.fullmatch(r'[\d.]+(?:E-?\d+)?', v or '') else 0.0
# A spreadsheet stores 0.075 as 7.4999999999999997E-2. A number cell is carried as the shortest number that is the same value
# (0.075); text cells are untouched. The courts' PDF of the same table prints that cell rounded to two places (0.08).
tidy = lambda v: (repr(float(v))[:-2] if repr(float(v)).endswith('.0') else repr(float(v))) if re.fullmatch(r'[\d.]+(?:E-?\d+)?', v or '') else (v or '')
SCOURTS = []
for r in srows:
    a = squash(r.get('A', ''))
    if not a or a.startswith('Superior Court') or a.startswith('Statewide') or a.startswith('\u2206 2023'):
        continue
    if re.fullmatch(r'[\d.]+', r.get('B', '') or ''):
        SCOURTS.append({'name': re.sub(r'\s*\u2206', '', a).strip(), 'mark': '\u2206' in a, 'cells': {lbl: tidy(r.get(c, '')) for c, lbl in SCOLS},
                        'judges': float(r['B']), 'ftc': num(r.get('D', ''))})
STOT = [r for r in srows if squash(r.get('A', '')) == 'Statewide Total'][0]
STF_NOTE = squash([r['A'] for r in srows if r.get('A', '').startswith('\u2206 2023')][0])
ONE = sorted(c['name'] for c in SCOURTS if c['judges'] == 1 and c['ftc'] == 0)
MARKED = sorted(c['name'] for c in SCOURTS if c['mark'])
counties_in = lambda name: len([x for x in re.split(r',| and |/|&', name) if x.strip()])
ONE_COUNTIES = sum(counties_in(x) for x in ONE)
SSUM = sum(c['judges'] for c in SCOURTS) == float(STOT['B'])

# campaign contributions to judge campaigns: counted, never printed
PDC = 'pdc/pdc_contributions_judge_offices_kv7h-kjye.csv'
COUNTY_LIST = ['ADAMS', 'ASOTIN', 'BENTON', 'CHELAN', 'CLALLAM', 'CLARK', 'COLUMBIA', 'COWLITZ', 'DOUGLAS', 'FERRY', 'FRANKLIN', 'GARFIELD', 'GRANT', 'GRAYS HARBOR', 'ISLAND',
               'JEFFERSON', 'KING', 'KITSAP', 'KITTITAS', 'KLICKITAT', 'LEWIS', 'LINCOLN', 'MASON', 'OKANOGAN', 'PACIFIC', 'PEND OREILLE', 'PIERCE', 'SAN JUAN', 'SKAGIT', 'SKAMANIA',
               'SNOHOMISH', 'SPOKANE', 'STEVENS', 'THURSTON', 'WAHKIAKUM', 'WALLA WALLA', 'WHATCOM', 'WHITMAN', 'YAKIMA']
with open(P(PDC), newline='', encoding='utf-8') as f:
    prow = list(csv.DictReader(f))
PDC_NAME_COLUMNS = sorted(c for c in prow[0] if c.startswith('contributor_'))
OFFICES = dict(sorted(collections.Counter(r['office'].strip().upper() for r in prow).items()))
sc = [r for r in prow if r['office'].strip().upper() == 'SUPERIOR COURT JUDGE']
cents = lambda rs: sum(int(round(float(r['amount'] or 0) * 100)) for r in rs)
money = lambda c: f'{c // 100:,}.{c % 100:02d}'
by_county = collections.defaultdict(list)
for r in sc:
    by_county[r['jurisdiction_county'].strip().upper()].append(r)
if sorted(c for c in by_county if c not in COUNTY_LIST):
    raise bc.BuildError('the contribution file holds a county value outside the 39')
OCC_LAW = lambda rs: sum(1 for r in rs if re.search(r'ATTORNEY|LAWYER', r['contributor_occupation'], re.I))
OCC_BLANK = lambda rs: sum(1 for r in rs if not r['contributor_occupation'].strip())
years = lambda rs: dict(sorted(collections.Counter(r['election_year'] for r in rs).items()))
PDC_N = {'all': len(prow), 'sc': len(sc), 'cents': cents(sc), 'filers': len({r['filer_id'] for r in sc}),
         'category': dict(sorted(collections.Counter(r['contributor_category'] for r in sc).items())), 'occ_law': OCC_LAW(sc), 'occ_blank': OCC_BLANK(sc),
         'counties': len(by_county), 'none': sorted(c for c in COUNTY_LIST if c not in by_county),
         'first': min(r['receipt_date'][:10] for r in sc if r['receipt_date']), 'last': max(r['receipt_date'][:10] for r in sc if r['receipt_date'])}
del prow

# who had a lawyer (the courts' 2016 report)
RT = 'aoc/ResidentialTimeSummaryReport2016.pdf'
rt = text(RT)
m1 = re.search(r'For ([\d.]+)% of cases, both parties were self-represented\. For ([\d.]+)%, one party was self-represented and the other party was represented by an attorney; for ([\d.]+)% of cases, both parties were represented by an attorney', rt)
m2 = re.search(r'Self-representation for both parents was the most common situation for most dissolutions \(([\d.]+)%\)\. Fewer than one in ten cases \(([\d.]+)%\) involved attorneys for both parents\. When one parent had an attorney and the other was self-represented \(([\d.]+)% of cases\)', rt)
m3 = re.search(r'(\d+) of the 3,661 cases were missing information related to the legal representation', rt)
mf = re.search(r'([\d,]+) RTSRs were filed in Washington\'s superior courts', rt)
mr2 = re.search(r'Of the ([\d,]+) filings on which we reported', rt)
RTN = {'filed': int(mf.group(1).replace(',', '')), 'reported': int(mr2.group(1).replace(',', '')), 'missing': int(m3.group(1)),
       'body': [m1.group(1), m1.group(2), m1.group(3)], 'box': [m2.group(1), m2.group(3), m2.group(2)]}   # neither, one side, both
Q_RT_BODY, Q_RT_BOX, Q_RT_MISS = dq(RT, 'body of the report', m1.group(0)), dq(RT, 'summary box', m2.group(0)), dq(RT, 'body of the report', m3.group(0))
Q_RT_FILED, Q_RT_REP = dq(RT, 'body of the report', mf.group(0)), dq(RT, 'body of the report', mr2.group(0))
Q_RT_UNV = dq(RT, 'body of the report', 'RTSRs are not signed by a judicial officer and the information contained in the report is not verified against the final Parenting Plan by any court staff, '
                           'the degree to which RTSR filings represent complete and accurate information is unknown')
Q_RT_MORE = dq(RT, 'body of the report', 'when either side had a lawyer, they were likely to get more residential time than when both parties were self-represented')

# the ombuds' 2026 yearly report: statewide counts only, no narrative
OF = 'ofco/OFCO_Annual_Report_2026.pdf'
o26 = text(OF)
mo = re.search(r'Between September 1, 2025, and August 31, 2026, OFCO received (\d+) child welfare related complaints\.', o26)
mp = re.search(r'OFCO received notice of (\d+) placement exception events', o26)
mc = re.search(r'experiencing a placement exception also declined from (\d+) in 2025 to (\d+) in 2026\.', o26)
mcr = re.search(r"Children's legal rights and court-related concerns (\d+) (\d+) (\d+)", o26)
myr = re.search(r'(2026) (2025) (2024) OTHER COMPLAINT ISSUES', o26)
if not myr:
    raise bc.BuildError("the ombuds' table of other complaint issues is not headed 2026 2025 2024")
OFN = {'complaints': int(mo.group(1)), 'events': int(mp.group(1)), 'children_2025': int(mc.group(1)), 'children_2026': int(mc.group(2)), 'court_row': [int(x) for x in mcr.groups()],
       'suppressed': '*' in o26 and 'number of children' in o26.lower()}
Q_OF_C, Q_OF_E, Q_OF_K = dq(OF, 'Complaints received', mo.group(0)), dq(OF, 'Placement exceptions', mp.group(0)), dq(OF, 'Placement exceptions', mc.group(0))

# the Commission on Judicial Conduct's docket for 2025
DK = 'cjc/cjc_docket.html'
dk = text(DK)
if 'Activity - Docket 2025' not in dk:
    raise bc.BuildError('the docket page is not the 2025 docket')
DK_LABELS = ['Matters pending on January 1, 2025', 'Complaints filed', 'Requests to reopen dismissed complaints', 'Total Complaints', 'Complaint withdrawn by complainant',
             'Insufficient evidence to proceed', 'Lack of jurisdiction', 'Left office unrelated to CJC action', 'Legal issues not involving ethics violations', 'No basis to reopen',
             'No Code violation found', 'Unsubstantiated', 'Admonishment', 'Recommended removal to Supreme Court', 'Reprimand', 'Total Complaints Disposed',
             'Matters Pending on December 31, 2025', 'Total inquiries filed']
DKN = {}
for lbl in DK_LABELS:
    mm = re.search(re.escape(lbl) + r'\s+(\d+)', dk)
    if not mm:
        raise bc.BuildError('docket row not found: ' + lbl)
    DKN[lbl] = int(mm.group(1))
Q_DK_NOTE = dq(DK, 'note under the docket', 'A single disposition by the Commission can sometimes close more than one complaint.')

# the Supreme Court commission's 2021 study, chapter 7
GJ, GJR = 'gjc/20_GJS_Chapter7.pdf', 'gjc/21_GJS_Chapter7Recommendations.pdf'
Q_GJ = {'vary': dq(GJ, 'chapter 7', 'GAL programs and training vary widely by county'),
        'guidebook': dq(GJ, 'chapter 7', 'currently on the AOC website dates from 2008'),
        'bias': dq(GJ, 'chapter 7', 'The statute does not require that GALs receive training on gender bias or any other form of bias'),
        'last': dq(GJ, 'chapter 7', 'The 2016 Residential Time Summary Report by the Administrative Office of the Courts (the last report available)'),
        'noncomp': dq(GJ, 'chapter 7', 'substantial non-compliance with reporting requirements'),
        'repeal': dq(GJR, 'recommendations', 'repealing requirements related to the filing of "residential time summary reports"'),
        'sample': dq(GJR, 'recommendations', 'an annual record review based on a sample of cases')}

# each county's local rules: a first pass by word count (admin edition only)
IDX = 'lcr/local_superior_court_rules_index_page.html'
_idx = open(P(IDX), encoding='utf-8', errors='replace').read()
OFFSITE = sorted({squash(nm) for u, nm in re.findall(r'href="([^"]+)"[^>]*>\s*([^<]*?(?:Superior|County|Court)[^<]*)', _idx) if u.startswith('http') and 'courts.wa.gov' not in u})
LCR_FILES = sorted(k for k in PINNED if k.startswith('lcr/') and k.endswith('.pdf'))
LCR = {}
for rel in LCR_FILES:
    t = text(rel)
    near = sum(1 for mm in re.finditer(r'guardians? ad litem', t, re.I) if re.search(r'grievance|complaint', t[max(0, mm.start() - 300):mm.end() + 300], re.I))
    LCR[rel] = {'chars': len(t), 'gal': n(t, r'guardians? ad litem'), 'near': near, 'galr': n(t, r'GALR')}
    del _text[rel]
court_of = lambda rel: re.sub(r'^LCR_\d+_|_SUP\.pdf$', '', os.path.basename(rel)).replace('_', ' ')
JOINT = {'Asotin Garfield Columbia': 3, 'Ferry Pend Oreille Stevens': 3, 'Klickitat Skamania': 2, 'Pacific Wahkiakum': 2}
LCR_N = {'files': len(LCR_FILES), 'counties': sum(JOINT.get(court_of(x), 1) for x in LCR_FILES), 'unread': sorted(os.path.basename(x) for x in LCR_FILES if LCR[x]['chars'] < 1000),
         'readable': sum(1 for x in LCR_FILES if LCR[x]['chars'] >= 1000), 'gal': sum(1 for x in LCR_FILES if LCR[x]['gal'] > 0), 'near': sum(1 for x in LCR_FILES if LCR[x]['near'] > 0),
         'without': sorted(os.path.basename(x) for x in LCR_FILES if LCR[x]['chars'] >= 1000 and LCR[x]['near'] == 0)}

# records --------------------------------------------------------------------------------------------------------
spine = []


def rec(stream, release, entity, id_system, name, fields, doc_key, admin=None):
    rid = b.record(stream, release, entity, id_system, name, fields, doc_key)
    r = b.rec_by_id[rid]
    row = {'record_id': rid, 'doc_id': r['doc_id'], 'entity_id': r['entity_id'], 'stream': r['stream'], 'release': r['release'], 'fields': r['fields'],
           'visibility': 'admin' if admin else 'public'}
    if admin:
        row['visibility_reason'] = admin
    if rid not in {x['record_id'] for x in spine}:
        spine.append(row)
    return rid


LAW_REL = f'law and court rules as published and read on {READ}'
MREC = {}


def measure(cite, rel, what, value, how):
    """One thing counted in one section of law or court rule. The entity is the section, so a finding counts sections."""
    MREC[(cite, what)] = rec('law_text_measure', LAW_REL, 'wa-law:' + cite, 'washington_law_or_court_rule_citation', cite,
                             {'Citation': cite, 'What Was Counted': what, 'Value': str(value), 'How It Was Counted': how}, rel)
    return MREC[(cite, what)]


for c in GAL_SECTIONS:
    measure('RCW ' + c, RCWF(c), 'sentences joining a criminal history to a bar or removal', BAR[c], BAR_RULE)
    measure('RCW ' + c, RCWF(c), 'words requiring a public record that the check was done', PUB[c], PUB_RULE)
measure('RCW 13.34.100', DEP, 'criminal history period (years)', 10, "the number in subsection (3)(j): 'for the period covering 10 years prior to the appointment'")
measure('RCW 13.34.100', DEP, 'fingerprint check repeated every (years)', 3, "the number in subsection (3): 'fingerprint-based background checks shall be updated every three years'")
measure('RCW 26.12.175', FAM, 'criminal history period (years)', 10, "the number in subsection (3)(j): 'for the period covering ten years prior to the appointment'")
measure('RCW 26.12.175', FAM, "times 'federal bureau' or 'fingerprint' appear", FAM_FBI, "times 'federal bureau' or 'fingerprint' appear in the saved page")
measure('GALR 7', G7, 'days to resolve a complaint filed while the case is pending (at most)', 25, 'the number in paragraph (g)')
measure('GALR 7', G7, 'days to resolve a complaint filed after the case ends (at most)', 60, 'the number in paragraph (g)')
measure('GALR 7', G7, "times the word 'public' appears", G7_PUBLIC, "times a word beginning 'public' appears in the rule's text")
for k_, lbl_ in (('paragraphs', 'paragraphs (A) to (D)'), ('should', "times 'should' appears in paragraphs (A) to (D)"), ('shall', "times 'shall' appears in paragraphs (A) to (D)"),
                 ('guardian', "times 'guardian' appears in paragraphs (A) to (D)")):
    measure(CJC + 'Rule 2.15', CJ, lbl_, R215[k_], "counted in the rule's own text, from its heading to the word Comments")
measure(CJC + 'Rule 2.12', CJ, 'paragraph (A) names court staff, court officials and others under the judge\'s direction and control', 'yes', 'the sentence is quoted in the bundle')
measure('RCW 26.44.030', MR, 'hours to report (at most)', 48, 'the number in subsection (1)(h)')
measure('RCW 26.44.030', MR, 'hours for the department to notify law enforcement in an emergency case', 24, 'the number in subsection (4)')
measure('RCW 26.44.030', MR, 'hours for the department to notify law enforcement in all other cases', 72, 'the number in subsection (4)')
measure('RCW 26.44.030', MR, 'days an investigation may run (at most, with the exception the sentence names)', 90, 'the number in subsection (13)(a)')
measure('RCW 26.09.140', RCWF('26.09.140'), "times 'appoint' appears", APPOINT_140, "times 'appoint' appears in the saved page")
measure('RCW 26.09.231 and RCW 26.18.230', RCWF('26.18.230'), "times 'annual', 'publish', 'legislature', 'compile' or 'transmit' appear", RTS_WORDS,
        'counted in the two sections\' own words, each from its heading to its bracketed history note')
measure('CR 71', 'rules/CR_71.pdf', 'days of notice before a withdrawal takes effect (at least)', 10, 'the number in section (c)(1)')
measure('CR 63', 'rules/CR_63.pdf', "times 'reassign' appears", C63['reassign'], "counted in the rule's text")
measure('CR 63', 'rules/CR_63.pdf', "times the word 'notice' appears", C63['notice'], "counted in the rule's text")
measure('CR 63', 'rules/CR_63.pdf', "times 'disab' appears (disability)", C63['disab'], "counted in the rule's text")
ML = lambda cite, what: R(MREC[(cite, what)])

A21REC = rec('aoc_dependency_timeliness_yearly_report', 'Dependent Children in Washington State: Case Timeliness and Outcomes, 2021 annual report', 'aoc-dependency-timeliness:2021:statewide',
             'aoc_report_year_and_area', 'Statewide, 2021',
             {'Year': '2021', 'Area': 'Statewide', 'Cases With Fact-Finding Within 75 Days Of The Petition (percent, as printed)': str(PCT75), 'Change From The Year Before (points; the sentence prints it with a percent sign)': str(RISE75),
              'Median Days From Petition To Fact-Finding (as printed)': str(MEDIAN75), 'Yearly Reports Archived On The Page': ', '.join(ARCHIVED),
              'Current Figures Are On': 'a Tableau Public dashboard (public.tableau.com), not pulled' if DASH_TABLEAU else ''}, A21)
JREL = JDP_TITLE
JREC = {}
for r in JCOURTS + [JTOT]:
    nm = r['A'].replace(' COUNTY SUPERIOR COURT', '') if r is not JTOT else 'STATEWIDE'
    JREC[nm] = rec('aoc_juvenile_dependency_filings', JREL, 'wa-county:' + nm, 'county_name_as_printed', r['A'],
                   {'Court (as printed)': r['A'], 'Year': '2025', 'Dependency': r['C'], 'Termination': r['E'], 'Total Filings (all ten case types in the table)': r['L']}, JDP)
SREC = {}
for c in SCOURTS:
    f = {'Court (as printed)': c['name']}
    f.update(c['cells'])
    f['2023 Survey Not Received (the table marks the court)'] = 'yes' if c['mark'] else 'no'
    f['Counties The Court Covers'] = str(counties_in(c['name']))
    SREC[c['name']] = rec('aoc_superior_court_staffing', STF_ASOF, 'wa-superior-court:' + c['name'], 'superior_court_name_as_printed', c['name'], f, STF)
STREC = rec('aoc_superior_court_staffing', STF_ASOF, 'wa-superior-court:Statewide Total', 'superior_court_name_as_printed', 'Statewide Total',
            dict({'Court (as printed)': 'Statewide Total'}, **{lbl: tidy(STOT.get(c, '')) for c, lbl in SCOLS}), STF)
PREL = f"Public Disclosure Commission contributions dataset kv7h-kjye, office SUPERIOR COURT JUDGE, receipts {PDC_N['first']} to {PDC_N['last']}, read {READ}"
PREC = {}
yrs = lambda rs: '; '.join(f'{y}: {c:,}' for y, c in years(rs).items()) or 'none'
for c in COUNTY_LIST:
    rs = by_county.get(c, [])
    PREC[c] = rec('pdc_superior_court_judge_contribution_counts', PREL, 'wa-county:' + c, 'county_name_as_printed', c,
                  {'County (as the file prints it)': c, 'Contribution Records': str(len(rs)), 'Campaign Filers (distinct filer IDs)': str(len({r['filer_id'] for r in rs})),
                   'Amount (dollars)': money(cents(rs)), 'Records By Election Year': yrs(rs), 'Records Whose Occupation Field Says Attorney Or Lawyer': str(OCC_LAW(rs)),
                   'Records With A Blank Occupation Field': str(OCC_BLANK(rs)), 'First Receipt Date': min((r['receipt_date'][:10] for r in rs if r['receipt_date']), default=''),
                   'Last Receipt Date': max((r['receipt_date'][:10] for r in rs if r['receipt_date']), default='')}, PDC)
PSREC = rec('pdc_superior_court_judge_contribution_counts', PREL, 'wa:all-counties', 'county_name_as_printed', 'ALL COUNTIES',
            {'County (as the file prints it)': 'ALL COUNTIES', 'Contribution Records': str(PDC_N['sc']), 'Campaign Filers (distinct filer IDs)': str(PDC_N['filers']), 'Amount (dollars)': money(PDC_N['cents']),
             'Records By Contributor Category': '; '.join(f'{k}: {v:,}' for k, v in PDC_N['category'].items()), 'Records Whose Occupation Field Says Attorney Or Lawyer': str(PDC_N['occ_law']),
             'Records With A Blank Occupation Field': str(PDC_N['occ_blank']), 'Counties With Records (of 39)': str(PDC_N['counties']), 'First Receipt Date': PDC_N['first'], 'Last Receipt Date': PDC_N['last']}, PDC)
WH = by_county.get('WHATCOM', [])
del sc
RTREC = rec('aoc_residential_time_summary_report', 'Residential Time Summary Report, 2016', 'aoc-residential-time-summary:2016:statewide', 'aoc_report_year_and_area', 'Statewide, 2016',
            {'Year': '2016', 'Area': 'Statewide', 'Forms Filed': str(RTN['filed']), 'Forms Reported On': str(RTN['reported']), 'Forms Missing Representation': str(RTN['missing']),
             'Neither Side Had A Lawyer (percent, report body)': RTN['body'][0], 'One Side Had A Lawyer (percent, report body)': RTN['body'][1], 'Both Had A Lawyer (percent, report body)': RTN['body'][2],
             'Neither Side Had A Lawyer (percent, summary box)': RTN['box'][0], 'One Side Had A Lawyer (percent, summary box)': RTN['box'][1], 'Both Had A Lawyer (percent, summary box)': RTN['box'][2],
             'What The Count Covers': 'dissolutions with children (not dependency cases)'}, RT)
OFREC = rec('ofco_yearly_report_statewide', "Office of the Family and Children's Ombuds annual report 2026 (September 1, 2025 to August 31, 2026)", 'ofco-annual-report:2026:statewide',
            'ofco_report_year_and_area', 'Statewide, 2026',
            {'Reporting Year': '2026', 'Area': 'Statewide', 'Child Welfare Complaints Received': str(OFN['complaints']), 'Placement Exception Events': str(OFN['events']),
             'Children With A Placement Exception': str(OFN['children_2026']), 'Children With A Placement Exception, The Year Before': str(OFN['children_2025']),
             "Complaint Issue Row: Children's Legal Rights And Court-Related Concerns (2026, 2025, 2024)": ', '.join(map(str, OFN['court_row']))}, OF)
CJREC = rec('cjc_docket_year', 'Commission on Judicial Conduct, Activity, Docket 2025, as shown on ' + READ, 'cjc-docket:2025', 'cjc_docket_year', 'Docket 2025',
            dict({'Year': '2025'}, **{lbl: str(v) for lbl, v in DKN.items()}), DK)
LREL = f'local superior court rules as filed with the state courts and read on {READ}; word counts by machine, read by no person'
LREC = {}
for rel in LCR_FILES:
    x = LCR[rel]
    LREC[rel] = rec('local_court_rule_file_word_count_unread', LREL, 'wa-local-rule-file:' + os.path.basename(rel), 'local_rule_file_name', court_of(rel),
                    {'File': os.path.basename(rel), 'Court (from the file name)': court_of(rel), 'Counties The File Covers': str(JOINT.get(court_of(rel), 1)), 'Characters Of Readable Text': str(x['chars']),
                     'Mentions Of Guardian Ad Litem': str(x['gal']), 'Mentions Within 300 Characters Of Grievance Or Complaint': str(x['near']), 'Mentions Of GALR': str(x['galr'])}, rel, admin='single_record')

# press and watchdog leads: carried word for word from the answer key's own list, as admin records, never as findings
_key = json.load(open(KEYP, encoding='utf-8'))
LEADS = _key['leads_not_findings']
del _key
LEADREC = {}
for L in LEADS:
    LEADREC[L['id']] = rec('press_or_watchdog_claim_lead_not_a_finding', f'as listed in answer key v0.2 on {READ}; not an official record', 'lead:' + L['id'], 'answer_key_lead_number', L['id'],
                           {'Lead': L['id'], 'Source': L['source'], 'How It Was Read': L['read'], 'Claims (not findings)': ' | '.join(L['claims']),
                            'Official Record That Would Settle It': L['official_record_that_would_settle_it']}, 'key', admin='single_record')

# totals -----------------------------------------------------------------------------------------------------------
T = {}


def tot(tid, what, value, unit, rule, keys):
    b.total(tid, what, value, unit, rule, keys)
    T[tid] = value


yes = lambda cite: 'yes'   # a row marked yes rests on a sentence quoted in the bundle under that cite (the quote is checked against its source)
tot('T01A', 'Dependency cases: the national fingerprint check is required (RCW 13.34.100(3)(i))', yes('RCW 13.34.100(3)(i)'), 'sentence of law', 'the sentence is quoted in report 02', [DEP])
tot('T01B', "Family law cases: times 'federal bureau' or 'fingerprint' appear in RCW 26.12.175", FAM_FBI, 'words', "counted in the saved page", [FAM])
tot('T01C', 'Criminal history period in each of the two sections', [10, 10], 'years (dependency, family law)', 'the number in subsection (3)(j) of each', [DEP, FAM])
tot('T02A', 'Guardian ad litem sections read', len(GAL_SECTIONS), 'sections', 'RCW ' + ', '.join(GAL_SECTIONS), [RCWF(c) for c in GAL_SECTIONS])
tot('T02B', 'Sentences in those sections joining a criminal history to a bar or removal', [BAR[c] for c in GAL_SECTIONS], 'sentences, section by section in the order above', BAR_RULE, [RCWF(c) for c in GAL_SECTIONS])
tot('T02C', 'Words in those sections requiring a public record that the check was done', sum(PUB.values()), 'words', PUB_RULE, [RCWF(c) for c in GAL_SECTIONS])
tot('T03A', 'GALR 7: days to resolve a complaint', [25, 60], 'days (case pending, case ended)', 'the numbers in paragraph (g)', [G7])
tot('T03B', "GALR 7: times the word 'public' appears", G7_PUBLIC, 'words', "words beginning 'public' in the rule's text", [G7])
tot('T04A', "Rule 2.15: paragraphs, and times 'should', 'shall' and 'guardian' appear in them", [R215['paragraphs'], R215['should'], R215['shall'], R215['guardian']],
    'paragraphs, should, shall, guardian', "counted from the rule's heading to the word Comments", [CJ])
tot('T05A', 'Mandated reporting clocks in RCW 26.44.030', [48, 24, 72, 90], 'hours to report, hours to law enforcement (emergency), hours (other cases), days of investigation',
    'the numbers in subsections (1)(h), (4) and (13)(a)', [MR])
tot('T06A', 'Fact-finding within 75 days of the petition, statewide, 2021', PCT75, 'percent of cases, as the courts print it', 'the sentence under Exhibit 2 of the 2021 yearly report', [A21])
tot('T06B', "Change from 2020 (the sentence prints 'increased " + str(RISE75) + "%'; the chart above it prints " + str(PCT75 - RISE75) + ' for 2020 and ' + str(PCT75) + ' for 2021)', RISE75, 'points', 'the same sentence and the chart above it', [A21])
tot('T06C', 'Median days from petition to fact-finding, 2021', MEDIAN75, 'days', 'the sentence under Exhibit 3', [A21])
tot('T06D', 'Yearly reports archived on the courts\' dashboard page', ARCHIVED, 'report years', 'links on the saved page whose address ends in archived-report/<year>-dependent-children-annual-report.pdf', ['aoc/dependency_dashboard_about_page.html'])
tot('T06E', 'The current dashboard is served from Tableau Public', 'yes' if DASH_TABLEAU else 'no', 'saved page', "the saved page holds the address public.tableau.com/views/DependencyDashboard", ['aoc/dependency_dashboard_v4_page.html'])
tot('T07A', 'County superior court rows in the 2025 filings table', len(JCOURTS), 'courts', "rows whose name ends in SUPERIOR COURT", [JDP])
tot('T07B', 'Statewide filings, 2025', [int(JTOT['C']), int(JTOT['E']), int(JTOT['L'])], 'dependency, termination, all ten case types', "the table's Statewide Total row", [JDP])
tot('T07C', 'Whatcom County filings, 2025', [int(x) for x in (lambda r: (r['C'], r['E'], r['L']))([r for r in JCOURTS if r['A'].startswith('WHATCOM')][0])], 'dependency, termination, all ten case types', "the table's own row", [JDP])
tot('T07D', 'The county rows add up to the statewide row', 'yes' if JSUM else 'no', 'check', 'dependency and total filings, summed over the county rows', [JDP])
tot('T08A', 'Superior courts in the staffing table', len(SCOURTS), 'courts', 'rows with a number of judges', [STF])
tot('T08B', 'Judges and full-time commissioners statewide', [float(STOT['B']), float(STOT['D'])], 'full-time equivalents (judges, full-time commissioners)', "the table's Statewide Total row", [STF])
tot('T08C', 'Courts with one judge and no full-time commissioner', ONE, 'courts, in the order of the table', 'Judges (FTE) is 1 and Full-Time Commissioners is empty or 0', [STF])
tot('T08D', 'Counties those courts cover', ONE_COUNTIES, 'counties', 'the county names in each court\'s printed name', [STF])
tot('T08E', "Courts the table marks '2023 survey not received'", MARKED, 'courts', "rows carrying the table's mark", [STF])
tot('T08F', 'Whatcom: judges and full-time commissioners', [[c['judges'], c['ftc']] for c in SCOURTS if c['name'].startswith('Whatcom')][0], 'full-time equivalents', "the table's own row", [STF])
tot('T08G', 'The court rows add up to the statewide judges', 'yes' if SSUM else 'no', 'check', 'Judges (FTE) summed over the court rows', [STF])
tot('T09A', 'Contribution records for every judge office in the file', PDC_N['all'], 'contribution records', 'rows of the saved file', [PDC])
tot('T09B', 'Those records by office', [[k, v] for k, v in OFFICES.items()], 'contribution records', "the file's office column, upper case", [PDC])
tot('T09C', 'Superior Court judge campaigns: records, filers, counties with records', [PDC_N['sc'], PDC_N['filers'], PDC_N['counties']], 'contribution records, distinct filer IDs, counties of 39', 'office is SUPERIOR COURT JUDGE', [PDC])
tot('T09D', 'Superior Court judge campaigns: amount', PDC_N['cents'], 'cents', 'the amount column, summed', [PDC])
tot('T09E', 'Those records by contributor category', [[k, v] for k, v in PDC_N['category'].items()], 'contribution records', "the file's contributor_category column", [PDC])
tot('T09F', "Records whose occupation field says attorney or lawyer, and records where it is blank", [PDC_N['occ_law'], PDC_N['occ_blank']], 'contribution records', 'the occupation field as filed; a floor on the text, not a count of lawyers or of people', [PDC])
tot('T09G', 'Counties with no Superior Court judge records', PDC_N['none'], 'counties', "counties of the 39 absent from the file's jurisdiction_county column", [PDC])
tot('T09H', 'First and last receipt dates', [PDC_N['first'], PDC_N['last']], 'dates', 'the receipt_date column', [PDC])
tot('T09I', 'Whatcom County: records and filers', [len(WH), len({r['filer_id'] for r in WH})], 'contribution records, distinct filer IDs', "jurisdiction_county is WHATCOM", [PDC])
tot('T09J', 'Whatcom County: records by election year', [[y, c] for y, c in years(WH).items()], 'contribution records', 'the election_year column', [PDC])
tot('T10A', 'Residential time summary forms, 2016', [RTN['filed'], RTN['reported'], RTN['missing']], 'forms filed, forms reported on, forms missing representation', "the report's own sentences", [RT])
tot('T10B', 'Who had a lawyer, as the report body prints it', [float(x) for x in RTN['body']], 'percent: neither side, one side, both', "the report's body", [RT])
tot('T10C', 'Who had a lawyer, as the summary box prints it', [float(x) for x in RTN['box']], 'percent: neither side, one side, both', "the report's summary box; the two sets differ and both are shown", [RT])
tot('T10D', "Times 'annual', 'publish', 'legislature', 'compile' or 'transmit' appear in RCW 26.09.231 and 26.18.230", RTS_WORDS, 'words', "counted in the two sections' own words", [RCWF('26.09.231'), RCWF('26.18.230')])
tot('T11A', "Times 'appoint' appears in RCW 26.09.140", APPOINT_140, 'words', 'counted in the saved page', [RCWF('26.09.140')])
tot('T12A', 'CR 71: days of notice before a withdrawal takes effect', 10, 'days, at least', 'the number in section (c)(1)', ['rules/CR_71.pdf'])
tot('T13A', "CR 63: times 'reassign', 'notice' and 'disab' appear", [C63['reassign'], C63['notice'], C63['disab']], 'words', "counted in the rule's text", ['rules/CR_63.pdf'])
tot('T13B', 'RCW 2.56.230 is pinned and read', RCW_2_56_230_CHARS, 'characters of text', 'the saved page from its heading', [RCWF('2.56.230')])
tot('T14A', "Ombuds, 2026: child welfare complaints, placement exception events", [OFN['complaints'], OFN['events']], 'complaints, events', "the report's own sentences", [OF])
tot('T14B', 'Children with a placement exception', [OFN['children_2025'], OFN['children_2026']], 'children (2025, 2026)', "the report's own sentence", [OF])
tot('T14C', "The complaint-issue row 'Children's legal rights and court-related concerns'", OFN['court_row'], 'complaint issues (2026, 2025, 2024)', "the report's table of other complaint issues", [OF])
tot('T14D', 'The report hides small regional counts', 'yes' if OFN['suppressed'] else 'no', 'check', "the report's tables by number of children carry the mark *", [OF])
tot('T15A', 'Commission on Judicial Conduct, 2025: complaints filed, disposed, pending on December 31', [DKN['Complaints filed'], DKN['Total Complaints Disposed'], DKN['Matters Pending on December 31, 2025']], 'complaints', 'the docket page for 2025', [DK])
tot('T15B', 'Dismissed as legal issues not involving ethics violations; dismissed as unsubstantiated', [DKN['Legal issues not involving ethics violations'], DKN['Unsubstantiated']], 'complaints', 'the docket page for 2025', [DK])
tot('T15C', "Complaints closed under the docket's heading Public Cases: by admonishment, by reprimand, by a recommended removal sent to the Supreme Court", [DKN['Admonishment'], DKN['Reprimand'], DKN['Recommended removal to Supreme Court']], 'complaints', 'the docket page for 2025', [DK])
DK_DISMISSED = ['Complaint withdrawn by complainant', 'Insufficient evidence to proceed', 'Lack of jurisdiction', 'Left office unrelated to CJC action', 'Legal issues not involving ethics violations',
                'No basis to reopen', 'No Code violation found', 'Unsubstantiated']
DK_PUBLIC = ['Admonishment', 'Recommended removal to Supreme Court', 'Reprimand']
DK_DIS_N, DK_PUB_N = sum(DKN[x] for x in DK_DISMISSED), sum(DKN[x] for x in DK_PUBLIC)
if DK_DIS_N + DK_PUB_N != DKN['Total Complaints Disposed']:
    raise bc.BuildError('the docket rows do not add up to the complaints disposed')
tot('T15D', 'The eight dismissed rows; the three public rows; complaints disposed (the first two add up to the third)', [DK_DIS_N, DK_PUB_N, DKN['Total Complaints Disposed']], 'complaints', 'the rows of the docket page for 2025, added', [DK])
tot('T17A', 'Local rule files on the state courts site, and the counties they cover', [LCR_N['files'], LCR_N['counties']], 'files, counties', 'the 26 pinned files; a joint court\'s file covers each of its counties', LCR_FILES)
tot('T17B', 'Courts the state index sends to a county site', OFFSITE, 'courts', 'links on the saved index page that leave courts.wa.gov', [IDX])
tot('T17C', 'Rule files with no readable text', LCR_N['unread'], 'files', 'under 1,000 characters from pdftotext', LCR_FILES)
tot('T17D', 'Readable files; files mentioning a guardian ad litem; files where that sits near grievance or complaint', [LCR_N['readable'], LCR_N['gal'], LCR_N['near']], 'files',
    "'guardian ad litem' within 300 characters of 'grievance' or 'complaint'; a pointer for reading, read by no person", LCR_FILES)
tot('T17E', 'Readable files without that nearness', LCR_N['without'], 'files', 'the same count; not a statement about any court', LCR_FILES)
ADMIN_TOTALS = {'T17A', 'T17B', 'T17C', 'T17D', 'T17E'}

# findings ---------------------------------------------------------------------------------------------------------------
FID, FS = {}, {}
CW, CT = ['child_welfare', 'courts'], ['courts']
NO_NAMES = 'which cases, children, parents, families and reporters: none is named in the sources used, and none is named here'


def finding(k, title, key_kind, duty, def_id, status, kinds, domains, statement, cites, rids, count, unit, not_shown, facts, says, admin=None):
    extra = {'title': title, 'kind_in_the_answer_key': key_kind, 'duty_holder': duty, 'edition': 'admin' if admin else 'public'}
    if admin:
        extra.update({'visibility': 'admin', 'visibility_reason': admin})
    FID[k] = b.finding(def_id, '1', status, kinds, domains, statement, [b.law_qid(c) for c in cites], rids, count, unit, not_shown, extra=extra)
    FS[k] = {'title': title, 'key_kind': key_kind, 'duty': duty, 'status': status, 'statement': statement, 'cites': cites, 'facts': facts, 'says': says, 'not_shown': not_shown, 'admin': admin,
             'count': count, 'unit': unit, 'rids': rids}


F = lambda k: f'[F:{S(FID[k])}]'
c_ = lambda v: f'{v:,}'

finding('F01', 'The 75-day fact-finding hearing', 'law against the record', 'Each superior court (juvenile court)', 'fostercare.courts.fact_finding_within_75_days', 'candidate',
        ['documented_contradiction'], CW,
        f"RCW 13.34.070(1) says the fact-finding hearing shall be held no later than seventy-five days after the petition is filed, unless exceptional reasons for a continuance are found. "
        f"The courts' own yearly report for 2021 prints {PCT75} percent of cases statewide with fact-finding within 75 days, and a median of {MEDIAN75} days. "
        "The missing piece is how many of the later cases had a continuance found, which the report does not count.",
        ['RCW 13.34.070(1)', 'RCW 13.34.070(1), who must prove it', 'RCW 13.34.065(1)(a)'], [A21REC], 1, 'yearly report (2021, statewide)',
        [NO_NAMES, 'any county figure: the 2021 report is used for its statewide figure only', 'any year after 2021'],
        [(f'cases with fact-finding within 75 days of the petition, 2021, statewide (percent): {PCT75}', f'{R(A21REC)} {Qd(Q_A21_PCT)}'),
         (f'median days from petition to fact-finding, 2021: {MEDIAN75}', f'{R(A21REC)} {Qd(Q_A21_MED)}'),
         (f'record: Administrative Office of the Courts, Dependent Children in Washington State: Case Timeliness and Outcomes, 2021 annual report', D(A21))],
        [(f"the {PCT75} percent is the courts' own published measure, for 2021, the last yearly report archived on the page", f"{R(A21REC)} {D('aoc/dependency_dashboard_about_page.html')}"),
         ('the law allows a continuance for exceptional reasons; the report does not count how many late cases had one', f"{Q('RCW 13.34.070(1)')} {D(A21)}"),
         ('current county figures live on a Tableau Public dashboard that was not pulled (G02)', 'G02'),
         ('the report imputes a date where no hearing is recorded (stipulation or dismissal)', Qd(Q_A21_IMP))])

finding('F02', 'What a guardian ad litem must put on record, and who sees it', 'what the law requires and does not', 'Each guardian ad litem program and each superior court',
        'fostercare.courts.guardian_ad_litem_background_record', 'found', ['legislative_gap'], CW,
        f"Washington law requires each guardian ad litem program to keep a background record for each guardian ad litem and to give it to the court. The parties get a copy without the criminal check results and the criminal history. "
        f"In the {len(GAL_SECTIONS)} guardian ad litem sections read, {sum(BAR.values())} sentences join a criminal history to a bar or removal, and {sum(PUB.values())} words require a public record that the check was done.",
        ['RCW 13.34.100(3)', 'RCW 13.34.100(3)(g)', 'RCW 13.34.100(3)(h)', 'RCW 13.34.100(3), to the court', 'RCW 13.34.100(3), copy to the parties', 'RCW 13.34.100(3), criminal part withheld',
         'RCW 13.34.100(8)', 'RCW 13.34.100(9)', 'RCW 13.34.100, finding of 2017 c 99 s 1', 'RCW 26.12.175(3)', 'RCW 26.12.175(3), to the court', 'RCW 26.12.175(3), copy to the parties',
         'RCW 26.12.175(3), criminal part withheld', 'RCW 26.12.175(5)'],
        [MREC[('RCW ' + c, w)] for c in GAL_SECTIONS for w in ('sentences joining a criminal history to a bar or removal', 'words requiring a public record that the check was done')],
        len(GAL_SECTIONS), 'sections of law read',
        [NO_NAMES, 'any guardian ad litem by name', 'law outside the ten sections: chapter 43.43 RCW, county registry rules and case law are not read'],
        [(f'sections read: {len(GAL_SECTIONS)} (RCW {", ".join(GAL_SECTIONS)})', ML('RCW 13.34.100', 'sentences joining a criminal history to a bar or removal')),
         (f'sentences joining a criminal history to a bar or removal: {sum(BAR.values())}', ' '.join(ML('RCW ' + c, 'sentences joining a criminal history to a bar or removal') for c in GAL_SECTIONS)),
         (f'words requiring a public record that the check was done: {sum(PUB.values())}', ' '.join(ML('RCW ' + c, 'words requiring a public record that the check was done') for c in GAL_SECTIONS))],
        [('the background record goes to the court; parties get a copy without the criminal check results and criminal history', f"{Q('RCW 13.34.100(3), to the court')} {Q('RCW 13.34.100(3), criminal part withheld')} {Q('RCW 26.12.175(3), criminal part withheld')}"),
         ('the count of 0 covers the ten sections named, not all of Washington law (G05)', 'G05'),
         ("RCW 13.34.100(8) and (9) do require action for volunteers: a program review within five judicial days on a party's request, and removal by the court of a volunteer removed from another county's registry or found to have made a materially false statement under oath", f"{Q('RCW 13.34.100(8)')} {Q('RCW 13.34.100(9)')}"),
         ('those two subsections name court-appointed special advocates and volunteer guardians ad litem, not paid ones', f"{Q('RCW 13.34.100(9)')}"),
         ("the legislature's 2017 finding, printed in the notes under RCW 13.34.100, says courts must be notified when a guardian ad litem is removed from a county's registry and that there is no requirement that a county must act on that information", Q('RCW 13.34.100, finding of 2017 c 99 s 1'))])

finding('F03', 'The family-law check is narrower than the dependency check', 'what the law requires and does not', 'Legislature (statute); each guardian ad litem program',
        'fostercare.courts.guardian_ad_litem_check_family_law_and_dependency', 'found', ['legislative_gap'], CW,
        f"For a guardian ad litem in a dependency case, RCW 13.34.100(3)(i) requires a national check from the federal bureau of investigation based on fingerprints, repeated every three years. "
        f"In the family-law section, RCW 26.12.175, the words 'federal bureau' and 'fingerprint' appear {FAM_FBI} times.",
        ['RCW 13.34.100(3)(i)', 'RCW 13.34.100(3)(j)', 'RCW 13.34.100(3), updates', 'RCW 26.12.175(3)(i)', 'RCW 26.12.175(3)(j)', 'RCW 26.12.175(3), updates'],
        [MREC[('RCW 13.34.100', 'criminal history period (years)')], MREC[('RCW 13.34.100', 'fingerprint check repeated every (years)')], MREC[('RCW 26.12.175', 'criminal history period (years)')],
         MREC[('RCW 26.12.175', "times 'federal bureau' or 'fingerprint' appear")]], 2, 'sections of law read',
        [NO_NAMES, 'what any check returned for any person'],
        [('dependency: national FBI fingerprint check required: yes', Q('RCW 13.34.100(3)(i)')),
         (f"family law: the words federal bureau or fingerprint appear: {FAM_FBI}", ML('RCW 26.12.175', "times 'federal bureau' or 'fingerprint' appear")),
         ('dependency: fingerprint check repeated every three years: yes', f"{Q('RCW 13.34.100(3), updates')} {ML('RCW 13.34.100', 'fingerprint check repeated every (years)')}")],
        [('both sections require the state patrol check and ten years of criminal history as defined in RCW 9.94A.030', f"{Q('RCW 13.34.100(3)(j)')} {Q('RCW 26.12.175(3)(i)')} {Q('RCW 26.12.175(3)(j)')}"),
         ("what the state patrol's file holds from city jails or other states is not read yet (G06)", 'G06')])

finding('F04', 'A complaint about a guardian ad litem goes to the same court, and nothing requires a public list', 'what the law requires and does not', 'Each superior court; the state court administrator',
        'fostercare.courts.guardian_ad_litem_grievance_rule', 'found', ['legislative_gap'], CW,
        f"GALR 7 has each court write its own grievance rules. Complaints are confidential until merit is found, must be resolved within 25 days while the case is pending or 60 days after it ends, "
        f"and the court keeps its record of grievances for its own reference purposes. The word 'public' appears {G7_PUBLIC} times in the rule.",
        ['GALR 7', 'GALR 7(e)', 'GALR 7(g)', 'GALR 7(h)', 'GALR 7(i)'],
        [MREC[('GALR 7', w)] for w in ('days to resolve a complaint filed while the case is pending (at most)', 'days to resolve a complaint filed after the case ends (at most)', "times the word 'public' appears")],
        1, 'court rule read',
        [NO_NAMES, 'any grievance, any guardian ad litem and any outcome: no grievance record is pinned', "any county's own grievance rule"],
        [('days to resolve while the case is pending: 25', ML('GALR 7', 'days to resolve a complaint filed while the case is pending (at most)')),
         ('days after the case ends: 60', ML('GALR 7', 'days to resolve a complaint filed after the case ends (at most)')),
         (f'times the word public appears in GALR 7: {G7_PUBLIC}', ML('GALR 7', "times the word 'public' appears"))],
        [('complaints are confidential until merit is found', Q('GALR 7(e)')),
         ('the court keeps its record of grievances for its own reference purposes', Q('GALR 7(h)')),
         ('a removal must be sent to the state court administrator, who forwards it to every superior court at least twice a year', Q('GALR 7(i)')),
         ("the press figures (31 grievances in six counties, four with merit, no removal reported to the administrator in five years) are leads, held in the admin edition until the courts' own records support them", 'G04')])

finding('F05', 'When misconduct comes out in court, the judge\'s rule says should', 'what the law requires and does not', 'Each judicial officer; Commission on Judicial Conduct',
        'fostercare.courts.judge_response_to_misconduct_rule', 'found', ['legislative_gap'], CT,
        f"Rule 2.15 of the Code of Judicial Conduct has {R215['paragraphs']} paragraphs on what a judge does about misconduct by another judge or a lawyer. The word 'should' appears {R215['should']} times in them, "
        f"'shall' {R215['shall']} times and 'guardian' {R215['guardian']} times. The rule's own comment says judges are not required to report.",
        [CJC + 'Rule 2.15(A)', CJC + 'Rule 2.15(B)', CJC + 'Rule 2.15(C)', CJC + 'Rule 2.15(D)', CJC + 'Rule 2.15, comment [1]', CJC + 'Rule 2.12(A)'],
        [MREC[(CJC + 'Rule 2.15', w)] for w in ('paragraphs (A) to (D)', "times 'should' appears in paragraphs (A) to (D)", "times 'shall' appears in paragraphs (A) to (D)", "times 'guardian' appears in paragraphs (A) to (D)")]
        + [MREC[(CJC + 'Rule 2.12', "paragraph (A) names court staff, court officials and others under the judge's direction and control")]], 2, 'rules of the Code of Judicial Conduct read',
        [NO_NAMES, 'any judge, any case and any complaint', 'any decision or ethics opinion applying either rule: none is read yet'],
        [(f"paragraphs in Rule 2.15: {R215['paragraphs']}", ML(CJC + 'Rule 2.15', 'paragraphs (A) to (D)')),
         (f"times should appears in them: {R215['should']}", ML(CJC + 'Rule 2.15', "times 'should' appears in paragraphs (A) to (D)")),
         (f"times shall appears in them: {R215['shall']}", ML(CJC + 'Rule 2.15', "times 'shall' appears in paragraphs (A) to (D)")),
         (f"times guardian appears in them: {R215['guardian']}", ML(CJC + 'Rule 2.15', "times 'guardian' appears in paragraphs (A) to (D)"))],
        [("the rule's own comment says judges are not required to report the misconduct of other judges or lawyers", Q(CJC + 'Rule 2.15, comment [1]')),
         ('Rule 2.15 names judges and lawyers; a guardian ad litem who is not a lawyer is not named in it', ML(CJC + 'Rule 2.15', "times 'guardian' appears in paragraphs (A) to (D)")),
         ("Rule 2.12(A) says a judge shall require court staff, court officials and others subject to the judge's direction and control to act with fidelity; whether that reaches an appointed guardian ad litem is not stated in the rule and no decision on it is read yet", Q(CJC + 'Rule 2.12(A)'))])

finding('F06', 'Campaign money and stepping aside', 'what the law requires and does not, beside the record', 'Each elected judge; Public Disclosure Commission (the record)',
        'fostercare.courts.judicial_campaign_money_and_disqualification_rule', 'found', ['legislative_gap'], CT,
        f"Rule 2.11(D) says a judge may step aside when a party shows, by a timely motion, that an adverse party gave campaign support in the last six years; Rule 2.11(A)(4) is reserved. "
        f"The state's campaign finance file holds {c_(PDC_N['sc'])} contribution records for Superior Court judge campaigns, from {PDC_N['filers']} campaign filers, in {PDC_N['counties']} of 39 counties.",
        [CJC + 'Rule 2.11(A)', CJC + 'Rule 2.11(A)(4)', CJC + 'Rule 2.11(D)'], [PREC[c] for c in COUNTY_LIST], 39, f"counties ({PDC_N['counties']} with contribution records, {len(PDC_N['none'])} with none)",
        ['any contributor: no name, address, employer or occupation text is carried', 'any match of a contributor to a judge, a ruling, a case or a family', 'any campaign filer by name', NO_NAMES],
        [(f"contribution records, Superior Court judge campaigns: {c_(PDC_N['sc'])}", R(PSREC)), (f"campaign filers: {PDC_N['filers']}", R(PSREC)), (f"counties with records (of 39): {PDC_N['counties']}", R(PSREC)),
         (f"records whose occupation field says attorney or lawyer: {c_(PDC_N['occ_law'])}", R(PSREC)), (f"records with a blank occupation field: {c_(PDC_N['occ_blank'])}", R(PSREC))],
        [("Rule 2.11(D): a judge may step aside on a party's timely motion when an adverse party gave campaign support in the last six years", Q(CJC + 'Rule 2.11(D)')),
         ('Rule 2.11(A)(4) is reserved', Q(CJC + 'Rule 2.11(A)(4)')),
         (f"the records run from {PDC_N['first'][:4]} to {PDC_N['last'][:4]} and count contributions, not people", R(PSREC)),
         (f"the occupation field is as filed and blank in two thirds of records, so {c_(PDC_N['occ_law'])} is a floor on the text, not a count of lawyers", R(PSREC)),
         ('nine counties show no records; that is what the file holds, not proof no money was raised' if len(PDC_N['none']) == 9 else f"{len(PDC_N['none'])} counties show no records; that is what the file holds, not proof no money was raised", ' '.join(R(PREC[c]) for c in PDC_N['none'])),
         ('no contributor is named and no contributor is matched to a case; this lane never looks into a particular family', D(PDC))])

finding('F07', 'The reporting clocks', 'law card', 'Mandated reporters; DCYF; law enforcement', 'fostercare.reporting.mandated_reporting_clocks', 'candidate', ['accountability_gap'], ['child_welfare', 'mandated_reporting'],
        "RCW 26.44.030 sets four clocks: a mandated reporter reports within 48 hours; the department tells law enforcement within 24 hours in an emergency case and within 72 hours in all other cases; "
        "an investigation runs no longer than 90 days, with the exception the sentence names. No public record of how often each clock is met is pinned; that is the missing piece.",
        ['RCW 26.44.030(1)(h)', 'RCW 26.44.030(1)(e)', 'RCW 26.44.030(4), emergency cases', 'RCW 26.44.030(4), all other cases', 'RCW 26.44.030(13)(a)', 'RCW 26.44.030(11)', 'RCW 26.44.080'],
        [MREC[('RCW 26.44.030', w)] for w in ('hours to report (at most)', 'hours for the department to notify law enforcement in an emergency case', 'hours for the department to notify law enforcement in all other cases',
                                               'days an investigation may run (at most, with the exception the sentence names)')], 1, 'section of law read (four clocks)',
        ['any reporter: a reporter is never named or pointed to', NO_NAMES, 'how often any clock was met'],
        [('hours to report: 48', ML('RCW 26.44.030', 'hours to report (at most)')), ('hours for DCYF to tell law enforcement in an emergency: 24', ML('RCW 26.44.030', 'hours for the department to notify law enforcement in an emergency case')),
         ('hours otherwise: 72', ML('RCW 26.44.030', 'hours for the department to notify law enforcement in all other cases')),
         ('days an investigation may run: 90', ML('RCW 26.44.030', 'days an investigation may run (at most, with the exception the sentence names)'))],
        [('guardians ad litem and court-appointed special advocates are mandated reporters', Q('RCW 26.44.030(1)(e)')),
         ('a knowing failure to report is a gross misdemeanor', Q('RCW 26.44.080')),
         ("the reporter's identity is confidential and no reporter is ever named here", Q('RCW 26.44.030(11)')),
         ('no public record of how often each clock is met has been pinned (G07)', 'G07')])

finding('F08', "Each case's form must say who had a lawyer; the last published count is from 2016", 'law against the record', 'Administrative Office of the Courts; parties (the form)',
        'fostercare.courts.who_had_a_lawyer_form_and_last_count', 'candidate', ['legislative_gap', 'documented_anomaly'], ['courts', 'family_law'],
        f"RCW 26.09.231 says the parties to dissolution matters shall file the residential time summary report, and RCW 26.18.230 says the form must record the representation status of the parties. "
        f"Neither section says who must publish a count or how often. The courts' report for 2016 is the last one pinned: of {c_(RTN['reported'])} forms reported on, {RTN['missing']} were missing representation. "
        "The missing piece is whether any report was published after 2016.",
        ['RCW 26.09.231', 'RCW 26.18.230(1)', 'RCW 26.18.230(2)'],
        [RTREC, MREC[('RCW 26.09.231 and RCW 26.18.230', "times 'annual', 'publish', 'legislature', 'compile' or 'transmit' appear")]], 2, 'sources (the 2016 report, and the two sections of law counted together)',
        [NO_NAMES, 'any county figure', 'dependency cases: the forms are filed in dissolutions with children'],
        [(f"forms filed in 2016: {c_(RTN['filed'])}", f'{R(RTREC)} {Qd(Q_RT_FILED)}'), (f"forms reported on: {c_(RTN['reported'])}", f'{R(RTREC)} {Qd(Q_RT_REP)}'),
         (f"forms missing representation: {RTN['missing']}", f'{R(RTREC)} {Qd(Q_RT_MISS)}'),
         (f"neither side had a lawyer (percent, report body): {RTN['body'][0]}", f'{R(RTREC)} {Qd(Q_RT_BODY)}'), (f"one side had a lawyer (percent, report body): {RTN['body'][1]}", f'{R(RTREC)} {Qd(Q_RT_BODY)}'),
         (f"both had a lawyer (percent, report body): {RTN['body'][2]}", f'{R(RTREC)} {Qd(Q_RT_BODY)}'),
         (f"times annual, publish, legislature, compile or transmit appear in RCW 26.09.231 and 26.18.230: {RTS_WORDS}", ML('RCW 26.09.231 and RCW 26.18.230', "times 'annual', 'publish', 'legislature', 'compile' or 'transmit' appear"))],
        [('RCW 26.09.231 says the parties shall file the form and RCW 26.18.230 says the form must record the representation status of the parties; neither section says who must publish a count or how often', f"{Q('RCW 26.09.231')} {Q('RCW 26.18.230(2)')}"),
         (f"the report prints two sets of percentages: {' / '.join(RTN['body'])} in its body and {' / '.join(RTN['box'])} in its summary box; both are shown as printed", f'{Qd(Q_RT_BODY)} {Qd(Q_RT_BOX)}'),
         ('the report says the forms are not verified by any court staff and their completeness is unknown', Qd(Q_RT_UNV)),
         ("the Supreme Court's Gender and Justice Commission called the 2016 report the last report available in 2021 and recommended a yearly sampled review instead", f"{Qd(Q_GJ['last'])} {Qd(Q_GJ['repeal'])} {Qd(Q_GJ['sample'])}"),
         ('whether a later report exists has not been confirmed with the courts (G08)', 'G08'),
         ('this count covers dissolutions with children, not dependency cases', R(RTREC))])

finding('F09', 'Nine courts have one judge', 'how the court is organized', 'Each superior court; Legislature and county (judge positions)', 'fostercare.courts.one_judge_superior_courts', 'found',
        ['documented_anomaly'], CT,
        f"The courts' staffing table lists {len(ONE)} superior courts with one judge and no full-time commissioner. They cover {ONE_COUNTIES} counties. "
        f"Statewide the table lists {float(STOT['B']):g} judges and {float(STOT['D']):g} full-time commissioners. This is how those courts are organized; no rule is claimed to be broken.",
        ['RCW 4.12.050(1)(b)', 'RCW 2.56.230(1)(a)'], [SREC[x] for x in ONE], len(ONE), 'superior courts with one judge and no full-time commissioner',
        ['any judge or commissioner by name: the table prints none', NO_NAMES, 'which cases any judge hears'],
        [(f'courts with one judge and no full-time commissioner: {len(ONE)}', ' '.join(R(SREC[x]) for x in ONE)), (f'counties those courts cover: {ONE_COUNTIES}', ' '.join(R(SREC[x]) for x in ONE)),
         (f"superior court judges statewide: {float(STOT['B']):g}", R(STREC)), (f"full-time commissioners statewide: {float(STOT['D']):g}", R(STREC)),
         ('the nine courts, in the order of the table: ' + '; '.join(ONE), ' '.join(R(SREC[x]) for x in ONE))],
        [('stated as how the court is organized, not as misconduct', D(STF)),
         ('staffing is as of 12/31/2023, the table the courts publish today', D(STF)),
         (f"six courts did not return the 2023 survey and carry earlier figures, three of the nine among them" if (len(MARKED), len(set(MARKED) & set(ONE))) == (6, 3) else
          f"{len(MARKED)} courts did not return the 2023 survey and carry earlier figures, {len(set(MARKED) & set(ONE))} of the nine among them", ' '.join(R(SREC[x]) for x in MARKED)),
         ('several of the nine list a part-time commissioner', ' '.join(R(SREC[x]) for x in ONE)),
         ('which courts with more than one judge keep a separate family or juvenile bench is not in this table (G09)', 'G09')])

finding('F10', 'Judicial conduct complaints, 2025', 'the record', 'Commission on Judicial Conduct', 'fostercare.courts.judicial_conduct_docket_year', 'found', ['documented_anomaly', 'legislative_gap'], CT,
        f"The Commission on Judicial Conduct's docket for 2025 shows {DKN['Complaints filed']} complaints filed and {c_(DKN['Total Complaints Disposed'])} disposed. "
        f"{DKN['Legal issues not involving ethics violations']} were dismissed as legal issues not involving ethics violations. Under the docket's heading Public Cases, {DKN['Admonishment']} complaints were closed by admonishment, "
        f"{DKN['Reprimand']} by reprimand and {DKN['Recommended removal to Supreme Court']} by a recommended removal sent to the Supreme Court. These rows count complaints, not judges, cases or sanctions. The commission's files are exempt from public disclosure during an investigation.",
        ['RCW 2.64.111'], [CJREC], 1, 'yearly docket (2025)',
        ['any judicial officer, complainant or case: the docket page prints none', NO_NAMES, 'which complaints arose from family or dependency cases: the docket does not say'],
        [(f"complaints filed: {DKN['Complaints filed']}", R(CJREC)), (f"complaints disposed: {c_(DKN['Total Complaints Disposed'])}", R(CJREC)),
         (f"dismissed as legal issues not involving ethics violations: {DKN['Legal issues not involving ethics violations']}", R(CJREC)), (f"complaints closed by public admonishment: {DKN['Admonishment']}", R(CJREC)),
         (f"complaints closed by public reprimand: {DKN['Reprimand']}", R(CJREC)),
         (f"complaints closed by a recommended removal sent to the Supreme Court: {DKN['Recommended removal to Supreme Court']}", R(CJREC)),
         (f"dismissed as unsubstantiated: {DKN['Unsubstantiated']}; pending on December 31, 2025: {DKN['Matters Pending on December 31, 2025']}", R(CJREC))],
        [(f"the docket counts complaints, not judges, cases or sanctions: its dismissed rows and its public rows add up to the {c_(DKN['Total Complaints Disposed'])} complaints disposed", R(CJREC)),
         ('the commission notes that one disposition can close more than one complaint', Qd(Q_DK_NOTE)),
         ("the commission's files, complaints and complainants' identities are exempt from public disclosure during an investigation", Q('RCW 2.64.111')),
         ('these counts cover all judicial officers and all case types, not family or dependency cases alone', R(CJREC))])

finding('F11', "Right to a lawyer: dependency yes, private custody by the judge's choice", 'law card', 'Each superior court', 'fostercare.courts.right_to_a_lawyer_dependency_and_private_custody', 'found',
        ['legislative_gap'], ['courts', 'family_law', 'child_welfare'],
        f"In a dependency case a parent has the right to counsel, and to appointed counsel if indigent (RCW 13.34.090(2)). In a private custody case RCW 26.09.140 says the court may order one party to pay "
        f"the other's attorneys' fees; the word 'appoint' appears {APPOINT_140} times in that section. For a guardian ad litem's costs in family law the court may order either or both parents to pay.",
        ['RCW 13.34.090(2)', 'RCW 26.09.140', 'RCW 26.12.175(1)(d)', 'RCW 26.12.175(1)(d), monthly accounting', 'RCW 13.34.108'], [MREC[('RCW 26.09.140', "times 'appoint' appears")]], 1, 'section of law counted',
        [NO_NAMES, 'how often a court orders fees paid: no count is pinned', 'other law that could give a right to a lawyer in private custody: not read (G05)'],
        [(f'times appoint appears in RCW 26.09.140: {APPOINT_140}', ML('RCW 26.09.140', "times 'appoint' appears"))],
        [('whether another statute or decision gives a right to a lawyer in private custody is not read yet (G05)', 'G05')])

finding('F12', "A lawyer's fee and leaving a case", 'law card', 'Each lawyer; each superior court; Washington State Bar Association', 'fostercare.courts.lawyer_fee_and_withdrawal_rules', 'found', ['legislative_gap'],
        ['courts', 'family_law'],
        "The conduct rules say a lawyer's fee basis and any change to it shall be communicated to the client, and bar a fee in a domestic relations matter that depends on securing a dissolution. "
        "CR 71 lets a lawyer withdraw on at least 10 days' notice; a timely written objection means only a court order can allow it, and the rule says it does not define when a court might deny a withdrawal.",
        ['RPC 1.5(b)', 'RPC 1.5(b), changes', 'RPC 1.5(d)(1)', 'RPC 1.16(b)(5)', 'RPC 1.16(c)', 'RPC 1.16(d)', 'CR 71(c)(1)', 'CR 71(c)(4)', 'CR 71(a)'],
        [MREC[('CR 71', 'days of notice before a withdrawal takes effect (at least)')]], 1, 'court rule counted',
        [NO_NAMES, 'any lawyer, any client and any fee', 'where fee disputes go and what discipline is public: not pinned (G10)'],
        [('days of notice before a withdrawal takes effect: 10', ML('CR 71', 'days of notice before a withdrawal takes effect (at least)'))],
        [('a written objection served before the date means only a judge can allow the withdrawal', Q('CR 71(c)(4)')),
         ('CR 71 says it does not define when a court might deny a withdrawal', Q('CR 71(a)')),
         ("where fee disputes go and what discipline is public come from the bar's page through a web reader and are not pinned (G10)", 'G10')])

finding('F13', 'Hearings are public unless closed; nothing pinned counts the closures or the changes of judge', 'what the law requires and does not', 'Each superior court; Administrative Office of the Courts',
        'fostercare.courts.open_hearings_and_change_of_judge', 'found', ['legislative_gap'], CW,
        f"Dependency hearings are public unless the judge finds that excluding the public is in the child's best interests (RCW 13.34.115), and the records are confidential (RCW 13.50.100). "
        f"CR 63 covers a judge's death, sickness or other disability; the words 'reassign' and 'notice' appear {C63['reassign']} and {C63['notice']} times in it. "
        "ER 103 says the court may add a statement of what evidence was offered.",
        ['RCW 13.34.115(1)', 'RCW 13.34.115(2)', 'RCW 13.50.100(2)', 'CR 63(b)', 'ER 103(b)', 'RCW 4.12.050(1)(a)', 'RCW 4.12.050(1)(b)'],
        [MREC[('CR 63', w)] for w in ("times 'reassign' appears", "times the word 'notice' appears", "times 'disab' appears (disability)")], 1, 'court rule counted',
        [NO_NAMES, 'any hearing, any closure order and any change of judge: no count is pinned (G03)'],
        [(f"times reassign appears in CR 63: {C63['reassign']}", ML('CR 63', "times 'reassign' appears")), (f"times notice appears in CR 63: {C63['notice']}", ML('CR 63', "times the word 'notice' appears"))],
        [("CR 63 covers a judge's death, sickness or other disability after a verdict or findings", Q('CR 63(b)')),
         ('ER 103 says the court may add a statement of what was offered; it does not say must', Q('ER 103(b)')),
         ('no published count of closed hearings or of judge reassignments has been found (G03)', 'G03')])

finding('F14', 'Complaints to the ombuds, 2026', 'the record', "DCYF; Office of the Family and Children's Ombuds", 'fostercare.agency.ombuds_complaints_year', 'found', ['documented_anomaly'], ['child_welfare'],
        f"The ombuds' report for 2026 (September 1, 2025 to August 31, 2026) counts {OFN['complaints']} child welfare complaints and {OFN['events']} placement exception events. "
        f"{OFN['children_2026']} children had a placement exception; the year before it was {OFN['children_2025']}.",
        ['RCW 43.06A.030(1)(b)'], [OFREC], 1, 'yearly report (2026, statewide)',
        ['any case narrative: the report holds them and none is carried', NO_NAMES, 'any regional count: the ombuds hides small ones, and only statewide figures are used'],
        [(f"child welfare complaints, Sep 1 2025 to Aug 31 2026: {OFN['complaints']}", f'{R(OFREC)} {Qd(Q_OF_C)}'), (f"placement exception events: {OFN['events']}", f'{R(OFREC)} {Qd(Q_OF_E)}'),
         (f"children with a placement exception: {OFN['children_2026']}", f'{R(OFREC)} {Qd(Q_OF_K)}'), (f"the year before: {OFN['children_2025']}", f'{R(OFREC)} {Qd(Q_OF_K)}'),
         (f"complaint issues under 'Children's legal rights and court-related concerns': {OFN['court_row'][0]} in 2026, {OFN['court_row'][1]} in 2025, {OFN['court_row'][2]} in 2024", R(OFREC))],
        [("the ombuds' report holds case narratives; none is carried", D(OF)),
         ('the ombuds suppresses small region counts; only statewide figures are used', R(OFREC))])

finding('F15', 'Local rules, county by county: first pass', 'the record', 'Each superior court', 'fostercare.courts.local_rules_word_count_first_pass', 'candidate', ['documented_anomaly'], CT,
        f"The state courts site holds {LCR_N['files']} local rule files covering {LCR_N['counties']} counties. {LCR_N['readable']} have readable text. In {LCR_N['near']} of those, 'guardian ad litem' sits within 300 characters of "
        "'grievance' or 'complaint'. This is a machine word count that no person has read; the missing piece is the reading. It is a pointer for reading, not a finding about any court.",
        ['GALR 7(j)'], [LREC[x] for x in LCR_FILES], len(LCR_FILES), 'local rule files',
        [NO_NAMES, 'what any rule says: no rule was read by a person', "Whatcom County's rules: its site refused the cloud machine and nothing from it is pinned"],
        [(f"rule files on the state courts site: {LCR_N['files']}", F'{D(IDX)}'), (f"counties they cover: {LCR_N['counties']}", D(IDX)), (f"files with readable text: {LCR_N['readable']}", D(IDX)),
         (f"readable files where guardian ad litem sits near grievance or complaint: {LCR_N['near']}", D(IDX))],
        [('admin edition only: a word-nearness count is a pointer for reading, not a finding about any court', D(IDX)),
         ('four files have no readable text and need reading from page images' if len(LCR_N['unread']) == 4 else f"{len(LCR_N['unread'])} files have no readable text and need reading from page images", D(IDX)),
         ("six courts (seven counties) keep their rules on a county site; Whatcom County's site refused the cloud machine" if len(OFFSITE) == 6 else f"{len(OFFSITE)} courts keep their rules on a county site; Whatcom County's site refused the cloud machine", 'G01')],
        admin='single_record')

# gaps -------------------------------------------------------------------------------------------------------------------
G, GTEXT = {}, {}


def gap(k, gtype, text_, item, why, blocks, where):
    G[k] = b.gap(gtype, item, why, blocks, where)
    b.gaps[-1]['named_as'] = text_
    GTEXT[k] = text_


Gt = lambda k: f'[G:{S(G[k])}]'
gap('G01', 'not_in_files', "Whatcom County's own pages (guardian ad litem registry, complaint process, local rules effective September 2024) are not pinned: the county site's security service refused this machine (HTTP 403). Fallback: Alexander's browser.",
    "Whatcom County's own pages: guardian ad litem registry, complaint process and local rules", 'Whatcom County is the first county example for the 39-county test', "any statement about Whatcom County's registry, complaint process or local rules",
    'www.whatcomcounty.us, read in a person\'s browser')
gap('G02', 'not_in_files', 'Current county-by-county dependency timeliness is on a Tableau Public dashboard and was not pulled. The last archived yearly report is 2021.',
    'current county-by-county dependency timeliness', 'the 2021 statewide figure is old and says nothing about any county', 'any current or county figure for the 75-day rule', "the courts' dependency dashboard on public.tableau.com")
gap('G03', 'not_in_files', "No published count of closed dependency hearings, sealing orders or judge reassignments was found. RCW 2.56.230's reporting was read but no report under it is pinned.",
    'a count of closed dependency hearings, sealing orders and judge reassignments', 'the law makes hearings public unless closed, and nothing pinned shows how often they are closed or a judge is changed', 'any figure on closures or changes of judge',
    'the Administrative Office of the Courts (a records request)')
gap('G04', 'not_public', "No public statewide list of guardians ad litem removed from a registry was found. The state court administrator's file of removal notices under GALR 7(i) would be a records request, drafted only, sent on Alexander's word.",
    'a statewide list of guardians ad litem removed from a registry', 'GALR 7(i) sends each removal to the state court administrator', 'any count of removals, and any check of the press figures', "the state court administrator's file of removal notices (a records request)")
gap('G05', 'not_in_files', 'Other law that could bar a person from serving or give a right to a lawyer in private custody is not read: chapter 43.43 RCW (background checks), each county\'s registry rules, GR 33, case law.',
    'other law on who may serve and on a right to a lawyer in private custody', 'the counts of 0 here cover only the sections named', 'any statement about all of Washington law', "chapter 43.43 RCW, county registry rules, GR 33 and court decisions")
gap('G06', 'not_in_files', "What the state patrol's criminal identification file holds from city jails and other states is not read (chapter 43.43 and 10.97 RCW).",
    "what the state patrol's criminal identification file holds", 'the family-law check runs through that file alone', 'any statement about what the family-law check can miss', 'chapter 43.43 and 10.97 RCW and the state patrol')
gap('G07', 'not_in_files', "No public record is pinned of how often the 48-hour, 24/72-hour and 90-day reporting and investigation clocks are met. DCYF's own timeliness data is the place to look.",
    'a record of how often the reporting and investigation clocks are met', 'the law sets the clocks; only a record shows whether they are met', 'any finding that a clock was or was not met', "DCYF's timeliness data")
gap('G08', 'not_checkable', 'Whether the courts published a residential time summary report after 2016 is not confirmed.',
    'any residential time summary report after 2016', 'the 2016 report is the last one pinned', 'any statement that no later report exists', 'the Administrative Office of the Courts')
gap('G09', 'not_in_files', 'Which multi-judge courts keep a dedicated family or juvenile bench is not in the staffing table; local rules and court pages would show it.',
    'which courts keep a dedicated family or juvenile bench', 'the staffing table counts judges and does not say what each hears', 'any statement about mixed dockets in a court with more than one judge', 'local rules and each court\'s own pages')
gap('G10', 'not_in_files', "The state bar's site is not reachable by script. Fee dispute routes and public discipline records are leads from a web reader. The lawyer discipline rules ELC 3.1 and 5.1 are pinned but not yet read into this key.",
    "the state bar's pages on fee disputes and public discipline", 'a client needs to know where a fee dispute or a complaint goes', 'any statement on fee dispute routes or on what lawyer discipline is public', 'wsba.org, and ELC 3.1 and 5.1')
gap('G11', 'not_in_files', "Who pays a guardian ad litem in a dependency case is not stated in the sections read (RCW 13.34.108 sets the court's control of rates).",
    'who pays a guardian ad litem in a dependency case', 'the family-law section says who pays; the dependency sections read do not', 'any statement on who pays in dependency cases', 'other sections of chapter 13.34 RCW and county budgets')
gap('G12', 'not_in_files', "The Commission on Judicial Conduct's site resets most scripted connections; four pages are pinned, its yearly reports are not.",
    "the Commission on Judicial Conduct's yearly reports", 'the docket page shows one year of counts', 'any trend across years', 'www.cjc.state.wa.us')
gap('G13', 'not_in_files', 'The federal Child and Family Services Review of Washington (Round 4, 2026) is not pinned.',
    'the federal Child and Family Services Review of Washington, Round 4', "it is the federal government's own review of the state's child welfare practice", 'any federal measure of the state', "the Children's Bureau")

# reports ------------------------------------------------------------------------------------------------------------------
PUBLIC_F = [k for k in FS if not FS[k]['admin']]
tok = lambda t: t if t.startswith('[') else Gt(t)     # a line's citation: tokens as written, or a gap named by its number
fx = {f['finding_id']: f for f in b.findings}
ONE_LINE = {
    'F01': f"The law says a dependency fact-finding hearing shall be held within 75 days unless a continuance is found. The courts' own 2021 report prints {PCT75} percent of cases within 75 days statewide.",
    'F02': f"A guardian ad litem's background record goes to the court. The parties get it without the criminal part. In the ten sections read, {sum(BAR.values())} sentences bar a person for a criminal history.",
    'F03': f"A dependency guardian ad litem needs a national fingerprint check every three years. The family-law section does not hold the words 'federal bureau' or 'fingerprint'.",
    'F04': f"A complaint about a guardian ad litem goes to the same court, stays confidential until merit is found, and the rule does not hold the word 'public'.",
    'F05': f"The rule on a judge answering misconduct says 'should' {R215['should']} times and 'shall' {R215['shall']} times, and its comment says judges are not required to report.",
    'F06': f"A judge may step aside over campaign support on a party's motion. The state holds {c_(PDC_N['sc'])} contribution records for Superior Court judge campaigns.",
    'F07': 'A mandated reporter has 48 hours. The department has 24 or 72 hours to tell law enforcement and 90 days to investigate. No record of how often the clocks are met is pinned.',
    'F08': f"Each case's form must say who had a lawyer. The last published count is for 2016: neither side had one in {RTN['body'][0]} or {RTN['box'][0]} percent of cases, as the report prints it in two places.",
    'F09': f"{len(ONE)} superior courts, covering {ONE_COUNTIES} counties, have one judge and no full-time commissioner. This is how they are organized.",
    'F10': f"The judicial conduct commission's 2025 docket: {DKN['Complaints filed']} complaints filed, {DK_PUB_N} of the {c_(DKN['Total Complaints Disposed'])} disposed were closed under the heading Public Cases. The docket counts complaints, not judges.",
    'F11': "A parent in a dependency case has a right to a lawyer. In private custody the section read lets the judge order one side to pay, and does not hold the word 'appoint'.",
    'F12': "A lawyer must tell the client the fee basis and any change. A lawyer can leave on 10 days' notice unless a party objects in writing.",
    'F13': "Dependency hearings are public unless closed for the child's best interests. No count of closures or of changes of judge is pinned.",
    'F14': f"The ombuds counted {OFN['complaints']} child welfare complaints in its 2026 year, and {OFN['children_2026']} children with a placement exception.",
}
synopsis = [
    '# Washington: courts, guardians ad litem and mandated reporting, what public records show', '',
    f"Scope: what Washington law and court rules require of guardians ad litem, judges, mandated reporters and lawyers in dependency and family cases, set beside the courts' own counts, the judicial conduct commission's docket, the ombuds' yearly report and the state's campaign finance file. {D(DEP)} {D(CJ)} {D(A21)} {D(PDC)}",
    f"This is the first part of the foster care lane. Facilities, child placing agencies, owners and federal dollars are not in it. {D('receipt')}",
    f"Sources: {len(PINNED)} files pinned on {READ} ({c_(INPUT_BYTES)} bytes), each listed in report 01 with its address, size and sha256. {D('receipt')}",
    f"Method: official sources only; each count is made from the pinned file and printed with what it is a count of; no child, parent, foster parent, family member or reporter is named; no campaign contributor is named; nothing here looks into a particular family or case. {D('receipt')}", '',
    '## At a glance', '']
synopsis += [f"- {ONE_LINE[k]} {F(k)}" for k in PUBLIC_F]
synopsis += ['', '## Held for the admin edition', '',
             f"- A first pass over each county's local rules by word count, which no person has read. {F('F15')}",
             f"- Press and watchdog claims about guardian ad litem grievances, carried as leads until a court's own record supports them. {' '.join(R(LEADREC[L['id']]) for L in LEADS)}", '',
             "## What public files can't show", '']
synopsis += [f"- {GTEXT[k]} {Gt(k)}" for k in G]
synopsis += ['', '_This synopsis is sealed inside the bundle, ahead of the reports._']

fmt_total = lambda v: '; '.join(f'{a}: {bc.fmtv(c)}' for a, c in v) if isinstance(v, list) and v and isinstance(v[0], list) else bc.fmtv(v)
rec_ = ['# Report 01: the record', '', '## The record in numbers', '', f"| What | Value | Unit | How counted | Source {D('receipt')} |", '|---|---|---|---|---|']
for t in b.totals:
    held = ' ' + F('F15') if t['id'] in ADMIN_TOTALS else ''
    rec_.append(f"| {t['what']} ({t['id']}) | {fmt_total(t['value'])} | {t['count_unit']} | {t['rule']} | {' '.join(sorted({f'[D:{S(x)}]' for x in t['doc_ids']})[:12])}{held} |")
rec_ += ['', '## Dependency filings by county, 2025', '',
         f"_{JDP_TITLE}. The table has ten case types; three columns are carried here. The other seven ({'; '.join(JOTHER)}) are in the pinned file. {D(JDP)}_", '',
         f"| Court (as printed) | Dependency | Termination | Total filings, all ten case types | Record {D(JDP)} |", '|---|---|---|---|---|']
for r in JCOURTS + [JTOT]:
    nm = r['A'].replace(' COUNTY SUPERIOR COURT', '') if r is not JTOT else 'STATEWIDE'
    rec_.append(f"| {r['A']} | {r['C']} | {r['E']} | {r['L']} | {R(JREC[nm])} |")
rec_ += ['', '## How each superior court is staffed', '',
         f"_{STF_ASOF} The table's own note: {STF_NOTE} A value is printed as the file stores it; an empty cell is empty in the file. Courts are in the order of the table. {D(STF)}_", '',
         f"| Court (as printed) | {' | '.join(lbl for _, lbl in SCOLS)} | 2023 survey not received | Record {D(STF)} |", '|---|---|---|---|---|---|---|---|']
for c in SCOURTS:
    rec_.append(f"| {c['name']} | {' | '.join(c['cells'][lbl] for _, lbl in SCOLS)} | {'yes' if c['mark'] else 'no'} | {R(SREC[c['name']])} |")
rec_.append(f"| Statewide Total | {' | '.join(tidy(STOT.get(c, '')) for c, _ in SCOLS)} |  | {R(STREC)} |")
rec_ += ['', '## Campaign contribution records for Superior Court judge campaigns, by county', '',
         f"_Counts of records in the Public Disclosure Commission's file, by the county the file prints. No contributor's name, address, employer or occupation text is carried. "
         f"A record is one contribution, not one person. Counties are in alphabetical order. {D(PDC)}_", '',
         f"| County | Contribution records | Campaign filers | Amount (dollars) | Records by election year | Occupation field says attorney or lawyer | Occupation field blank | Record {D(PDC)} |", '|---|---|---|---|---|---|---|---|']
for c in COUNTY_LIST:
    f = b.rec_by_id[PREC[c]]['fields']
    rec_.append(f"| {c} | {int(f['Contribution Records']):,} | {f['Campaign Filers (distinct filer IDs)']} | {f['Amount (dollars)']} | {f['Records By Election Year']} | {int(f['Records Whose Occupation Field Says Attorney Or Lawyer']):,} | {int(f['Records With A Blank Occupation Field']):,} | {R(PREC[c])} |")
rec_.append(f"| ALL COUNTIES | {PDC_N['sc']:,} | {PDC_N['filers']} | {money(PDC_N['cents'])} |  | {PDC_N['occ_law']:,} | {PDC_N['occ_blank']:,} | {R(PSREC)} |")
rec_ += ['', '## The judicial conduct commission\'s docket, 2025', '', f"| Row (as the page prints it) | Count | Record {D(DK)} |", '|---|---|---|']
rec_ += [f"| {lbl} | {v:,} | {R(CJREC)} |" for lbl, v in DKN.items()]
rec_ += ['', "## Local rule files, by word count", '',
         f"_A machine count that no person has read. 'Near' means the words guardian ad litem within 300 characters of grievance or complaint. A file with under 1,000 characters has no readable text. "
         f"It is a pointer for reading and says nothing about any court's rules. {D(IDX)} {F('F15')}_", '',
         f"| File | Court (from the file name) | Counties | Characters of readable text | Mentions of guardian ad litem | Near grievance or complaint | Mentions of GALR | Record {D(IDX)} {F('F15')} |", '|---|---|---|---|---|---|---|---|']
for rel in LCR_FILES:
    x = LCR[rel]
    rec_.append(f"| {os.path.basename(rel)} | {court_of(rel)} | {JOINT.get(court_of(rel), 1)} | {x['chars']:,} | {x['gal']} | {x['near']} | {x['galr']} | {R(LREC[rel])} {F('F15')} |")
rec_ += ['', '## The federal floor', '',
         f"- {LQ('42 U.S.C. 5106a(b)(2)(B)(xiii)')}",
         f"- {LQ('42 U.S.C. 671(a)(35)(B)')}", '',
         '## The pinned sources', '',
         f"_{len(PINNED)} files, {c_(INPUT_BYTES)} bytes, fetched between {FETCHED[0]} and {FETCHED[-1]} (UTC). The address and time of each fetch are in the receipt. "
         f"The contribution file is pinned whole and holds contributors' names; it is kept out of the public repository and none of those values is in this bundle. {D('receipt')}_", '',
         f"| File | Bytes | sha256 | Fetched (UTC) | Address | Document {D('receipt')} |", '|---|---|---|---|---|---|']
for r in sorted(receipt, key=lambda r: r['file']):
    rec_.append(f"| {r['file']} | {int(r['bytes']):,} | {r['sha256']} | {r['fetched_utc']} | {r['url']} | {D(r['file'])} |")
rec_.append(f"| RECEIPT.tsv (the receipt itself; not a government file) | {os.path.getsize(P('RECEIPT.tsv')):,} | {RECEIPT_SHA} |  | project files | {D('receipt')} |")
rec_.append(f"| {KEY_NAME} (the answer key; read only for its list of leads; not a government file) | {os.path.getsize(KEYP):,} | {KEY_SHA} |  | Atlas repository | {D('key')} |")

fin = ['# Report 02: findings', '', f"| Finding | Kind | Status | Who holds the duty | Edition | Count | {D('receipt')} |", '|---|---|---|---|---|---|---|']
for k in FS:
    s = FS[k]
    fin.append(f"| {s['title']} | {s['key_kind']} | {s['status']} | {s['duty']} | {'admin' if s['admin'] else 'public'} | {s['count']} {s['unit']} | {F(k)} |")
for k in FS:
    s = FS[k]
    fin += ['', f"## {s['title']}", '',
            f"- Finding {k[1:]} ({s['key_kind']}). Who holds the duty: {s['duty']}. Status: {s['status']}. {F(k)}",
            f"- {s['statement']} {F(k)}", '', '### What the law says', '']
    fin += [f"- {LQ(c)}" for c in s['cites']] or [f"- No section of law is quoted for this finding. {F(k)}"]
    fin += ['', '### What the record shows', '']
    fin += [f"- {a}. {tok(t)}{' ' + F(k) if s['admin'] else ''}" for a, t in s['facts']]
    fin += ['', '### What this does and does not say', '']
    fin += [f"- {a}. {tok(t)}{' ' + F(k) if s['admin'] else ''}" for a, t in s['says']]
    fin += ['', '### Not shown', '']
    fin += [f"- {a}. {F(k)}" for a in s['not_shown']]

gap_ = ['# Report 03: gaps and conflicts', '', '## What is missing', '']
gap_ += [f"- {k}. {GTEXT[k]} {Gt(k)}" for k in G]
gap_ += ['', '## Where a source disagrees with itself', '',
         f"- The 2016 residential time report prints who had a lawyer twice, and the two sets differ: {' / '.join(RTN['body'])} percent in its body and {' / '.join(RTN['box'])} percent in its summary box (neither side, one side, both). Both are shown as printed and neither is chosen. {Qd(Q_RT_BODY)} {Qd(Q_RT_BOX)}",
         '', '## Press and watchdog claims, kept as leads', '',
         f"_A press or watchdog claim is a lead until an official record supports it. Each lead below was read through a web reader and is not pinned; it is carried word for word from the answer key's list. None is a finding. {D('key')}_", '']
for L in LEADS:
    r = R(LEADREC[L['id']])
    gap_.append(f"- Lead {L['id']}, not a finding. Source: {L['source']}. How it was read: {L['read']}. {r}")
    gap_ += [f"- Lead {L['id']}, claim (a lead, not a finding): {cl}. {r}" for cl in L['claims']]
    gap_.append(f"- Lead {L['id']}, the official record that would settle it: {L['official_record_that_would_settle_it']}. {r}")

pk = ['# Report 04: findings packet', '', '## How to check this yourself', '',
      f"- Every source is listed in report 01 with its address, size and sha256; the same {len(PINNED)} files are fingerprinted in the answer key folder's pinned_inputs_sha256.txt. {D('receipt')}",
      f"- The answer key ({KEY_NAME}) and its second count were committed before any builder code. This bundle reads one thing from the key file: its list of leads, which it carries word for word. {D('key')}",
      f"- Each law quote names its section and place, and was found character for character in the pinned page or PDF, read as the check rule on the quote says. {D(DEP)} {D(CJ)}",
      f"- Each count of words in a section says how it was counted, in the record that holds it. {ML('RCW 13.34.100', 'sentences joining a criminal history to a bar or removal')}",
      f"- The filings, staffing and docket figures are the cells of the pinned tables, printed as stored. {D(JDP)} {D(STF)} {D(DK)}",
      f"- The contribution counts can be made again from the pinned file's office, jurisdiction_county, filer_id, amount, election_year and contributor_occupation columns. No other column is used, and no value of a contributor column is written out. {D(PDC)}",
      '', '## Each finding and its records', '']
for k in FS:
    f = fx[FID[k]]
    pk.append(f"- {FS[k]['title']}: {f['count']} {f['count_unit']}, {len(f['record_ids'])} record{'' if len(f['record_ids']) == 1 else 's'}, {len(f['law_quote_ids'])} law quote{'' if len(f['law_quote_ids']) == 1 else 's'}. {F(k)}")

reports = {'report/00-synopsis.md': synopsis, 'report/01-record.md': rec_, 'report/02-findings.md': fin, 'report/03-gaps-and-conflicts.md': gap_, 'report/04-findings-packet.md': pk}
res = b.write(OUT, reports, {
    'key': KEY_NAME,
    'title': 'Washington: courts, guardians ad litem and mandated reporting',
    'finding_ids': FID, 'gap_ids': G,
    'finding_titles': {k: FS[k]['title'] for k in FS},
    'decided': "Alexander, 2026-12-23: 04:22 UTC (decision card) scope approved, courts and guardians ad litem first; 05:26 UTC (decision card) merge the answer key (Atlas pull request 209). "
               "The packet itself was started after that merge under his standing rule that steps which can be undone go ahead on the recommended option; it reaches nothing live.",
    'visibility_rule': "public by default; admin where an item rests on a single piece of evidence, reason single_record (Alexander, 2026-12-19 09:21 UTC): here, a machine word count of local rule files that no person has read, "
                       "and press or watchdog claims that no official record supports yet. A press claim is a lead until an official record supports it.",
    'names_rule': 'no child, parent, foster parent, family member or reporter is named; system actors are named as official sources print them; no campaign contributor is named; no guardian ad litem, judge or lawyer is named in this version, since no source used here prints one',
    'pinned_inputs': {'files': len(PINNED), 'bytes': INPUT_BYTES, 'pinned_on': READ, 'first_fetch_utc': FETCHED[0], 'last_fetch_utc': FETCHED[-1], 'receipt_sha256': RECEIPT_SHA,
                      'list': 'report/01-record.md, The pinned sources; docs/keys/foster-care/pinned_inputs_sha256.txt'},
    'contribution_file': {'columns_read': ['office', 'jurisdiction_county', 'filer_id', 'amount', 'election_year', 'contributor_category', 'contributor_occupation (matched for the words attorney or lawyer, and for blank; never written)', 'receipt_date'],
                          'contributor_columns_in_the_file_never_written': PDC_NAME_COLUMNS, 'kept_out_of_the_public_repository': True},
    'leads': {'count': len(LEADS), 'ids': [L['id'] for L in LEADS], 'edition': 'admin only', 'carried_from': KEY_NAME, 'status': 'leads, not findings; read through a web reader or skimmed, not pinned'},
    'local_rules_first_pass': {'edition': 'admin only', 'read_by_a_person': False, 'near_rule': "'guardian ad litem' within 300 characters of 'grievance' or 'complaint'", 'unreadable_under_characters': 1000},
    'text_rules': RULES,
    'beyond_key': ['the contribution counts are carried for each of the 39 counties with a year breakdown (the key holds the statewide figures and Whatcom County\'s)',
                   'the staffing table\'s five judicial columns are carried for each of the 32 courts (the key holds the statewide figures, the nine one-judge courts and Whatcom County\'s)',
                   'the filings table is carried for each of the 39 county courts (the key holds the statewide and Whatcom County figures)',
                   'RCW 4.12.050(1)(b) and RCW 2.56.230(1)(a) are quoted beside the one-judge courts; RCW 13.34.108 and RCW 26.12.175(1)(d) are quoted on fees'],
    'not_in_this_part': ['facilities, child placing agencies, owners and federal dollars', 'DCYF timeliness records', 'matching system-actor contributors to judges', 'every other state'],
}, extra_files={'data/records_spine.json': sorted(spine, key=lambda x: x['record_id'])})
meta_p = os.path.join(OUT, 'export_meta.json')
meta = json.load(open(meta_p))
meta['built_by'] = 'Claude (foster care lane)'
meta['pdftotext'] = subprocess.run(['pdftotext', '-v'], capture_output=True, text=True).stderr.split('\n')[0]
open(meta_p, 'w').write(bc.canon(meta))
print(json.dumps(res, indent=1))
