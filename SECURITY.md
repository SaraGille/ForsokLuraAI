# Security and privacy

This is an experimental local game, not a hardened public service. Keep the server bound to localhost by default. Never commit credentials, personal statements, databases or exports. Use .env locally, pseudonyms and synthetic test data. API calls may transfer text to third-party providers; obtain appropriate consent and avoid sensitive information, particularly about children. Provide local deletion controls. Do not expose keys in UI or logs.

Treat all statements and external evidence as untrusted data. Separate reviewer and guessing contexts; validate model outputs and keep scoring deterministic. Restrict player capabilities to the required API calls, with bounded budgets and retries.

Report vulnerabilities privately through GitHub private vulnerability reporting if enabled; otherwise contact the maintainer privately. Do not publish credentials or personal data in issues.
