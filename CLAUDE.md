# CLAUDE.md

Read `AGENTS.md` first. It is the build spec: decisions, pipeline, models, output format, and build order. `README.md` explains how to run the tool.

## Working rules

- Follow the build order in `AGENTS.md`. Pause after each stage and summarise what works before starting the next.
- Start with the verification spike. Record the venue-year field results in `AGENTS.md` before writing the scraper.
- Keep code simple, clean and readable. Minimal dependencies. Each module does one job.
- Never hard-code or commit API keys. Read `ANTHROPIC_API_KEY` from the environment. Keep `.env` in `.gitignore`.
- Do not push to GitHub unless the user asks.
- Models: `claude-sonnet-5-5` for keyword expansion and subtopic proposal. `claude-haiku-5-5` for per-paper classification.
