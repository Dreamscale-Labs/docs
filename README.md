# Dreamscale documentation

User-facing documentation for [Dreamscale](https://app.dreamscalelabs.com),
hosted by Mintlify at
[docs.dreamscalelabs.com](https://docs.dreamscalelabs.com).

The documentation is organized around user jobs, one page each:

- see a model work in two minutes (Quick start);
- run a model on an SO-101 or a bimanual YAM;
- run a model on any other robot, from your own Python code (Custom robots);
- know what each model family runs on, returns, and takes to fine-tune and
  deploy (Models, one page per family);
- look up any command, option, function or parameter (CLI reference, SDK
  reference);
- fix what just failed (Troubleshooting).

Outside the main path, short pages cover datasets, training, deployments and
simulations, and each experimental robot (Franka, OpenARM) has its own page.

The supported public integration surfaces are the Python SDK and CLI. This
repository does not document internal control-plane, worker, infrastructure, or
admin APIs.

## Local development

Install the Mintlify CLI:

```bash
npm install --global mint@4.2.742
```

Start a local preview from this directory:

```bash
mint dev
```

The preview is available at `http://localhost:3000`.

## Validation

Run the same checks used by CI:

```bash
mint validate
mint broken-links --check-anchors --check-redirects --check-snippets
mint a11y
python3 scripts/check_content.py
python3 scripts/run_snippets.py
```

`run_snippets.py` expects the Dreamscale version configured in `docs.json` to
be installed in the active Python environment. It checks every `dreamscale`
command against the CLI's `--help`, runs every Python block against the SDK with
synthetic observations and a stand-in `connect`, and checks each model family
page's table against the SDK's model contracts. It also checks every signature on the SDK
reference against the SDK, and that the CLI reference has a section for every
public command listing each public option. After a CLI or SDK release, update
the reference pages until it passes.

Before publishing, run the snippets live, one session at a time, first on dev
and then on prod:

```bash
set -a; . ~/.config/dreamscale/dev.env; set +a
python3 scripts/run_snippets.py --live dev --sim --uv
```

Robot commands (`robots`, `run`, `doctor so101|yam`) need hardware, so the
script checks them against `--help` only.

## Publishing

Mintlify deploys the default branch of `Dreamscale-Labs/docs`. Review the
preview deployment before merging. After the docs commit is merged, update the
`mvp/user-docs` submodule pointer in the parent MVP repository as a separate
change.

About 5 and 15 minutes after the **Mintlify Deployment** check succeeds, run
`scripts/verify_live_docs.sh`. It checks that every page serves the `sdkVersion`
in `docs.json` and every redirect returns 308, requesting each URL several times
because CDN edges can keep an old copy after a deploy. If a page stays stale, a
new commit on `main` redeploys the site.
