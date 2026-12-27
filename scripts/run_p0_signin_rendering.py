#!/usr/bin/env python3
"""Build exact production P0 sign-in controls, then exercise them using real XCTest UI input.

Called by run_issue25_rendering in its existing booted-device loop. This module
never discovers, boots, erases, or creates a simulator. Backend calls are local,
deterministic fixtures; these results do not establish real account operations.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import plistlib
from pathlib import Path
import re
import shutil
import stat
import sys
import struct
import tempfile
import uuid
import zlib
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import rendering_localization as localization

SIGNIN_LOCALIZATION_KEYS = (
    "Apple ID", "Password", "Submit", "Cancel", "Copy Details", "Technical details",
    "Apple ID Sign In", "Enter the Apple ID and password used for signing.",
    "Sign-in failed before completion. Copy Details to help identify the cause.",
)
DECLARATIONS = (
    "struct V3PromptSection", "enum V3MultiSelectPromptAnswerPolicy",
    "enum V3AuthRepairURLPolicy", "enum V3TwoFactorStep",
    "enum V3AuthPromptFailurePolicy", "enum V3AuthFailureDiagnosticsPolicy",
)
# The copied text starts with the store's own sign-in report; these are the types it reads.
SIGNIN_REPORT = "LiveContainerSwiftUI/Models/V3SignInReport.swift"
REPORT_DECLARATIONS = ("enum V3AuthTerminalFailureAction", "enum V3AuthTerminalFailureActionPolicy")
# The advice in that report depends on the provider that was asked last.
PROVIDERS = "LiveContainerSwiftUI/Models/V3DiagnosticProviderSequence.swift"
PROVIDER_DECLARATIONS = ("enum V3DiagnosticProvider", "struct V3DiagnosticProviderPlan", "struct V3DiagnosticProviderResult")
VIEW_MEMBERS = (
    "var body: some View", "private var shouldShowAccountSection: Bool",
    "private var visiblePromptFailure: [String: Any]?",
    "private var promptFailureMessage: String", "private var promptFailureDetails: String",
)
REQUIRED_CASES = {"credentials-default", "credentials-largest", "submitting-default", "submitting-largest"}
REQUIRED_SCREENSHOTS = {name: {"prompt-top", "copy-details", "cancel-reachable"} for name in REQUIRED_CASES}
REQUIRED_CONTROLS = {"username", "password", "copy-details", "cancel"}
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
EVIDENCE_RUN_ID_KEY = "P0_SIGNIN_EVIDENCE_RUN_ID"
MAX_DURABLE_FILES = 64
MAX_DURABLE_FILE_BYTES = 16 * 1024 * 1024
MAX_DURABLE_TOTAL_BYTES = 128 * 1024 * 1024


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def valid_png(data: bytes) -> bool:
    """Check screenshot chunks AND bounded decoded pixel scanlines (including Adam7)."""
    if not data.startswith(PNG_MAGIC):
        return False
    offset = 8
    header = None
    compressed = bytearray()
    palette = False
    while offset + 12 <= len(data):
        length = struct.unpack(">I", data[offset:offset + 4])[0]
        end = offset + 12 + length
        if end > len(data):
            return False
        kind = data[offset + 4:offset + 8]
        payload = data[offset + 8:offset + 8 + length]
        crc = struct.unpack(">I", data[end - 4:end])[0]
        if zlib.crc32(kind + payload) & 0xffffffff != crc:
            return False
        if header is None:
            if kind != b"IHDR" or length != 13:
                return False
            header = struct.unpack(">IIBBBBB", payload)
            width, height, depth, color, compression, filtering, interlace = header
            allowed = {0: {1, 2, 4, 8, 16}, 2: {8, 16}, 3: {1, 2, 4, 8}, 4: {8, 16}, 6: {8, 16}}
            if (not 100 <= width <= 8192 or not 100 <= height <= 8192 or
                    depth not in allowed.get(color, set()) or compression != 0 or filtering != 0 or interlace not in (0, 1)):
                return False
        elif kind == b"IHDR":
            return False
        if kind == b"PLTE":
            palette = 0 < length <= 768 and length % 3 == 0
        if kind == b"IDAT":
            compressed.extend(payload)
        if kind == b"IEND":
            if not header or not compressed or length != 0 or end != len(data):
                return False
            width, height, depth, color, _, _, interlace = header
            if color == 3 and not palette:
                return False
            channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color]
            passes = [(0, 0, 1, 1)] if interlace == 0 else [
                (0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4),
                (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2)]
            rows = []
            for x, y, dx, dy in passes:
                pass_width = max(0, (width - x + dx - 1) // dx)
                pass_height = max(0, (height - y + dy - 1) // dy)
                if pass_width and pass_height:
                    rows.extend([1 + (pass_width * channels * depth + 7) // 8] * pass_height)
            expected = sum(rows)
            if expected > 128 * 1024 * 1024:
                return False
            try:
                decoder = zlib.decompressobj()
                pixels = decoder.decompress(compressed, expected + 1)
                if (len(pixels) != expected or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail):
                    return False
            except zlib.error:
                return False
            position = 0
            for row_bytes in rows:
                if pixels[position] > 4:
                    return False
                position += row_bytes
            return True
        offset = end
    return False


def declaration(source: str, signature: str) -> str:
    """Extract an unmodified top-level declaration; reject ambiguity and drift.

    Production uses an unindented closing brace for top-level types. Anchoring
    to complete lines avoids treating interpolated/string braces as syntax.
    """
    matches = list(re.finditer(r"^" + re.escape(signature) + r"(?:\s|:|\{)", source, re.M))
    if len(matches) != 1:
        raise ValueError(f"Expected one production {signature}, found {len(matches)}")
    start = matches[0].start()
    # Preserve the actor annotation on the store exactly as generated.
    if source[max(0, start - 11):start] == "@MainActor\n":
        start -= 11
    closing = re.search(r"^}\s*$", source[matches[0].end():], re.M)
    if not closing:
        raise ValueError(f"Unclosed production declaration: {signature}")
    end = matches[0].end() + closing.end()
    return source[start:end].rstrip() + "\n"


def member(source: str, signature: str) -> str:
    """Extract one complete four-space member verbatim; fail on absent/drifted anchors."""
    matches = list(re.finditer(r"^    " + re.escape(signature) + r"(?:\s|\{|\()", source, re.M))
    if len(matches) != 1:
        raise ValueError(f"Expected one production member {signature}, found {len(matches)}")
    start = matches[0].start()
    line_end = source.find("\n", start)
    if source[start:line_end].rstrip().endswith("}"):
        return source[start:line_end + 1]
    closing = re.search(r"^    }[ \t]*$", source[matches[0].end():], re.M)
    if not closing:
        raise ValueError(f"Unclosed production member: {signature}")
    end = matches[0].end() + closing.end()
    return source[start:end] + "\n"


def extract_sources(source: Path, templates: Path | None = None) -> tuple[dict[str, str], dict]:
    """Only production code owns control layout and diagnostic rendering.

    The shell contains its behavioral primitives. Only the maintained source
    tree supplies support and localization. The optional second argument is
    retained for existing callers but is never read as a template directory.
    """
    source_text = source.read_text()
    # Maintained hosts own their support implementation. Never silently replace
    # it with a historical generator template when exercising the actual host.
    maintained = source.parent.parts[-2:] == ("LiveContainerSwiftUI", "Views")
    if not maintained:
        raise ValueError("Sign-in rendering requires its actual maintained source tree")
    support = source.parents[2] / "SideStoreSupport/SideStore.swift"
    support_text = support.read_text()
    if support_text is None and any(name in source_text for name in (
            "V3TemporaryADIConsumption", "V3LoginDiagnosticSnapshot")):
        raise ValueError("Maintained diagnostic policy requires its actual SideStore.swift support source")
    hashes = {"generated-shell": digest(source)}
    extracted = {}
    def retain(name, value):
        hashes[name] = hashlib.sha256(value.encode()).hexdigest()
        return value
    imports = "import Foundation\nimport SwiftUI\nimport UIKit\nimport CoreFoundation\n"
    for signature in DECLARATIONS:
        name = signature.split()[-1]
        extracted[name + ".swift"] = imports + retain(name, declaration(source_text, signature))
    view = declaration(source_text, "struct V3SignInView")
    members = "\n".join(retain("V3SignInView." + item, member(view, item)) for item in VIEW_MEMBERS)
    extracted["V3SignInView.swift"] = imports + """// Exact production body/properties, with injected fixture-owned service state.
