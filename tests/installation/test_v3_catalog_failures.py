from tests.support.product_sources import ProductSource
from tests.support.product_sources import read_product_source, SOURCES
from tests.owner_source import owner_source
"""Coverage for catalog request failure classification and propagation.

The physical defect this file locks down: a source from issue #38 could be
added and appeared in Sources, but opening it failed with "SideStore could not
start or complete the requested action", which is the generic command-stage
message. That message is produced on both sides of the boundary:
- host: V3ServiceBridge minted stage=.command for unavailable, XPC, busy,
  timeout and invalid-response failures;
- service: the catalog Core Data read already had a typed failure, but a
  pre-query rejection returned an idless token.

Rules enforced here:
- A catalog request keeps its operation context on both sides of the boundary.
- Each boundary gets its own typed classification instead of a generic message.
- The source manifest is never blamed unless manifest parsing actually failed.
- Diagnostics are privacy-safe: no source identifier, URL, app names, bundle
  identifiers, credentials, pairing records, or filesystem paths.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BRIDGE = ProductSource('v3_service_bridge.swift')
SERVICE = ProductSource('v3_sidestore_service.swift')
SHELL = ProductSource('v3_unified_shell.swift')
FAILURE = ProductSource('combined_failure.swift')



def normalized(text: str) -> str:
    """Collapse whitespace so assertions do not depend on line wrapping."""
    return re.sub(r"\s+", " ", text)


def uncommented(text: str) -> str:
    """Strip // comments so prose about a rule is not read as the rule."""
    return "\n".join(re.sub(r"//.*$", "", line) for line in text.splitlines())


def swift_braced_block(text: str, marker: str) -> str:
    """Extract a balanced Swift block beginning at marker, including nested blocks."""
    start = text.index(marker)
    opening = text.index("{", start)
    depth = 0
    for index in range(opening, len(text)):
        if text[index] == "{":
            depth += 1
        elif text[index] == "}":
            depth -= 1
            if depth == 0:
                return text[start:index + 1]
    raise AssertionError(f"unterminated Swift block: {marker}")

def bridge():
    return BRIDGE.read_text(encoding="utf-8")


def service():
    return SERVICE.read_text(encoding="utf-8")


def catalog_view() -> str:
    text = SHELL.read_text(encoding="utf-8")
    start = text.index("struct V3CatalogView")
    return text[start:start + 14000]


def request_function() -> str:
    text = bridge()
    start = text.index("public func request(operation: String")
    return text[start:text.index("public func disconnected()", start)]


def classify_function() -> str:
    """The reply classifier, which is the pure half of the host bridge.

    V3_RESPONSE_CLASSIFICATION_CARRIER_V1 moved reply classification out of
    request() so the exact production path can be executed against a real
    service fallback envelope. These assertions follow it there. Comments are
    stripped so prose describing a rule is never read as the rule.
    """
    text = bridge()
    start = text.index("static func classifyReply(")
    return text[start:text.index("\n    public func disconnected()", start)]


