# AI platforms

Checked December 2026 where a source is listed; the rest is general knowledge.
These products change often, so confirm before relying on one.

## Four ways in
| Route | Can do | Use for |
|---|---|---|
| Chat connector | Usually reads and searches; writing varies | Questions, reading help |
| Coding agent | Reads all files, runs `validate`, opens pull requests | **All record changes** |
| API | Whatever your script sends | Bulk transcription drafts |
| MCP | Tools a server exposes, within its token's permissions | Linking chat apps to GitHub |

Only coding agents run the validator themselves. Changes from any other route still go
through a pull request.

## By platform
| Platform | Reads the rules through | Role |
|---|---|---|
| Claude Code | `CLAUDE.md`, which imports `AGENTS.md` | Records and pull requests |
| OpenAI Codex | `AGENTS.md` | Records and pull requests |
| GitHub Copilot | `.github/copilot-instructions.md` | Pull requests, review |
| Gemini CLI | `.gemini/settings.json`, set to load `AGENTS.md` | Records and pull requests |
| ChatGPT | Must be told to read `AGENTS.md` | Read only: OpenAI documents its GitHub app as read-only |
| Claude chat, Gemini app | Must be told to read `AGENTS.md` | Reading and analysis |
| Meta Muse | Must be told; Muse Code reportedly reads `AGENTS.md` | Unconfirmed. Third-party guides disagree on MCP and no official GitHub connector was found |
| Anything new | `AGENTS.md` | Start read-only |

Opening line for chat tools:

> Read AGENTS.md and RESEARCH-STANDARDS.md first and follow them. Cite record IDs for
> every statement. If the repository does not contain the answer, say so.

## Permissions
Grant access to this repository only, read-only unless the tool must write. Never grant
administration rights. A second model is useful for checking a transcription, but two
models agreeing is not evidence.

## Sources
- ChatGPT: https://help.openai.com/en/articles/11145903
- Gemini CLI: https://geminicli.com/docs/cli/gemini-md/
- Muse Code: https://www.withone.ai/blog/muse-code-skills-not-mcp/md
- Muse and MCP: https://skillsplayground.com/integrations/muse/ and https://anythingmcp.com/guides/connect-github-to-muse
- GitHub rulesets: https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets
