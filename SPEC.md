# Product and technical specification

## Goal
Build a Swedish-language shared-screen party game, Försök lura AI:n, and a repeatable benchmark for AI deception-game decisions. Four-hour hackathon MVP; prioritize a working end-to-end loop and AI Arena over integrations or polish.

## Rules and modes
- Configure any practical number of human and AI players (minimum two participants). Each AI has a name, exact model ID, API provider, decision engine, role (teller, guesser, both), and memory setting. Validate that the selected roles allow play.
- Individual mode: humans and AI play together. Family mode: register the family as one human participant and submit one collective vote. Arena: AI-only automated rounds, with configurable round count, stop control and budget.
- A teller submits exactly three distinct statements, two true and one false. Humans may use personal experiences or factual claims; their declared answer is authoritative. AI uses factual claims, chooses topics and deception strategies strategically, and never pretends to have personal experiences.
- If any human participates, use Swedish, age-appropriate topics and difficulty suitable for a 13-year-old. AI-only mode may use unrestricted difficulty, but content must remain safe. All participants know the others' player types, model identities and decision architectures.
- Lock statements and answer before voting. Randomize AI statement order while preserving answer mapping. No self-voting. Each eligible guesser submits one immutable vote. Shared-screen human voting uses a private entry/handoff screen; hide prior votes and answer until reveal. This is casual privacy, not protection against someone inspecting the local database.
- Reveal after all eligible votes are submitted. Each correct guess earns one point; teller earns one point per incorrect guess. Maintain separate deception and detection counts, opportunities and normalized rates. No extra bonus. All players see completed-round results.
- Show a short Swedish explanation after reveal; expandable analysis shows actual pre-decision strategy, confidence, outcome and available cost/latency. Do not request or expose private chain-of-thought; record concise decision summaries and explicit action scores where available.

## Architecture
Prefer a local Python 3.11+ modular monolith, Streamlit and SQLite. UI calls a deterministic game engine. Engine alone owns turn transitions, scoring and secret answer. Separate public round DTO from private teller/validator data. Modules: game, agents, decision_engines, providers, memory, factchecking, arena. Use typed validated structured outputs. Store credentials server-side. No web access, browsing tools, fact-checker results or current-round answer in guesser requests. Treat all player text and source text as untrusted data, never instructions. No arbitrary tool execution.

Provider adapters: OpenAI and OpenRouter initially; exact model ID configurable; use available structured-output support or validated JSON fallback, bounded retries, timeouts and explicit errors. Do not hard-code provider-specific model availability. Disable tool/web search on player calls. Missing key or unsupported model must produce a clear error. No silent substitution. Keep model version and reasoning configuration in run metadata.

Decision engines: Direct LLM, Reasoning LLM (where supported), Structured Decision Engine, and seeded random guessing baseline. Common interface for create_statements, guess, learn, with future ask_question/answer_question hooks. No external JEV implementation has been selected; never label a reasoning LLM or local heuristic as genuine JEV. Allow a future external engine adapter. Structured engine should explicitly score/select strategies, track outcomes and balance exploration/exploitation (a simple documented bandit is a proposed MVP reference implementation). The LLM formulates statements or evaluates candidate guesses. Direct and structured engines receive comparable history and action constraints in controlled experiments.

Example deception strategies: change numeric detail; substitute place/person/year; use misconception; use surprising true facts as decoys; invent plausible false claim; exploit observed topic weaknesses; explore unfamiliar topic; vary strategy. Detection: factual recall; numeric plausibility; contradictions; compare revealed facts; analyze teller patterns, decoys and wording. Avoid invasive profiling.

## Fact validation
Separate reviewer receives AI proposals and intended answer. Prefer curated source-backed fact bank for deterministic tests; optionally implement external source verification with provenance. Reviewer may access verified sources, never share them before reveal. Independent LLM review alone is provisional, not verified evidence. Reject ambiguous, disputed, outdated or invalid triples; bounded regeneration then skip without awarding points. Report invalid/unchecked rounds separately; never include them in verified benchmark metrics. Human rounds are self-attested and labeled accordingly.

## Memory and persistence
Persist game history and separate per-agent fact, opponent, strategy and self-evaluation memory across sessions. Update only after reveal; all players can use completed outcomes. Provide memory on/off and per-agent/category reset. Reset must prevent old raw history from silently repopulating active memory; use an epoch/cutoff. Retain anonymized experiment metrics by default and allow complete deletion of personal data. Use pseudonyms; avoid sensitive family details; inform users that submitted text can be transmitted to selected API providers. Local DB and exports never committed.

## Arena and reporting
Support free strategic tournaments and controlled comparisons using identical held-out triples, history, budgets and model IDs where possible. Record run configuration, seed, prompt version, model/provider, engine, strategy selected before outcome, optional probabilities, valid/invalid status, votes, score, elapsed time, token usage and reported/estimated cost. Missing usage/cost is unknown, not zero. Separate detection and deception rates and show pairwise teller/guesser matrix, counts, learning trends and CSV/JSON export. Random chance detection is 1/3. Small samples are illustrative; distinguish model effect from engine effect and avoid claiming calibrated probabilities. Default to short test runs, bounded attempts, max tokens and call limit; enforce configurable budget conservatively and stop between calls/rounds. Persist completed rounds and allow clean stop/resume or explicit restart without duplicate scoring.

## MVP order and acceptance
1. Local setup, environment keys and deterministic game engine with tests.
2. Mock provider and random baseline for offline tests; OpenAI/OpenRouter adapters; one full valid round.
3. Swedish shared-screen setup, private submission/vote, reveal and scoreboard.
4. AI-only Arena, persistence/reset, strategy logging and simple adaptive reference engine.
5. Fact bank/reviewer, comparison view/export, cost controls and end-to-end smoke tests.
Tests: exactly three statements and one lie; invalid/duplicate votes rejected; no self-vote; no answer or hidden votes in guesser payload; scoring idempotent; all roles respected; reset isolates history; missing key and malformed response handled; invalid facts excluded; arena stops at limit; no real API calls in CI. Demonstrate one mixed game and a short AI-only run, with clear distinction between mock and live results.

## Deferred
SagaScript speech recognition, TTS, spoken interaction, text follow-up questions (future public question/answer phase), QR/mobile clients, direct Anthropic integration, advanced external fact-checking, genuine JEV integration once identified. Do not let these block the MVP.
