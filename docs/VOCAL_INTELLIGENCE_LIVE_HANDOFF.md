# Beta 1.4 vocal intelligence handoff

**Resume branch** `codex/vocal-intelligence-checkpoint-20261130`. Base and rollback commit `97e2d67701b2f9905ee4da48a0092e35fdb0009a` (PR #264). Use `git log -1 --format=%H -- docs/VOCAL_INTELLIGENCE_LIVE_HANDOFF.md` for the latest checkpoint. [Master coordination](https://github.com/ryankorkowski-boop/helix-sequencer/issues/272) · [Command Center](https://chatgpt.com/space/page_ba1d9d453188819190c66931d0645188). Coordination workspace task `stem-vocals`. Preserve the other lab's Extraordinary 50–53 s Infinity pilot and the canonical six performers.

| Task | Priority | Status | Evidence, remaining work and next action |
|---|---|---|---|
| V01 Recover prior results | P0 | Verified and complete | Read master issue and handoffs. PR #280 already catalogues the full Extraordinary master and four raw vocal recordings, including SHA-256 hashes and four Drive package IDs. Reuse its verifier. PR #276 Rubidium 3 s/30 s receipts below. |
| V02 Qualify AlbumDB sources | P0 | In progress | Zenodo 19683001 v1.0, artist Tom McKenzie, dataset creators Thomas McKenzie, Eloi Moliner Juanpere and Alec Wright. CC BY 4.0. Raw 3.6 GB publisher MD5 d38a9539f4a88559f4d7ef61c9b856d1, mixed-dry 4.6 GB 5857b6d38a69cad42131a96416e25bcc. Inspect central directories and only extract required vocal members. |
| V03 Drive inventory and verified uploads | P0 | Blocked | Connected Google Drive returns 404 checking the supplied Stems folder. Anonymous URL requires Google sign-in. Empty search results do not establish an empty folder. Check destination permissions before writing. Existing source workflow run 46394736368 failed at extraction, skipped artifact upload. |
| V04 Command Center reference | P0 | Blocked | Page read returned page_read_forbidden. Add link to this file in the existing Page after access is restored. |
| V05 Baseline and feature cache | P0 | In progress | Prior blind Rubidium benchmark, source truth withheld from input. Inspect active production path and score independent AlbumDB controls. Preserve per-case denominators, SHA and configuration. |
| V06 Role separation and confidence | P0 | Not started | After a working positive, measure lead/background, simultaneous presence, leakage, false harmony and singer continuity on held-out songs. Keep estimated output behind existing gates. |
| V07 Mouth timing and silence | P0 | Not started | Measure onsets, offsets, silent passages and post-vocal mouths. Independent phoneme evidence required for ten-phoneme accuracy. |
| V08 Native evidence and owner decision | P0 | Not started | Matched 3 s then 30 s then full song if prior gate passes. Check independent snowmen, coro and tree mappings. Submit exact playable results to the existing approval queue when qualified. |
| V09 Platform performance | P1 | Not started | Measure time, Windows peak memory and Android memory on each target. |
| V10 Further cycles | P1 | Not started | Select highest measured remaining error, hold out songs and artists where possible, compare against pinned configuration. |

Status vocabulary also includes **Implemented, awaiting verification** and **Awaiting owner approval**. A task inherits the branch and base above unless an experiment pins another. No authorization to merge or release.

## Experiment ledger

| ID | Baseline and material | Modification and result | Decision and next action |
|---|---|---|---|
| Prior RUB-BLIND | 22ba1d6, Rubidium five 3 s blind mixtures | Zero usable review clocks. Full mix XSQ missed 35/35 active lead bins and 29/29 backing bins at 20 Hz against source RMS proxy. | Preserve existing admission gates. [Detailed configuration, failures and hashes](https://github.com/ryankorkowski-boop/helix-sequencer/issues/272#issuecomment-7269322731) |
| Prior RUB-CONTEXT | Same commit, Rubidium 78.600–108.600 s; score 13–16 s within clip | Production four-stem combined vocal SI-SDR +16.68 dB vs −0.37 dB six-stem deterministic. Role model still failed the silent-lead check. | Keep stronger bus for controlled backend comparison. No generalized or native singing result. [Receipt and cached evidence](https://github.com/ryankorkowski-boop/helix-sequencer/issues/272#issuecomment-7269446769) |