class HostBridgePropagationTests(unittest.TestCase):
    """Item 15: the host side must retain the operation context."""

    def test_request_correlation_is_minted_before_connecting(self):
        body = request_function()
        # A failure before dispatch must still be attributable to the caller.
        self.assertLess(body.index("let id = UUID().uuidString"), body.index("try await connect()"))

    def test_pre_connect_failure_keeps_its_own_truthful_operation(self):
        body = request_function()
        connect_do = swift_braced_block(body, "do {")
        after_connect_do = body[body.index(connect_do) + len(connect_do):]
        connect_catch = swift_braced_block(after_connect_do, "catch {")
        self.assertIn("try await connect()", connect_do)
        self.assertIn("if error is CancellationError { throw CancellationError() }", connect_catch)
        self.assertIn("V3CatalogRequestContext.annotating(error, requestedOperation: operation, requestID: id)", connect_catch)
        self.assertIn("throw annotated", connect_catch)
        # operation=connect is what proves no mutation ran; it is never rewritten.
        self.assertIn("guard combined.operation != requestedOperation else { return combined }", bridge())

    def test_catalog_boundaries_use_the_catalog_stage(self):
        text = bridge()
        self.assertIn("operation == \"catalog\" ? .catalog : .command", text)
        # Timeout reports the catalog stage in request()...
        flat = normalized(request_function())
        self.assertIn("stage: V3CatalogRequestContext.hostStage(for: operation), code: .timedOut", flat)
        # ...and malformed reply fields report it in the classifier.
        replies = normalized(uncommented(classify_function()))
        self.assertIn("stage: hostStage(for: operation), code: .invalidResponse", replies)
        self.assertEqual(replies.count("stage: hostStage(for: operation), code: .invalidResponse"), 5)
        # The transport-size boundary is a reply-encoding defect rather than a
        # catalog query failure or malformed request reply.
        self.assertIn("stage: V3CatalogRequestContext.replyEncodingStage(for: operation), code: .invalidResponse, id: id, safeCause: .responseTooLarge", flat)

    def test_a_well_formed_reply_with_a_foreign_id_stays_stale_result(self):
        body = normalized(uncommented(classify_function()))
        self.assertIn('let responseID = decoded["id"] as? String', body)
        self.assertIn('UUID(uuidString: responseID) != nil', body)
        self.assertIn('CombinedFailure.uuidCorrelationMatches(responseID, expectedID: id)', body)
        self.assertIn('code: .staleResult, id: id', body)
        # Malformed and mismatched replies are no longer conflated.
        self.assertNotIn('as? [String: Any], decoded["id"]', body)
        self.assertIn('as? [String: Any] else { throw CombinedFailure(operation: operation, stage: hostStage(for: operation), code: .invalidResponse', body)

    def test_missing_client_is_retryable_for_a_read(self):
        body = request_function()
        self.assertIn("code: .interrupted, id: id, retryable: V3WireContract.readOperations.contains(operation)", body)

    def test_plain_service_error_tokens_are_typed_not_vocabulary_losing(self):
        text = bridge()
        start = text.index("static func hostFailure(")
        block = text[start:text.index("\n    }", start)]
        for token, code in (("notReady", ".notReady"), ("busy", ".busy"),
                            ("responseTooLarge", ".invalidResponse"),
                            ("invalidRequest", ".invalidConfiguration"),
                            ("cancelled", ".cancelled")):
            self.assertIn(f'case "{token}":', block)
            self.assertIn(f"code: {code}", block)
        # notReady is service startup, not a generic command boundary.
        self.assertIn("stage: .serviceReadiness", block)
        # No bare numeric comparison.
        self.assertNotIn("errorCode ==", block)
        self.assertNotIn("== 29", block)

    def test_read_timeout_retirement_behaviour_is_preserved(self):
        body = request_function()
        self.assertIn("timeouts[id] = Task { @MainActor in", body)
        self.assertIn("RefreshHandler.shared.v3_stopService()", body)
        self.assertIn("onCancel: {", body)


