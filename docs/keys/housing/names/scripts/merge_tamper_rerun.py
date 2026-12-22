#!/usr/bin/env python3
"""Put the tests run again alone (TAMPER_ONLY) into the full altered-copy result.

Usage: merge_tamper_rerun.py <full result.json> <rerun result.json> <out.json>
A test is replaced only when the full run recorded an error for it (its grader did not finish: on 2026-12-21 the machine stopped
24 graders for lack of memory while large state slices were graded beside them) and the rerun used the same grader, checks and key.
Each replaced test says so. Results hold test titles, item IDs and counts only.
"""
import json, sys
F, R, OUT = sys.argv[1:4]
f, r = json.load(open(F)), json.load(open(R))
same = [k for k in f if k.endswith('sha256') or k in ('key', 'source', 'set', 'unaltered', 'unaltered_passed')]
assert all(f[k] == r[k] for k in same), [k for k in same if f[k] != r[k]]
nums = r['only_tests_numbered']
assert len(nums) == len(r['tests']) and all('error' in f['tests'][i - 1] for i in nums) and all(f['tests'][i - 1]['test'] == t['test'] for i, t in zip(nums, r['tests']))
assert sorted(nums) == [i for i, t in enumerate(f['tests'], 1) if 'error' in t], 'the rerun does not cover every test that errored'
for i, t in zip(nums, r['tests']):
    f['tests'][i - 1] = {**t, 'run_again_alone': 'its grader did not finish in the full run (stopped by the machine for lack of memory); this is the result of the rerun'}
f['run_again_alone_tests_numbered'] = nums
f['caught'] = f"{sum(bool(t['caught']) for t in f['tests'])} of {len(f['tests'])}"
json.dump(f, open(OUT, 'w'), indent=1)
print(f['caught'], '| run again alone:', len(nums), '| not caught:', [(i, t['expected_item']) for i, t in enumerate(f['tests'], 1) if not t['caught']])
