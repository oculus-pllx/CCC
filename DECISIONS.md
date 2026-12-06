# CCC Architecture Decisions

Durable decisions and the reasoning behind them. Append; don't rewrite history.
Session-local state belongs in `.claude/HANDOFF.md` (untracked), not here.

---

## 2026-07-29 — Agent config drift is fixed at the provisioner, never by hand

**Context.** Four managed accounts (`oculus`, `prime`, `terminus`, `ollama`) had
diverged: a plugin explicitly disabled on one, `model` missing on two,
`autoCompactWindow` missing or stale everywhere. Hand-repairing the four files
would have left the cause in place.

**Decision.** Every agent-config value is owned by
`install/ccc-provision-workstation.sh`. Hand edits to a managed file are a bug
report about the provisioner, not a fix.

**Consequence.** Repairs land via commit → push → `sudo ccc-self-update`, which
applies them to all four accounts at once. Nothing is patched in place.

---

## 2026-07-29 — A write guarded on *missing* cannot repair anything

**Context.** Three unrelated defects turned out to share one shape:

| Site | Guard | Why it never healed |
|---|---|---|
| `enabledPlugins` merge | `ep.setdefault(k, True)` | `setdefault` never overwrites, so a stray `false` survived every run |
| statusline script | `if [[ ! -f … ]]` | file existed, so a stale 200000 context fallback was permanent |
| superpowers clone | `[[ ! -d "$cache/superpowers" ]]` | parent existed, so a bumped version pin never re-cloned |

**Decision.** Distinguish the two categories explicitly, and say which in a
comment at each site:

- **Managed content** — assignment, rewritten every run. Anything whose correct
  value the provisioner defines: the statusline script, the terse output style,
  plugin enablement.
- **Preference** — `setdefault`, written once. Anything a user may legitimately
  change and keep: `outputStyle`, `model`.

When a guard tests existence, it must test the *exact* thing whose absence
implies work is needed — the versioned directory, not its parent.

---

## 2026-07-29 — `autoCompactWindow` is a window size, not a trigger point

**Context.** Set to 150000 fleet-wide, which fired compaction at 11.7% of the
context window. The name reads like a trigger, so a "raise it" request has no
obvious correct number.

**Decision.** Value is **833000**. Semantics were read out of the Claude Code
2.1.220 binary, not guessed: the trigger is `window − 20000 (output reserve) −
13000 (headroom)`. 833000 therefore fires at 800000 = 80% of Opus 5's 1M window.

**Consequence.** The merge is **raise-only** — a machine tuned higher keeps its
value, while stale low ones get repaired. Any future model-family change to the
context size makes this number wrong; it is derived, not arbitrary, so re-derive
rather than scale it.

---

## 2026-07-29 — Python tooling installs through `uv`, never `pip install --user`

**Context.** Aider could not install for any account. Root cause was PEP 668:
Ubuntu 24.04 ships `/usr/lib/python3.12/EXTERNALLY-MANAGED`, so pip refuses to
touch the system interpreter and fails unconditionally.

**Decision.** Python-based tools in the catalog install via `uv tool install`,
which builds an isolated venv per tool and puts the launcher in `~/.local/bin`.
Aider additionally needs `--with pip` because it shells out to pip at runtime.

**Consequence.** `~/.local/bin` is a legitimate path for non-npm tools. The
`TestProviderNPMToolsUseSharedPrefix` sweep is scoped to npm specs so it does not
false-positive on them.

---

## 2026-07-29 — Response shaping goes in an output style, not `CLAUDE.md`

**Context.** Request was for terser, more direct responses, and separately for
whether superpowers could be reimplemented as `.md` directives to save context.

**Measurement.** Superpowers costs ~1.9K tokens/session resident (a ~3KB
SessionStart primer plus 14 skill descriptions); the 114KB of skill bodies load
lazily on invocation. `CLAUDE.md` loads **in full, every session**.

**Decision.** Keep superpowers as a plugin. Put response-shaping instructions in
`~/.claude/output-styles/terse.md` and point `outputStyle` at it.

