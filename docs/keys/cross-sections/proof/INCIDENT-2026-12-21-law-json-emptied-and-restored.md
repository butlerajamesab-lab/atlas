# Four sealed law.json files emptied by my shell mistake, then restored (2026-12-21)

What happened: at 00:45:48-00:45:49 UTC a read-only survey command in the cross-section thread
had a shell precedence error (`[ -f F ] || F=tmp && unzip ... > F`). Where the file existed, the
`&& unzip ... > F` part still ran and wrote an empty result over the real file.

Files emptied (0 bytes):
- wa-elder-care-cms-2026-11-v25/bundle/data/law.json   (sealed sha256 d6ce3c16bd62...)
- wa-mental-health-facilities-cms-2026q3-v19/bundle/data/law.json (7df6352b7a53...)
- ak-mental-health-federal-cms-2026q3-v9/bundle/data/law.json (37517e5f3dc6...)
- ak-elder-care-federal-cms-2026-11-v3/bundle/data/law.json (ff6e8e008fa3...)
- wa-housing-2026-12-v3/bundle/data/law.json was touched but its bytes are unchanged (d513dd10..., matches SHA256SUMS).

Restore (~00:55 UTC): each file copied from an earlier sealed version whose law.json has the exact
same sha256 (checked before copying): EC v24, MH WA v18, AK MH v8, AK EC v2.
Check: `sha256sum -c SHA256SUMS` inside each of the five bundle folders: every file OK, 0 failures.

Nothing else was written. No seal, manifest or registry row changed. Rule kept for this thread:
survey commands never redirect output into a bundle path.
If a sweep ran between 00:45 and 00:55 UTC, an empty copy of these files may sit under a bucket
`updates/<stamp>/` prefix; it is a corrupt copy and can be marked as such (the files' original
bytes are what the bucket's first copy holds).