// accountContent is empty ONLY for unsigned-in credentials with no recovery,
// cancellation-in-progress, progress message, or account diagnostics content.
// No layout claims after Cancel: only callback and button-disabled state are tested.
// This does not cover signed-in, terminal, recovery or cancellation-pending layout.
@MainActor struct V3SignInView: View {
    @ObservedObject var auth: V3AuthStore
    @EnvironmentObject private var status: FixtureStatusStore
    private var accountContent: some View { EmptyView() }
""" + members + "}\n"
    hashes["V3SignInView.full-production"] = hashlib.sha256(view.encode()).hexdigest()
    extracted["V3SignInView.production.txt"] = view
    auth = declaration(source_text, "final class V3AuthStore")
    auth_members = ["static func failureMessage", "static func failureDetails"]
    if "failureMessageWithoutDiagnosticCode" in auth:
        auth_members.append("private static func failureMessageWithoutDiagnosticCode")
    report_types = ""
    if "    func diagnostics(for " in auth:
        auth_members.append("func diagnostics")
        report = source.parents[2] / SIGNIN_REPORT
        if report.is_symlink() or not report.is_file():
            raise ValueError("Sign-in report dependency missing or linked: " + str(report))
        hashes["maintained-source/" + SIGNIN_REPORT] = digest(report)
        report_types = "\n".join(
            [retain(item.split()[-1], declaration(source_text, item)) for item in REPORT_DECLARATIONS]
            + [retain("V3SignInReport", declaration(report.read_text(), "struct V3SignInReport"))])
    if "    private func nextStep(" in auth:
        auth_members.append("private func nextStep")
        providers = source.parents[2] / PROVIDERS
        if providers.is_symlink() or not providers.is_file():
            raise ValueError("Sign-in provider dependency missing or linked: " + str(providers))
        hashes["maintained-source/" + PROVIDERS] = digest(providers)
        report_types += "\n" + "\n".join(
            retain(item.split()[-1], declaration(providers.read_text(), item)) for item in PROVIDER_DECLARATIONS)
    extracted["V3AuthStoreDiagnostics.swift"] = imports + "extension V3AuthStore {\n" + "\n".join(
        retain("V3AuthStore." + item, member(auth, item)) for item in auth_members) + "}\n" + report_types
    for typename, filename, signatures in (
        ("V3WireContract", "v3_wire_contract.swift", ("static func strictBool", "static func strictInt")),
        ("V3ServiceBridge", "v3_service_bridge.swift", ("public static func strictBool", "public static func strictInt")),
    ):
        signature = "enum V3WireContract" if typename == "V3WireContract" else "public final class V3ServiceBridge"
        text = declaration(support_text, signature)
        extracted[typename + ".swift"] = imports + "enum " + typename + " {\n" + "\n".join(
            retain(typename + "." + item, member(text, item)) for item in signatures) + "}\n"
    first = declaration(support_text, "public struct CombinedRefreshTargetPlan")
    last = declaration(support_text, "public enum V3DiagnosticPresentation")
    start = support_text.index(first)
    end = support_text.index(last) + len(last)
    if end <= start:
        raise ValueError("Maintained combined failure support anchors are out of order")
    combined_text = support_text[start:end]
    # Validate the new policy dependency explicitly, even before compilation.
    if "V3TemporaryADIConsumption" in source_text:
        consumption = declaration(support_text, "public struct V3TemporaryADIConsumption")
        if consumption not in combined_text:
            raise ValueError("Maintained ADI consumption lies outside the diagnostic support region")
    trace = declaration(support_text, "public struct V3TemporaryAnisetteTrace")
    if trace not in combined_text:
        raise ValueError("Maintained Anisette trace lies outside the diagnostic support region")
    # CombinedFailure validates the login trace and the shell renders it.
    # Keep the genuine parser/bounds/encoding implementation in the same
    # compiled support unit. A missing, duplicate, or relocated declaration
    # must fail here, never fall back to a historical diagnostic stub.
    if "V3LoginDiagnosticSnapshot" in source_text + combined_text:
        snapshot = declaration(support_text, "public struct V3LoginDiagnosticSnapshot")
        if snapshot not in combined_text:
            raise ValueError("Maintained login snapshot lies outside the diagnostic support region")
        retain("V3LoginDiagnosticSnapshot", snapshot)
    hashes["maintained-source/SideStoreSupport/SideStore.swift"] = digest(support)
    extracted["CombinedFailure.swift"] = "import Foundation\nimport CoreFoundation\n\n" + retain(
        "maintained-combined-failure", combined_text)
    host = source.parents[2]
    try:
        helpers = localization.localization_sources(host, [source])
    except RuntimeError as error:
        raise LocalizationDependencyError(
            "P2 fixture requires exact maintained helpers, Shared.swift and catalog: " + str(error)) from error
    if helpers:
        catalog = host / localization.LOCALIZATION_CATALOG
        shared = host / "LiveContainerSwiftUI/Utilities/Shared.swift"
        if shared.is_symlink() or not shared.is_file():
            raise LocalizationDependencyError(
                "P2 fixture requires exact maintained helpers, Shared.swift and catalog: "
                "Production localization dependency missing or linked: " + str(shared))
        for path in [*helpers, catalog, shared]:
            hashes["maintained-source/" + str(path.relative_to(host))] = digest(path)
            hashes["maintained-localization/" + path.name] = digest(path)
        for path in [*helpers, catalog]:
            extracted[path.name] = path.read_text()
        text = shared.read_text()
        extracted["LocalizedStringFormatting.swift"] = "import Foundation\n\nextension String {\n" + member(text, "var loc: String") + member(text, "func localizeWithFormat") + "}\n"
    return extracted, hashes


class LocalizationDependencyError(ValueError, RuntimeError):
    """Fail closed for both maintained-source and P2 dependency callers."""


def configure_localized_project(project: Path, live: Path, *, p2: bool = False) -> None:
    """Retain the genuine catalog in the evidence project, with one resource edge."""
    _configure_localization_project(project / "project.pbxproj", p2=p2, catalog_in_project=True)
    shutil.copyfile(live / localization.LOCALIZATION_CATALOG, project / "Localizable.xcstrings")


def enable_localization_project(path: Path) -> None:
    """Configure a standalone P2 fixture with the catalog in its Sources group."""
    _configure_localization_project(path, p2=True, catalog_in_project=False)


def _configure_localization_project(path: Path, *, p2: bool, catalog_in_project: bool) -> None:
    """One fail-closed configurator owns all localization objects and build edges."""
    text = path.read_text()
    catalog_reference = ('path = P0SignIn.xcodeproj/Localizable.xcstrings; sourceTree = SOURCE_ROOT;'
                         if catalog_in_project else 'path = Localizable.xcstrings; sourceTree = "<group>";')
    objects = """000000000000000000000100 = {isa = PBXFileReference; lastKnownFileType = sourcecode.swift; path = V3Localization.swift; sourceTree = "<group>";};
000000000000000000000101 = {isa = PBXBuildFile; fileRef = 000000000000000000000100;};
000000000000000000000102 = {isa = PBXFileReference; lastKnownFileType = sourcecode.swift; path = V3LanguageSettings.swift; sourceTree = "<group>";};
000000000000000000000103 = {isa = PBXBuildFile; fileRef = 000000000000000000000102;};
000000000000000000000104 = {isa = PBXFileReference; lastKnownFileType = text.json.xcstrings; """ + catalog_reference + """};
000000000000000000000105 = {isa = PBXBuildFile; fileRef = 000000000000000000000104;};
000000000000000000000106 = {isa = PBXResourcesBuildPhase; buildActionMask = 2147483647; files = (000000000000000000000105,); runOnlyForDeploymentPostprocessing = 0;};
"""
    refs = "000000000000000000000100,000000000000000000000102,000000000000000000000104,"
    builds = "000000000000000000000101,000000000000000000000103,"
    if p2:
        objects += """000000000000000000000107 = {isa = PBXFileReference; lastKnownFileType = sourcecode.swift; path = LocalizedStringFormatting.swift; sourceTree = "<group>";};
000000000000000000000108 = {isa = PBXBuildFile; fileRef = 000000000000000000000107;};
"""
        refs += "000000000000000000000107,"
        builds += "000000000000000000000108,"
    replacements = {
        "objectVersion = 56; objects = {\n": "objectVersion = 56; objects = {\n" + objects,
        "000000000000000000000083 = {isa = PBXGroup; children = (": "000000000000000000000083 = {isa = PBXGroup; children = (" + refs,
        "00000000000000000000008F = {isa = PBXSourcesBuildPhase; buildActionMask = 2147483647; files = (": "00000000000000000000008F = {isa = PBXSourcesBuildPhase; buildActionMask = 2147483647; files = (" + builds,
        "buildPhases = (00000000000000000000008F,);": "buildPhases = (00000000000000000000008F,000000000000000000000106,);",
        "knownRegions = (en,Base);": 'knownRegions = (en,he,"zh-Hans","zh-Hant",Base);',
    }
    if any(identifier in text for identifier in re.findall(r"^([0-9A-F]{24}) =", objects, re.M)):
        raise ValueError("Localized fixture project identifiers already present")
    for before, after in replacements.items():
        if text.count(before) != 1:
            raise ValueError("Localized fixture project anchor drift: " + before)
        text = text.replace(before, after)
    if p2:
        anchor = 'SWIFT_VERSION = 5.0;'
        if text.count(anchor) != 6 or 'SWIFT_ACTIVE_COMPILATION_CONDITIONS' in text:
            raise ValueError("Localized fixture project anchor drift: Swift compilation conditions")
        text = text.replace(anchor, anchor + ' SWIFT_ACTIVE_COMPILATION_CONDITIONS = "$(inherited) P2_LOCALIZATION";')
    path.write_text(text)



def prepare(output: Path, source: Path, command) -> dict:
    build = output / "p0-build"
    build.mkdir()
    sources = build / "Sources"
    sources.mkdir()
    extracted, hashes = extract_sources(source)
    for filename, content in extracted.items():
        path = sources / filename
        path.write_text(content)
        hashes[filename] = digest(path)
    for filename in ("p0_signin_app.swift", "p0_signin_ui_tests.swift"):
        path = sources / filename
        shutil.copyfile(ROOT / "tests/fixtures" / filename, path)
        hashes[filename] = digest(path)
    project = build / "P0SignIn.xcodeproj"
    shutil.copytree(ROOT / "tests/fixtures/p0_signin_project", project)
    localized = "V3Localization.swift" in extracted
    if localized:
        configure_localized_project(project, source.parents[2], p2=True)
    if "copiedDiagnostic" in source.read_text():
        pbx = project / "project.pbxproj"
        text = pbx.read_text()
        if "P2_LOCALIZATION" in text:
            text = text.replace("$(inherited) P2_LOCALIZATION", "$(inherited) P2_LOCALIZATION P1_COPY_FEEDBACK")
        else:
            text = text.replace('SWIFT_VERSION = 5.0;', 'SWIFT_VERSION = 5.0; SWIFT_ACTIVE_COMPILATION_CONDITIONS = "$(inherited) P1_COPY_FEEDBACK";')
        pbx.write_text(text)

    # The diagnostic build tag is the actual builder checkout, not a user value.
    builder_commit = command("git", "-C", str(ROOT), "rev-parse", "HEAD")
    if not re.fullmatch(r"[0-9a-f]{40}", builder_commit):
        raise ValueError("Cannot record a verified builder commit for the fixture")
    info = project / "Info.plist"
    plist = plistlib.loads(info.read_bytes())
    plist["LCBuilderCommit"] = builder_commit
    info.write_bytes(plistlib.dumps(plist))
    for path in sorted(project.rglob("*")):
        if path.is_file():
            hashes["project/" + str(path.relative_to(project))] = digest(path)
    evidence = output / "p0-signin"
    evidence.mkdir()
    shutil.copytree(sources, evidence / "sources")
    shutil.copytree(project, evidence / "project")
    identity = {"schemaVersion": 1, "sourceSHA256": hashes,
                "productionSource": str(source), "sourceInstrumentation": "none in extracted members",
                "scope": "unsigned-in credentials + prior unknown failure; no account/recovery content",
                "omittedProductionMember": "V3SignInView.accountContent (empty for this exact state)",
                "bridge": "deterministic state/cancel fixture; no backend or network execution"}
    (evidence / "source-identity.json").write_text(json.dumps(identity, indent=2, sort_keys=True) + "\n")
    command("xcodebuild", "build-for-testing", "-project", str(project), "-scheme", "P0SignIn",
            "-sdk", "iphonesimulator", "-destination", "generic/platform=iOS Simulator",
            "-derivedDataPath", str(build / "DerivedData"), "-jobs", "2", "CODE_SIGNING_ALLOWED=NO",
            "CODE_SIGNING_REQUIRED=NO", timeout=300)
    if localized:
        from p2_localization_contract import verify_app
        apps = list((build / "DerivedData/Build/Products").glob("Debug-iphonesimulator/P0SignIn.app"))
        if len(apps) != 1: raise RuntimeError("Expected one compiled localized fixture app")
        resource_proof = verify_app(apps[0])
        (evidence / "compiled-localization.json").write_text(json.dumps(resource_proof, indent=2) + "\n")
        if resource_proof["status"] != "passed": raise RuntimeError(str(resource_proof["failures"]))
    candidates = list((build / "DerivedData/Build/Products").glob("*.xctestrun"))
    if len(candidates) != 1:
        raise RuntimeError(f"Expected exactly one P0 sign-in UI test run, found {len(candidates)}")
    if localized:
        for filename in (*[Path(relative).name for relative in localization.LOCALIZATION_SOURCES],
                         "LocalizedStringFormatting.swift", "Localizable.xcstrings"):
            if digest(sources / filename) != hashes[filename]:
                raise RuntimeError("Sign-in localization source changed during build")
        if digest(project / "Localizable.xcstrings") != hashes["project/Localizable.xcstrings"]:
            raise RuntimeError("Sign-in localization catalog changed during build")
        # Resource verification happens before any XCTest UI execution. Retain
        # compiled resource bytes as data under the already-published project scope.
        app = build / "DerivedData/Build/Products/Debug-iphonesimulator/P0SignIn.app"
        resource_hashes = localization.verify_localization(app, source.parents[2], command,
                                                           keys=SIGNIN_LOCALIZATION_KEYS)
        for name, expected in resource_hashes.items():
            if not name.startswith("compiled-localization/"):
                continue
            relative = name.removeprefix("compiled-localization/")
            target = evidence / "project/compiled-localization" / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(app / relative, target)
            if digest(target) != expected:
                raise RuntimeError("Compiled sign-in localization changed during retention")
            hashes["project/compiled-localization/" + relative] = expected
        identity["localization"] = {"catalogSHA256": digest(project / "Localizable.xcstrings"),
            "resourceSHA256": resource_hashes, "languages": list(localization.LOCALIZATION_LANGUAGES),
            "requiredLabels": list(SIGNIN_LOCALIZATION_KEYS), "compiledResourcesVerified": True,
            "localeSwitchingVerified": False}
        (evidence / "source-identity.json").write_text(json.dumps(identity, indent=2, sort_keys=True) + "\n")
    return {"xctestrun": str(candidates[0]), "sourceSHA256": hashes}


def verify_export(directory: Path, summary: dict, localization: bool = False) -> dict:
    """Do not turn source/string checks or a partial xcresult into UI proof."""
    failures = []
    if summary.get("result") != "Passed" or summary.get("failedTests") != 0:
        failures.append("XCTest did not report Passed with zero failures")
    if summary.get("passedTests") != len(REQUIRED_CASES) or summary.get("skippedTests") != 0:
        failures.append("Expected four passed XCTest methods with zero skips")
    cases = []
    artifacts = {}
    for path in sorted(directory.rglob("*")):
        if not path.is_file():
            continue
        data = path.read_bytes()
        if data.startswith(PNG_MAGIC):
            if not valid_png(data):
                failures.append(f"Invalid or truncated screenshot: {path.name}")
            artifacts[str(path.relative_to(directory))] = hashlib.sha256(data).hexdigest()
        try:
            report = json.loads(data)
        except (ValueError, UnicodeDecodeError):
            continue
        if isinstance(report, dict) and report.get("schema") == "p0-signin-case-v1":
            cases.append(report)
            artifacts[str(path.relative_to(directory))] = hashlib.sha256(data).hexdigest()
    if len(cases) != len(REQUIRED_CASES) or {case.get("case") for case in cases} != REQUIRED_CASES:
        failures.append("Missing or duplicated P0 sign-in case reports")
    for case in cases:
        if localization:
            expected_language = {"credentials-default":"en", "credentials-largest":"he", "submitting-default":"zh-Hans", "submitting-largest":"he"}.get(case.get("case"))
            if case.get("language") != expected_language:
                failures.append("Wrong selected locale: " + str(case.get("case")))
            for proof in ("layoutDirectionVerified", "pluralRuntimeVerified"):
                if case.get(proof) is not True:
                    failures.append("Missing runtime localization proof " + proof + ": " + str(case.get("case")))
            if case.get("case") == "submitting-default" and case.get("languageSwitchVerified") is not True:
                failures.append("Missing live language-switch state retention")
            if case.get("case") == "submitting-default":
                persistence = case.get("persistenceObservations")
                expected_persistence = ["en", "he", "zh-Hans", "zh-Hant"]
                if (not isinstance(persistence, list) or len(persistence) != 4
                        or any(not isinstance(row, dict) for row in persistence)
                        or [row.get("language") for row in persistence] != expected_persistence):
                    failures.append("Missing exact four-language process-relaunch persistence evidence")
                else:
                    for observation in persistence:
                        if observation.get("launchArguments") != [] or any(observation.get(proof) is not True for proof in (
                                "selectedThroughSettingsPicker", "terminatedAndRelaunched", "selectionRetained",
                                "renderedLocaleVerified", "layoutDirectionVerified", "pluralRuntimeVerified")):
                            failures.append("Missing unforced Settings language persistence proof: " + str(observation.get("language")))
            verified = case.get("verifiedLanguages")
            required = {"en", "he", "zh-Hans", "zh-Hant"} if case.get("case") == "submitting-default" else {expected_language}
            if (not isinstance(verified, list) or not all(isinstance(value, str) for value in verified)
                    or len(set(verified)) != len(verified) or set(verified) != required):
                failures.append("Missing exact per-language native locale/plural proof: " + str(case.get("case")))
        if case.get("passed") is not True or case.get("failures") != []:
            failures.append(f"Failed P0 sign-in case: {case.get('case')}")
        if type(case.get("xctestFailureCount")) is not int or case.get("xctestFailureCount") != 0 or case.get("teardownCaptured") is not True:
            failures.append(f"Missing clean XCTest teardown proof: {case.get('case')}")
        measurements = case.get("measurements")
        if not isinstance(measurements, list) or not measurements:
            failures.append(f"Missing measured control geometry: {case.get('case')}")
        else:
            for measurement in measurements:
                frame = measurement.get("bounds", [])
                if (not isinstance(frame, list) or len(frame) != 4 or
                        not all(isinstance(value, (int, float)) and math.isfinite(value) for value in frame) or
                        frame[2] <= 0 or frame[3] <= 0 or measurement.get("hittable") is not True or
                        not measurement.get("label")):
                    failures.append(f"Invalid runtime measurement: {case.get('case')}")
        expected_largest = case.get("case", "").endswith("-largest")
        expected_submitting = case.get("case", "").startswith("submitting-")
        for proof in ("clipboardExactMatch", "safeDiagnosticOnly", "cancelInvoked", "noRedundantStatusPanel", "oneCredentialsPanel"):
            if case.get(proof) is not True:
                failures.append(f"Missing runtime proof {proof}: {case.get('case')}")
        if (case.get("largestDynamicType") is not expected_largest or case.get("submitting") is not expected_submitting or
                case.get("submissionInvoked") is not expected_submitting or case.get("priorFailureCleared") is not expected_submitting):
            failures.append(f"Wrong fixture state or Dynamic Type: {case.get('case')}")
        if isinstance(measurements, list):
            if {item.get("control") for item in measurements} != REQUIRED_CONTROLS:
                failures.append(f"Missing required control measurements: {case.get('case')}")
            for item in measurements:
                frame, viewport = item.get("bounds", []), item.get("viewportBounds", [])
                if (len(frame) != 4 or len(viewport) != 4 or
                        not all(isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
                                for value in frame + viewport) or
                        abs(viewport[2] - 320) > 1 or viewport[3] <= 0 or
                        item.get("viewportWidth") != viewport[2] or
                        item.get("largestDynamicType") is not expected_largest or
                        (item.get("control") in {"copy-details", "cancel"} and frame[3] < 43) or
                        frame[0] < viewport[0] - 1 or frame[0] + frame[2] > viewport[0] + viewport[2] + 1 or
                        frame[1] < viewport[1] - 1 or frame[1] + frame[3] > viewport[1] + viewport[3] + 1):
                    failures.append(f"Invalid 320-point visible control bounds: {case.get('case')}")
        required = case.get("screenshots")
        if not isinstance(required, list) or not required:
            failures.append(f"Missing screenshot requirements: {case.get('case')}")
        expected = {f"p0-{case.get('case')}-{suffix}" for suffix in REQUIRED_SCREENSHOTS.get(case.get("case"), set())}
        if not isinstance(required, list) or set(required) != expected:
            failures.append(f"Screenshot matrix is incomplete: {case.get('case')}")
    # Attachment export's manifest maps the XCTest name to its actual file.
    manifests = []
    for path in directory.rglob("manifest.json"):
        try:
            manifests.append(json.loads(path.read_text()))
        except ValueError:
            failures.append("Invalid attachment manifest")
    manifest_text = json.dumps(manifests)
    for case in cases:
        for name in case.get("screenshots", []):
            if name not in manifest_text:
                failures.append(f"Screenshot attachment absent from export manifest: {name}")
    # Verify each named screenshot is associated with actual exported PNG bytes,
    # rather than accepting a manifest name alone.
    def attachment_rows(value):
        if isinstance(value, dict):
            if "exportedFileName" in value:
                yield value
            for child in value.values():
                yield from attachment_rows(child)
        elif isinstance(value, list):
            for child in value:
                yield from attachment_rows(child)
    rows = list(attachment_rows(manifests))
    screenshot_files = {}
    for case in cases:
        for name in case.get("screenshots", []):
            # Xcode appends _<index>_<UUID> to the human-readable name. An
            # unrelated prefix match or a duplicate row is not one screenshot.
            def named_attachment(row):
                suggested = row.get("suggestedHumanReadableName", "")
                return (row.get("attachmentName") == name or isinstance(suggested, str) and
                        (suggested in (name, name + ".png") or suggested.startswith(name + "_")))
            matches = [row for row in rows if named_attachment(row)]
            if len(matches) != 1:
                failures.append(f"Expected exactly one exported attachment for screenshot: {name}")
            def valid_attachment(row):
                if not isinstance(row["exportedFileName"], str):
                    return False
                candidate = (directory / row["exportedFileName"]).resolve()
                if not candidate.is_relative_to(directory.resolve()):
                    return False
                return candidate.is_file() and valid_png(candidate.read_bytes())
            if not matches or not any(valid_attachment(row) for row in matches):
                failures.append(f"No exported PNG bytes for screenshot: {name}")
            if len(matches) == 1 and isinstance(matches[0]["exportedFileName"], str):
                candidate = (directory / matches[0]["exportedFileName"]).resolve()
                if candidate in screenshot_files:
                    failures.append(f"Exported PNG reused for screenshots: {screenshot_files[candidate]}, {name}")
                screenshot_files[candidate] = name
    return {"passed": not failures, "failures": failures, "cases": cases,
            "artifactSHA256": artifacts, "reportCount": len(cases)}


def configure_evidence_run(xctestrun: Path, kind: str) -> dict:
    """Inject a fresh ID into the test runner, preserving Xcode's relative roots.