**Rationale.** An output style *replaces* the response-shaping layer rather than
adding resident tokens, so it is roughly free. Moving even one skill into
`CLAUDE.md` would cost more than the whole plugin does now.

**Trap.** `keep-coding-instructions: true` is mandatory. Without it Claude Code
treats an output style as a replacement for the software-engineering system
prompt, not an addition to it.

---

## 2026-07-30 — One superpowers version on disk, pinned by explicit edit

**Context.** The registry pinned 5.1.0 on all four accounts while newer trees sat
beside it unused, because the registry generator picked `vdirs[0]` —
lexicographically first, not newest. That sort is wrong in general: it ranks
`10.0.0` below `5.1.0`.

**Decision.** Pin an explicit version (`sp_version`, currently 6.2.0) so a bump
is a deliberate edit that lands everywhere at once. The registry selects the
newest directory by numeric component. Superseded trees are pruned.

**Safety.** Pruning is gated on the pinned tree having a readable
`.claude-plugin/plugin.json`, so a failed or half-finished clone prunes nothing
and never leaves an account without a working plugin.

---

## 2026-08-10 — Agent instruction *content* lives in `oculus-configs`, not this repo

**Context.** This repo owns the provisioner; the global `CLAUDE.md`, `rules/*.md`,
and `mcp.json` it distributes live in `oculus-pllx/oculus-configs`, cloned to
`/opt/oculus-configs`. The provisioner runs `git reset --hard origin/$REF` on every
pull, so an edit made in place there is destroyed on the next update.

**Decision.** Instruction content changes are committed to `oculus-configs` and
deployed with `sudo ccc-sync-agent-configs --all-users`. Provisioner *mechanism*
changes are committed here and deployed with `sudo ccc-self-update`.

**Trap (fixed 2026-08-10, `7ec40b2`).** `ccc-sync-agent-configs` used to default
to a **single** account, so a bare run silently left three of four on stale
content — while every doc and MOTD line told users to run the bare form. The
default is now every managed account; `--user` narrows and `--all-users` is an
accepted no-op alias.

---

## 2026-08-10 — A shared UI baseline is accessibility, not a design system

*Superseded the same-week decision to make Material Design 3 the global default
(`64b5ecf`); corrected in `ba1fc40`.*

**Context.** Request was for a shared UI baseline usable from project or global
instructions. It named "Google Layout", which is not a system Google ships. I
mapped that to Material Design 3 and shipped all of M3 as the global default.

**Why that was wrong.** M3 is Google's *house style* — tonal palettes, surface-tint
elevation, FAB/nav-rail component vocabulary — not a neutral summary of best
practices. `@`-included on every account, it nudged every project toward looking
like a Google product without anyone having chosen that, including projects with
their own design language. The applicability gate limited *when* it applied, but
not *what* it imposed once it did.

**Decision.** Split by what is universal versus what is a house style:

| | File | Loaded |
|---|---|---|
| Universal | `rules/ui-baseline.md` — WCAG AA contrast, focus indicators, target size, reduced motion, labels, keyboard reachability, tokens-not-hardcoded, break on container width | `@`-included, always |
| House style | `rules/ui-material3.md` — the full M3 spec | synced, read on request only |

The baseline explicitly declares **no default design system** and says to ask
before adopting one, because that is a product decision visible to every user.

**Test for anything added to global instructions.** Would a competent engineer on
a project that never heard of this call it *wrong*, or merely *different*? Only
the first belongs in a default. Accessibility fails that test as wrong; a type
scale is merely different. Resident cost fell 5,063 B → 2,432 B as a side effect,
which is the usual sign the line was drawn in the right place.

---

## 2026-08-10 — The safe default is the widest one, for a fleet-wide sync tool

**Context.** Three defects in `ccc-sync-agent-configs` shared a root: the tool's
default was narrower than its documented purpose. A bare run synced one account;
the docs, MOTD, and every runbook said to run it bare.

