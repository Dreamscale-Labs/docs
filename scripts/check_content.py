#!/usr/bin/env python3
"""Fail CI when launch docs drift outside the supported public surface."""

from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS_CONFIG = ROOT / "docs.json"
FENCE_RE = re.compile(
    r"```(?P<language>[A-Za-z0-9_+-]+)(?:[^\n]*)\n(?P<body>.*?)```",
    re.DOTALL,
)
INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
# A link to a page (`](/models/flux-3-action)`) names a page, not a model.
PAGE_LINK_RE = re.compile(r"\]\(/[^)\s]*\)")
VARIABLE_RE = re.compile(r"\{\{(?P<name>[A-Za-z][A-Za-z0-9]*)\}\}")
FORBIDDEN_TEXT = {
    "Mintlify Starter Kit": "starter branding",
    "hi@mintlify.com": "starter support address",
    "app.mintlify.com": "starter dashboard link",
    "mintlify.com/blog": "starter blog link",
    "https://dropbear.dreamscalelabs.com/docs": "stale documentation domain",
    "docs.dropbear.dreamscalelabs.com": "legacy documentation domain",
}
# Our own packages install from PyPI. A git reference is both a pin that goes
# stale silently and, in any project that declares its own dependencies, an
# outright failure: hatchling rejects direct references, so the reader's very
# first command dies with an error that names hatchling rather than us.
GIT_INSTALL_RE = re.compile(r"git\+\w+://[^\s\"']*dreamscale-labs", re.IGNORECASE)
STAGED_MODEL_MARKERS = ("groot",)
# The launch docs cover the shared models only, plus the deployment base model.
DOCUMENTED_MODELS = {
    "isaac-0.5-yam",
    "isaac-0.5-so101",
    "isaac-0.5-libero",
    "pi0.5-libero",
    "gr00t-n1.7-libero",
    "flexpi-libero",
    "flux-3-action-so101",
    "molmoact2-so101",
    "pi0.5-so101",
    "molmoact2-bimanual-yam",
    "pi0.5-bimanualyam",
    "xiaomi-robotics-1-robocasa365",
    "long-wam-libero",
    "long-wam-robocasa365",
    # Franka / DROID (experimental page): beta models, named as beta there.
    "molmoact2-droid",
    "pi0.5-droid",
    "cosmos3-edge-policy-droid",
    "cosmos3-nano-policy-droid",
    "flux-3-action-droid",
    # Runway's Praxis-1: one checkpoint per robot.
    "praxis-1-droid",
    "praxis-1-yam",
    "praxis-1-so101",
    # Amazon FAR's ABC-VLA on a bimanual YAM.
    "abc-vla-yam",
    # Verne Robotics' Verne V0.5: the two catalog models released to every organization.
    "verne-v0.5-libero",
    "verne-v0.5-robotwin",
    # Bagel Labs' Bagel-Robotics-1 on a bimanual YAM.
    "bagel-robotics-1-yam",
}
# Base models that `dreamscale train --base` and `deployments create --base` take.
BASE_MODELS = {
    "flux-3-action-base", "pi0.5-rtc-yam", "xiaomi-robotics-1", "gr00t-n1.7", "long-wam-yam",
    "praxis-1-base",
    "abc-vla-base", "molmoact2-base", "isaac0.5", "verne-v05-base",
    "bagel-robotics-1-base",
}
# The previous pi0.5 ids stay valid as permanent aliases. Only a line that says
# "previous ids" may name them; anywhere else they fail as undocumented.
PREVIOUS_IDS = {"pi05-libero", "pi05-so101", "pi05-yam"}
MODEL_ID_RE = re.compile(
    r"(?<![\w-])((?:molmoact2|pi0\.5|pi05|flux|perceptron|rho|lingbot|fastwam|rldx|xiaomi|cosmos3|"
    r"dreamzero|flexpi|long-wam|abc-vla)-[a-z0-9-]+|gr00t-[a-z0-9.-]*[a-z0-9]|praxis-[0-9]+-[a-z0-9-]*[a-z0-9]"
    r"|bagel-robotics-[0-9]+-[a-z0-9-]*[a-z0-9]"
    r"|isaac-0\.5-[a-z0-9-]*[a-z0-9]|verne-v0\.5-[a-z0-9-]*[a-z0-9]|verne-v05-[a-z0-9-]*[a-z0-9])"
)
# One way to do each thing: plain Markdown, the safety warning as the only callout,
# at most one table per page (reference pages: one per command or function), and no images.
FORBIDDEN_COMPONENTS = re.compile(
    r"<(Note|Tip|Info|Check|Danger|Callout|Card|CardGroup|Frame|Tabs|Tab|CodeGroup|"
    r"Accordion|AccordionGroup|Steps|Step|img)\b|```mermaid"
)
IMAGE_RE = re.compile(r"!\[[^\]]*\]\((?P<src>[^)\s]+)")
TABLE_DIVIDER_RE = re.compile(r"(?m)^\|(?: *:?-{3,}:? *\|)+ *$")
REFERENCE_DIR = "reference/"
# The six main pages share a word budget, frontmatter excluded.
MAIN_PAGES = ("index", "robots/so101", "robots/yam", "robots/custom", "models", "troubleshooting")
MAIN_WORD_BUDGET = 2450


def _navigation_pages(node: object) -> list[str]:
    if isinstance(node, str):
        return [node]
    if isinstance(node, list):
        return [page for item in node for page in _navigation_pages(item)]
    if isinstance(node, dict):
        return _navigation_pages(node.get("pages", []))
    return []


def _frontmatter(text: str) -> str | None:
    if not text.startswith("---\n"):
        return None
    end = text.find("\n---\n", 4)
    if end < 0:
        return None
    return text[4:end]