class ServiceSidePropagationTests(unittest.TestCase):
    """Item 15: the service must return typed, correlated failures."""

    def test_invalid_request_is_correlated_when_the_envelope_is_well_formed(self):
        text = service()
        start = text.index("private func receive(")
        block = text[start:text.index("let expiredReplies = completed.compactMap", start)]
        # Rejection paths share the correlated builder. Collision safety is
        # checked in the builder so every caller gets the same protection.
        self.assertIn("reply(encode(invalidRequestReply(for: data)))", block)
        builder_start = text.index("private func invalidRequestReply(")
        builder = text[builder_start:text.index("private func encode(", builder_start)]
        self.assertIn('"error": "invalidRequest"', builder)
        self.assertIn("code: .invalidConfiguration, id: id", builder)
        self.assertIn("isIdentifierCollision(", builder)
        self.assertIn("inFlightRequestFingerprints[$0] ?? completedRequestFingerprints[$0]", builder)
        self.assertIn("mayClaimInvalidRequestNotDispatched(", builder)
        self.assertIn("identifierCollision: identifierCollision", builder)
        self.assertIn("heldRequestID: heldDirectRequestID", builder)
        self.assertIn("journalReadable: directJournalReadable", builder)
        # Only trusted envelope fields are echoed back, never the payload.
        wire = read_product_source('v3_wire_contract.swift')
        self.assertIn('operations.contains($0) ? $0 : nil', wire)
        self.assertIn("guard data.count <= requestLimit", wire)
        self.assertIn("UUID(uuidString: $0) != nil ? $0 : nil", wire)
        self.assertIn("UUID(uuidString:) accepts lowercase forms as valid UUIDs too", wire)
        for forbidden in ("payload", "target", "deadline"):
            self.assertNotIn(f'["{forbidden}"]', builder)

    def test_encode_call_sites_preserve_the_operation(self):
        text = normalized(service())
        head, _, tail = text.partition("let expiredReplies = completed.compactMap")
        # Only reply emission sites are counted. A bare "encode(" also matches the
        # encoder's own declaration and its internal call to the shared encoder,
        # neither of which is a reply, so the sites are named explicitly.
        sites = [m.start() for m in re.finditer(r"reply\(encode\(|let encoded = encode\(", tail)]
        forwarded = sum(1 for start in sites
                        if "operation: operation" in tail[start:start + 240])
        # Every reply emitted after the operation is bound forwards it, so an
        # oversized response is never misattributed to a generic command. The
        # only exception is the pre-validation rejection, which has no trusted
        # operation to forward and carries it inside the failure envelope.
        self.assertGreaterEqual(len(sites), 4, "the reply emission sites must all be found")
        self.assertEqual(len(sites), forwarded,
                         f"{len(sites)} reply encode sites but {forwarded} forward the operation")
        self.assertIn("encode(invalidRequestReply(for: data))", head)

    def test_encoder_separates_encoding_failure_from_oversize(self):
        # V3_RESPONSE_ENCODING_CLASSIFICATION_V1: a reply that cannot be
        # serialized must never be reported as too large. That conflation is
        # what turned a boxed Optional into an opaque "invalidResponse".
        #
        # The encoder lives in the behavioural primitives as a pure enum, beside
        # CombinedFailure, so it can be executed against the host classifier
        # instead of only described. The encoder lives in the behavioural
        # primitives, beside CombinedFailure:
        # the wire contract is a shared source compiled independently in each
        # process and must not gain a dependency on the error model.
        helper = read_product_source('v3_behavioral_primitives.swift')
        # Keep the pure encoder independent from the process wire contract.
        # The executable codec harnesses validate its leaf types and failure modes.
        helper_code = re.sub(r"//[^\n]*", "", helper)
        self.assertNotIn("V3WireContract", helper_code)
        start = helper.index("enum V3ResponseEncoder {")
        whole = normalized(helper[start:])
        encoder = normalized(helper[start:helper.index("static func fallback(", start)])
        self.assertIn("let data = try PropertyListSerialization.data(fromPropertyList: value, format: .binary, options: 0)", encoder)
        self.assertIn("guard data.count <= limit else", encoder)
        # The shared limit is used, not a fourth copy of the literal.
        self.assertNotIn("4_194_304", whole)
        self.assertIn("V3ResponseClassifier.Token.tooLarge", encoder)
        self.assertIn("V3ResponseClassifier.Token.encodingFailed", encoder)
        # A try? in encode() would swallow the failure into a size claim, which
        # is exactly the original conflation. The fallback's own try? is
        # different and correct: that dictionary is always serializable, and a
        # failure there must still return Data rather than trap.
        self.assertNotIn("try? PropertyListSerialization.data(fromPropertyList: value", encoder)
        # The fallback carries the classification inside the structured envelope,
        # which is the part the host actually reads.
        self.assertIn('"error": token', whole)
        self.assertIn("id: id, safeCause: safeCause).wire", whole)
        self.assertIn("safeCause: V3ResponseClassifier.safeCause(for:", whole)
        # No offending value or raw error text may cross the boundary.
        for forbidden in ("localizedDescription", "String(describing:"):
            self.assertNotIn(forbidden, whole)
        # The service delegates rather than keeping a second encoder.
        service_text = service()
        delegate = normalized(service_text[service_text.index("private func encode("):])
        self.assertIn("V3ResponseEncoder.encodeDetailed(value, operation: operation,", delegate)
        self.assertIn("limit: V3WireContract.responseLimit", delegate)
        self.assertNotIn("PropertyListSerialization.data(fromPropertyList: value", delegate)
        # A fallback is a defect and must be diagnosable in the field.
        self.assertIn("[V3_ENCODE] FAIL", delegate)
        self.assertIn("classification=", delegate)

    def test_encoding_classification_travels_in_the_structured_envelope(self):
        # V3_RESPONSE_CLASSIFICATION_CARRIER_V1: the service emits BOTH a legacy
        # "error" token and a structured "failure" envelope, and the host prefers
        # the structured one. A classification carried only by the token was
        # therefore discarded on arrival, so every encoding failure reached the
        # user as a generic invalidResponse.
        # The encoder and the token table live in the behavioural primitives,
        # beside CombinedFailure. The wire contract is a shared source compiled
        # independently in each process, so it must not depend on the error model
        # and a test that compiles it alone has to keep passing.
        helper = read_product_source('v3_behavioral_primitives.swift')
        classifier = normalized(helper[helper.index("enum V3ResponseClassifier {"):])
        self.assertIn("case Token.encodingFailed: return .responseEncodingFailed", classifier)
        self.assertIn("case Token.tooLarge: return .responseTooLarge", classifier)
        wire = read_product_source('v3_wire_contract.swift')
        self.assertNotIn("CombinedFailure", wire)
        failure_text = read_product_source('combined_failure.swift')
        # Both causes exist, are distinct, and are not retryable: repeating the
        # same request reproduces the same defect.
        self.assertIn("case responseEncodingFailed", failure_text)
        self.assertIn("case responseTooLarge", failure_text)
        self.assertIn("case .responseTooLarge:\n                return false", failure_text)
        bridge = read_product_source('v3_service_bridge.swift')
        # The legacy token path still types both, for a foreign older service.
        self.assertIn("case \"responseEncodingFailed\":", bridge)
        self.assertIn("case \"responseTooLarge\":", bridge)
        self.assertIn("safeCause: .responseTooLarge", bridge)
        # The host oversize boundary is a distinct cause, staged like every other
        # host boundary, instead of a bare invalidResponse.
        self.assertIn("safeCause: .responseTooLarge))); return", bridge)
        self.assertIn("stage: V3CatalogRequestContext.replyEncodingStage(for: operation),\n                                code: .invalidResponse, id: id, safeCause: .responseTooLarge", bridge)
        # The reply classifier is a pure function so it can be executed.
        self.assertIn("static func classifyReply(_ response: Data, operation: String, id: String) throws -> [String: Any]", bridge)
        self.assertIn("result = try V3CatalogRequestContext.classifyReply(response, operation: operation, id: id)", bridge)
        self.assertIn("updateOperationSessionOwnership(operation: operation, target: target", bridge)
        self.assertIn("return result", bridge)

    def test_catalog_source_missing_is_typed_and_not_a_manifest_problem(self):
        # V3_CATALOG_SOURCE_MISSING_V1: a deleted source must fail, not return
        # an empty catalog that looks like a valid source with zero apps.
        service = SERVICE.read_text(encoding="utf-8")
        self.assertIn("case .catalogSourceUnavailable: code = .unavailable", service)
        self.assertIn("guard let storedSource else {", service)
        self.assertIn("throw V3SideStoreServiceError.catalogSourceUnavailable", service)
        self.assertIn("safeCause: .catalogSourceUnavailable", service)
        self.assertIn("sourceStep: .catalogRead", service)
        runtime = read_product_source('v3_headless_runtime.swift')
        self.assertIn("case catalogSourceUnavailable", runtime)
        failure = read_product_source('combined_failure.swift')
        self.assertIn("This source is no longer in the SideStore source list.", failure)
        self.assertIn("Return to Sources and reload the source list", failure)
        # A missing source must never be reported as a bad manifest.
        self.assertNotIn('safeCause: .sourceInvalidManifest, sourceStep: .catalogRead', service)
        # A present source with zero apps is still a success.
        self.assertIn("source_found=yes", service)

    def test_catalog_row_avoids_every_known_plist_unsafe_value(self):
        # V3_CATALOG_ROW_PLIST_SAFE_V1 / V3_PLIST_LEAF_CONTRACT_V1: no Optional
        # may be boxed into the row, and no unsupported type may reach
        # PropertyListSerialization. `as [String: Any]` cannot enforce either, so
        # the row must not be built that way.
        #
        # This replaced two same-named methods. The second silently shadowed the
        # first, so one of the two never ran and its assertions were never
        # checked by anything.
        service = SERVICE.read_text(encoding="utf-8")
        start = service.index('case "catalog":')
        end = service.index('case "signOut":', start)
        block = service[start:end]
        self.assertIn("V3WireContract.V3PropertyListValue.dictionary([", block)
        self.assertNotIn("as [String: Any]", block)
        # The genuinely optional field is omitted rather than given a fake value.
        self.assertIn('"installedVersion": app.installedApp?.version', block)
        self.assertNotIn('"installedVersion": app.installedApp?.version ??', block)
        # The display-contract fields stay coalesced.
        self.assertIn('"version": app.latestSupportedVersion?.version ?? "Unavailable"', block)
        self.assertIn('"downloadURL": app.latestSupportedVersion?.downloadURL.absoluteString ?? ""', block)
        # V3_PLIST_LEAF_CONTRACT_V1: URL is not a property-list leaf. Every URL
        # on this wire must be sent as a string, or the whole catalog reply
        # fails to serialize after the Core Data read already succeeded.
        self.assertIn('"iconURL": app.iconURL.absoluteString', block)
        self.assertNotIn('"iconURL": app.iconURL,', block)
        self.assertNotIn('"iconURL": app.iconURL ', block)
        for raw in ('"iconURL": app.iconURL,', '"downloadURL": app.latestSupportedVersion?.downloadURL,'):
            self.assertNotIn(raw, block, "a raw URL cannot cross the property-list boundary")
        # No unvalidated cast dictionary may reappear in the row.
        self.assertNotIn("] as [String: Any]", block)

    def test_no_optional_can_leak_into_any_response_dictionary(self):
        """Repo-wide audit for the P0 defect class.

        A `?.` that lands directly in a dictionary value boxes `Optional.none`
        into `Any`, which PropertyListSerialization cannot encode. Coalescing with
        `??` is safe. An uncoalesced value is only safe when it is handed to the
        shared plist-safe builder, which unwraps and omits the absent key.
        """
        safe = ("??", "unwrapOptional")
        offenders = []
        inputs = sorted({(owner, path) for owner, path, *_ in SOURCES.values()
                         if path.endswith(".swift")})
        self.assertGreater(len(inputs), 5)
        for owner, path in inputs:
            in_builder = False
            for number, line in enumerate(owner_source(path, owner).splitlines(), 1):
                stripped = line.strip()
                if "V3PropertyListValue.dictionary(" in stripped:
                    in_builder = True
                if in_builder and re.match(r'^"[A-Za-z]+":\s*.*\?\.', stripped) \
                        and not any(token in stripped for token in safe):
                    # Only a value inside the builder may stay uncoalesced.
                    pass
                elif re.match(r'^"[A-Za-z]+":\s*.*\?\.', stripped) \
                        and not any(token in stripped for token in safe):
                    offenders.append(f"{owner}/{path}:{number}: {stripped}")
                if in_builder and stripped in ("]) , " "]", "]", "])", ")]"):
                    in_builder = False
        self.assertEqual(offenders, [],
                         "an Optional may be boxed into a response dictionary:\n"
                         + "\n".join(offenders))

    def test_catalog_core_data_failure_is_unchanged(self):
        text = service()
        self.assertIn('} else if operation == "catalog" {', text)
        self.assertIn('operation: "catalog", stage: .catalog, code: .failed', text)
        self.assertIn("safeCause: .catalogUnavailable, sourceStep: .catalogRead", text)

    def test_catalog_query_records_privacy_safe_facts(self):
        text = service()
        # The catalog query is the last `case "catalog":` in the file.
        start = text.rindex("case \"catalog\":")
        block = text[start:start + 3000]
        self.assertIn("[V3_CATALOG] RESULT operation=catalog stage=catalogRead", block)
        for fact in ("source_found=", "source_identifier_match=", "catalog_row_count=", "has_more=", "cursor=", "request_id="):
            self.assertIn(fact, block)
        # Nothing identifying the source or its apps may be logged.
        for forbidden in ("target)", "sourceURL", "bundleIdentifier", "localizedDescription", "absoluteString"):
            self.assertNotIn(forbidden, block.split("debugLog(")[1].split("\n")[0],
                             "the catalog result line must stay privacy-safe")

    def test_source_add_persistence_is_untouched(self):
        text = service()
        self.assertIn('"sourceAddConfirmed"', text)
        # The verified-result response for an added source is preserved.
        self.assertIn("sourcePersistenceUnverified", text)
        self.assertNotIn("V3AuthSessionSnapshot", text.replace("V3_AUTH_SESSION_SNAPSHOT_V1", ""))
        host = read_product_source('v3_unified_shell.swift')
        self.assertIn("V3SourceAddFailurePolicy.normalized(combined)", host)
        self.assertIn("unverifiedPersistenceFailure(", host)


