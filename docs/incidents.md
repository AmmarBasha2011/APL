Last updated: 2026-12-30

# Incidents

One entry per alarm that turned out to be real. A false alarm that the alarm itself caused
(a rehearsal, a broken check) belongs here only when it changed what someone did.

## 2026-12-26 06:30Z — catalog merge late by about an hour

**What fired.** `watch` (Catalog merge stall) at 06:30:45Z: catalog 8,444 rows, last commit
touching `data/libraries.json` was `adf7631` at 02:49:13Z, merge age 3.7 h, zero open
merge branches. Verdict: `DEFECT late fire`.

**Was it real.** Yes. Rows were published and waiting that morning: the queue held 9
`published` rows at 06:07Z and 23 at 06:39Z, and no `wave3-` merge PR was open at 06:30Z.
The previous catalog merge was 4 h 06 m old when the next one landed.

**How it ended.** PR #863 merged at 06:55:42Z (catalog 8,461, +17 rows), 25 minutes after
the alarm. Nothing was lost and no row was mis-stated; the catalog was simply behind for
about an hour past the 3 h line.

**What changed because of it.** Nothing yet. The two alarms that followed this one
(18:38Z and 22:36Z on the same day) were not real: the watch did not know whether rows were
waiting, so it called every old catalog a defect. It now reads `data/pending_merge.json` and
only fires the age lines when at least one row is waiting, and the lines moved to 10 h and
16 h to match the schedule GitHub actually gives this workflow (about four runs a day, not
every 30 minutes).
