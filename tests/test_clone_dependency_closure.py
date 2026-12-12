"""Controls for the clone-packaging dependency-closure validator.

Synthetic trees for the validator itself, plus one source-bound
characterization of the reviewed LiveContainer candidate.
"""
import subprocess
import tempfile
from pathlib import Path
import plistlib
import struct
import unittest
import zipfile

from ci.packaging.clone_dependency_closure import (
    _selector_body,
    analyze,
    ipa_closure,
    macho_commands,
    project_frameworks,
    removed_frameworks,
    runtime_framework_uses,
)
from tests.owner_source import owner_pin, owner_root

PROJECT = """
/* Begin PBXBuildFile section */
	AAAA /* Support.framework in Frameworks */ = {isa = PBXBuildFile; fileRef = BBBB /* Support.framework */; };
	CCCC /* Support.framework in Embed Frameworks */ = {isa = PBXBuildFile; fileRef = BBBB /* Support.framework */; settings = {ATTRIBUTES = (CodeSignOnCopy, ); }; };
	DDDD /* Shared.framework in Frameworks */ = {isa = PBXBuildFile; fileRef = EEEE /* Shared.framework */; };
/* End PBXBuildFile section */
"""

PACKAGING = """
+ (NSURL *)archiveIPAWithBundleName:(NSString*)name includingExtraInfoDict:(NSDictionary *)extra error:(NSError **)error {
    if (*error) return nil;
    // A removal outside the selector must not be attributed to clone packaging.
    if ([NSUserDefaults sideStoreExist]) {
        [manager removeItemAtURL:[appBundlePath URLByAppendingPathComponent:@"Frameworks/Support.framework"] error:nil];
        [manager removeItemAtURL:[appBundlePath URLByAppendingPathComponent:@"Frameworks/App.framework"] error:nil];
    }
    NSString *brace = @"{ not a real brace }";
    return nil;
}

+ (void)pruneStalePayloadAt:(NSURL *)bundle {
    [manager removeItemAtURL:[bundle URLByAppendingPathComponent:@"Frameworks/Legacy.framework"] error:nil];
}
"""


def tree(root: Path, *, project: str = PROJECT, packaging: str = PACKAGING,
         source: str = 'void use(void) { dlopen("@executable_path/Frameworks/Support.framework/Support", 2); }\n'
         ) -> Path:
    (root / "LiveContainer.xcodeproj").mkdir(parents=True)
    (root / "LiveContainer.xcodeproj/project.pbxproj").write_text(project, encoding="utf-8")
    (root / "LiveContainerSwiftUI/Utilities").mkdir(parents=True)
    (root / "LiveContainerSwiftUI/Utilities/LCUtils.m").write_text(packaging, encoding="utf-8")
    (root / "LiveContainer").mkdir()
    (root / "LiveContainer/Bootstrap.m").write_text(source, encoding="utf-8")
    return root


class ProjectInventoryTests(unittest.TestCase):
    def test_link_and_embed_phases_are_both_collected(self):
        self.assertEqual(project_frameworks(PROJECT),
                         {"Support.framework", "Shared.framework"})


class SelectorScopeTests(unittest.TestCase):
    def test_only_removals_inside_the_selector_are_clone_packaging(self):
        self.assertEqual(removed_frameworks(PACKAGING), {"Support.framework", "App.framework"})

    def test_braces_inside_strings_do_not_end_the_selector(self):
        body = _selector_body(PACKAGING, "archiveIPAWithBundleName")
        self.assertIn("App.framework", body)
        self.assertNotIn("Legacy.framework", body)

    def test_missing_selector_is_an_error(self):
        with self.assertRaises(ValueError):
            removed_frameworks("+ (void)other { }")

    def test_call_site_before_the_definition_does_not_shift_the_body(self):
        text = """+ (void)caller {
    [self archiveIPAWithBundleName:@"x" includingExtraInfoDict:@{} error:nil];
}
+ (NSURL *)archiveIPAWithBundleName:(NSString *)name includingExtraInfoDict:(NSDictionary *)extra error:(NSError **)error {
    [manager removeItemAtURL:[b URLByAppendingPathComponent:@"Frameworks/Support.framework"] error:nil];
    return nil;
}
"""
        self.assertEqual(removed_frameworks(text), {"Support.framework"})


