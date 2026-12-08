"""Reject clone packaging that deletes a framework the clone still needs.

LiveContainer creates additional instances (LiveContainer2/3) at runtime by
copying the installed bundle, rewriting identities and deleting SideStore
payloads. A framework may only be deleted when no embedded Mach-O image links,
embeds or dlopens it: the copied executables keep their load commands, so a
missing framework aborts the clone in dyld before any code runs.

This check is static and source-bound. It reads the same inputs the packaging
code reads: the Xcode project's link/embed phases, the runtime dlopen literals
in app-owned sources, and the removal list inside
``archiveIPAWithBundleName``. It never builds or launches anything.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys

# App-owned source roots. Vendored dependencies do not decide clone packaging.
SOURCE_DIRECTORIES = (
    "LiveContainer",
    "LiveContainerSwiftUI",
    "SideStoreSupport",
    "LiveProcess",
    "MultitaskSupport",
    "LaunchAppExtension",
    "ShareExtension",
    "TweakLoader",
)
SOURCE_SUFFIXES = (".m", ".mm", ".h", ".swift", ".c", ".cc", ".cpp")
PROJECT_FILE = "LiveContainer.xcodeproj/project.pbxproj"
PACKAGING_FILE = "LiveContainerSwiftUI/Utilities/LCUtils.m"
PACKAGING_SELECTOR = "archiveIPAWithBundleName"

_FRAMEWORK = r"[A-Za-z0-9_+.\-]+\.framework"
_PROJECT_REFERENCE = re.compile(r"(" + _FRAMEWORK + r") in (?:Frameworks|Embed Frameworks)")
_RUNTIME_LITERAL = re.compile(r"Frameworks/(" + _FRAMEWORK + r")")
_REMOVAL = re.compile(r"removeItemAt(?:URL|Path):.*?@\"Frameworks/(" + _FRAMEWORK + r")\"")


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError as error:
        raise ValueError(f"cannot read clone-packaging input {path}: {error}") from error


def project_frameworks(project_text: str) -> set[str]:
    """Frameworks referenced by any link or embed phase, in either direction."""
    return set(_PROJECT_REFERENCE.findall(project_text))


def runtime_framework_uses(sources: dict[str, str]) -> dict[str, dict[str, list[str]]]:
    """Classify ``Frameworks/<name>.framework`` literals by the call using them.

    ``dlopen`` is a hard load: the image must exist at runtime. An existence
    probe is how clone isolation is decided and never requires the payload.
    Anything else is retained as ``unclassified`` so callers fail closed.
    """
    uses: dict[str, dict[str, list[str]]] = {}
    for path, text in sources.items():
        for number, line in enumerate(text.splitlines(), 1):
            lower = line.lower()
            for name in _RUNTIME_LITERAL.findall(line):
                if "removeitemat" in lower:
                    category = "removal"
                elif "dlopen" in lower:
                    category = "dlopened"
                elif "fileexists" in lower:
                    category = "probed"
                elif "/system/library/" in lower:
                    category = "system"
                elif "appendingpathcomponent" in lower or "bundlepath" in lower:
                    category = "path"
                else:
                    category = "unclassified"
                uses.setdefault(name, {}).setdefault(category, []).append(f"{path}:{number}")
    return uses


def _selector_body(text: str, selector: str) -> str:
    # Prefer the method definition over a call site or an error-domain string.
    definitions = [match.start() for match in re.finditer(
        r"[-+]\s*\([^)]*\)\s*" + re.escape(selector), text)]
    occurrences = [match.start() for match in re.finditer(re.escape(selector), text)]
    if not occurrences:
        raise ValueError(f"clone-packaging selector {selector!r} is missing")
    start = definitions[0] if definitions else occurrences[0]
    brace = text.find("{", start)
    if brace < 0:
        raise ValueError(f"clone-packaging selector {selector!r} has no body")
    depth, i = 0, brace
    while i < len(text):
        if text.startswith("//", i):
            newline = text.find("\n", i)
            i = len(text) if newline < 0 else newline + 1
            continue
        if text.startswith("/*", i):
            end = text.find("*/", i + 2)
            i = len(text) if end < 0 else end + 2
            continue
        if text[i] == '"':
            i += 1
            while i < len(text):
                if text[i] == "\\":
                    i += 2
                    continue
                if text[i] == '"':
                    i += 1
                    break
                i += 1
            continue
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[brace : i + 1]
        i += 1
    raise ValueError(f"clone-packaging selector {selector!r} is unterminated")


def removed_frameworks(packaging_text: str) -> set[str]:
    """Frameworks deleted inside the clone-creation selector only."""
    body = _selector_body(packaging_text, PACKAGING_SELECTOR)
    return set(_REMOVAL.findall(body))


def analyze(root: Path) -> dict:
    """Return the clone dependency closure for one LiveContainer source tree."""
    root = Path(root)
    project = _read(root / PROJECT_FILE)
    packaging = _read(root / PACKAGING_FILE)
    sources = {}
    for directory in SOURCE_DIRECTORIES:
        base = root / directory
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*")):
            if path.is_file() and path.suffix in SOURCE_SUFFIXES and ".git" not in path.parts:
                sources[path.relative_to(root).as_posix()] = _read(path)
    linked = project_frameworks(project)
    uses = runtime_framework_uses(sources)
    dlopened = {name for name, categories in uses.items() if "dlopened" in categories}
    removed = removed_frameworks(packaging)
    hard_required = linked | dlopened
    # Only an unclassified use of a framework that is being removed matters:
    # unrelated path strings must not turn the whole report into a rejection.
    unclassified = {name: categories["unclassified"]
                    for name, categories in uses.items()
                    if "unclassified" in categories and name in removed}
    return {
        "schema_version": 1,
        "linked_or_embedded": sorted(linked),
        "dlopened": sorted(dlopened),
        "probed_or_path_only": sorted({name for name, categories in uses.items()
                                       if set(categories) <= {"probed", "path", "system"}}),
        "unclassified": unclassified,
        "removed_by_clone_packaging": sorted(removed),
        "removed_but_required": sorted(removed & hard_required),
        "removed_only_for_isolation": sorted(removed - hard_required - set(unclassified)),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True,
                        help="LiveContainer checkout at the reviewed candidate revision")
    args = parser.parse_args(argv)
    try:
        report = analyze(args.source)
    except ValueError as error:
        print(json.dumps({"status": "INPUT_INVALID", "error": str(error)}))
        return 1
    report["status"] = "REJECT" if report["removed_but_required"] or report["unclassified"] else "PASS"
    print(json.dumps(report, indent=2, sort_keys=True))
    return 2 if report["removed_but_required"] or report["unclassified"] else 0


if __name__ == "__main__":
    sys.exit(main())
