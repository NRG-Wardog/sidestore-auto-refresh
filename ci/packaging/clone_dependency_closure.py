"""Reject clone packaging that deletes a framework the clone still needs.

LiveContainer creates additional instances (LiveContainer2/3) at runtime by
copying the installed bundle, rewriting identities and deleting SideStore
payloads. A framework may only be deleted when no embedded Mach-O image links,
embeds or dlopens it: the copied executables keep their load commands, so a
missing framework aborts the clone in dyld before any code runs.

Two source-bound modes are provided:

- ``--source`` reads the Xcode project's link/embed phases, the runtime dlopen
  literals, and the removal list inside ``archiveIPAWithBundleName``.
- ``--ipa`` parses the actual Mach-O load commands of a packaged IPA, resolves
  ``@rpath``/``@executable_path``/``@loader_path`` dependencies against the
  bundle, and can emulate the clone removals to prove the resulting closure.

Neither mode builds, signs or launches anything.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import plistlib
import re
import struct
import sys
import zipfile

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


def _statements(text: str):
    """Yield (offset, statement) chunks split on top-level ';' or braces."""
    start = 0
    for index, character in enumerate(text):
        if character in ";{}":
            statement = text[start:index + 1]
            if statement.strip():
                yield start, statement
            start = index + 1
    tail = text[start:]
    if tail.strip():
        yield start, tail


def runtime_framework_uses(sources: dict[str, str]) -> dict[str, dict[str, list[str]]]:
    """Classify ``Frameworks/<name>.framework`` literals by their call.

    Classification is per statement, not per line, so a ``dlopen`` whose path
    argument spans lines is still a hard load. ``dlopen`` is required at runtime;
    an existence probe is how clone isolation is decided and never requires the
    payload. Anything else is retained as ``unclassified`` so callers fail closed.
    """
    uses: dict[str, dict[str, list[str]]] = {}
    for path, text in sources.items():
        for offset, statement in _statements(text):
            lower = statement.lower()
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
            for name in _RUNTIME_LITERAL.findall(statement):
                line = text.count("\n", 0, offset) + 1
                uses.setdefault(name, {}).setdefault(category, []).append(f"{path}:{line}")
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


# ---- Packaged artifact inspection -------------------------------------------

MACHO_MAGIC_64 = 0xFEEDFACF
FAT_MAGIC = 0xCAFEBABE
FAT_MAGIC_64 = 0xCAFEBABF
LC_LOAD_DYLIB = 0xC
LC_ID_DYLIB = 0xD
LC_LOAD_WEAK_DYLIB = 0x80000018
LC_RPATH = 0x8000001C
LC_REEXPORT_DYLIB = 0x8000001F
LC_LOAD_UPWARD_DYLIB = 0x80000023
_DYLIB_COMMANDS = {LC_LOAD_DYLIB, LC_LOAD_WEAK_DYLIB, LC_REEXPORT_DYLIB, LC_LOAD_UPWARD_DYLIB}
_SYSTEM_PREFIXES = ("/usr/lib/", "/System/Library/", "/System/iOSSupport/")
# @rpath dependencies that the OS, not the bundle, must provide.
_SYSTEM_RUNTIME = re.compile(r"(?:libswift[A-Za-z0-9_]*|libobjc|libc\+\+abi)\.dylib")


def _lc_string(data: bytes, command_offset: int, command_size: int, string_offset: int) -> str:
    if string_offset < 8 or string_offset >= command_size:
        raise ValueError("invalid load-command string offset")
    raw = data[command_offset + string_offset:command_offset + command_size]
    name, separator, _ = raw.partition(b"\0")
    if not separator:
        raise ValueError("unterminated load-command string")
    return name.decode("utf-8", "replace")


def _thin_macho_commands(data: bytes) -> tuple[str | None, list[tuple[str, bool]], list[str]]:
    if len(data) < 32:
        raise ValueError("truncated Mach-O header")
    magic, _, _, _, command_count, command_bytes, _, _ = struct.unpack_from("<IIIIIIII", data)
    if magic != MACHO_MAGIC_64:
        raise ValueError("unsupported Mach-O header")
    offset = 32
    end = 32 + command_bytes
    if end > len(data):
        raise ValueError("truncated Mach-O load commands")
    install_name, dependencies, rpaths = None, [], []
    for _ in range(command_count):
        if offset + 8 > end:
            raise ValueError("truncated Mach-O load command")
        command, size = struct.unpack_from("<II", data, offset)
        if size < 8 or offset + size > end:
            raise ValueError("invalid Mach-O load command size")
        if command in _DYLIB_COMMANDS or command == LC_ID_DYLIB:
            name = _lc_string(data, offset, size, struct.unpack_from("<I", data, offset + 8)[0])
            if command == LC_ID_DYLIB:
                install_name = name
            else:
                dependencies.append((name, command != LC_LOAD_WEAK_DYLIB))
        elif command == LC_RPATH:
            rpaths.append(_lc_string(data, offset, size, struct.unpack_from("<I", data, offset + 8)[0]))
        offset += size
    return install_name, dependencies, rpaths


def macho_commands(data: bytes) -> tuple[str | None, list[tuple[str, bool]], list[str]] | None:
    """Return (install name, [(dependency, required)], rpaths) or None if not Mach-O."""
    if len(data) < 8:
        return None
    magic = struct.unpack_from(">I", data)[0]
    if magic in (FAT_MAGIC, FAT_MAGIC_64):
        count = struct.unpack_from(">I", data, 4)[0]
        entry = 32 if magic == FAT_MAGIC_64 else 20
        start = 8
        if count == 0 or 8 + count * entry > len(data):
            raise ValueError("invalid fat Mach-O header")
        results = []
        for index in range(count):
            base = start + index * entry
            if magic == FAT_MAGIC_64:
                offset, size = struct.unpack_from(">QQ", data, base + 8)
            else:
                offset, size = struct.unpack_from(">II", data, base + 8)
            if offset + size > len(data):
                raise ValueError("fat Mach-O slice escapes the file")
            results.append(_thin_macho_commands(data[offset:offset + size]))
        install = next((item[0] for item in results if item[0]), None)
        dependencies = sorted({dep for item in results for dep in item[1]})
        rpaths = sorted({path for item in results for path in item[2]})
        return install, dependencies, rpaths
    if len(data) >= 4 and struct.unpack_from("<I", data)[0] == MACHO_MAGIC_64:
        return _thin_macho_commands(data)
    return None


def _expand(base_file: str, value: str, executable: str) -> str | None:
    for token, anchor in (("@executable_path", executable), ("@loader_path", base_file)):
        if value == token or value.startswith(token + "/"):
            directory = anchor.rsplit("/", 1)[0] if "/" in anchor else ""
            return _normalize(directory + value[len(token):])
    if value.startswith("/") or value.startswith("@rpath/"):
        return value
    return _normalize(base_file.rsplit("/", 1)[0] + "/" + value)


def _normalize(path: str) -> str:
    absolute = path.startswith("/")
    parts: list[str] = []
    for part in path.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            if not parts:
                return "@escaped"
            parts.pop()
        else:
            parts.append(part)
    result = "/".join(parts)
    return "/" + result if absolute else result


def _resolve(dependency: str, binary: str, rpaths: list[str], executable: str,
             members: set[str]) -> str | None:
    """Return the resolved member path, a system marker, or None if unresolved."""
    if dependency.startswith("/"):
        return "@system" if dependency.startswith(_SYSTEM_PREFIXES) else None
    if dependency.startswith("@rpath/"):
        remainder = dependency[len("@rpath/"):]
        for rpath in rpaths:
            base = _expand(binary, rpath, executable)
            if not base or base == "@escaped":
                continue
            candidate = _normalize(base + "/" + remainder)
            if candidate in members:
                return candidate
            if candidate.startswith(_SYSTEM_PREFIXES) and _SYSTEM_RUNTIME.fullmatch(remainder):
                return "@system"
        return None
    expanded = _expand(binary, dependency, executable)
    if expanded and expanded != "@escaped" and expanded in members:
        return expanded
    return None


def ipa_closure(ipa: Path, removals: tuple[str, ...] = (), app: str = "Payload/LiveContainer.app") -> dict:
    """Resolve every Mach-O dependency of an IPA bundle, optionally after removals."""
    with zipfile.ZipFile(ipa) as archive:
        payload = {info.filename: archive.read(info.filename)
                   for info in archive.infolist() if not info.is_dir()}
    if app + "/Info.plist" not in payload:
        raise ValueError("IPA has no main app Info.plist at " + app)
    info = plistlib.loads(payload[app + "/Info.plist"])
    executable_name = info.get("CFBundleExecutable")
    if not isinstance(executable_name, str) or not executable_name:
        raise ValueError("main app has no CFBundleExecutable")
    executable = app + "/" + executable_name

    prefix = app + "/"
    removed_members: set[str] = set()
    for name in payload:
        if not name.startswith(prefix):
            continue
        relative = name[len(prefix):]
        for removal in removals:
            if relative == removal or relative.startswith(removal + "/"):
                removed_members.add(name)
    members = set(payload) - removed_members

    executable_rpaths: list[str] = []
    if executable in members:
        executable_commands = macho_commands(payload[executable])
        if executable_commands is not None:
            executable_rpaths = executable_commands[2]

    binaries, unresolved, weak_unresolved = 0, [], []
    for name in sorted(members):
        commands = macho_commands(payload[name])
        if commands is None:
            continue
        binaries += 1
        _, dependencies, rpaths = commands
        for dependency, required in dependencies:
            resolved = _resolve(dependency, name, rpaths + executable_rpaths, executable, members)
            if resolved is None:
                record = {"binary": name, "dependency": dependency}
                (unresolved if required else weak_unresolved).append(record)
    return {
        "schema_version": 1,
        "ipa": ipa.name,
        "app": app,
        "executable": executable,
        "macho_binaries": binaries,
        "emulated_removals": sorted(removals),
        "unresolved": unresolved,
        "weak_unresolved": weak_unresolved,
    }


def _run_ipa(ipa: Path, removals: tuple[str, ...], app: str) -> int:
    try:
        report = ipa_closure(ipa, removals, app)
    except (ValueError, zipfile.BadZipFile) as error:
        print(json.dumps({"status": "INPUT_INVALID", "error": str(error)}))
        return 1
    report["status"] = "REJECT" if report["unresolved"] else "PASS"
    print(json.dumps(report, indent=2, sort_keys=True))
    return 2 if report["unresolved"] else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--source", type=Path,
                      help="LiveContainer checkout at the reviewed candidate revision")
    mode.add_argument("--ipa", type=Path, help="packaged IPA to inspect")
    parser.add_argument("--app", default="Payload/LiveContainer.app",
                        help="main app path inside the IPA")
    parser.add_argument("--emulate-removal", action="append", default=[],
                        metavar="RELATIVE_PATH",
                        help="remove a bundle-relative path before resolving (repeatable)")
    args = parser.parse_args(argv)
    if args.ipa is not None:
        return _run_ipa(args.ipa, tuple(args.emulate_removal), args.app)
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