class CatalogFailureMessageTests(unittest.TestCase):
    """Item 15: each classified failure gets its own honest sentence."""

    def test_catalog_stage_names_every_boundary(self):
        text = FAILURE.read_text(encoding="utf-8")
        start = text.index("case .catalog:")
        block = text[start:start + 1600]
        for message in ("The SideStore service is not ready to load this source yet.",
                        "The connection to the SideStore service was interrupted while loading the source.",
                        "SideStore is still finishing another operation. Wait a moment, then reload the source.",
                        "SideStore returned an unreadable response while loading the source catalog.",
                        "SideStore could not read this source's saved catalog."):
            self.assertIn(message, text)

    def test_manifest_is_not_blamed_for_a_catalog_read_failure(self):
        text = FAILURE.read_text(encoding="utf-8")
        start = text.index("case .catalog:")
        block = text[start:start + 1600]
        block = uncommented(block)
        for forbidden in ("manifest", "source returned data", "invalid source"):
            self.assertNotIn(forbidden, block,
                             f"a catalog read failure must not claim a {forbidden} problem")

    def test_recovery_is_specific_to_the_boundary(self):
        text = FAILURE.read_text(encoding="utf-8")
        self.assertIn("Wait for SideStore to finish starting, then reload the source.", text)
        self.assertIn("Wait for the current SideStore operation to finish, then reload the source.", text)

    def test_generic_command_message_is_not_used_for_a_catalog_read(self):
        text = FAILURE.read_text(encoding="utf-8")
        text = text[text.index("public struct CombinedFailure: Error, LocalizedError {"):]
        generic = "SideStore could not start or complete the requested "
        # The generic sentence is reachable only from the command stage.
        command_stage = text[text.index("case .command:"):]
        self.assertIn(generic, command_stage)
        # A catalog request selects its wording from the operation, before any
        # stage is consulted, so the generic branch is unreachable for it.
        message = text[text.index("public var message: String {"):]
        self.assertIn('if operation == "catalog"', message)
        self.assertIn("catalogFailureMessage { return catalog }", message)
        self.assertLess(message.index('if operation == "catalog"'),
                        message.index("switch stage {"))
        # V3_RESPONSE_CLASSIFICATION_CARRIER_V1: the two reply-level causes are
        # the deliberate exception. They describe the reply rather than the
        # catalog, and the catalog vocabulary covered both with one sentence, so
        # an unencodable reply and an oversized one read identically.
        self.assertIn("safeCause != .responseEncodingFailed", message)
        self.assertIn("safeCause != .responseTooLarge", message)
        # The exception is a narrowing, not a removal: every other catalog cause
        # still takes the catalog vocabulary.
        guard_block = message[message.index('if operation == "catalog"'):]
        guard_block = guard_block[:guard_block.index("\n        if ")]
        self.assertIn("let catalog = catalogFailureMessage", guard_block)
        # The recovery copy carries the same exception. Repeating an unencodable
        # request, or the same oversized one, fails identically, so the catalog
        # advice to reload would send the user in a circle.
        recovery = text[text.index("public var recovery: String {"):]
        self.assertIn('if operation == "catalog", safeCause != .responseEncodingFailed,', recovery)
        self.assertIn("safeCause != .responseTooLarge, let catalog = catalogFailureRecovery", recovery)
        # Every catalog cause that is not one of the two reply-level defects
        # still reaches its specific recovery copy.
        catalog_recovery = recovery[recovery.index("if let safeCause {"):]
        self.assertIn("case .catalogSourceUnavailable:", catalog_recovery)
        self.assertIn("Return to Sources and reload the source list", catalog_recovery)