def _python_blocks(path: Path, text: str) -> list[tuple[str, str]]:
    blocks: list[tuple[str, str]] = []
    for index, match in enumerate(FENCE_RE.finditer(text), start=1):
        if match.group("language").lower() in {"python", "py"}:
            blocks.append((f"{path.relative_to(ROOT)} block {index}", match.group("body")))
    return blocks


def main() -> int:
    config = json.loads(DOCS_CONFIG.read_text())
    variables = set(config.get("variables", {}))
    pages = _navigation_pages(config.get("navigation", {}))
    errors: list[str] = []

    for slug in pages:
        path = ROOT / f"{slug}.mdx"
        if not path.exists():
            errors.append(f"{path.relative_to(ROOT)}: navigation target is missing")
            continue
        frontmatter = _frontmatter(path.read_text())
        if frontmatter is None:
            errors.append(f"{path.relative_to(ROOT)}: missing frontmatter")
            continue
        for key in ("title", "description", "keywords"):
            if not re.search(rf"(?m)^{key}:\s*\S", frontmatter):
                errors.append(f"{path.relative_to(ROOT)}: missing frontmatter {key}")

    content_paths = sorted(ROOT.rglob("*.mdx"))
    supporting_paths = [ROOT / "README.md", ROOT / "AGENTS.md", DOCS_CONFIG]
    for path in [*content_paths, *supporting_paths]:
        text = path.read_text()
        relative = path.relative_to(ROOT)
        for marker, description in FORBIDDEN_TEXT.items():
            if marker.lower() in text.lower():
                errors.append(f"{relative}: contains {description}: {marker!r}")
        for variable in VARIABLE_RE.findall(text):
            if variable not in variables:
                errors.append(f"{relative}: unknown docs variable {variable!r}")

    for path in content_paths:
        text = path.read_text()
        relative = path.relative_to(ROOT)
        lowered = text.lower()
        if re.search(r"(?<![a-z0-9])/v1(?:/|\b)", lowered):
            errors.append(f"{relative}: documents an internal API path")
        for marker in STAGED_MODEL_MARKERS:
            if marker in lowered:
                errors.append(f"{relative}: mentions staged model {marker!r}")
        for component in FORBIDDEN_COMPONENTS.finditer(text):
            errors.append(f"{relative}: uses {component.group(0)!r}; the only callout is <Warning>")
        for image in IMAGE_RE.finditer(text):
            errors.append(f"{relative}: image {image.group('src')}; the pages use no images")
        is_reference = relative.as_posix().startswith(REFERENCE_DIR)
        if len(TABLE_DIVIDER_RE.findall(text)) > 1 and not is_reference:
            errors.append(f"{relative}: more than one table")
        undocumented = {
            model
            for line in lowered.splitlines()
            for model in MODEL_ID_RE.findall(PAGE_LINK_RE.sub("", line))
            if model not in DOCUMENTED_MODELS | BASE_MODELS
            and not (model in PREVIOUS_IDS and "previous ids" in line)
        }
        for model in sorted(undocumented):
            errors.append(f"{relative}: mentions {model!r}, which is not a launch model")
        prose = INLINE_CODE_RE.sub("", FENCE_RE.sub("", text))
        if re.search(r"(?<!\\)\$", prose):
            errors.append(f"{relative}: unescaped $ in prose renders as math; write \\$")
        if GIT_INSTALL_RE.search(text):
            errors.append(f"{relative}: installs one of our packages from a git URL, not PyPI")

        for label, code in _python_blocks(path, text):
            try:
                ast.parse(code, filename=label)
            except SyntaxError as exc:
                errors.append(f"{label}: invalid Python: {exc.msg} (line {exc.lineno})")

        for match in FENCE_RE.finditer(text):
            language = match.group("language").lower()
            body = match.group("body")
            if language in {"python", "py"} and (
                "dreamscale.connect_so101(" in body
                or re.search(r"\bconnect_so101\s*\(", body)
            ):
                errors.append(
                    f"{relative}: deprecated connect_so101 appears in a Python example"
                )

    # Installs track the latest release rather than a pin. A pinned example goes
    # stale silently: the docs advertised 0.1.0a4 long after the hosted models
    # required a9, which would have handed readers an SDK that disagreed with
    # the live control rate. The version is still surfaced in prose, and that
    # reference has to stay for the release check below to mean anything.
    words = 0
    for slug in MAIN_PAGES:
        text = (ROOT / f"{slug}.mdx").read_text()
        words += len(text.split("\n---\n", 1)[-1].split())
    if words > MAIN_WORD_BUDGET:
        errors.append(f"main pages: {words} words, over the {MAIN_WORD_BUDGET}-word budget")

    quickstart = (ROOT / "index.mdx").read_text()
    if '"dreamscale==' in quickstart or "'dreamscale==" in quickstart:
        errors.append("index.mdx: install examples must track the latest release, not a pin")
    if "{{sdkVersion}}" not in quickstart:
        errors.append("index.mdx: must state the current release via sdkVersion")
    if "team@dreamscalelabs.com" not in DOCS_CONFIG.read_text():
        errors.append("docs.json: support email is missing")
    if '"docsUrl": "https://docs.dreamscalelabs.com"' not in DOCS_CONFIG.read_text():
        errors.append("docs.json: canonical docs URL is missing")

    if errors:
        print("Documentation content guard failed:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1

    print(
        f"Content guard passed: {len(pages)} pages, "
        f"{sum(len(_python_blocks(path, path.read_text())) for path in content_paths)} "
        f"Python blocks, {words} words on the main pages."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
