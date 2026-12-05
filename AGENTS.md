# Dreamscale documentation guide

User-facing docs for the Python SDK and CLI, the only public integration
surfaces, built with Mintlify: MDX pages, with navigation, variables, and
redirects in `docs.json`. Merging to `main` publishes to docs.dreamscalelabs.com.

## The docs are the spec

- Document only behavior verified against the published `dreamscale` package
  (`sdkVersion` in `docs.json`) and the current production model catalog.
- Document only released shared models and bases available to users for
  fine-tuning or deployment. Add new ids to `DOCUMENTED_MODELS` (shared) or
  `BASE_MODELS` (base) in `scripts/check_content.py` in the same change, and name
  beta models as beta on their page.
- Model ids are irregular (`pi0.5-bimanualyam`, `molmoact2-bimanual-yam`,
  `pi0.5-libero`): copy them exactly, never normalise them.
- Write for a first-time user: no legacy names, migrations, or version
  qualifiers such as "from SDK 0.1.0a…".
- Say **action chunk** for what `predict()` returns, and keep model coordinates
  distinct from robot-controller coordinates.

## Structure

- The sidebar groups pages by what the reader wants to do, never by interface:
  Get started, Robots (one CLI page per robot, then Custom robots for any other
  robot, from Python), Models (an overview, then one page per model family: the
  main families first, the rest under Other (experimental)), Fine-tune and
  evaluate, References, Help.
- A model family's page (`models/<family>.mdx`) is the one place for that
  family. Start with its Shared models table, or say it has no shared model;
  then cover what is particular to fine-tuning and deploying it. Training and
  Deployments hold only what every base shares.
- A new shared model is one row on its family's page and one line on its robot
  page. A new family is one page and one row on Models. A new robot is one page
  under Robots.
- A robot's joint order, units and observation helper live on its robot page
  (From Python); a simulator's live on Simulations.
- One page per task. Where the CLI and Python both work, show the CLI command
  first, then the Python line.
- The CLI and SDK references list every public command, option, function, and
  parameter, and nothing else: hidden CLI commands and options, and SDK names the
  guides don't use (the raw session API, unreleased robots' helpers), stay out.
- Each step is a command plus how you know it worked. Where recovery may need
  help, give the support path to `team@dreamscalelabs.com`.

## Safety

- The quick start runs in simulation and never moves a robot.
- Robot pages go setup, diagnostics, a visible `<Warning>` about local limits and
  a physical e-stop, then a run that previews and waits for the operator's
  confirmation before motion.
- Never imply that cloud inference replaces a local safety controller.

## Never document

- raw control-plane REST or WebSocket endpoints;
- internal worker, admin, billing-reconciliation, or infrastructure workflows;
- secrets, test credentials, internal tokens, or private operational URLs;
- models marked coming soon or beta-only as generally available;
- prices, except the one pricing line on the Quick start page.

## Validation

CI (`.github/workflows/validate.yml`) runs the five commands in `README.md`
§ Validation; run them locally with `dreamscale==<sdkVersion>` installed.
`scripts/check_content.py` enforces frontmatter, the one-callout, one-table, and
no-image rules, the model id allowlists, and the main-page word budget.
`scripts/run_snippets.py` checks every `dreamscale` command against `--help` and
runs Python blocks against the SDK, except blocks that start paid work. A
Python block titled with an SDK name is checked as a signature, not run.
