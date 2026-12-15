"""Run maintained provisioning plus a child-identity mutant against DB/portal doubles."""

from __future__ import annotations

import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SOURCE_PATH = "SideStore/Core/Operations/PipelineOperations/FetchProvisioningProfilesOperation.swift"
HARNESS_PATH = ROOT / "tests/fixtures/v3_provisioning_extension_identity_harness.swift"


import sys
sys.path.insert(0, str(ROOT / "tests"))
from owner_source import owner_source
from support.product_sources import declaration_end


def swift_declaration(source: str, signature: str) -> str:
    if source.count(signature) != 1:
        raise AssertionError(f"Expected one production declaration: {signature}")
    start = source.index(signature)
    return source[start:declaration_end(source, start)]


DATABASE_MANAGER_PATH = "AltStore/Core/Model/DatabaseManager/DatabaseManager.swift"
HOST_EXTENSION_LOOP = "for appExtension in localAppBundle.appExtensions"
HOST_EXTENSION_LOOP_END = "installedApp.appExtensions = installedExtensions"
CANONICAL_HOST_EXTENSION_ID = ("V3ExtensionIdentifier.rebase(resignedBundleID, from: localAppBundle.bundleIdentifier, "
                               "to: StoreApp.altstoreAppID) ?? resignedBundleID")
GLOBAL_HOST_EXTENSION_ID = ("resignedBundleID.replacingOccurrences(of: localAppBundle.bundleIdentifier, "
                            "with: StoreApp.altstoreAppID)")


def host_extension_loop() -> str:
    source = owner_source(DATABASE_MANAGER_PATH, "SideStore")
    if source.count(HOST_EXTENSION_LOOP) != 1:
        raise AssertionError("Expected one host-extension identity loop")
    loop = source[source.index(HOST_EXTENSION_LOOP):]
    return loop[:loop.index(HOST_EXTENSION_LOOP_END)]


def host_extension_identity_is_canonical(snippet: str) -> bool:
    return CANONICAL_HOST_EXTENSION_ID in snippet and GLOBAL_HOST_EXTENSION_ID not in snippet


def harness_source() -> tuple[str, str, str]:
    source = owner_source(SOURCE_PATH, "SideStore")
    production = swift_declaration(source, "    private func provisionAndFetchProfile(")
    preferred_lookup = swift_declaration(source, "    private func getPreferredBundleID(")
    # Explicit negative control: restore the preferred-parent child-ID bug in
    # a copy of the current method. No historical generated implementation.
    mapping = swift_declaration(source, "enum V3ExtensionIdentifier {")
    anchor = "bundleID = extensionID"
    if production.count(anchor) != 1:
        raise AssertionError("Current child identity mutation anchor changed")
    mutant = production.replace(anchor, "bundleID = preferredBundleID ?? extensionID")
    pinned_method = mutant.replace("private func provisionAndFetchProfile(", "func provisionAndFetchProfilePinned(", 1)
    generated_method = production.replace("private func provisionAndFetchProfile(", "func provisionAndFetchProfileGenerated(", 1)
    fixture = HARNESS_PATH.read_text(encoding="utf-8")
    parent_lookup = swift_declaration(source, "    private func parentBundleIdentifier(preferredBundleID:")
    parent_lookup_async = swift_declaration(source, "    private func parentBundleIdentifier(for ")
    program = mapping + "\n" + fixture.replace("// {{PINNED_PROVISION_AND_FETCH_PROFILE}}", pinned_method)
    program = program.replace("// {{GENERATED_PROVISION_AND_FETCH_PROFILE}}", generated_method)
    # The current provisioning path resolves its parent through this pair; compose
    # the real declarations instead of an incomplete harness copy.
    program = program.replace("// {{GENERATED_PREFERRED_BUNDLE_LOOKUP}}",
                              preferred_lookup + "\n" + parent_lookup + "\n" + parent_lookup_async)
    if "{{PINNED_" in program or "{{GENERATED_" in program:
        raise AssertionError("A production source declaration was not inserted into the harness")
    return program, pinned_method, generated_method


class ProvisioningExtensionIdentityTests(unittest.TestCase):
    def test_current_method_and_explicit_identity_mutant_are_complete(self):
        program, pinned_method, generated_method = harness_source()
        self.assertIn("let preferredBundleID = await self.getPreferredBundleID", pinned_method)
        self.assertIn("V3ExtensionIdentifier.rebase(targetAppBundle.bundleIdentifier,", generated_method)
        self.assertIn("from: parentAppBundle.bundleIdentifier, to: parentID)", generated_method)
        self.assertIn("bundleID = extensionID", generated_method)
        self.assertIn("bundleID = preferredBundleID ?? extensionID", pinned_method)
        self.assertIn('identifier.hasPrefix(prefix)', program)
        self.assertIn('return target + identifier.dropFirst(parent.count)', program)
        self.assertIn("lcProvisioningBundleRequest(", generated_method)
        self.assertIn("NSPredicate(", program)
        self.assertIn("DeveloperPortalProxy.shared.downloadProvisioningProfile", generated_method)

    def test_host_extension_original_identity_rebases_only_the_leading_component(self):
        # Negative control: the historical global-replacement spelling must be rejected.
        self.assertFalse(host_extension_identity_is_canonical("let originalBundleID = " + GLOBAL_HOST_EXTENSION_ID))
        self.assertTrue(host_extension_identity_is_canonical(host_extension_loop()))

    def test_pinned_and_generated_profile_identity_paths_execute(self):
        compiler = shutil.which("swiftc")
        if not compiler:
            self.skipTest("swiftc unavailable; execute production Swift harness in macOS CI")
        program, _, _ = harness_source()

        with tempfile.TemporaryDirectory() as temporary:
            swift = Path(temporary) / "ProvisioningExtensionIdentityHarness.swift"
            executable = Path(temporary) / "provisioning-extension-identity"
            swift.write_text(program, encoding="utf-8")
            compiled = subprocess.run(
                [compiler, "-swift-version", "5", "-parse-as-library", str(swift), "-o", str(executable)],
                capture_output=True,
                text=True,
                timeout=90,
            )
            self.assertEqual(0, compiled.returncode, compiled.stdout + compiled.stderr)
            result = subprocess.run([str(executable)], capture_output=True, text=True, timeout=30)
            self.assertEqual(0, result.returncode, result.stdout + result.stderr)
            self.assertIn("V3_PROVISIONING_EXTENSION_IDENTITY_PASS", result.stdout)


if __name__ == "__main__":
    unittest.main()
