# In Her Name: Case Files — Autopilot Skill

Portable, cross-agent documentary production skill for **Antigravity (Desktop + Cloud/Mobile)**, **OpenAI Codex**, **Claude Code**, and **OpenCode**.

## Included Skill Paths
- `.agents/skills/in-her-name-autopilot/` — Auto-discovered by **Antigravity**, **Codex**, and **OpenCode**
- `.claude/skills/in-her-name-autopilot/` — Auto-discovered by **Claude Code**

## Cloud / Mobile Setup
1. Push this repository to a **private GitHub repo**.
2. Open the repo from your phone in **Antigravity Cloud/Mobile** or **Codex Web**.
3. Install Python dependencies (if not preinstalled in the container):
   ```bash
   pip install -r requirements.txt
   ```
4. Set `PIXABAY_API_KEY` (and `FISH_API_KEY` + `FISH_VOICE_ID` or `GEMINI_API_KEY` for automated phone TTS) in your cloud environment secrets or `.env`.

## Quick Start
Ask the agent:
> Start a new episode using `in-her-name-autopilot` and propose 3 cases for Checkpoint 1.