**Decision.** A tool whose job is "keep the fleet consistent" defaults to the
whole fleet. Narrowing is the flag, not the default. Where that widens blast
radius, tighten *enumeration* instead of falling back to a narrow default — this
one now enumerates members of `$CCC_SHARED_GROUP` rather than every UID ≥ 1000.

**Corollary — `set -euo pipefail` turns `getent` into a silent killer.** `getent`
exits non-zero on a missing key. Inside `x="$(getent … | cut …)"` that fails the
pipeline, and `set -e` aborts *before* the next line can report why. Two paths
were dead because of it: the missing-group fallback, and the `Unknown user`
message (`--user nosuchuser` exited 2 with no output). Every such capture takes
its own `|| x=""`. Same hazard with `ls` in a prune pipeline when nothing matches
— hence `|| true`.

**Corollary — never fan out inside a pipeline.** The old loop was
`getent … | while read user; do …; done`, so a failed account vanished into the
pipeline's exit status and a partial sync looked clean. Collect failures in an
array, name them, exit non-zero.

---

## 2026-08-10 — Cleanup must not be gated behind the change it cleans up after

**Context.** `backup_file` skips when content is identical (added 2026-07-29 to
stop backup accumulation), then prunes to the 3 newest. The prune sat *after* the
skip's early return, so it ran only when a snapshot was taken. Files that had
stopped changing kept their entire pre-fix backlog permanently — 368 backups
across four accounts, none reachable by any later run.

**Decision.** Make the *action* conditional and the *cleanup* unconditional. A
retention policy that only runs on write is not a retention policy.

