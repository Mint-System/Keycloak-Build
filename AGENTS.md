# AGENTS.md

Note: @Clanker refers to the "ai agent" (you) who is working on this task.

## General

This section outlines the universal rules and expectations for any LLM agent working within this repository.

**Safety and Quality First:** The highest priority is to produce secure, well-documented, and high-quality code. Do not introduce vulnerabilities, hardcoded secrets, or unreadable code.

**Propose a Plan:** For any new task, first provide a brief plan of action. This plan should clearly outline the intended changes and the rationale behind them.

**Maintain Context:** Before making any changes, an agent must read and understand the relevant files, including the project's main documentation and existing code structure.

**Be Sparse:** Only introduce new code if needed. Comment only what is worth commenting. When testing focus on the user workflow. When writing documentations keep the explanation to a minimum.

**Never Commit:** Do not run `git commit`, `git push`, or any other version control write operation. Only the author is allowed to commit changes. You may stage files, run diffs, and prepare commit messages, but the actual commit and push must be done by the author.

## Project

This project runs a Keycloak container for local development.

| Path | Description |
|------|-------------|
| `compose.yml` | Keycloak and Postgres services. Keycloak imports the realm files from `realm/`. |
| `.env` | Local container configuration, ignored by git. Template in `.env.template`. |
| `./task` | Task commands: `start`, `stop`, `remove` and the Zensical docs commands. |
| `docs/` | Zensical documentation source, deployed to <https://keycloak.build>. |
| `zensical.toml` | Zensical project configuration. |
| `logo.png`, `docs/icon.png` | Project logo and site icon. |

Environment defaults: Keycloak `quay.io/keycloak/keycloak:26.4.7` on port `8080` (management `9000`), Postgres `16-alpine` on port `5433`, admin `admin`/`admin`.

## Environment

## Conventions

- Container environment variables are declared in `.env.template` and exported by the `./task` script.
- Ports are bound to `127.0.0.1` only.
- Product documentation goes to `docs/`, the README is the project entry point.

## Environment

### Taskfile

This project uses the <https://taskfile.build/> standard.

The `./task` file is a bash script that provides all functions necessary to work with this project.

Always try to run a command with the `./task` file script.

### Nono sandbox