class RuntimeUseClassificationTests(unittest.TestCase):
    def test_dlopen_probe_path_system_and_removal_are_distinct(self):
        sources = {"a.m": '\n'.join([
            'dlopen("Frameworks/Hard.framework/Hard", 2);',
            '[fm fileExistsAtPath:@"Frameworks/Probe.framework"];',
            'p = [root URLByAppendingPathComponent:@"Frameworks/PathOnly.framework"];',
            'p = @"/System/Library/Frameworks/System.framework";',
            '[fm removeItemAtURL:[b URLByAppendingPathComponent:@"Frameworks/Gone.framework"] error:nil];',
        ])}
        uses = runtime_framework_uses(sources)
        self.assertIn("dlopened", uses["Hard.framework"])
        self.assertIn("probed", uses["Probe.framework"])
        self.assertIn("path", uses["PathOnly.framework"])
        self.assertIn("system", uses["System.framework"])
        self.assertIn("removal", uses["Gone.framework"])


class AnalyzeTests(unittest.TestCase):
    def test_linked_framework_removal_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = analyze(tree(Path(tmp)))
        self.assertEqual(report["removed_but_required"], ["Support.framework"])

    def test_probe_only_removal_is_isolation(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = analyze(tree(Path(tmp), source='[fm fileExistsAtPath:@"Frameworks/App.framework"];\n'))
        self.assertNotIn("App.framework", report["removed_but_required"])
        self.assertIn("App.framework", report["removed_only_for_isolation"])

    def test_unclassified_use_of_a_removed_framework_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = analyze(tree(Path(tmp), source='char *p = getenv("Frameworks/App.framework");\n'))
        self.assertNotIn("App.framework", report["removed_but_required"])
        self.assertEqual(list(report["unclassified"]), ["App.framework"])

    def test_unclassified_use_of_a_kept_framework_does_not_reject(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = analyze(tree(Path(tmp), source='char *p = getenv("Frameworks/Unrelated.framework");\n'))
        self.assertEqual(report["unclassified"], {})

    def test_missing_inputs_are_reported_not_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                analyze(Path(tmp))


# SSA-88 fix commit in NRG-Wardog/LiveContainer. The candidate pin now contains
# it, so this test requires the defect to be gone instead of accepting it
# forever; if a future pin drops the fix, the ratchet fails again.
SSA_88_FIX_COMMIT = "c815cd867ff7b5f9012a9f4641abe171161ffdab"

class PinnedCandidateTests(unittest.TestCase):
    """Characterize clone packaging of the exact reviewed candidate source."""

    def test_pinned_candidate_removes_only_isolation_payloads(self):
        root = owner_root("LiveContainer")
        expected = owner_pin("LiveContainer")
        head = subprocess.check_output(
            ["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
        self.assertEqual(head, expected, "source checkout is not the candidate pin")
        dirty = subprocess.check_output(
            ["git", "-C", str(root), "status", "--porcelain", "--untracked-files=no"],
            text=True).strip()
        self.assertEqual(dirty, "", "candidate source tree has tracked modifications")
        fixed = subprocess.run(
            ["git", "-C", str(root), "merge-base", "--is-ancestor",
             SSA_88_FIX_COMMIT, expected],
            capture_output=True).returncode == 0
        report = analyze(root)
        expected_removed = {"SideStore.framework", "SideStoreApp.framework"}
        if not fixed:
            expected_removed.add("SideStoreSupport.framework")
        self.assertEqual(report["removed_by_clone_packaging"], sorted(expected_removed))
        self.assertEqual(report["removed_but_required"],
                         [] if fixed else ["SideStoreSupport.framework"])
        self.assertEqual(report["unclassified"], {})


MH_MAGIC_64 = 0xFEEDFACF
ARM64_CPU = 0x0100000C
LC_LOAD_DYLIB = 0xC
LC_ID_DYLIB = 0xD
LC_LOAD_WEAK_DYLIB = 0x80000018
LC_RPATH = 0x8000001C


def _command(command, payload):
    size = 8 + len(payload)
    padded = payload + b"\0" * ((8 - size % 8) % 8)
    return struct.pack("<II", command, 8 + len(padded)) + padded


def dylib_command(command, name):
    return _command(command, struct.pack("<IIII", 24, 0, 0x10000, 0x10000) + name.encode() + b"\0")


def rpath_command(path):
    return _command(LC_RPATH, struct.pack("<I", 12) + path.encode() + b"\0")


def macho(*commands):
    body = b"".join(commands)
    return struct.pack("<IIIIIIII", MH_MAGIC_64, ARM64_CPU, 0, 6, len(commands), len(body), 0, 0) + body


def write_ipa(root, entries):
    path = Path(root) / "synthetic.ipa"
    with zipfile.ZipFile(path, "w") as archive:
        for name, data in entries.items():
            archive.writestr(name, data)
    return path


def app_ipa(root, *, executable_commands, support=True):
    entries = {
        "Payload/LiveContainer.app/Info.plist": plistlib.dumps({"CFBundleExecutable": "App"}),
        "Payload/LiveContainer.app/App": macho(*executable_commands),
    }
    if support:
        entries["Payload/LiveContainer.app/Frameworks/Support.framework/Support"] = macho(
            dylib_command(LC_ID_DYLIB, "@rpath/Support.framework/Support"))
    return write_ipa(root, entries)


class MachOCommandTests(unittest.TestCase):
    def test_install_name_dependencies_and_rpaths(self):
        binary = macho(dylib_command(LC_ID_DYLIB, "@rpath/A.framework/A"),
                       dylib_command(LC_LOAD_DYLIB, "@rpath/B.framework/B"),
                       rpath_command("@executable_path/Frameworks"))
        install, dependencies, rpaths = macho_commands(binary)
        self.assertEqual(install, "@rpath/A.framework/A")
        self.assertEqual(dependencies, [("@rpath/B.framework/B", True)])
        self.assertEqual(rpaths, ["@executable_path/Frameworks"])

    def test_weak_dependency_is_not_required(self):
        _, dependencies, _ = macho_commands(macho(dylib_command(LC_LOAD_WEAK_DYLIB, "@rpath/W.dylib")))
        self.assertEqual(dependencies, [("@rpath/W.dylib", False)])

    def test_non_macho_and_truncated_commands_are_distinguished(self):
        self.assertIsNone(macho_commands(b"# not a binary"))
        truncated = macho(dylib_command(LC_LOAD_DYLIB, "@rpath/X.framework/X"))[:-4]
        with self.assertRaises(ValueError):
            macho_commands(truncated)


class IPAArtifactClosureTests(unittest.TestCase):
    def test_bundle_dependency_resolves_through_executable_rpath(self):
        with tempfile.TemporaryDirectory() as tmp:
            ipa = app_ipa(tmp, executable_commands=[
                dylib_command(LC_LOAD_DYLIB, "@rpath/Support.framework/Support"),
                rpath_command("@executable_path/Frameworks")])
            report = ipa_closure(ipa)
        self.assertEqual(report["unresolved"], [])
        self.assertEqual(report["macho_binaries"], 2)

    def test_removing_a_linked_framework_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            ipa = app_ipa(tmp, executable_commands=[
                dylib_command(LC_LOAD_DYLIB, "@rpath/Support.framework/Support"),
                rpath_command("@executable_path/Frameworks")])
            report = ipa_closure(ipa, ("Frameworks/Support.framework",))
        self.assertEqual([row["dependency"] for row in report["unresolved"]],
                         ["@rpath/Support.framework/Support"])

    def test_removing_an_unrelated_framework_is_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            ipa = app_ipa(tmp, executable_commands=[
                dylib_command(LC_LOAD_DYLIB, "@rpath/Support.framework/Support"),
                rpath_command("@executable_path/Frameworks")])
            report = ipa_closure(ipa, ("Frameworks/Other.framework",))
        self.assertEqual(report["unresolved"], [])

    def test_weak_missing_dependency_is_reported_but_not_fatal(self):
        with tempfile.TemporaryDirectory() as tmp:
            ipa = app_ipa(tmp, executable_commands=[
                dylib_command(LC_LOAD_WEAK_DYLIB, "@rpath/Missing.dylib")])
            report = ipa_closure(ipa)
        self.assertEqual(report["unresolved"], [])
        self.assertEqual([row["dependency"] for row in report["weak_unresolved"]], ["@rpath/Missing.dylib"])

    def test_system_runtime_resolves_but_arbitrary_names_do_not(self):
        with tempfile.TemporaryDirectory() as tmp:
            ipa = app_ipa(tmp, executable_commands=[
                dylib_command(LC_LOAD_DYLIB, "@rpath/libswiftCore.dylib"),
                dylib_command(LC_LOAD_DYLIB, "@rpath/NotSystem.framework/NotSystem"),
                rpath_command("/usr/lib/swift")])
            report = ipa_closure(ipa)
        self.assertEqual([row["dependency"] for row in report["unresolved"]],
                         ["@rpath/NotSystem.framework/NotSystem"])

    def test_missing_app_metadata_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            ipa = write_ipa(tmp, {"Payload/LiveContainer.app/App": macho()})
            with self.assertRaises(ValueError):
                ipa_closure(ipa)


if __name__ == "__main__":
    unittest.main()