**Consequence.** 368 → 40 (3 each for `CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, plus
`settings.json`). This is the same shape as the 2026-07-29 entry above: a guard
placed so that the broken state is exactly the state that prevents repair.

---

## 2026-08-11 — Never mock the contract you are trying to verify

**Context.** The statusline read `.context.used` / `.context.max` from Claude
Code's payload. Those keys have never existed; the real ones are
`.context_window.used_percentage`, `.total_input_tokens`, and
`.context_window_size`. Every account displayed `ctx:0%` for as long as the
feature has existed.

**Why no test caught it.** There *was* a behavioural test — and it stubbed `jq`
with a fake that answered `.context.used` and `.context.max`. The mock was
written from the same wrong assumption as the code, so the two agreed and the
suite stayed green. A mock of an external contract can only ever confirm what
its author already believed.

**Decision.** For an external payload, test against a **recorded real sample**,
not a hand-written mock. The statusline test now runs actual `jq` over a payload
captured from a live 2.1.227 session (temporarily teeing the statusline's stdin),
and covers the derive path, an unparseable payload, and a host without `jq`.
Mocks stay legitimate for things we own; for a schema someone else defines, the
sample is the only honest source.

**Corollary — `set -euo pipefail` again.** `jq` exits non-zero on unparseable
input, which killed the script before its `echo`, so the statusline vanished
instead of degrading. Same shape as the `getent` entry above. Any capture from an
external parser takes its own `|| x=` fallback, and numeric fields are
range-checked before arithmetic — `[[ $x -le 0 ]]` on a non-numeric string is
itself fatal under `set -e`.

**Consequence.** Fixed across `1ad7ace` (schema) and `c2f99f0` (robustness +
honest test). `1ad7ace` was pushed with the suite red, which is how the two stale
assertions surfaced.

---

## 2026-08-11 — A managed directory is a mirror, not a merge

**Context.** `ui-material3.md` was deleted from `oculus-configs`. It stayed on all
four accounts anyway. `copy_optional_dir` is `cp -a "$src"/. "$dest"/` — purely
additive, so a file retired upstream is never removed. It remained readable and
`@`-includable while being invisible to anyone reviewing the source repo. Every
rule ever shipped was still resident.

**Decision.** A directory the provisioner *owns* is mirrored: `mirror_managed_dir`
deletes top-level destination files with no counterpart in the source. Applied to
`claude/rules` only. `copy_optional_dir` stays for everything else, because
`~/.claude/plugins` holds the cloned plugin cache alongside the synced files and a
mirror would delete it as retired. Which helper a call site uses is the statement
of whether the provisioner owns that directory outright.

**Guards, both against the same failure — emptying every account at once.** A
missing source dir skips, as before. An *empty* source dir also skips: git does not
track empty directories, so that state means a partial checkout or a bad ref, never
a mass retirement. Deletion is `-maxdepth 1 -type f`, so subdirectories are never
touched.

**Consequence.** `f8ffcad`. Verified against a real-shaped tree before shipping,
per the destructive-logic convention below: retired file gone, current file kept,
subdirectory untouched, missing and empty sources both no-ops.

---

## 2026-08-11 — `gh` credentials are provisioned, not logged in by hand

**Context.** Git worked on all four accounts — shared deploy key at
`/etc/ccc/ssh/github_ed25519`, `root:ccc 0640`, write access verified by dry-run
push. But `gh` was authenticated on only `oculus` and `prime`: whoever set those
up had run `gh auth login` interactively. `terminus` and `ollama` got *"To get
started with GitHub CLI, please run: gh auth login"* from every subcommand. The
two authenticated accounts had also drifted apart — `oculus` on `git_protocol:
ssh`, `prime` on `https`, so `gh repo clone` under `prime` wrote an HTTPS remote
and authenticated git with the OAuth token instead of the shared key.

**Decision.** The token is machine-local at `/etc/ccc/gh/token` (`root:ccc 0640`,
deliberately the same posture as the SSH key — one credential, shared by the
group), and `write_gh_auth` renders `~/.config/gh/hosts.yml` at 0600 for every
account on every run. Managed content, not preference: a rotation lands
everywhere at the next update. `git_protocol` is pinned to `ssh` so git always
routes through the deploy key and the OAuth token is used only for API calls.

**Secret handling.** The token never enters this repo. A test greps the entire
tree for `gh[pousr]_[A-Za-z0-9]{16,}`, so a careless paste fails the suite rather
than reaching a public remote — this repo is **public**. The test's own fixture is
split across two string literals so it does not trip its own scan.

**Degradation.** A missing *or empty* token file warns and returns 0. Failing the
run would be wrong (git does not use this token), and writing a blank credential
over a working one would be worse. Same shape as the empty-source guard on
`mirror_managed_dir` above: a degenerate input is never read as an instruction to
destroy state.

**`delete_repo` is withheld on purpose — do not "fix" this.** Scopes are `gist,
read:org, repo, workflow`: enough to create and manage repositories, not to delete
them. `gh repo delete` returns HTTP 403 and suggests `gh auth refresh -s
delete_repo`; **decline it.** One token is readable by every member of group `ccc`
and is rendered onto four accounts, so any scope it carries is held by all of
them at once, including agent sessions. Repository deletion is irreversible,
unreviewable, and needed roughly never — the wrong thing to hold fleet-wide to
save an occasional trip to the web UI. Creation and management are recoverable;
deletion is not, which is exactly where the line belongs.

Delete repositories through the GitHub web UI instead.

---

## App catalog scope: what belongs on a CCC workstation

The catalog mirrors what a CCC box actually has, not a curated subset. It had 15
entries while the provisioner installed roughly twice that; tools like `yq`,
`bat`, `fd`, `tmux`, and `code-server` were installed on every workstation and
invisible in the UI that exists to manage them.

**The rule: a tool belongs in the catalog if it runs where you edit code.**
Tools that run where you *deploy* do not.

That rule is what keeps **Docker out**, and the exclusion is deliberate — do not
"complete" the catalog by adding it. Docker was installed here ad hoc on
2026-04-29 and 15 of 42 projects carry a `Dockerfile` or compose file, which
makes it look load-bearing. It is not: those compose files are deploy-shaped
(`restart: unless-stopped`, named volumes, healthchecks, `expose` over `ports`),
no `docker` command appears in any user's shell history, the daemon has idled
with `NRestarts=0` since 2026-08-04, and container builds run on the remote build
boxes. Shipping it to every workstation would also make the README's headline
"Zero Docker — pure native toolchain" false. `TestDockerIsNotInTheCatalog` and a
`require_file_not_contains` assertion both guard this.

The same rule *admits* `sshpass`, `shellcheck`, `pnpm`, `psql`, and Tesseract:
each runs on the machine where the editing happens.

Postgres was assessed under the same rule and the **server** was excluded while
the client stays. If a local Postgres is ever needed for tests, follow the
`redis-server` precedent in provision step 7 — install it with autostart
disabled — rather than enabling a service on every workstation.

**Tesseract ships with `eng` and `osd` language data.** `tesseract-ocr` alone
carries no traineddata, so the binary installs and then fails on the first real
page. Other languages are a deliberate opt-in: `tesseract-ocr-all` is 500MB+,
against a lean-image goal.

**Catalog entries stay grouped by category and contiguous in `toolSpecs()`.** The
UI groups in slice order rather than sorting, so splitting a category across
non-adjacent entries renders two headings with the same name.
`TestToolSpecsGroupCategoriesContiguously` guards it.

---

## A CCC workstation can be its own test target

`WriteProjectDeploymentConfigs` renders the deployment block into each project's
CLAUDE.md / AGENTS.md / GEMINI.md. It used to emit one shape only — `Test
machine: root@<host>` with an `ssh -i <key> root@<host>` deploy line — which is
wrong whenever the configured test host *is* the workstation doing the
rendering, as it is for CCC itself.

That failure is expensive out of proportion to its size. The instruction dials
the local box, where CCC provisioning disabled root SSH login, so it fails
looking like a credentials problem; the obvious next moves are trying other
keys and usernames, none of which can work. It burned a debugging session on
2026-06-10 and the hand-written correction that followed was living in a
gitignored file that the generator would have overwritten on the next
save-test-host or generate-key.

`isThisMachine` now picks the block: it matches localhost, 127.0.0.1, ::1, the
hostname (bare or FQDN), and every IP bound to a local interface, after
stripping any `user@` prefix and `:port` suffix. Self-hosted projects get a
local `sudo ccc-self-update` block that names the SSH trap explicitly; genuinely
remote targets keep the SSH block unchanged.

**(Superseded 2026-10-01: every `ccc` member now has passwordless sudo; see the entry of that date.)** **The sudo language in that block is exact on purpose.** Claude sessions here
hold precisely one NOPASSWD entry, `/usr/local/bin/ccc-self-update`. The earlier
text claimed blanket passwordless sudo, which is worse than claiming none —
`sudo -n true` fails, so an agent that believes the claim reads the failure as a
broken environment instead of a scoped grant, and an agent that disbelieves it
asks the user for things it could have run itself. The block states the single
grant and points at `sudo -n -l`.

---

## Rust is opt-in, not part of the base build

Provision installed the Rust toolchain twice — once as root, once for the
workstation user — and no project in the workspace has ever used it: zero
`Cargo.toml` files, zero `.rs` files across 42 projects. The README had already
flagged the double install as a cleanup candidate.

Both steps are removed. Rust stays in the App Catalog, so anyone who needs it is
one click away, which is the right shape for a toolchain that is genuinely
useful but genuinely unused here.

**Keep `$HOME/.cargo/bin` on the machine-wide login PATH** even though nothing
installs Rust any more. rustup runs with `--no-modify-path` and never touches
per-user dotfiles, so that profile entry is the only thing that makes a
catalog-installed cargo reachable in a login shell. Its absence was a live bug
before this: provision installed Rust and every login shell then reported it
missing, including `ccc-doctor`.

`ccc-doctor` no longer fails on a missing cargo — an opt-in toolchain is not a
health problem. The rust-analyzer code-server extension stays: it is inert
without a toolchain and immediately useful with one.

This is the same rule that keeps Docker out, applied to something already in the
build rather than something proposed for it. "The provisioner installs it"
is not evidence that anything needs it.

---

## Testing conventions

- `tests/container-code-companion-static.sh` asserts on provisioner source text.
  Helpers use `grep -F` — **fixed strings, not regex**. Escaping a pattern breaks
  the assertion silently.
- Both helpers pass `--` to grep. Without it a pattern starting with a dash is
  parsed as an option, and the resulting usage error makes
  `require_file_not_contains` pass vacuously.
- Go code under `internal/system` has full `go test` infrastructure — use TDD.
  `web/app.js` has none; verify browser behavior with Playwright instead and
  record it as a deliberate exception.
- Destructive logic (anything looping `rm -rf` across home directories) gets a
  dry run against a fake tree, including the failure cases, before it ships.

---

## 2026-09-25: Shared workstation facts live machine-wide, per-user files only point

Credentials, host trust and the registry pointer had been saved per user (`~/.bashrc`, `~/.ssh/known_hosts`,
one tool's instruction file), so what one account knew another did not. Decision: machine-wide locations owned
`root:ccc` (`/etc/ccc/secrets` with an owner-local `env.map`, `/etc/ccc/known_hosts` via an `ssh_config.d`
drop-in, every group member's home in group `ccc`), a generic loader that holds no secret, delivery of the
registry pointer to all three tools through the existing `ccc-self-update` sync, and a `ccc-doctor` drift check.
Account-level secrets are machine-wide; project-specific secrets stay in the project's gitignored `.env` or the
vault; nothing secret is committed. Spec and plan are in `docs/superpowers/` (git-ignored by convention).
The loader is `/etc/profile.d/ccc-secrets-env.sh`, a separate file from the one the provisioner's step 18
already writes for EDITOR, LANG and PATH. Group-readable homes expose every world-readable file to the group, not just directory listings; this was corrected after the final review. On 2026-09-26 the owner decided to share the primary account's home too and accept that exposure: the accounts exist to hold separate provider logins (Claude, Codex, Gemini, Ollama), not as a security boundary. Deployed in `0ad6da4`.

---

## 2026-09-26: Planned next feature: Routes management, as its own project

Owner decision: CCC gets first-class persistent static routes, built as a separate project after the shared-facts work.

**Why it is needed.** An LXC's network file, `/etc/systemd/network/eth0.network`, is generated by Proxmox ("autoconfigured by PVE") and was rewritten at the 2026-09-25 boot, so routes put there, or added with `ip route add`, do not survive. CCC currently has no route mechanism, and the README tells users to change networking from the Proxmox side.

**Interim on the primary workstation (192.168.0.53).** A hand-made `add-ts-route.service` (enabled, `Type=oneshot`, `RemainAfterExit=yes`, after `network-online.target`) runs `/usr/local/sbin/add-ts-route.sh` at boot. It holds two lines, `ip route replace 10.11.0.0/16 via 192.168.0.2 dev eth0` and `ip route replace 100.64.0.0/10 via 192.168.0.2 dev eth0`. `192.168.0.2` is the Tailscale subnet router. `192.168.0.7` is Caddy, which forwards DNS requests to `.2`; it is not a router. The tailnet route is what lets this workstation SSH to the two VPSes (cus-srv 100.110.243.114, ceu-srv 100.95.156.25) and reach 10.11.x.x hosts.

**Model to follow.** Caddy Companion's `src/server/services/subnetRouteService.ts` and its docs (`docs/configuration.md` *Static Subnet Routes*, `docs/troubleshooting.md`): one unit per route, `Type=oneshot`, `RemainAfterExit=yes`, `After=network-online.target`, `ExecStart=/bin/ip route replace <cidr> via <gateway>`, `ExecStop=/bin/ip route del <cidr> via <gateway>`, `WantedBy=multi-user.target`; per-route status and Start/Stop/Restart/Start-on-boot; Tailscale CIDR discovery from `tailscale status --json`; migration of a legacy single-route unit.

**Carried into that project.** Validate the CIDR and that the gateway is on a local subnet; use a `ccc-`prefixed unit name so it never collides with Caddy Companion's units; migrate the hand-made `add-ts-route.service` on first run and retire `add-ts-route.sh`; deploy through the provisioner's updateable section like every other CCC piece; tests per the project conventions (Go TDD under `internal/system`, static-suite pins for provisioner text). The shape (CLI, native UI page, or both) is left to that project's own brainstorm.

---

## 2026-10-01 — Every ccc member gets passwordless sudo

**Context.** AI agents on this machine run without a terminal, so a sudo password prompt can never be answered.
Each privileged step (creating `/etc/ccc/registry`, for one) went back to the owner as a `! sudo …` command.
Only `oculus` had blanket NOPASSWD (from the installer's step 11); the others had only `ccc-self-update`.

**Decision (owner).** `/etc/sudoers.d/zz-ccc-group` grants `%ccc ALL=(ALL:ALL) NOPASSWD: ALL`, written by the
updateable section, so `ccc-self-update` installs it everywhere and a new account added to `ccc` is covered at once.
It is checked with `visudo -c` before it is moved into place (a broken sudoers file locks out sudo), and named `zz-` so
it is read last. `ccc-doctor` reports the file and whether passwordless sudo works for the invoking account.

**Why not a short command list.** Considered and rejected: `cp`, `tee`, `install`, `chown` or `systemctl` as root
can write a new sudoers rule, so any useful list is full root with extra steps. Better to grant it plainly than to
imply a boundary that is not there.

**Trade-off accepted.** Any process running as a `ccc` member, including an agent following injected instructions,
can act as root without a prompt. Keep the group to trusted accounts.


---

## 2026-10-21 — An OOM kill takes out only its victim, not the tmux pane

**Context.** On ccc-dev (an 8 GB LXC shared by every account's agents) one 6 GB job was OOM-killed at 13:58. tmux
runs each pane in its own `tmux-spawn-*.scope` under the user's systemd manager, and systemd's default
`OOMPolicy=stop` then stopped the whole scope: the shell, the Claude session and the job together, so the tmux
session closed. The journal: `tmux-spawn-….scope: A process of this unit has been killed by the OOM killer` →
`Stopping timed out. Killing.` → `Failed with result 'oom-kill'`.

**Decision.** The updateable section writes `/etc/systemd/user.conf.d/zz-ccc-oom.conf` with
`DefaultOOMPolicy=continue`, one drop-in for every account's user manager, and re-executes each running manager
(`daemon-reexec`, which keeps every unit and scope) so it holds at once. It is rewritten when its content differs,
not only when missing. `ccc-doctor` reports the file and the invoking account's live policy.

**Trade-off accepted.** A pane can lose one process to the OOM killer and keep running in a half-broken state;
that is recoverable, a vanished agent session is not. Heavy jobs still belong on their own host or in their own
scope with a `MemoryMax`.

---

## 2026-12-06 — Account usage belongs in CCC

**Scope.** The owner chose design A. CCC provisions the Claude status line, collects Claude and Codex usage for managed profiles, serves the dashboard and pop-out, and sends opt-in Discord alerts. Profiles belong to the workstation and can be used across projects.

**Display and alerts.** Both views show percent used with a number, a band name, and a color. OK is green below 50%, High is yellow from 50% to under 90%, and Critical is red from 90%. Ordering and hiding are browser preferences. Hidden profiles continue to collect and alert at the configured thresholds, which default to 75% for the five-hour window and 80% for the week.

**Freshness.** Merge Claude readings per account and per window. The newest API response wins. If response timestamps cannot establish the order, prefer the later reset, then the higher percentage for the same reset. Repainting an idle session cannot renew the age of an identical reading or erase an omitted window. Claude readings expire at reset. Codex marks five-hour readings stale after one hour and weekly readings stale after 24 hours. Show reading ages and stale states explicitly. Once a reset passes, clear the old percentage until a new reading arrives.
