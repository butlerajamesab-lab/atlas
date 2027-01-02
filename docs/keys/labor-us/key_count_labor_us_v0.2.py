#!/usr/bin/env python3
"""First count for US_LABOR_KEY_v0.2: six findings, nation and every state. Reads saved raw rows; no network, no database.
  python3 key_count_labor_us_v0.2.py RAW_DIR OUT.json
RAW_DIR holds whd_all.json, insp_all.json and viol_all.json (pull_labor_us_v0.2.py)."""
import collections, json, os, sys

def n(x): return float(x or 0)
def load(d, f): return json.load(open(os.path.join(d, f)))

def wage(rows):
    ot = [r for r in rows if n(r['flsa_ot_bw_atp_amt']) > 0]
    cl = [r for r in rows if n(r['flsa_cl_violtn_cnt']) > 0]
    rw = [r for r in rows if r['flsa_repeat_violator'] in ('R', 'W', 'RW')]
    z = [r for r in rw if n(r['flsa_cmp_assd_amt']) == 0 and n(r['cmp_assd']) == 0]
    return {
        'F01': {'cases': len(ot), 'overtime_back_wages_agreed': round(sum(n(r['flsa_ot_bw_atp_amt']) for r in ot))},
        'F02': {'cases': len(cl), 'minors': round(sum(n(r['flsa_cl_minor_cnt']) for r in cl)),
                'child_labor_penalties': round(sum(n(r['flsa_cl_cmp_assd_amt']) for r in cl)),
                'cases_no_child_labor_penalty_shown': sum(n(r['flsa_cl_cmp_assd_amt']) == 0 for r in cl)},
        'F03': {'cases_marked_repeat_or_willful': len(rw), 'no_penalty_shown': len(z),
                'no_penalty_shown_with_flsa_back_wages': sum(n(r['flsa_bw_atp_amt']) > 0 for r in z)}}

def safety(insp, by_insp):
    made = [r for r in insp if r['insp_scope'] != 'D']
    srw = nc = low = up = withfirst = first = cur = 0
    nci = set(); srwi = set(); codes = collections.Counter()
    for r in insp:
        vs = by_insp.get(r['activity_nr'], [])
        for v in vs:
            if v['final_order_date'] and v['viol_type'] in ('S', 'R', 'W'): srw += 1; srwi.add(r['activity_nr'])
            if v['final_order_date'] and v['abate_complete'] in ('4', 'E', '5', 'W', '6', 'S', '7', 'A'):
                nc += 1; nci.add(r['activity_nr']); codes[{'E': '4', 'W': '5', 'S': '6', 'A': '7'}.get(v['abate_complete'], v['abate_complete'])] += 1
        a = sum(n(v['initial_penalty']) for v in vs); b = sum(n(v['current_penalty']) for v in vs)
        first += a; cur += b; withfirst += a > 0; low += b < a; up += b > a
    return {
        'F04': {'inspections_made': len(made), 'records_with_no_inspection': len(insp) - len(made),
                'inspections_with_final_serious_repeat_or_willful': len(srwi), 'citations': srw},
        'F05': {'inspections_with_a_first_penalty': withfirst, 'lowered': low, 'raised': up,
                'first_total': round(first), 'current_total': round(cur)},
        'F06': {'citations': nc, 'inspections': len(nci), 'code_4_out_of_business': codes['4'],
                'code_5_worksite_changed': codes['5'], 'code_6_solicitor_advised': codes['6'], 'code_7_ad_discretion': codes['7']}}

def run_by(r): return 'state' if (r['reporting_id'] or '')[2:3] == '5' else 'federal'

def main(raw, out):
    whd, insp = load(raw, 'whd_all.json'), load(raw, 'insp_all.json')
    by = collections.defaultdict(list)
    for v in load(raw, 'viol_all.json'):
        if v['delete_flag'] != 'X': by[v['activity_nr']].append(v)
    ws, os_ = collections.defaultdict(list), collections.defaultdict(list)
    for r in whd: ws[r['st_cd'] or 'not stated'].append(r)
    for r in insp: os_[r['site_state'] or 'not stated'].append(r)
    def place(w, i):
        d = wage(w); fed = safety([r for r in i if run_by(r) == 'federal'], by); st = safety([r for r in i if run_by(r) == 'state'], by)
        allr = safety(i, by)
        for f in ('F04', 'F05', 'F06'): d[f] = {'all': allr[f], 'federal_run': fed[f], 'state_run': st[f]}
        return d
    res = {'nation': place(whd, insp), 'places': {s: place(ws[s], os_[s]) for s in sorted(set(ws) | set(os_))}}
    res['places_note'] = 'Wage cases by employer state, inspections by site state, as DOL prints them.'
    json.dump(res, open(out, 'w'), indent=1)
    print(json.dumps(res['nation'], indent=1))

if __name__ == '__main__': main(sys.argv[1], sys.argv[2])
