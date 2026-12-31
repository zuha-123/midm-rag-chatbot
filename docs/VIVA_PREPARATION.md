# Viva preparation
**What is RAG?** Find relevant trusted text first, then let the model answer from it.
**Why not let the model answer everything?** A small model invents facts; fees and placement need exact, sourced wording.
**Why hybrid search?** BM25 matches exact terms like SEO; embeddings match meaning and other languages.
**What is rank fusion?** Each list contributes 1/(60+rank); items high in both win.
**How is hallucination reduced?** Fixed answers, retrieval thresholds, strict prompt, NOT_FOUND, number check, human approval. Not eliminated.
**How are languages detected?** Devanagari script plus marker words separate Hindi and Marathi; Latin marker words identify Hinglish.
**Why Argon2?** Deliberately slow and memory-hard, so stolen hashes are costly to crack.
**What is CSRF?** Another site making your logged-in browser send requests; blocked by SameSite and a token.
**What is prompt injection?** Text that tries to override instructions; we filter it and give the model nothing sensitive.
**Main limitations?** Untested models, unapproved data, rule-based understanding, single process.
