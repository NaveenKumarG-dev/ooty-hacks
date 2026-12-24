# FIRELINE — Official Submission Compliance Checklist

**Branch:** `release/phase-10.6.3-final-verification` (`23bf740`)  
**Prepared:** Phase 10.7 (No push, merge, release publication, or external submission performed.)

---

## 1. Competition Rules Availability (Honest Audit)

| Rule Category | Official Source Present in Repo? | Status / Flag |
|---|---|---|
| **Bonus Mission PS 01 (*THE BLACKOUT*) rules, schema, grid, causality, `U1–U6`** | **YES** — `hackathon_details/PS1_THE_BLACKOUT_Participant_Release.pdf` | Fully verified (`10/10` requirements MET). |
| **Main Ooty Hacks 2026 submission format, portal URL, deadline** | **NO** — Not present in repo | **USER CHECK REQUIRED** *(prior report mentions extension through 24 Dec 2026; verify exact portal cutoff time).* |
| **Presentation slide limit & demo video duration / format** | **NO** — Not present in repo | **USER CHECK REQUIRED** *(12-slide template ready to adapt).* |
| **Repository visibility & commit-history requirements** | **NO** — Not present in repo | **USER CHECK REQUIRED** *(185 commits on current branch; history preserved cleanly).* |
| **Allowed external/pre-trained models & pre-event self-trained code** | **NO** — Not present in repo | **⚠️ FLAG FOR USER REVIEW** — see Section 3 below. |

---

## 2. Deliverable Preparation Inventory

| Deliverable | Location / Status | Verified Size / Integrity | Action Required |
|---|---|---|---|
| **Source Code (frozen)** | `fireline/`, `backend/`, `frontend/` (`release/phase-10.6.3-final-verification`) | `330/330` pytest, `vite build` pass, `5/5` E2E | Merge/push only after user approval. |
| **Root `README.md`** | `README.md` | Updated in Phase 10.7 | Ready. |
| **Official BLACKOUT Submission CSV** | `outputs/blackout/blackout_submission.csv` | **`1,755,302` B, `40,960` rows, SHA-256 `a47446a485c13558f7ced2c4a7c0d4cca0f9611d6fe61ccf96295e86c2d1150a`** | **Protected — do NOT regenerate.** Upload to official portal if required. |
| **Alternative Zero-BLACKOUT-Fit CSV** | `outputs/blackout_phase_9_2/blackout_submission.csv` | SHA-256 `b6e56d884441e600978af77119d9efcc6c31dcb00aeebd07ac47dd6b733c90235` | Submit **only** if rules strictly prohibit `CAL01` calibration. |
| **Architecture & Technical Docs** | `reports/phase_10_7_final_submission/` (`19` files + `diagrams/` + `screenshots/`) | Manifested in `FINAL_ARTIFACT_MANIFEST.json` | Ready. |
| **Distributable Documentation Archive** | `FIRELINE_JUDGE_DOCUMENTATION.zip` (repo root, gitignored) | No datasets, caches, secrets, or restricted files | Ready for sharing with judges. |
| **Slide Deck File (`.pptx`/`.pdf`/Canva)** | Content + notes ready (`PRESENTATION_CONTENT.md`, `PRESENTATION_SPEAKER_NOTES.md`) | — | **USER ACTION:** Assemble final slides using curated `screenshots/` and `diagrams/`. |
| **Demo Video (`.mp4`)** | 3/5/10-min scripts ready | — | **USER ACTION:** Record backup video on demo laptop if required by portal. |
| **Git Remote Push / Final Merge** | Remote: `https://github.com/NaveenKumarG-dev/ooty-hacks.git` | Local branch `release/phase-10.6.3-final-verification` | **USER ACTION:** Approve before merging to `main` and pushing. |

---

## 3. ⚠️ Potential Rule-Compliance Flags for User Review

1. **Imported `SegFormerWildfire` v1.1 (`D:\Pyro Gaurd`, trained `2026-12-18`):**
   - This repository's initial commit (`1a7fb6c`) is dated **`2026-12-21`**, whereas `SegFormerWildfire` v1.1 (`best_checkpoint.pt`) was trained **`2026-12-18`** by the project author (`NaveenKumarG-dev`) in `D:\Pyro Gaurd` on August 2020 global Sentinel-2 scenes.
   - **Why flagged:** Some hackathons permit pre-trained foundation models (like `nvidia/mit-b0`) and open-source libraries, while restricting custom models trained by the participant prior to the event window.
   - **Action taken:** Zero history rewriting, zero timestamp edits, full commit hashes & training date disclosed honestly in [`DATA_AND_MODEL_PROVENANCE.md`](DATA_AND_MODEL_PROVENANCE.md).
   - **Recommended user action:** Confirm with Ooty Hacks organizers whether reusing your own pre-event `SegFormerWildfire` checkpoint is allowed; if prohibited, historical REACT (`phase3_v1`, trained `2026-12-21`), PREVENT, CONTAIN, and BLACKOUT all remain 100% self-contained inside the event window.
2. **External Runtime Artifacts on Fresh Clone:**
   - Gitignored `datasets/`, `artifacts/models/`, and `artifacts/*_cache/` are **not** included in GitHub. Confirm whether judges evaluate via live demo, video, or fresh clone (if fresh clone, provide an authorized download link or note external requirements per `README.md`).
3. **ODF Oregon Study Dataset License:**
   - Historical Phase 5 study cache (not used by default UI) lacked explicit reuse license metadata — raw rows remain gitignored and excluded from `FIRELINE_JUDGE_DOCUMENTATION.zip`.
4. **Official `hackathon_details/` Bundle:**
   - Remains gitignored and excluded from `FIRELINE_JUDGE_DOCUMENTATION.zip` so organizer-supplied raw bundles are not redistributed.
5. **Secret Scan:** `0` hardcoded API keys, tokens, or credentials detected across `backend/`, `fireline/`, `frontend/src/`, and `scripts/` (Phase 10.6.3).
