#!/bin/bash
# usage: run_v4.sh <out> [spine ...]   builds each named spine (default all 12) once into <out>
set -e; T=/mnt/project-files/cross-sections
O="$1"; shift; mkdir -p "$O"
SP="$@"; [ -z "$SP" ] && SP="directory exclusions management_agent money money_influence prescriber provider_number real_estate regulator_deadlines residential_support shared_address ownership"
for sp in $SP; do python3 -I $T/tools/build_cross_section_edition.py $sp $T/slices-2026-12-21-v4.json $T/US_CROSS_SECTION_EDITIONS_KEY_v0.5.json $T/law/law-quotes-v0.2.json $T/law/ecfr-2026-12-01 "$O" /mnt/project-files/export-format/bundles $T/name-index-fields-v0.1.json; done
