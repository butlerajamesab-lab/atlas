OLD=/mnt/project-files/export-format/tools/check_bundle.py; NEW=/tmp/ck/check_bundle_ws.py
X=/mnt/project-files/export-format/bundles
l9(){ python3 -I "$1" "$2" --blocked /tmp/blocked.txt ${3:+--system-name-streams "$3"} 2>&1 | grep -E "^\s*9 " | cut -c1-60; }
one(){ f=$1; s=$2; a=$(l9 $OLD $X/$f/bundle "$s"); b=$(l9 $NEW $X/$f/bundle "$s"); [ "$a" = "$b" ] && echo "SAME $f |$a" || echo "DIFF $f |$a|$b"; }
export -f l9 one; export OLD NEW X
SPH=$(sed 's/^--system-name-streams //' /mnt/project-files/pharmacy-lane/state-bundles-2026-12/check9-system-name-streams-2026-12-22.txt | tr -d '\n')
SEC="cms_snf_owner_individuals,pharmacy_prescriber_facility_link:prescriber_name,hcris_a81_landlord_as_filed:interest_holder_as_filed,hcris_a81_landlord_as_filed:related_org_as_filed,hcris_a81_related_party_as_filed:interest_holder_as_filed,hcris_a81_related_party_as_filed:related_org_as_filed,leie_person_name_lead:cms_last_name,leie_person_name_lead:cms_first_name,leie_person_name_lead:cms_middle_name,leie_person_name_lead:list_last_name,leie_person_name_lead:list_first_name,leie_person_name_lead:list_middle_name,atlas_ownership_stack:attributes.owner_name,atlas_ownership_stack:attributes.owner_doing_business_as"
STR="bia_icwa_designated_agent_listing_state_rows:Designated Agent,fr_2025_designated_agent_list_state_entries_superseded:ICWA Agent (the cell as printed),fr_2026_designated_agent_list_state_entries_read_from_page_pictures_unchecked:ICWA Agent (the cell as read),fr_2026_designated_agent_list_state_entries_read_from_page_pictures_unchecked:ICWA Agent (the cell; machine reading, where it differs)"
cat /tmp/ph9/list.txt | xargs -P 4 -I{} bash -c 'one "$0" "$1"' {} "$SPH" > reg_ph.txt
one wa-tribal-health-icwa-2026-12-v6 "$STR" > reg_tr.txt; one wa-tribal-health-icwa-2026-12-v6 "" >> reg_tr.txt
ls -d $X/*-elder-care-federal-cms-2026-11-v7 $X/wa-elder-care-cms-2026-11-v28 | xargs -n1 basename | grep -v '^us-' | xargs -P 4 -I{} bash -c 'one "$0" "$1"' {} "$SEC" > reg_ec.txt
