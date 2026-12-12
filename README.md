# Försök lura AI:n

A Swedish-language tabletop party game and experimental benchmark for AI decision-making, based on two truths and one lie.

**Status:** Playable hackathon MVP. Offline play and Arena work without API keys.

Play with humans and configurable AI opponents, play as one family team, or run automated AI-vs-AI tournaments. Compare direct language-model decisions with explicit adaptive decision strategies.

- [Product and technical specification](SPEC.md)
- [Development instructions](AGENTS.md)
- [Security and privacy](SECURITY.md)

Built with Python, Streamlit and SQLite. The game menu offers preset AI players
for OpenAI, TypeSafe JEV via OpenRouter, and the offline random baseline.

## Development

Use Python 3.11 or newer. From the repository directory:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open [the local game](http://127.0.0.1:8501). For a quick mixed demo, keep one
human and choose **Offline** for the AI. Enter three synthetic statements as the human, mark the lie,
handoff the screen, let the AI vote and inspect the reveal. For a benchmark demo,
select **AI Arena**, choose **Offline** for both players and select **Kör Arena**.
The baseline makes a seeded random choice.

For live play, copy `.env.example` to `.env` only if no local file already exists,
and set the chosen provider key. In the game menu, selecting **OpenAI** automatically
uses `gpt-4.1-mini` in direct mode and selecting **JEV** uses
`~typesafe/jev-latest` through OpenRouter's Decisions API.
Guessers receive the three statements, pseudonymous participant IDs, and optional
limited memory from revealed, curated rounds. A model can reject JSON mode or
reasoning effort. The app reports that failure explicitly.

Use **JEV mot OpenAI · 4 omgångar** to load the ready-to-play Arena duel. Both models select
verified fact packs and vote on the other player's claims, alternating roles.
New AI rounds rotate among Japan, the history of Mariefred, the Roman Empire,
and Roblox. Each topic has source links in the reveal. Controlled comparisons
use a separate set of packs.
The preset uses no previous game memory and caps the match at eight API calls.
The alias follows TypeSafe's latest release; the returned model ID is recorded.
Reveals include short, player-facing justifications for votes and fact-pack
choices. OpenAI returns a sentence with its decision. JEV selects a reason
category for each candidate in the same request, and the game displays the
category associated with its choice.

The post-match report plots AI vote accuracy, latency and USD cost per vote.
The cost summary also includes recorded teller decisions. OpenRouter/TypeSafe
cost is provider-reported when supplied. For `gpt-4.1-mini` the app estimates
standard text cost from uncached prompt, cached prompt and completion tokens using
[published rates](https://developers.openai.com/api/docs/models/gpt-4.1-mini).
Historical records with only a total token count stay unknown. Failed calls
without usage data are outside the match report.

Run the same offline checks as CI:

```powershell
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## MVP limits

- The AI teller selects from a small reviewed fact bank. Exact checks reject
  unrecognized triples and mismatched answers. Human statements are self-attested.
  External source retrieval and open-ended AI statement generation remain future work.
- Controlled Arena compares guessers on common held-out triples with memory off.
  Strategic Arena rotates tellers and can adapt using previously revealed rounds.
  Reported accuracy is descriptive and small runs cannot establish model superiority.
- The API budget caps attempts including retries, request size, output tokens and
  timeout. Provider-reported cost appears when supplied. Enforce currency ceilings
  with provider account controls.
- Live pause stops at a decision boundary. Reopening a saved game resumes after
  the last completed or skipped round. An interrupted unfinished round restarts,
  and spent API attempts are carried forward.
- The local database stores completed games, including pseudonyms and human
  statements. The game menu can clear it or reset individual agent memories by
  category. Saved games do not repopulate cleared memory. CSV and JSON exports are
  intended for local use. Keep credentials, databases, exports and real family
  data out of Git.