class CatalogViewValidationTests(unittest.TestCase):
    """Items 14 and 16: the view must not hide or invent a failure."""

    def test_catalog_retry_cta_respects_prerequisite_and_unknown_dispositions(self):
        view = catalog_view()
        self.assertIn("V3CatalogRetryPresentationPolicy.action", view)
        self.assertIn('Button("Retry Catalog")', view)
        self.assertIn('Button { Task { await load() } } label: { V3LocalizedText("Try Catalog Again (retryability unknown)") }', view)
        self.assertIn("case .prerequisite, .blocked: return .noRetry", read_product_source('v3_behavioral_primitives.swift'))

    def test_cancellation_is_not_presented_as_a_catalog_failure(self):
        view = catalog_view()
        self.assertIn("catch is CancellationError {", view)
        cancel = view[view.index("catch is CancellationError {"):]
        cancel = cancel[:cancel.index("} catch {")]
        self.assertIn("error = nil", cancel)
        self.assertIn("failure = nil", cancel)

    def test_pages_are_validated_instead_of_coerced(self):
        view = catalog_view()
        self.assertNotIn('result["apps"] as? [[String: Any]] ?? []', view)
        self.assertNotIn('result["nextCursor"] as? Int ?? -1', view)
        self.assertIn('guard let rawApps = result["apps"] as? [[String: Any]] else', view)
        self.assertIn("CFGetTypeID(number) != CFBooleanGetTypeID()", view)
        self.assertIn("rawApps.allSatisfy(V3CatalogRowPolicy.isDisplayable)", view)
        self.assertIn("mappedApps.count == accumulated.rows.count", view)
        self.assertIn("guard next == -1 || next > cursor else", view)

    def test_dedupe_uses_the_shared_row_policy(self):
        # V3_CATALOG_ROW_POLICY_V1: the incremental identifier set is executed
        # by the harness; the view must use it instead of rescanning prior pages.
        view = catalog_view()
        self.assertIn("accumulated.append(rawApps)", view)
        self.assertIn("let mappedApps = accumulated.rows.compactMap(V3CatalogApp.init)", view)
        self.assertIn("var identifiers = Set<String>()", read_product_source('v3_behavioral_primitives.swift'))
        # The weaker snapshot-then-filter shape is gone.
        self.assertNotIn("var existing = Set(apps.map(\\.id))", view)
        self.assertNotIn("seen.insert($0.id).inserted", view)

    def test_invalid_page_reports_a_correlated_typed_failure(self):
        view = catalog_view()
        start = view.index("private func catalogResponseFailure(")
        block = normalized(view[start:start + 700])
        self.assertIn('operation: "catalog", stage: .catalog, code: .invalidResponse', block)
        self.assertIn("safeCause: .catalogUnavailable, sourceStep: .catalogRead", block)
        self.assertIn("annotatingCatalogPage(cursor: cursor)", block)

    def test_every_visible_catalog_failure_offers_diagnostics(self):
        view = catalog_view()
        self.assertIn('DisclosureGroup("Technical details")', view)
        self.assertIn('Button("Copy Diagnostics")', view)
        self.assertIn("V3OperationFailureDetails(combined)", view)

    def test_host_request_context_is_appended_to_diagnostics(self):
        text = FAILURE.read_text(encoding="utf-8")
        text = text[text.index("public struct CombinedFailure: Error, LocalizedError {"):]
        self.assertIn("public var requestContext: String?", text)
        self.assertIn("private var requestContextSuffix: String {", text)
        self.assertIn("request_operation=\\(requestedOperation) request_correlation=\\(requestID)", text)
        # Host-only: it must never appear on the wire envelope.
        wire = text[text.index("public var wire: [String: Any]"):]
        wire = wire[:wire.index("public var encodedString")]
        self.assertNotIn("requestContext", wire)
        decoder = text[text.index("public static func decode("):]
        decoder = decoder[:decoder.index("public static func preserving")]
        self.assertNotIn("requestContext", decoder)


