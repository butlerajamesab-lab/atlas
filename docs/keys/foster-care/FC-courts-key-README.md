# Foster care lane, courts part: Washington answer key (v0.1)

Written 2026-12-23, **before any builder code exists** (Alexander's rule: the key comes first).
Lane: foster care and child welfare. This is the first part: courts, guardians ad litem and mandated
reporting. Facilities, child placing agencies, owners and federal dollars come in a later key.
Washington is the proof set; every state follows with the same builder.

## Decided

- 2026-12-23 04:22 UTC, Alexander (decision card): scope approved; courts and guardians ad litem first.
- Lane rules (in the key): children, parents, foster parents, family members and reporters are never named;
  system actors are named as official sources print them; contributors are counted, never named; no scores;
  a press claim is a lead until an official record supports it; this lane never looks into a particular family.

## Files

| File | What it is |
|---|---|
| `WA_FOSTER_CARE_COURTS_KEY_v0.1.json` | The key: totals T01-T18, findings F01-F15, gaps G01-G13, leads L01-L03, privacy rules, traps X01-X18, cover page, end condition. |
| `make_key_v0_1.py` | Writes the key. Every value in it was typed from reading the pinned sources; it opens no source file. |
| `foster_care_courts_key_recount_v1.py` | Independent recount from the pinned raw inputs. Shares no code with any builder. Writes no contributor name. |
| `recount_v1_output.json` | Its output on the pinned inputs (every input's bytes and sha256 inside). Two runs were byte-identical. |
| `compare_key_to_recount_v1.py` | Compares the key with the recount, item by item. Result: **172 of 172 items match**. |
| `pinned_inputs_sha256.txt` | sha256 of the 114 pinned inputs. |

## How to check

```
python3 -I foster_care_courts_key_recount_v1.py <pinned_inputs_dir> out.json     # needs poppler (pdftotext)
python3 -I compare_key_to_recount_v1.py WA_FOSTER_CARE_COURTS_KEY_v0.1.json out.json
```

The pinned inputs are stored outside git (83 MB, and one file holds contributors' names and addresses as the
state publishes them): project files `foster-care-lane/wa-courts-2026-12-v1/inputs/`, with `RECEIPT.tsv`
(file, address, time fetched, bytes, sha256). Check them against `pinned_inputs_sha256.txt`.

## Pinned inputs (114), all fetched 2026-12-23

| Folder | Files | Where from |
|---|---|---|
| `law/rcw/` | 38 sections of the Revised Code of Washington | lawfilesext.leg.wa.gov |
| `rules/` | GALR 1-7; Code of Judicial Conduct Canon 2; ER 103; CR 63, 71; RPC 1.5, 1.16; GR 15, 22, 29, 31; ELC 3.1, 5.1; JuCR 9.2 | www.courts.wa.gov |
| `federal/` | 42 U.S.C. 5106a, 622, 671 (2023 edition) | www.govinfo.gov |
| `aoc/` | 2016 Residential Time Summary Report; 2021 dependent children annual report; dependency dashboard pages; 2025 juvenile dependency caseload tables; superior court staffing (as of 12/31/2023) | www.courts.wa.gov |
| `gjc/` | 2021 Gender Justice Study, chapter 7 and its recommendations | www.courts.wa.gov |
| `ofco/` | Ombuds annual reports 2025 and 2026; 2026 critical incident report; two placement exception dashboards; reports page | ofco.wa.gov |
| `cjc/` | Commission on Judicial Conduct: 2025 docket, dispositions, statistics, jurisdiction and FAQ pages | www.cjc.state.wa.us |
| `pdc/` | Contributions to candidates, every judge office (55,264 rows) and the dataset's description | data.wa.gov (kv7h-kjye) |
| `lcr/` | 26 local superior court rule files (32 counties) and the state index page | www.courts.wa.gov |

## What the recount found that the key had to record

- **The law does require a count of who had a lawyer.** RCW 26.09.231 and 26.18.230 require a form in every
  dissolution with children, and the form must record each side's representation. The courts' last published
  report is for 2016. It prints **two sets of percentages**: 76.3 / 16.2 / 7.5 in its body and 77.8 / 14.2 /
  8.0 in its summary box. The key shows both as printed (trap X07) and carries the report's own warning that
  the forms are unverified. An earlier version of the scope page said no official count was found; that was
  wrong and is corrected there.
- **RCW 13.34.100(8) and (9) do require action, for volunteers.** A program review within five judicial days
  on a party's request, and removal by the court of a volunteer removed in another county or found to have
  made a materially false statement under oath. The ten sections read hold no sentence joining a criminal
  history to a bar, and no words requiring a public record that the check was done (traps X03, X04).
- **The family-law check has no FBI fingerprint check.** RCW 13.34.100 requires one, repeated every three
  years. RCW 26.12.175 names only the state patrol.
- **Code of Judicial Conduct Rule 2.15 says "should" four times and "shall" not once**, and its comment says
  judges are not required to report. It names judges and lawyers, not guardians ad litem.
- **Nine superior courts have one judge and no full-time commissioner**, covering 13 counties (staffing as of
  12/31/2023; three of the nine carry earlier survey figures). Stated as organization, not misconduct.
- **The ombuds' 2026 report is the current one** (812 complaints, 749 placement exception events, 94 children).
  The scope page's figures came from the 2025 report through a web reader (trap X18).
- **Four local rule files have no readable text** (Asotin/Garfield/Columbia, Chelan, Kittitas,
  Klickitat/Skamania). They need reading from page images before any count of local grievance rules can stand.
  Until then F15 is admin only.

## What this key does not prove

- The wording checks prove the quoted words are in the pinned text. They do not prove what a court would
  hold the words to mean. No person has checked the readings.
- The key's values were typed after reading the same pinned files the recount reads. The recount is a
  separate script, so agreement shows the typing and the counting match, not that the sources are right.
- Counts of "0 sentences" cover the sections named, not all of Washington law (gap G05).
- Whatcom County's own pages are not pinned: the county site refused this machine (gap G01).

## Key v0.2 (2026-12-23, written before any builder code)

v0.1 was merged on Alexander's word (pull request 209, 05:26 UTC). v0.2 restates three items after the pinned law and the docket page were read again, line by line. Nothing in v0.1 is removed, and `WA_FOSTER_CARE_COURTS_KEY_v0.1.json` stays as merged.

- **F08, corrected wording.** v0.1's title said "The law requires a count of who had a lawyer". The pinned sections say less. RCW 26.09.231 says the parties shall file the residential time summary report. RCW 26.18.230 says the Administrative Office of the Courts shall develop the form and that the form must record the representation status of the parties. Neither section says who must publish a count or how often: the words annual, publish, legislature, compile and transmit appear 0 times in the two sections. The new title is "Each case's form must say who had a lawyer; the last published count is from 2016". Trap X19 keeps the looser sentence out.
- **F02, one more line.** The notes printed under RCW 13.34.100 carry the legislature's own finding from 2017 (2017 c 99 s 1): courts must be notified when a guardian ad litem is removed from a county's registry, and "there is no requirement that a county must act on that information".

- **F10, corrected labels.** The docket's rows under "Public Cases" count complaints closed, not judges, cases or sanctions: the eight dismissed rows (1,018) and the three public rows (19) add up to the 1,037 complaints disposed. v0.1's labels ("public admonishments: 2") could be read as two admonishments. They now read "complaints closed by public admonishment: 2" and so on. Trap X20 keeps the looser reading out.

Files: `make_key_v0_2.py` (writes v0.2 from v0.1 and the typed changes), `foster_care_courts_key_recount_v2_additions.py` (second count of the four added values), `recount_v2_output.json`.

```
python3 -I foster_care_courts_key_recount_v1.py <pinned_inputs_dir> out_v1.json
python3 -I foster_care_courts_key_recount_v2_additions.py <pinned_inputs_dir> out_v1.json out_v2.json
python3 -I compare_key_to_recount_v1.py WA_FOSTER_CARE_COURTS_KEY_v0.2.json out_v2.json
```

Measured 2026-12-23: 176 of 176 items match (v0.1 against its own recount is still 172 of 172). Two runs of the additions script are byte-identical. The pinned inputs are the same 114 files.
