#!/usr/bin/env python3
"""2026-12-22: as housing_key_recount_v2.py, with one change: HUD participant ID 0 is a placeholder for "none listed", never an owner or an agent (side_id).

Independent recount for WA_HOUSING_BUNDLE_KEY_v0.2 (v1 recount kept beside it, unchanged).

v2, 2026-12-20: T18 counted rows, while its unit is recordnum. One Seattle recordnum is on two
LandLord/Tenant rows that differ only in address, so records and rows now come out separately.

Written before any housing builder exists. It reads only the pinned raw
input files (see manifest-inputs.json in the project files folder
housing-lane/wa-2026-12-v1/) and prints the totals the key states.

Usage: python3 -I housing_key_recount_v1.py <inputs_dir> [output.json]

Nothing here scores, ranks or orders by count. Every count carries its unit.
"""
import collections
import csv
import datetime
import hashlib
import json
import os
import re
import sys

from python_calamine import CalamineWorkbook

csv.field_size_limit(1 << 30)
IN = sys.argv[1]
OUT = sys.argv[2] if len(sys.argv) > 2 else None


def path(name):
    return os.path.join(IN, name)


def sha256(name):
    h = hashlib.sha256()
    with open(path(name), "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def sheet(name):
    rows = CalamineWorkbook.from_path(path(name)).get_sheet_by_index(0).to_python()
    head = [str(h).strip() for h in rows[0]]
    return [dict(zip(head, r)) for r in rows[1:]]


def text(v):
    return "" if v is None else str(v).strip()


def ident(v):
    """Official IDs arrive as floats from the spreadsheet reader: 800000070.0."""
    if v is None or v == "":
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return text(v)


def side_id(p, side):
    """The participant ID HUD lists for a property's owner or management agent, or '' when it lists none. HUD writes participant ID 0,
    with no name, company type, address or phone, where it lists none (found by the Prism lane on Washington, 2026-12-22; measured here on the
    raw file: 34 owner and 86 agent rows, of which 2 and 1 hold a contact email and nothing else). An ID 0 beside a name, a type, an address
    or a phone would be something else, so that stops the recount."""
    col, pre = {'owner': ('owner_participant_id', 'owner_'), 'agent': ('mgmt_agent_participant_id', 'mgmt_')}[side]
    v = ident(p.get(col))
    if v == '0':
        filled = [k for k in p if str(k).startswith(pre) and k != col and 'email' not in k and text(p.get(k))]
        assert not filled, f'participant ID 0 beside filled fields: {filled}'
        return ''
    return v


def norm_name(s):
    s = text(s).upper()
    s = re.sub(r"\b([A-Z])\.(?=[A-Z]\.)", r"\1", s)
    s = s.replace(".", " ").replace(",", " ")
    return re.sub(r"\s+", " ", s).strip()


def norm_addr(street, city):
    """Exact address text only: upper case, punctuation to space, spaces
    collapsed. No suffix swapping (ST vs STREET stay different)."""
    s = re.sub(r"[^A-Z0-9 ]", " ", text(street).upper())
    c = re.sub(r"[^A-Z0-9 ]", " ", text(city).upper())
    s = re.sub(r"\s+", " ", s).strip()
    c = re.sub(r"\s+", " ", c).strip()
    return (s, c) if s and c else None


def iso(v):
    if isinstance(v, (datetime.date, datetime.datetime)):
        return v.strftime("%Y-%m-%d")
    return text(v)[:10]


R = {"inputs": {}}
for n in sorted(os.listdir(IN)):
    if os.path.isfile(path(n)):
        R["inputs"][n] = sha256(n)

# ---------------------------------------------------------------- HUD overlay
props = sheet("MF-Properties-with-Assistance-Sec8-Contracts1.xlsx")
wa_props = [p for p in props if text(p.get("state_code")) == "WA"]
wa_ids = {ident(p["property_id"]) for p in wa_props}
R["T01_wa_hud_mf_properties"] = {"value": len(wa_ids), "unit": "properties (HUD property_id)",
                                 "rows": len(wa_props), "national_properties": len({ident(p["property_id"]) for p in props})}
units = sum(int(p.get("property_total_unit_count") or 0) for p in wa_props)
R["T02_wa_hud_mf_total_units"] = {"value": units, "unit": "units (property_total_unit_count, as HUD lists it)"}

contracts = sheet("MF-Assistance-Sec8-Contracts1.xlsx")
wa_con = [c for c in contracts if ident(c["property_id"]) in wa_ids]
con_ids = sorted({text(c["contract_number"]) for c in wa_con})
status = collections.Counter(text(c["tracs_status_name"]) for c in wa_con)
prefix = collections.Counter(text(c["contract_number"])[:2] for c in wa_con)
R["T03_wa_contracts"] = {"value": len(con_ids), "unit": "contracts (contract_number)",
                         "by_status": dict(sorted(status.items())),
                         "by_number_prefix": dict(sorted(prefix.items())),
                         "non_WA_prefix_contracts": sorted(c for c in con_ids if not c.startswith("WA")),
                         "assisted_units": sum(int(c.get("assisted_units_count") or 0) for c in wa_con)}
prog = collections.Counter(text(c["program_type_name"]) for c in wa_con)
R["T04_wa_contracts_by_program"] = {"value": dict(sorted(prog.items())), "unit": "contracts"}

own = collections.defaultdict(set)
agent = collections.defaultdict(set)
own_names = collections.defaultdict(set)
own_type = collections.Counter()
no_owner_id = 0
for p in wa_props:
    pid = ident(p["property_id"])
    oid = side_id(p, "owner")
    if oid:
        own[oid].add(pid)
        nm = text(p.get("owner_organization_name")) or text(p.get("owner_individual_full_name"))
        own_names[norm_name(nm)].add(oid)
    else:
        no_owner_id += 1
    own_type[text(p.get("owner_company_type")) or "(blank)"] += 1
    aid = side_id(p, "agent")
    if aid:
        agent[aid].add(pid)
multi_own = {k: sorted(v) for k, v in own.items() if len(v) >= 2}
multi_agent = {k: sorted(v) for k, v in agent.items() if len(v) >= 2}
same_name_many_ids = {n: sorted(ids) for n, ids in own_names.items() if n and len(ids) > 1}
R["T05_owners_by_participant_id"] = {
    "value": len(own), "unit": "owners (owner_participant_id)",
    "properties_without_owner_id": no_owner_id,
    "owners_with_2plus_wa_properties": len(multi_own),
    "properties_held_by_those_owners": sum(len(v) for v in multi_own.values()),
    "owner_company_type_property_counts": dict(sorted(own_type.items()))}
R["T06_management_agents_by_participant_id"] = {
    "value": len(agent), "unit": "management agents (mgmt_agent_participant_id)",
    "agents_with_2plus_wa_properties": len(multi_agent),
    "properties_run_by_those_agents": sum(len(v) for v in multi_agent.values())}
R["T07_same_owner_name_different_ids"] = {
    "value": len(same_name_many_ids), "unit": "owner names listed under more than one participant ID",
    "names": same_name_many_ids}

# ---------------------------------------------------------------- inspections
mf = [r for r in sheet("multifamily_physical_inspection_scores_04082026.xlsx") if text(r["STATE_NAME"]) == "WA"]
mf_by_prop = collections.defaultdict(list)
for r in mf:
    mf_by_prop[ident(r["PROPERTY_ID"])].append(r)
mf_scores = [float(r["INSPECTION_SCORE"]) for r in mf]
low30 = sorted(ident(r["PROPERTY_ID"]) for r in mf if float(r["INSPECTION_SCORE"]) <= 30)
under60 = sorted(ident(r["PROPERTY_ID"]) for r in mf if float(r["INSPECTION_SCORE"]) < 60)
R["T08_wa_mf_inspections"] = {
    "value": len(mf), "unit": "inspections (INSPECTION_ID)",
    "distinct_properties": len(mf_by_prop),
    "max_inspections_per_property_on_file": max(len(v) for v in mf_by_prop.values()),
    "by_protocol": dict(sorted(collections.Counter(text(r["INSPECTION_PROTOCOL"]) for r in mf).items())),
    "date_min": min(iso(r["INSPECTION_DATE"]) for r in mf), "date_max": max(iso(r["INSPECTION_DATE"]) for r in mf),
    "on_sec8_file": len(set(mf_by_prop) & wa_ids), "not_on_sec8_file": len(set(mf_by_prop) - wa_ids),
    "sec8_properties_without_inspection_row": len(wa_ids - set(mf_by_prop))}
R["T09_wa_mf_published_score_at_or_below_30"] = {
    "value": len(low30), "unit": "properties (HUD property_id)", "property_ids": low30,
    "on_sec8_file": sorted(set(low30) & wa_ids)}
R["T10_wa_mf_published_score_under_60"] = {"value": len(under60), "unit": "properties (HUD property_id)",
                                          "on_sec8_file": len(set(under60) & wa_ids),
                                          "exactly_59": len([r for r in mf if float(r["INSPECTION_SCORE"]) == 59]),
                                          "exactly_59_nspire": len([r for r in mf if float(r["INSPECTION_SCORE"]) == 59 and text(r["INSPECTION_PROTOCOL"]) == "NSPIRE"])}

ph = [r for r in sheet("public_housing_physical_inspection_scores_04082026.xlsx") if text(r["STATE_NAME"]) == "WA"]
R["T11_wa_public_housing_inspections"] = {
    "value": len(ph), "unit": "inspections (INSPECTION_ID)",
    "distinct_developments": len({text(r["DEVELOPMENT_ID"]) for r in ph}),
    "distinct_phas": len({text(r["PHA_CODE"]) for r in ph}),
    "by_protocol": dict(sorted(collections.Counter(text(r["INSPECTION_PROTOCOL"]) for r in ph).items())),
    "date_min": min(iso(r["INSPECTION_DATE"]) for r in ph), "date_max": max(iso(r["INSPECTION_DATE"]) for r in ph),
    "score_at_or_below_30": sorted(text(r["DEVELOPMENT_ID"]) for r in ph if float(r["INSPECTION_SCORE"]) <= 30),
    "score_under_60": len([r for r in ph if float(r["INSPECTION_SCORE"]) < 60]),
    "score_exactly_59": len([r for r in ph if float(r["INSPECTION_SCORE"]) == 59])}

# ---------------------------------------------------------------- federal payments
awards = [json.loads(l) for l in open(path("usa_wa_contract_awards.jsonl"))]
errors = [a for a in awards if "error" in a]
kept, fuzzy = [], []
for a in awards:
    if "error" in a:
        continue
    aid = text(a.get("Award ID"))
    (kept if aid.startswith(a["contract"] + "-") else fuzzy).append(a)
by_award = {}
for a in kept:
    by_award[a["Award ID"]] = a
con_paid = sorted({a["contract"] for a in by_award.values()})
ueis = {text(a.get("Recipient UEI")) for a in by_award.values() if a.get("Recipient UEI")}
pop = collections.Counter(text(a.get("Place of Performance State Code")) or "(blank)" for a in by_award.values())
R["T12_fy2025_award_records_by_contract_number"] = {
    "value": len(con_paid), "unit": "contracts with at least one award record active in the FY2025 search window (2024-10-01..2025-09-30) whose Award ID begins with the contract number",
    "award_records_by_award_id_year": dict(sorted(collections.Counter(a["Award ID"].split("-")[1][:2] for a in by_award.values()).items())),
    "of_contracts": len(con_ids),
    "award_records": len(by_award), "unit_award_records": "awards (Award ID)",
    "award_amount_sum": round(sum(float(a.get("Award Amount") or 0) for a in by_award.values()), 2),
    "recipient_ueis": len(ueis), "awards_without_uei": len([a for a in by_award.values() if not a.get("Recipient UEI")]),
    "place_of_performance_codes": dict(sorted(pop.items())),
    "fuzzy_keyword_hits_dropped": len(fuzzy), "lookup_errors": len(errors)}
con_prop = {text(c["contract_number"]): ident(c["property_id"]) for c in wa_con}
paid_props = {con_prop[c] for c in con_paid}
insp_date = {ident(r["PROPERTY_ID"]): iso(r["INSPECTION_DATE"]) for r in mf}
detail = []
hist = json.load(open(path("usa_WA19Q001002_all_years.json")))
for pid in sorted(set(low30) & wa_ids):
    cons = sorted(c for c, q in con_prop.items() if q == pid)
    after = sorted({(t["award_id"], t["action_date"], t["federal_action_obligation"]) for t in hist["transactions"]
                    if any(t["award_id"].startswith(c + "-") for c in cons) and t["action_date"] > insp_date[pid]})
    cinfo = [{"contract_number": text(c["contract_number"]), "status": text(c["tracs_status_name"]),
              "program": text(c["program_type_name"]), "assisted_units": int(c["assisted_units_count"] or 0),
              "current_term_start": iso(c["tracs_effective_date"]), "current_term_end": iso(c["tracs_current_expiration_date"])}
             for c in wa_con if ident(c["property_id"]) == pid]
    insp = [r for r in mf if ident(r["PROPERTY_ID"]) == pid][0]
    detail.append({"property_id": pid, "published_score": float(insp["INSPECTION_SCORE"]), "inspection_id": text(insp["INSPECTION_ID"]),
                   "inspection_date": insp_date[pid], "protocol": text(insp["INSPECTION_PROTOCOL"]), "contracts": cinfo,
                   "obligations_dated_after_inspection": [{"award_id": a, "action_date": d, "obligation": o} for a, d, o in after]})
R["T13_score_30_or_less_contract_and_money_after"] = {
    "value": len([d for d in detail if d["obligations_dated_after_inspection"]]),
    "unit": "properties (HUD property_id) with a federal obligation dated after the inspection",
    "of_score_30_or_less_on_sec8_file": len(set(low30) & wa_ids), "detail": detail}
owner_org = {norm_name(p.get("owner_organization_name")) for p in wa_props if text(p.get("owner_organization_name"))}
rec_names = {norm_name(a.get("Recipient Name")) for a in by_award.values() if a.get("Recipient Name")}
R["T14_recipient_name_equals_hud_owner_org_name"] = {
    "value": len(owner_org & rec_names), "unit": "exact names shared (shared_detail_not_identity)",
    "label": "shared_detail_not_identity"}

# ---------------------------------------------------------------- tax credits
lihtc = [r for r in sheet("LIHTCPUB.xlsx") if text(r.get("proj_st")) == "WA"]
R["T15_wa_lihtc_projects"] = {
    "value": len({text(r["hud_id"]) for r in lihtc}), "unit": "projects (LIHTC hud_id)", "rows": len(lihtc),
    "units_sum": sum(int(r["n_units"]) for r in lihtc if isinstance(r.get("n_units"), (int, float))),
    "li_units_sum": sum(int(r["li_units"]) for r in lihtc if isinstance(r.get("li_units"), (int, float))),
    "rows_without_n_units": len([r for r in lihtc if not isinstance(r.get("n_units"), (int, float))])}
hud_addr = {norm_addr(p.get("address_line1_text"), p.get("city_name_text")): ident(p["property_id"]) for p in wa_props}
hud_addr.pop(None, None)
lihtc_addr = {norm_addr(r.get("proj_add"), r.get("proj_cty")) for r in lihtc}
lihtc_addr.discard(None)
R["T16_lihtc_address_equals_hud_property_address"] = {
    "value": len(lihtc_addr & set(hud_addr)), "unit": "addresses shared (shared_detail_not_identity)",
    "label": "shared_detail_not_identity"}

# ---------------------------------------------------------------- Seattle
rrio = list(csv.DictReader(open(path("seattle_rrio.csv"), newline="", encoding="utf-8")))
R["T17_seattle_rental_registrations"] = {
    "value": len({r["permitnum"] for r in rrio}), "unit": "registrations (permitnum)", "rows": len(rrio),
    "by_status": dict(sorted(collections.Counter(r["statuscurrent"] for r in rrio).items())),
    "units_sum": sum(int(float(r["rentalhousingunits"])) for r in rrio if r["rentalhousingunits"].strip()),
    "rows_without_units": len([r for r in rrio if not r["rentalhousingunits"].strip()])}
lt = collections.Counter()
lt_ids = collections.defaultdict(set)
lt_dates = []
lt_addr = set()
total_code = 0
code_ids = set()
with open(path("seattle_code.csv"), newline="", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        total_code += 1
        code_ids.add(r["recordnum"])
        if "landlord/tenant" in r["recordtypedesc"].lower():
            lt[r["recordtypemapped"]] += 1
            lt_ids[r["recordtypemapped"]].add(r["recordnum"])
            if r["opendate"]:
                lt_dates.append(r["opendate"][:10])
            a = norm_addr(r["originaladdress1"], r["originalcity"])
            if a:
                lt_addr.add(a)
R["T18_seattle_code_landlord_tenant_records"] = {
    "value": len(set().union(*lt_ids.values())), "unit": "code records (recordnum) whose type includes LandLord/Tenant",
    "by_kind": {k: len(v) for k, v in sorted(lt_ids.items())}, "rows": sum(lt.values()), "rows_by_kind": dict(sorted(lt.items())),
    "all_code_records": len(code_ids), "all_code_rows": total_code,
    "opendate_min": min(lt_dates), "opendate_max": max(lt_dates)}
sea_hud = {a for a in hud_addr if a[1] == "SEATTLE"}
R["T19_hud_seattle_address_with_landlord_tenant_record"] = {
    "value": len(sea_hud & lt_addr), "unit": "HUD Seattle property addresses with an exact-text address match (shared_detail_not_identity)",
    "of_hud_seattle_addresses": len(sea_hud), "label": "shared_detail_not_identity"}

# ---------------------------------------------------------------- AG complaints
ag = collections.Counter()
ag_ids = collections.defaultdict(set)
ag_biz = collections.defaultdict(set)
ag_dates = collections.defaultdict(list)
ag_window = collections.Counter()
cats = {"Residential Landlord": "residential_landlord", "MHU Use Only - MH landlord": "mh_landlord",
        "Mortgage Lending": "mortgage_lending", "MHU Use Only - MH Tenant": "mh_tenant_never_carried"}
all_ids = set()
total_ag = 0
with open(path("wa_ag_all.csv"), newline="", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        total_ag += 1
        all_ids.add(r["id"])
        k = cats.get(r["businesscategory"].strip())
        if not k:
            continue
        ag[k] += 1
        ag_ids[k].add(r["id"])
        if r["business_id"]:
            ag_biz[k].add(r["business_id"])
        d = r["openeddate"][:10]
        ag_dates[k].append(d)
        if "2026-06-01" <= d <= "2026-12-18":
            ag_window[k] += 1
R["T20_wa_ag_complaints"] = {
    "value": {k: len(ag_ids[k]) for k in sorted(ag_ids)}, "unit": "complaints (id)",
    "rows": dict(sorted(ag.items())), "all_complaints_in_file": total_ag, "distinct_ids_in_file": len(all_ids),
    "distinct_business_ids": {k: len(v) for k, v in sorted(ag_biz.items())},
    "opened_min": {k: min(v) for k, v in sorted(ag_dates.items())},
    "opened_max": {k: max(v) for k, v in sorted(ag_dates.items())},
    "opened_2026_06_01_to_2026_12_18": dict(sorted(ag_window.items()))}

# ---------------------------------------------------------------- mortgage sub-lane
cf = list(csv.DictReader(open(path("cfpb_wa_mortgage.csv"), newline="", encoding="utf-8")))
R["T21_cfpb_wa_mortgage_complaints"] = {
    "value": len({r["Complaint ID"] for r in cf}), "unit": "complaints (Complaint ID)", "rows": len(cf),
    "received_min": min(r["Date received"][:10] for r in cf), "received_max": max(r["Date received"][:10] for r in cf),
    "distinct_companies": len({r["Company"] for r in cf}),
    "by_sub_product": dict(sorted(collections.Counter(r["Sub-product"] for r in cf).items())),
    "by_timely": dict(sorted(collections.Counter(r["Timely response?"] for r in cf).items())),
    "columns": list(cf[0].keys())}
for yr in ("2025", "2024"):
    fl = json.load(open(path(f"hmda_filers_wa_{yr}.json")))["institutions"]
    agg = json.load(open(path(f"hmda_agg_wa_{yr}.json")))["aggregations"]
    by_action = {a["actions_taken"]: a["count"] for a in agg}
    R[f"T22_hmda_wa_{yr}"] = {
        "value": sum(by_action.values()), "unit": "loan application records (HMDA LAR rows)",
        "by_action_taken": dict(sorted(by_action.items())),
        "filers": len({x["lei"] for x in fl}), "unit_filers": "lenders (LEI)",
        "filer_count_sum": sum(x["count"] for x in fl),
        "sums_agree": sum(by_action.values()) == sum(x["count"] for x in fl)}

out = json.dumps(R, indent=1, sort_keys=True, default=str)
if OUT:
    open(OUT, "w").write(out + "\n")
print(out)