    The runner writes inside its own Documents container, not a host path. The
    actual built runner bundle supplies the ID used to harvest that container.
    """
    xctestrun = xctestrun.resolve()
    configuration = plistlib.loads(xctestrun.read_bytes())
    if "TestConfigurations" in configuration:
        targets = [target for group in configuration["TestConfigurations"]
                   for target in group.get("TestTargets", [])]
    else:
        targets = [value for value in configuration.values() if isinstance(value, dict)]
    targets = [target for target in targets if "TestHostPath" in target and "TestBundlePath" in target]
    if len(targets) != 1:
        raise ValueError("Expected exactly one P0 sign-in test runner target")
    target = targets[0]
    raw_host = target["TestHostPath"]
    if re.search(r"__[A-Z][A-Z0-9_]*__", raw_host.replace("__TESTROOT__", "")):
        raise ValueError("Unsupported placeholder in P0 sign-in test runner host path")
    host = raw_host.replace("__TESTROOT__", str(xctestrun.parent))
    host_path = Path(host)
    if not host_path.is_absolute():
        host_path = xctestrun.parent / host_path
    host_path = host_path.resolve()
    if not host_path.is_relative_to(xctestrun.parent) or host_path.suffix != ".app":
        raise ValueError("P0 sign-in test runner host is outside its build products")
    info = plistlib.loads((host_path / "Info.plist").read_bytes())
    runner_id = info.get("CFBundleIdentifier")
    if not isinstance(runner_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]+", runner_id):
        raise ValueError("Built P0 sign-in test runner has no usable bundle identifier")
    run_id = uuid.uuid4().hex
    environment = target.setdefault("EnvironmentVariables", {})
    if not isinstance(environment, dict):
        raise ValueError("P0 sign-in test runner environment is not a dictionary")
    environment[EVIDENCE_RUN_ID_KEY] = run_id
    # A sibling retains the meaning of __TESTROOT__ in every unchanged setting.
    configured = xctestrun.with_name(xctestrun.stem + f"-p0-{kind}-{run_id}.xctestrun")
    configured.write_bytes(plistlib.dumps(configuration))
    return {"xctestrun": str(configured), "runnerBundleIdentifier": runner_id, "runID": run_id}


def harvest_durable_files(container: Path, run_id: str, destination: Path) -> dict:
    """Copy only bounded, flat, regular files from this exact test-run directory."""
    if not re.fullmatch(r"[0-9a-f]{32}", run_id):
        raise ValueError("Invalid P0 sign-in evidence run ID")
    if not container.is_absolute() or container.is_symlink() or not container.is_dir():
        raise ValueError("UI test runner data container is unavailable or a symlink")
    source = container
    for part in ("Documents", "p0-signin-evidence", run_id):
        source = source / part
        if source.is_symlink() or not source.is_dir():
            raise ValueError("Current-run UI test evidence directory is unavailable or a symlink")
    files, errors, total = {}, [], 0
    destination.mkdir(parents=True, exist_ok=False)
    with os.scandir(source) as entries:
        for index, entry in enumerate(entries):
            if index >= MAX_DURABLE_FILES:
                errors.append("UI test evidence exceeds the file-count bound")
                break
            if (not re.fullmatch(r"p0-[A-Za-z0-9_.-]+\.(?:png|json|txt)", entry.name)
                    or not entry.is_file(follow_symlinks=False)):
                errors.append("Rejected non-regular or unexpected evidence entry: " + entry.name)
                continue
            # O_NOFOLLOW also prevents a file replaced by a symlink between
            # directory enumeration and opening from escaping the runner folder.
            try:
                descriptor = os.open(entry.path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
                with os.fdopen(descriptor, "rb") as stream:
                    details = os.fstat(stream.fileno())
                    if not stat.S_ISREG(details.st_mode) or details.st_size > MAX_DURABLE_FILE_BYTES:
                        raise ValueError("Non-regular or oversized evidence file")
                    data = stream.read(MAX_DURABLE_FILE_BYTES + 1)
                if len(data) > MAX_DURABLE_FILE_BYTES or total + len(data) > MAX_DURABLE_TOTAL_BYTES:
                    raise ValueError("UI test evidence exceeds the byte bound")
                total += len(data)
                (destination / entry.name).write_bytes(data)
                files[entry.name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                if entry.name.endswith(".png") and not valid_png(data):
                    errors.append("Invalid durable diagnostic PNG: " + entry.name)
            except (OSError, ValueError) as error:
                errors.append(entry.name + ": " + str(error))
    if not files:
        errors.append("No durable files were recovered for the current test run")
    return {"files": files, "errors": errors, "totalBytes": total}


def capture_diagnostics(evidence: Path, kind: str, device: str, run: dict | None, command) -> dict:
    """Preserve pixels and runner files even when xcresult never finalizes.

