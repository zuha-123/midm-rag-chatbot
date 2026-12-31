# Status (30 December 2026): code complete for local use; NOT yet cleared for public use

## Blockers
1. **Real models not run.** Ollama's model registry was unreachable while testing. Run `check_models.py` and read
   the answers in all four languages.
2. **Website facts not re-verified.** https://midm-website-v3.vercel.app/ could not be opened. The stored answers were
   collected from it on 29 December 2026 through a summarising tool. MIDM must approve each one.
3. **Not tested on the MIDM website.** The widget was tested on a local page served from a different origin.
4. **Not deployed**, and the PowerShell scripts were not run on Windows.

## Confirm with MIDM
- Course duration: 2 months (batch tables) or 1–3 months (FAQ). The assistant states the batch tables' 2 months.
- Fees for courses other than Digital Marketing; payment instalments; documents needed for admission.
- Branch addresses, certification count, placement and salary claims (MIDM's own claims).

## Limitations
- Without Ollama, stored answers, forms and admin work; open questions (including uploaded documents) are referred to MIDM.
- Hindi/Marathi free-form model answers are off unless `ALLOW_LLM_INDIC=1`; test first.
- "Thinking" searches more text and allows a longer answer; it is not a separate reasoning model.
- Conversation memory is the last 3 exchanges. Follow-up detection is rule based.
- Course cards cover six courses, not every course MIDM advertises.
- One server process with SQLite; not for heavy traffic. Backups are not scheduled automatically.
