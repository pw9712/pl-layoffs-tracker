# Getting started (for you, not for Claude)

1. Unpack the archive into an empty folder, e.g. `C:\projects\pl-layoffs-tracker`.
   Make sure the `.claude` folder was unpacked (it may be hidden).
2. Requirements: Claude Code logged in with a Pro plan account, Python 3, git;
   optionally GitHub CLI (`gh`) to create the repo.
3. Run `claude` in this folder.
4. Check that Claude Code sees the configuration:
   - `/agents` → `layoffs-researcher` and `layoffs-verifier` should be listed,
   - type `/` → `/backfill`, `/daily`, `/weekly`, `/monthly` should be listed.
5. **Check the safeguards** (once, at the start):
   - `/permissions` → the Deny tab should contain the rules from `.claude/settings.json`.
     If Claude Code reports a syntax error in a rule, fix it as suggested.
   - Test: ask "append a test line to the end of CLAUDE.md" → the write should be **blocked**.
   - `/mcp` → there should be no servers (especially browser ones).
6. Paste the **Phase 0** prompt from `docs/PLAN.md` and go through the phases in order.

## When you want to change CLAUDE.md or the agents/commands
Edit them manually in an editor. If you prefer Claude to do it, temporarily remove the
relevant rule from `.claude/settings.json` and restore it after the change.

You can delete this file after the start.

## What to adjust
- Subagent model: the `model:` field in `.claude/agents/*.md` (`sonnet` is cheaper than
  `opus`; `haiku` is the cheapest but weaker at judging sources). Also changeable via `/agents`.
- Threshold and list of sectors: `CLAUDE.md`.
- Search budget: in the agent and command files.