    This runs before result export and the caller's simulator cleanup. Nothing
    collected here can substitute for acceptance screenshots or XCTest success.
    """
    evidence.mkdir(parents=True, exist_ok=True)
    report = {"schemaVersion": 1, "deviceClass": kind, "diagnosticOnly": True,
              "runID": run.get("runID") if run else None, "errors": []}
    screenshot = evidence / (kind + "-terminal-diagnostic.png")
    try:
        command("xcrun", "simctl", "io", device, "screenshot", str(screenshot), timeout=30)
        data = screenshot.read_bytes()
        if not valid_png(data):
            raise ValueError("Terminal simulator screenshot is not a valid PNG")
        report["terminalScreenshot"] = {"file": screenshot.name, "sha256": hashlib.sha256(data).hexdigest()}
    except Exception as error:
        report["errors"].append("Terminal simulator screenshot: " + str(error))
    try:
        if not run:
            raise ValueError("Verified test runner identity/run ID unavailable; no container guessed")
        container = command("xcrun", "simctl", "get_app_container", device,
                            run["runnerBundleIdentifier"], "data", timeout=15)
        report["runnerBundleIdentifier"] = run["runnerBundleIdentifier"]
        report["durableEvidence"] = harvest_durable_files(
            Path(container.strip()), run["runID"], evidence / (kind + "-durable-diagnostics"))
        report["errors"].extend(report["durableEvidence"]["errors"])
    except Exception as error:
        report["errors"].append("Durable UI test evidence: " + str(error))
    (evidence / (kind + "-capture-diagnostics.json")).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    return report


def execute(prepared: dict, kind: str, device: str, output: Path, command,
            diagnostic_case: str | None = None) -> dict:
    if diagnostic_case not in (None, "credentials-default"):
        raise ValueError("Unsupported diagnostic case")
    evidence = output / "p0-signin"
    evidence.mkdir(parents=True, exist_ok=True)
    result = evidence / (kind + ".xcresult")
    exports = evidence / (kind + "-attachments")
    failure = None
    run = None
    try:
        run = configure_evidence_run(Path(prepared["xctestrun"]), kind)
        # Run 37472893006 completed assertions/reporting in up to 166 seconds.
        # 240/case includes cleanup; 1080 covers four cases plus 120s startup.
        # The prior 120s watchdog interrupted UI work; termination/relaunch then failed.
        command("xcodebuild", "test-without-building", "-xctestrun", run["xctestrun"],
                "-destination", "id=" + device, "-resultBundlePath", str(result),
                "-parallel-testing-enabled", "NO", "-maximum-concurrent-test-simulator-destinations", "1",
                "-test-timeouts-enabled", "YES", "-default-test-execution-time-allowance", "240",
                "-maximum-test-execution-time-allowance", "240",
                *(["-only-testing:P0SignInUITests/P0SignInUITests/testCredentialsDefault"]
                  if diagnostic_case else []), timeout=660 if diagnostic_case else 1080)
    except Exception as error:
        failure = str(error)
    finally:
        capture_diagnostics(evidence, kind, device, run, command)
    if not result.exists():
        raise RuntimeError("P0 sign-in XCTest produced no result bundle: " + (failure or kind))
    command("xcrun", "xcresulttool", "export", "attachments", "--path", str(result),
            "--output-path", str(exports), timeout=120)
    summary = json.loads(command("xcrun", "xcresulttool", "get", "test-results", "summary", "--path", str(result)))
    (evidence / (kind + "-xctest-summary.json")).write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    report = verify_export(exports, summary, "maintained-localization/V3Localization.swift" in prepared["sourceSHA256"])
    report.update({"schemaVersion": 1, "mode": "p0-signin", "deviceClass": kind,
                   "sourceSHA256": prepared["sourceSHA256"], "physicalDeviceExecution": False,
                   "voiceOverSpokenOutputValidated": False,
                   "interaction": "XCTest taps on exact extracted production prompt/sign-in body; fixture state/cancel only",
                   "scope": "unsigned-in/no-recovery credentials, 320-point viewport, default and largest Dynamic Type"})
    if failure:
        report["passed"] = False
        report["failures"].append(failure)
    if diagnostic_case:
        # Keep the full-matrix verifier's rejection: a one-case observation can
        # never become preflight/release acceptance, even when XCTest succeeds.
        report.update({"mode": "p0-signin-input-diagnostic", "diagnosticOnly": True,
                       "releaseEligible": False, "passed": False,
                       "diagnosticCase": diagnostic_case,
                       "xcodebuildInvocationCount": 1, "nativeSummary": summary,
                       "frameworkRestartPolicy": "XCTest defaults; retained summary and logs expose framework restarts",
                       "diagnosticExecutionSucceeded": failure is None and
                           summary.get("result") == "Passed" and summary.get("passedTests") == 1 and
                           summary.get("failedTests") == 0 and summary.get("skippedTests") == 0 and
                           summary.get("totalTestCount") == 1 and
                           all(type(summary.get(key)) is int for key in ("passedTests", "failedTests", "skippedTests", "totalTestCount")) and
                           report["failures"] == ["Expected four passed XCTest methods with zero skips",
                                                  "Missing or duplicated P0 sign-in case reports"] and
                           len(report.get("cases", [])) == 1 and
                           report["cases"][0].get("case") == diagnostic_case and
                           report["cases"][0].get("passed") is True})
    (evidence / (kind + "-verification.json")).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    return report


TRANSPORT_ZIP_LIMIT = 31 * 1024 * 1024
TRANSPORT_FILE_LIMIT = 64 * 1024 * 1024
TRANSPORT_TOTAL_LIMIT = 256 * 1024 * 1024


def transport_read(path: Path) -> bytes:
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as stream:
        details = os.fstat(stream.fileno())
        if not stat.S_ISREG(details.st_mode) or details.st_size > TRANSPORT_FILE_LIMIT:
            raise ValueError("Transport input must be a bounded regular file")
        data = stream.read(TRANSPORT_FILE_LIMIT + 1)
    if len(data) > TRANSPORT_FILE_LIMIT: raise ValueError("Transport input grew beyond its bound")
    return data


def prepare_transport_fragments(evidence_root: Path, output_dir: Path, builder_commit: str, run_id: str, log_root: Path | None = None) -> dict:
    """Transport existing evidence unchanged; never changes verification outcomes."""
    if not re.fullmatch(r"[0-9a-f]{40}", builder_commit) or not re.fullmatch(r"[1-9][0-9]*", run_id):
        raise ValueError("Exact builder commit and positive CI run ID are required")
    if evidence_root.is_symlink() or not evidence_root.is_dir() or output_dir.is_symlink():
        raise ValueError("Evidence/output cannot be symlinks and evidence must exist")
    root, output = evidence_root.resolve(), output_dir.resolve()
    if root == output or root.is_relative_to(output) or output.is_relative_to(root):
        raise ValueError("Fragment output must be outside and disjoint from source evidence")
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError("Fragment output must be fresh")
    identities = []
    identity_bytes = {}
    for name in ("p0-preflight-verification.json", "rendering-verification.json", "input-diagnostic.json"):
        path = root / name
        if path.exists():
            if path.is_symlink() or path.stat().st_size > TRANSPORT_FILE_LIMIT:
                raise ValueError("Invalid evidence identity file")
            identity_bytes[name] = transport_read(path)
            identity = json.loads(identity_bytes[name])
            if identity.get("builderCommit") != builder_commit or str(identity.get("ciRun")) != run_id:
                raise ValueError("Evidence identity differs from requested commit/run")
            identities.append({"path": name, "passed": identity.get("passed")})
    if not identities:
        raise ValueError("No existing run/commit identity manifest; refuse to invent provenance")

    # Snapshot a bounded, regular-file inventory before invoking the existing
    # verifier. It reads only our safe temporary copies, never source symlinks/FIFOs.
    validated = {}
    validation_bytes = 0
    for parent, directories, files in os.walk(root, followlinks=False):
        parent = Path(parent)
        directories[:] = [name for name in directories if name != "p0-build" and not name.endswith(".xcresult")]
        if any((parent / name).is_symlink() for name in directories + files):
            raise ValueError("Symlink in published evidence tree")
        for name in files:
            if len(validated) >= 2048: raise ValueError("Too many evidence files")
            path = parent / name
            if path.suffix.lower() not in {".json", ".jsonl", ".txt", ".swift", ".png"} and "project" not in path.relative_to(root).parts:
                continue  # Same publication scope; videos/event blobs are not published by this workflow.
            data = transport_read(path)
            validation_bytes += len(data)
            if validation_bytes > TRANSPORT_TOTAL_LIMIT: raise ValueError("Evidence exceeds verification byte bound")
            validated[str(path.relative_to(root))] = data
    if any(validated.get(name) != data for name, data in identity_bytes.items()):
        raise ValueError("Evidence identity changed during inventory")
    groups = {"metadata": set(), "phone": set(), "tablet": set()}
    verification = {}
    replayed_verification = {}
    selection_errors = []
    roots = [(root / "p0-signin", "")]
    if (root / "input-diagnostic.json").exists():
        roots = [(root / name / "p0-signin", name + "/")
                 for name in ("cold-launch", "fresh-app-relaunch")]
    for p0_root, prefix in roots:
        for kind in ("phone", "tablet"):
            proof_key = prefix + kind
            directory = p0_root / (kind + "-attachments")
            summary = p0_root / (kind + "-xctest-summary.json")
            try:
                original = json.loads(validated[str((p0_root / (kind + "-verification.json")).relative_to(root))])
                if not isinstance(original, dict): raise ValueError("Invalid original verification report")
                verification[proof_key] = original
            except (OSError, ValueError, KeyError) as error:
                verification[proof_key] = {"passed": False, "failures": ["Original verification unavailable: " + str(error)]}
            try:
                with tempfile.TemporaryDirectory(prefix="p0-fragment-verify-") as temporary:
                    copied = Path(temporary)
                    prefix_path = str(directory.relative_to(root)) + "/"
                    for relative, data in validated.items():
                        if relative.startswith(prefix_path):
                            target = copied / relative[len(prefix_path):]
                            target.parent.mkdir(parents=True, exist_ok=True)
                            target.write_bytes(data)
                    replayed_verification[proof_key] = verify_export(copied, json.loads(validated[str(summary.relative_to(root))]), "maintained-localization/V3Localization.swift" in verification.get(proof_key, {}).get("sourceSHA256", {}))
            except (OSError, ValueError, TypeError, KeyError) as error:
                replayed_verification[proof_key] = {"passed": False, "failures": [str(error)]}
            rows = []
            def collect(value):
                if isinstance(value, dict):
                    if "exportedFileName" in value:
                        rows.append(value)
                    for child in value.values(): collect(child)
                elif isinstance(value, list):
                    for child in value: collect(child)
            manifest = directory / "manifest.json"
            if manifest.exists():
                if manifest.is_symlink() or manifest.stat().st_size > TRANSPORT_FILE_LIMIT:
                    raise ValueError("Invalid attachment manifest")
                collect(json.loads(validated[str(manifest.relative_to(root))]))
            for case in sorted(REQUIRED_CASES):
                for suffix in sorted(REQUIRED_SCREENSHOTS[case]):
                    name = f"p0-{case}-{suffix}"
                    matches = [row for row in rows if row.get("attachmentName") == name or
                               isinstance(row.get("suggestedHumanReadableName"), str) and
                               (row["suggestedHumanReadableName"] in (name, name + ".png") or
                                row["suggestedHumanReadableName"].startswith(name + "_"))]
                    if len(matches) != 1:
                        selection_errors.append(f"{kind}: expected unique attachment for {name}")
                        continue
                    filename = matches[0].get("exportedFileName")
                    if not isinstance(filename, str) or Path(filename).is_absolute() or ".." in Path(filename).parts:
                        raise ValueError("Unsafe attachment path")
                    path = directory / filename
                    if path.is_symlink() or not path.resolve().is_relative_to(directory.resolve()):
                        raise ValueError("Attachment escaped its export directory")
                    if not path.is_file():
                        selection_errors.append(f"{kind}: missing PNG for {name}")
                        continue
                    relative = str(path.relative_to(root))
                    if relative in groups[kind]:
                        raise ValueError("One attachment cannot stand for multiple acceptance screenshots")
                    groups[kind].add(relative)

    # Match the existing published evidence scope, excluding compiled products
    # and xcresult internals. The original full artifact remains unchanged.
    omitted_pngs = []
    for parent, directories, files in os.walk(root, followlinks=False):
        parent = Path(parent)
        directories[:] = [name for name in directories
                          if name != "p0-build" and not name.endswith(".xcresult")]
        for name in directories:
            if (parent / name).is_symlink(): raise ValueError("Symlink in evidence tree")
        for name in files:
            path = parent / name
            if path.is_symlink(): raise ValueError("Symlink in evidence tree")
            relative = str(path.relative_to(root))
            if relative in groups["phone"] or relative in groups["tablet"]: continue
            if path.suffix.lower() == ".png":
                if "p0-signin" not in path.relative_to(root).parts:
                    groups["metadata"].add(relative)  # Existing legacy layout pixels.
                else:
                    omitted_pngs.append(relative)  # Non-acceptance sign-in diagnostics remain in full artifact.
            elif path.suffix.lower() in {".json", ".jsonl", ".txt", ".swift"} or "project" in path.relative_to(root).parts:
                groups["metadata"].add(relative)
    sources = {root.name + "/" + relative: root / relative
               for relative in set().union(*groups.values())}
    groups = {kind: {root.name + "/" + relative for relative in files} for kind, files in groups.items()}
    if log_root is not None:
        if log_root.is_symlink() or not log_root.is_dir(): raise ValueError("Invalid log root")
        logs = log_root.resolve()
        if logs == root or logs.is_relative_to(root) or root.is_relative_to(logs) or output.is_relative_to(logs) or logs.is_relative_to(output):
            raise ValueError("Log root must be disjoint from evidence and output")
        for parent, directories, files in os.walk(logs, followlinks=False):
            parent = Path(parent)
            if any((parent / name).is_symlink() for name in directories + files): raise ValueError("Symlink in log tree")
            for name in files:
                path = parent / name
                if path.suffix.lower() not in {".log", ".json", ".jsonl", ".txt"}: continue
                if len(sources) >= 2048: raise ValueError("Too many transport files")
                relative = "logs/" + str(path.relative_to(logs))
                if relative in sources: raise ValueError("Archive path collision")
                groups["metadata"].add(relative); sources[relative] = path
    total = 0
    snapshots = {}
    for relative in sorted(set().union(*groups.values())):
        path = sources[relative]
        if path.stat().st_size > TRANSPORT_FILE_LIMIT:
            raise ValueError("Evidence file exceeds transport bound: " + relative)
        data = validated[str(path.relative_to(root))] if path.is_relative_to(root) else transport_read(path)
        total += len(data)
        if len(data) > TRANSPORT_FILE_LIMIT or total > TRANSPORT_TOTAL_LIMIT:
            raise ValueError("Evidence exceeds bounded transport inventory")
        if relative in groups["phone"] or relative in groups["tablet"]:
            if not valid_png(data): raise ValueError("Invalid acceptance PNG: " + relative)
        snapshots[relative] = data
    output.mkdir(parents=True, exist_ok=True)
    index = {"schema": "p0-evidence-transport-v1", "transportOnly": True,
             "builderCommit": builder_commit, "ciRun": run_id, "evidenceRoot": root.name, "sourceManifests": identities,
             "originalEvidenceModified": False, "verification": verification,
             "replayedExportVerification": replayed_verification,
             "selectionErrors": selection_errors, "omittedNonAcceptancePNGs": omitted_pngs,
             "zipLimitBytes": TRANSPORT_ZIP_LIMIT, "fragments": {}}
    for kind, files in groups.items():
        inventory = {relative: {"bytes": len(snapshots[relative]),
                               "sha256": hashlib.sha256(snapshots[relative]).hexdigest()}
                     for relative in sorted(files)}
        identity = {"schema": "p0-evidence-fragment-v1", "transportOnly": True, "fragment": kind,
                    "builderCommit": builder_commit, "ciRun": run_id, "files": inventory}
        path = output / ("metadata.zip" if kind == "metadata" else kind + "-images.zip")
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            for relative in sorted(files): archive.writestr(relative, snapshots[relative])
            archive.writestr("transport-fragment-identity.json", json.dumps(identity, sort_keys=True))
        if path.stat().st_size > TRANSPORT_ZIP_LIMIT:
            raise ValueError(f"{kind} ZIP exceeds 31 MiB; do not upload this fragment set")
        index["fragments"][kind] = {"file": path.name, "bytes": path.stat().st_size,
                                    "sha256": digest(path), "files": inventory}
    # Detect evidence changed while packaging; no stale identity is accepted.
    if any(transport_read(sources[relative]) != data for relative, data in snapshots.items()):
        raise ValueError("Source evidence changed during transport preparation")
    index_data = (json.dumps(index, indent=2, sort_keys=True) + "\n").encode("utf-8")
    if any(fragment["bytes"] + len(index_data) > TRANSPORT_ZIP_LIMIT for fragment in index["fragments"].values()):
        raise ValueError("ZIP plus shared index exceeds 31 MiB; do not upload this fragment set")
    (output / "transport-index.json").write_bytes(index_data)
    return index


def transport_main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Prepare bounded transport fragments without modifying evidence")
    parser.add_argument("--fragment-evidence", type=Path, required=True)
    parser.add_argument("--fragment-output", type=Path, required=True)
    parser.add_argument("--builder-commit", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--log-root", type=Path)
    args = parser.parse_args(argv)
    prepare_transport_fragments(args.fragment_evidence, args.fragment_output, args.builder_commit, args.run_id, args.log_root)
    return 0


if __name__ == "__main__":
    raise SystemExit(transport_main())
