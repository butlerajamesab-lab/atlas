"""One place for what an elder-care edition may say about immediate jeopardy.

42 CFR 488.410(a)(4) requires termination within 23 days only "if the immediate
jeopardy has not been removed". A home that is still certified after such a
citation is therefore not a missed step unless its removal date shows it. Federal
tables carry no removal date (CMS's correction date is a different thing), so the
dates have to be read from the inspection reports and the state's letters.

READ lists the states where a person has read them. It is keyed by the exact set
of citations that was read: if an edition holds any other set, for example after
a new CMS release, the wording falls back to "removal dates not checked".
"""
import hashlib

DEFINITION = 'atlas.inversion.immediate_jeopardy_still_certified'   # an address other records point to, so it stays; it is never printed as a claim
SECTION = '488.410'
CONDITION = 'CMS does and the State must terminate the provider agreement within 23 calendar days of the last day of survey if the immediate jeopardy has not been removed.'
KIND = 'documented_anomaly'   # its rule says "no rule is claimed to be broken"
TITLE = 'Immediate jeopardy cited in a health inspection'

READ = {
    # 52 health citations at J to L, 42 homes, CMS release 2026-11-01. Every removal date printed is on or before the
    # inspection's last day; two readers agree (2026-12-24). Table: explorer-build/wa-nursing-homes/side-by-side/
    # jeopardy-dates/jeopardy-dates-by-citation.csv, sha256 6768cab75efb9e83ec995393eaa884ba610d1db41782ec16ef0c68eb22294dd6.
    'WA': {'citations_sha256': 'a8484fcb41079fca0157f954a8785318d586700d8e7d0801bdff3957a004fc6b',
           'fire_safety': 'fire-safety citations: Medicare lists 7 more at immediate jeopardy, at 6 homes, 2 of them not among these 42; their removal dates are not covered here'},
}

TERMINATION_LIFTED = 'a termination imposed and later lifted would not show: the provider file gives certification as of the Nov 2026 release only'
NO_MANAGER_FIELD = 'whether a temporary manager was appointed (no public CMS file in this run carries it)'


def citations_sha256(record_ids):
    return hashlib.sha256('\n'.join(sorted(set(record_ids))).encode('utf-8')).hexdigest()


def jeopardy_wording(state, homes, citation_record_ids):
    """homes: how many homes; citation_record_ids: the record IDs of their J, K and L health citations."""
    n = len(set(citation_record_ids))
    read = READ.get(state)
    checked = bool(read) and citations_sha256(citation_record_ids) == read['citations_sha256']
    h, c = f"{homes:,} home{'' if homes == 1 else 's'}", f"{n:,} health citation{'' if n == 1 else 's'}"
    was = 'was' if homes == 1 else 'were'
    lead = f'In {state}, {h} {was} cited for immediate jeopardy in health inspections, in {c}.'
    short = f"home{'' if homes == 1 else 's'} {was} cited for immediate jeopardy in health inspections"
    if checked:
        return {'checked': True,
                'statement': f"{lead} The inspection reports and state letters say the jeopardy was removed on or before the inspection's last day each time. "
                             'The 23-day termination rule applies only if it was not removed, so these records do not show that rule being missed. They do not show whether the fix lasted.',
                'short': short + "; the reports and state letters say it was removed on or before the inspection's last day each time, so the 23-day termination rule is not shown as missed",
                'missing': 'the records do not show whether the fix lasted',
                'caveat': 'the removal dates were read from the reports and letters; whether the fix lasted is not shown',
                'not_shown': [read['fire_safety'],
                              'whether the fix lasted, or whether it was enough',
                              NO_MANAGER_FIELD,
                              'how long the danger lasted before anyone identified it: some reports print the day it began, others hide it or do not state it',
                              "the removal dates come from Medicare's inspection text, the state's reports and the state's letters, which are not in this packet",
                              TERMINATION_LIFTED]}
    return {'checked': False,
            'statement': f'{lead} Removal dates not checked. The 23-day termination rule applies only if the jeopardy was not removed, so these records do not show whether that rule was met or missed.',
            'short': short + '; removal dates not checked; termination within 23 days is required only if the jeopardy has not been removed',
            'missing': 'federal tables carry no removal date',
            'caveat': 'removal dates not checked; the 23-day rule applies only if the jeopardy has not been removed',
            'not_shown': ["whether and when the jeopardy was removed: federal tables carry no removal date, and CMS's correction date is not one",
                          NO_MANAGER_FIELD,
                          'fire-safety citations at immediate jeopardy are not counted here',
                          TERMINATION_LIFTED]}
