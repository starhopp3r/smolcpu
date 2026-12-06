# TapeLoop project settings

Read by TapeLoop's skills. `/setup-tapeloop` wrote this file; edit it by hand, run the skill again, or tell the agent to switch the process.

## Process

- **Process**: full

Full process uses a design interview with a final shared-understanding check, a glossary, ADRs, and the issue tracker. Light process keeps decisions and the build checklist in `docs/spec.md` instead.

## Project

- **Template**: `gf` (digital), PDK `gf180mcuD`. Source: `tt_status` and `.tapeloop/project.json`; if they disagree with this file, they win.
- **Target shuttle**: `ttgf26d`, with a workshop tile recorded in `.tapeloop/project.json`.
- **CI shuttle**: `ttgf26c`, as pinned in `.github/workflows/gds.yaml`. Recording a target shuttle does not migrate the template or change the workflow.
- **Tile budget**: at most `1x1`. Current size in `info.yaml`: `1x1`. Valid sizes: `1x1`, `1x2`, `2x2`, `3x2`, `4x2`, `3x4`, `4x4`. Check actual fit after hardening.

## Issue tracker

**GitHub Issues** in `starhopp3r/smolcpu`, through the `gh` CLI. TapeLoop's guard asks before every `gh` command that writes (`gh-write`); in print and JSON modes these commands are blocked unless the run passes `--tapeloop-allow gh-write`.

- **Create an issue**: `gh issue create --title "…" --body-file <file>`. Write the body to a temporary file first.
- **Read an issue**: `gh issue view <number> --json number,title,body,labels,comments`.
- **List issues**: `gh issue list --state open --limit 1000 --json number,title,labels`.
- **Sub-issue**: put `Part of #<parent>` on the first line of the child's body.
- **Blocking**: put `Blocked by: #<n>, #<n>` on the first line of the body. A ticket is unblocked when all listed issues are closed.
- **Comment**: `gh issue comment <number> --body-file <file>`.
- **Labels**: use `gh issue edit <number>` with `--add-label` or `--remove-label` and the label strings below.
- **Close**: comment with the evidence first, then `gh issue close <number>`.

File issues only in the user's own repository. Before the first issue creation in a session, check the target with `gh repo view --json nameWithOwner`; if it isn't the user's repository, confirm the target before proceeding.

When a skill says “publish to the issue tracker,” create a GitHub issue. When it says “fetch the ticket,” read it with `gh issue view`.

## Triage labels

| Role | Label in this tracker | Meaning |
|---|---|---|
| `bug` | `bug` | Something is broken |
| `enhancement` | `enhancement` | New behaviour |
| `needs-triage` | `needs-triage` | Waiting for the maintainer to evaluate it |
| `needs-info` | `question` | Waiting for the reporter |
| `ready-for-agent` | `ready-for-agent` | Fully specified; an agent can build it from its brief |
| `ready-for-human` | `ready-for-human` | Needs a person for a judgment call or hands-on work |
| `wontfix` | `wontfix` | Will not be done |

When a skill names a role, use the label in the second column.

## Documents

- **Specification**: `docs/spec.md`. The spec stage reads it; `/to-spec` writes it.
- **Datasheet**: `docs/info.md`. Tiny Tapeout's docs check reads it.
- **Glossary**: `GLOSSARY.md`.
- **ADRs**: `docs/adr/`, numbered from `0001-slug.md`.

Read the glossary and relevant ADRs before exploring the design once those files exist. Use the glossary's terms and flag contradictions with an ADR rather than overriding it.
