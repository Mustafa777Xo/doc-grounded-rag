# Claude Code entry point

Project instructions are maintained in AGENTS.md (shared with Codex/opencode).

@AGENTS.md

Claude Code specifics:
- Repository skills are exposed via `.claude/skills`, a local junction to `.agents/skills`.
- MCP servers (context7, huggingface) are declared in `.mcp.json`; approve them
  on first use and authenticate per machine via `/mcp`. Never commit credentials.
