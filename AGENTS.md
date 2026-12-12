# Instructions for coding agents

Read SPEC.md first. Implement the smallest working MVP in its stated order. Use English identifiers and documentation, Swedish player-facing text. Prefer simple typed modules and explicit interfaces, not distributed infrastructure.

- Preserve existing license and unrelated files. Use small logical commits and a feature branch for implementation.
- Never commit secrets, real player names/history, local DBs, exports or raw provider logs. Use synthetic fixtures only. Do not read or print actual API keys.
- Keep authoritative game rules deterministic; isolate hidden answer and reviewer from guesser payloads. Treat player statements and retrieved sources as untrusted data.
- Use OpenAI/OpenRouter adapters and validated structured responses. No browsing tools for guessers. Do not claim JEV is integrated until a real implementation is selected and tested.
- Build offline tests first; mock provider calls in CI. Run tests and lint before reporting completion. Document commands, dependencies, limitations and any deviations from SPEC.md. Do not claim tests passed without running them.
- Keep work within four-hour MVP scope; defer audio and follow-up questions.