class CatalogPrivacyTests(unittest.TestCase):
    """Item 16: diagnostics stay privacy-safe."""

    def test_request_context_never_records_the_source_identifier(self):
        text = bridge()
        start = text.index("static func annotating(")
        block = text[start:text.index("\n}", start)]
        self.assertNotIn("target", block)
        self.assertNotIn("source", block.lower().replace("requestedOperation", ""))

    def test_catalog_page_context_records_only_the_offset(self):
        text = FAILURE.read_text(encoding="utf-8")
        start = text.index("public mutating func annotatingCatalogPage(")
        block = text[start:text.index("}", text.index("source_step=catalogRead page_cursor", start))]
        self.assertIn("page_cursor=", block)
        for forbidden in ("identifier", "url", "bundleID", "apps"):
            self.assertNotIn(forbidden, block)

    def test_no_catalog_log_line_contains_content(self):
        for path, needle in ((SERVICE, "[V3_CATALOG]"),):
            text = path.read_text(encoding="utf-8")
            for line in text.splitlines():
                if needle in line:
                    self.assertNotIn("target)", line)
                    self.assertNotIn("absoluteString", line)
                    self.assertIsNone(re.search(r"(appName|bundleID|appleID|udid|pairing)\b", line))


if __name__ == "__main__":
    unittest.main()