Applies only when `NONO_CAP_FILE` or `NONO_SESSION_ID` is set. [nono](https://nono.sh) enforces the `pi` profile at OS level before pi starts: no `chmod`, `sudo`, retry or approval can widen it. Everything under `$HOME` outside the profile's grants is unreadable, and API keys never enter the sandbox (the proxy injects phantom tokens). Logged to `~/.nono/audit/`.

**On a denial** (`Operation not permitted`, `Permission denied`, `EPERM`, `EACCES`, `landlock`):

```bash
nono why --self --path <blocked-path> --op <read|write|readwrite>
```

Do not retry, do not work around it, and never start nono yourself with grant arguments (`--allow`, `--read`, `--write`, `--allow-net`). Inline grants are invisible to review and die with the process.

**Instead, ask the author.** Report the blocked path, operation and command, then ask: "Do you want me to add `<grant>` to the project `nono.json`?" Wait for a yes, then write the narrowest grant that works, preferring `filesystem.read` over `filesystem.allow`. The author restarts the session so the profile applies.

Never edit `~/.config/nono/profiles` or `~/.config/nono/packages` from inside. `~/.config/nono/profile-drafts/<name>.json` is the fallback when the author does not want a project profile.

**Profile schema:** nono hosts no schema URL, and the CLI emits it offline. Read the authoritative reference with `nono profile guide` (field-by-field, LLM oriented) and the machine schema with `nono profile schema`. A copy is at `~/.config/nono/profiles/schema/nono-profile.schema.json`, readable inside the sandbox. Validate a profile before proposing it with `nono profile validate <path>`.

**Network and DNS:** there is no UDP. nono's seccomp filter denies Internet socket creation, so raw UDP and `getaddrinfo` fail in-sandbox and no profile field reopens them; `RES_OPTIONS=use-vc` does not help either, because TCP `:53` is denied too. The proxy resolves DNS itself and `HTTP(S)_PROXY` is already set, so a client handed the proxy works. Verify a grant by running the command, not by inspecting `profile show --format manifest`.

Start a session with `./task run-nono-pi`; it uses `./nono.json` when the current directory has one. Grants belong in that profile, never on the command line.

### Prompt WIP

Tasks are tracked in `prompt.md` with a frontmatter state of `draft`, `wip`, `review`, `completed` or `cancelled`.

When the author tells you to stop (e.g. "wip", "stop" or "continue later"), preserve your work in progress:

- Set the frontmatter state to `wip`.
- If you have access to session info add token count and session id.
- Store the prompt with `./task commit-prompt`.

When you resume work on a `wip` prompt, read the `## WIP` section and continue from there.

### Encrypted secrets

All required env vars are stored in `secrets.env`. `show-dotenv` and `load-dotenv` are shell functions in `$HOME/taskfile.build/bin`, so source them first:

```bash
source "$HOME/taskfile.build/bin/load-dotenv"
load-dotenv secrets
```

Set `SOPS_AGE_KEY_FILE=/home/$USER/.config/sops/age/keys.txt` to decrypt.

### Session Info (Pi harness)

Inside the **Pi** harness, session details are exposed as environment variables:

- `PI_MODEL` – model ID, e.g. `deepseek-v4-1-flash-1017`
- `PI_PROVIDER` – provider, e.g. `mistral`
- `PI_REASONING_LEVEL` – e.g. `off`
- `PI_SESSION_ID` – e.g. `01a1a57c-a4b1-777f-ac7b-6b912be9400a`
- `PI_SESSION_FILE` – path to the session log, e.g. `$HOME/.pi/agent/sessions/*/2026-11-04T07-36-11-698Z_01a1a57c-a4b1-777f-ac7b-6b912be9400a.jsonl`
- `AI_AGENT` – e.g. `Pi`
- `PI_CODING_AGENT` – e.g. `true`
- `NONO_CAP_FILE` – set by nono for every sandboxed process, e.g. `$XDG_RUNTIME_DIR/nono/capability.json`. Also set is `NONO_SESSION_ID`, plus `NONO_PROXY_TOKEN` and `NONO_NO_PROXY` while the API proxy is active.

The sandbox is detected by the presence of these environment variables, not by a separate `PI_*` marker: nono sets `NONO_CAP_FILE` and `NONO_SESSION_ID`, gondolin runs pi as an extension in the same process and sets none. Use the result for the `sandbox` frontmatter field:

- `sandbox: nono` when `NONO_CAP_FILE` or `NONO_SESSION_ID` is set
- `sandbox: gondolin` only if the harness reports it (no env marker)
- `sandbox: none` otherwise

The session log at `$PI_SESSION_FILE` is a JSONL file. Each assistant message carries token usage in `message.usage` (`input` and `output`). When completing a prompt file, extract the model and cumulative token counts from these sources:

```bash
jq -s '[.[] | select(.type == "message" and .message.usage) | .message.usage]
  | {input: (map(.input) | add // 0), output: (map(.output) | add // 0)}' "$PI_SESSION_FILE"
```

This prints the totals, e.g. `{"input": 19876, "output": 1064}`.

If `jq` is unavailable (e.g. inside a Gondolin micro-VM), use `node`:

```bash
node -e 'const l=require("fs").readFileSync(process.env.PI_SESSION_FILE,"utf8").split("\n").filter(Boolean);let i=0,o=0;for(const x of l){const m=JSON.parse(x);if(m.type==="message"&&m.message?.usage){i+=m.message.usage.input||0;o+=m.message.usage.output||0}}console.log(JSON.stringify({input:i,output:o}))'
```

### Temporary files

When creating temporary files and scripts, use the `./tmp` directory.

## Conventions

- Container environment variables are declared in `.env.template` and exported by the `./task` script.
- Ports are bound to `127.0.0.1` only.
- Product documentation goes to `docs/`, the README is the project entry point.


