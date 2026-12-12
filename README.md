# Försök lura AI:n

A Swedish-language tabletop party game and experimental benchmark for AI decision-making, based on two truths and one lie.

**Status:** Hackathon design; implementation pending.

Play with humans and configurable AI opponents, play as one family team, or run automated AI-vs-AI tournaments. Compare direct language-model decisions with explicit adaptive decision strategies.

- [Product and technical specification](SPEC.md)
- [Development instructions](AGENTS.md)
- [Security and privacy](SECURITY.md)

Planned stack: Python, Streamlit, SQLite, OpenAI and OpenRouter. The decision engine is replaceable; no specific JEV implementation is currently integrated.

## Development

Clone this repository and read SPEC.md before implementing. Copy .env.example to .env locally and populate only the provider keys needed. Never commit credentials or real family game data.

The application is not runnable yet. Codex should implement the MVP and document tested installation and launch commands as part of the first implementation.
