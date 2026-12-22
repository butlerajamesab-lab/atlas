#!/usr/bin/env python3
"""Join altered-copy results run in parts (TAMPER_ONLY) into one result covering every test of the set exactly once.
Usage: join_tamper_parts.py <part.json> [<part.json> ...] <out.json>. Every part must name the same grader, checks, key and source, and its
unaltered copy must pass. A test in two parts, or in none, stops the script. Results hold test titles, item IDs and counts only."""
import json, sys
P = [json.load(open(f)) for f in sys.argv[1:-1]]
same = [k for k in P[0] if k.endswith('sha256') or k in ('key', 'source', 'set', 'unaltered', 'unaltered_passed')]
assert all(p[k] == P[0][k] for p in P for k in same), [k for k in same if any(p[k] != P[0][k] for p in P)]
nums = [(n, t) for p in P for n, t in zip(p['only_tests_numbered'], p['tests'])]
assert sum(len(p['only_tests_numbered']) for p in P) == len(nums) and sorted(n for n, _ in nums) == list(range(1, len(nums) + 1)), 'the parts do not cover each test once'
out = {k: v for k, v in P[0].items() if k not in ('tests', 'only_tests_numbered', 'caught')}
out['tests'] = [t for _, t in sorted(nums, key=lambda x: x[0])]
out['run_in_parts'] = [p['only_tests_numbered'] for p in P]
out['caught'] = f"{sum(bool(t.get('caught')) for t in out['tests'])} of {len(out['tests'])}"
json.dump(out, open(sys.argv[-1], 'w'), indent=1)
print(out['caught'], '| not caught:', [(i, t['expected_item'], t.get('error', '')[:80]) for i, t in enumerate(out['tests'], 1) if not t.get('caught')])
