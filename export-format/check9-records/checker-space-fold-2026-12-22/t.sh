set -u
OLD=/mnt/project-files/export-format/tools/check_bundle.py; NEW=/tmp/ck/check_bundle_ws.py
E=/mnt/project-files/epa-lane/every-state-2026-12/names-check-v1/bundles
SE="epa_sdwis_public_water_system:ADMIN_NAME,epa_sdwis_public_water_system:ORG_NAME"
SP="$SE,epa_icis_npdes_permit_facility:FACILITY_NAME,epa_icis_npdes_individual_permit:PERMIT_NAME"
l9(){ python3 -I "$1" "$2" --blocked /tmp/blocked.txt ${3:+--system-name-streams "$3"} 2>&1 | grep -E "^\s*9 " | cut -c1-60; }
echo "PA four fields old: $(l9 $OLD $E/pa-epa-water-2026-12-v1 "$SP")"
echo "PA four fields new: $(l9 $NEW $E/pa-epa-water-2026-12-v1 "$SP")"
echo "PA two fields new: $(l9 $NEW $E/pa-epa-water-2026-12-v1 "$SE")"
echo "PA bare new: $(l9 $NEW $E/pa-epa-water-2026-12-v1 "")"
d=0;n=0
for f in $(ls $E); do for s in "" "$SE"; do a=$(l9 $OLD $E/$f "$s"); b=$(l9 $NEW $E/$f "$s"); n=$((n+1)); [ "$a" = "$b" ] || { d=$((d+1)); echo "DIFF $f [$s]: $a / $b"; }; done; done
echo "EPA 57 x 2 forms: $n compared, $d differ"
