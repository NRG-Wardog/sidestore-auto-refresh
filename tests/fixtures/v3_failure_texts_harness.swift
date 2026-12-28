import Foundation

// Every failure the app can report, as the operation screen tells it, in the app's five languages.
// The failures, their words and their translations are the app's own code and texts.
@main struct FailureTextsHarness {
    static let id = "00000000-0000-0000-0000-000000000001"
    static var texts: [String: String] = [:], guided = 0

    /// The optimised build keeps no message of a precondition.
    static func demand(_ holds: Bool, _ reason: @autoclosure () -> String) {
        guard !holds else { return }
        print(reason()); exit(1)
    }

    static func note(_ failure: CombinedFailure, _ origin: String) {
        let details = V3OperationFailureDetails(failure)
        var told = [details.whatHappened, details.whatToDo, details.recommendedAction]
        // The first attempt could not start, and then the second one, too.
        var attempts = V3OperationRetryContext()
        attempts.recordStartFailure(failure)
        told += [attempts.whatHappened, attempts.whatToDo]
        attempts.recordPipelineFailure(failure)
        attempts.beginRetry()
        attempts.recordStartFailure(failure)
        told += [attempts.whatHappened, attempts.whatToDo]
        // The pages of certificates, settings, backups and others say all of it in one text.
        let page = V3FailureGuidance.message(failure)
        told.append(page)
        if failure.operation == "signIn" { told += signIn(failure, page) }
        // The page of the Anisette servers has its own words for some of them.
        if let guidance = V3AnisetteFailureGuidance.message(failure) { told.append(guidance); guided += 1 }
        for text in told {
            // Only the words count here, not the many error IDs.
            let same = text.replacingOccurrences(of: "Error ID: \\S+", with: "Error ID: SS-CMD-C11", options: .regularExpression)
            if texts[same] == nil { texts[same] = origin }
        }
    }

    /// The sign-in page puts what it knows before a failure.
    static func signIn(_ failure: CombinedFailure, _ page: String) -> [String] {
        var told = provisioning.map { $0 + page }
        // A retry that did not start, an answer that got lost, and a sign-in that SideStore no longer knows.
        let retry = V3AuthProvisioningRetryDispatchPolicy.whatHappened(failure)
        told += [V3FailureGuidance.text(retry, then: failure.recovery), V3AuthPromptResponsePolicy.failureMessage(failure),
                 V3AuthSessionUnavailablePolicy.resolve(authenticated: false, provisioningIncomplete: false, snapshotConfirmed: true,
                     safeMessage: failure.safeMessage, recovery: failure.recovery).message]
        for text in told {
            let ids = text.components(separatedBy: "\n").enumerated().filter { $0.element.contains("Error ID:") }
            // One of the sentences about a retry has no ID.
            guard !ids.isEmpty || !retry.contains("Error ID:") else { preconditionFailure(text) }
            guard ids.allSatisfy({ $0.offset == text.components(separatedBy: "\n").count - 1 && $0.element.hasPrefix("Error ID: SS-")
                && !$0.element.dropFirst(10).contains(" ") }) else { preconditionFailure(text) }
        }
        for (signedIn, confirmed) in [(true, true), (false, true), (false, false)] {
            var notice = V3AuthAttemptFailureNotice()
            notice.record(snapshotConfirmed: confirmed, authenticated: signedIn, failureMessage: page, technicalDetails: "")
            // The page looks at the end of this text to find out whether the failure is already told.
            precondition(notice.message.hasSuffix(page), notice.message)
            told.append(notice.message)
        }
        for signedIn in [true, false] {
            told.append(V3AuthOtherSessionReconciliationPolicy.resolve(
                reportedState: "working", authenticated: signedIn, anotherSessionActive: true)!.message)
            told.append(V3AuthReconciliationPresentationPolicy.resolve(reportedState: "failed", authenticated: true,
                provisioningIncomplete: signedIn, previousFailureMessage: failure.safeMessage).message)
        }
        return told
    }
    static var provisioning: [String] = []

    static func main() throws {
        let data = try Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[2]))
        let names = try JSONSerialization.jsonObject(with: data) as! [String: [String]]
        provisioning = names["provisioning"]!
        for operation in names["operations"]! {
            for stage in CombinedFailure.Stage.allCases {
                for code in CombinedFailure.Code.allCases {
                    note(CombinedFailure(operation: operation, stage: stage, code: code, id: id), "\(operation) \(stage) \(code)")
                }
                note(CombinedFailure(operation: operation, stage: stage, code: .failed, id: id,
                                     underlying: NSError(domain: "unknown", code: 7)), "\(operation) \(stage) 7")
            }
            for cause in CombinedFailure.SafeCause.allCases {
                note(CombinedFailure(operation: operation, stage: .command, code: .failed, id: id, safeCause: cause), "\(operation) \(cause)")
            }
        }
        for step in CombinedFailure.SourceStep.allCases {
            for stage in [CombinedFailure.Stage.source, .signing, .provisioning, .authentication] {
                for cause in [nil, .developerPortalRejectedRequest] as [CombinedFailure.SafeCause?] {
                    note(CombinedFailure(operation: "install", stage: stage, code: .failed, id: id, safeCause: cause, sourceStep: step),
                         "\(step) \(stage)")
                }
            }
        }
        // How far an installation got, and what is left to do.
        var records = 0
        for recovery in V3InstallRecoveryAction.allCases {
            for lifecycle in ["a=no|d=no|k=no|v=unknown|r=notRequired", "a=yes|d=yes|k=no|v=unknown|r=blocked",
                              "a=yes|d=yes|k=yes|v=unknown|r=blocked", "a=unknown|d=unknown|k=unknown|v=unknown|r=unknown"] {
                let record = V3InstallEvidence(encoded: "v1|o=pipeline|b=unknown|\(lifecycle)|x=\(recovery.rawValue)")!
                records += 1
                for operation in ["install", "update", "refresh"] {
                    note(CombinedFailure(operation: operation, stage: .installation, code: .failed, id: id, installContext: record),
                         "\(operation) \(record.encoded)")
                }
            }
        }
        var questions: Set<String> = []
        // A sign-in that stopped at a step of Anisette. The step stays in the copied details and off the screen.
        var trace = V3TemporaryAnisetteTrace()
        trace.record(step: .primaryProvider, outcome: .failed)
        let traced = CombinedFailure(operation: "signIn", stage: .authentication, code: .failed, id: id,
                                     signingContext: [V3TemporaryAnisetteTrace.contextKey: trace.snapshot!])
        let unreached = CombinedFailure(operation: "anisetteList", stage: .network, code: .failed, id: id)
        for message in [V3OperationFailureDetails(traced).whatHappened, V3AnisetteFailureGuidance.message(unreached)!] {
            let copied = V3AuthFailureDiagnosticsPolicy.display(message, failure: traced.wire)
            demand(copied.contains("\nDEBUG TEMPORARY failed step: primaryProvider\nError ID: "), copied)
            texts[copied] = "trace"
        }
        // What SideStore asks during a sign-in or an installation. Its own code explains what happens to the extensions
        // of an app, and which of them cannot share the App ID of the app. One of them has five reasons at most.
        let reasons = ["extensionIdentifierOutsideContainer", "mainSigningIdentityUnavailable", "invalidExtensionApplicationIdentifier",
                       "debugEntitlementMismatch", "keychainGroupsMismatch", "appGroupsMismatch", "capabilitiesMismatch",
                       "mainProfileExpired", "customEntitlementOverridesRequireSeparateProfiles", "somethingNew"]
        demand(Set(reasons.map { V3ReuseMainExplanation.reasonText([$0]) }).count == reasons.count, "reasons")
        for question in names["questions"]! {
            for count in [1, 3] {
                questions.insert(question.replacingOccurrences(of: "<count>", with: "\(count)")
                    .replacingOccurrences(of: "<offer>", with: V3ReuseMainExplanation.offer(extensionCount: count)))
            }
        }
        for codes in reasons.map({ [$0] }) + [Array(reasons[2...6])] {
            for blocked in [["org.example.app.share": codes], ["org.example.app.share": codes, "not an identifier": [codes[0]]]] {
                questions.insert(V3ReuseMainExplanation.fallback(reasonCodes: codes, extensionReasonCodes: blocked, extensionCount: 2))
            }
        }
        questions.insert(V3ReuseMainExplanation.fallback(reasonCodes: [reasons[5]], extensionReasonCodes: [:], extensionCount: 2))
        demand(questions.count == 13 + 1 + 23, "\(questions.count)")
        for question in questions { texts[question] = "question" }
        // An operation that was still open when the app was closed, as the start page names it.
        for text in names["sentences"]! { texts[text] = "sentence" }
        demand(texts.count > 600 && records == 24 && guided > 100, "\(texts.count) \(records) \(guided)")

        let bundle = Bundle(path: CommandLine.arguments[1])!
        var unreadable: [String] = []
        for language in V3AppLanguage.allCases {
            let unavailable = V3Localization.string("Some details are unavailable in the selected language.", language: language, bundle: bundle)
            for (text, origin) in texts {
                let shown = V3Localization.prose(text, language: language, bundle: bundle)
                // No sentence is lost, and none contains a name from the code, such as "signIn".
                let words = shown.replacingOccurrences(of: "iOS|iPhone|iPad|iCloud", with: "", options: .regularExpression)
                // A question names buttons and accounts, but it has no English sentence in it.
                let half = origin == "question" && language != .english
                    && shown.range(of: "([A-Za-z]{2,},? ){3}[A-Za-z]{2,}", options: .regularExpression) != nil
                // A failure says what happened in the words people use, not with the names of the parts inside.
                let technical = language == .english
                    && shown.range(of: "underlying cause|authoritative app|explicitly|need reconciliation|not marked safe|not acknowledged"
                        + "|transport|lockdownd|RSD|CoreDevice|heartbeat|LiveProcess|provisioning (service|data)|staged|pipeline"
                        + "|host container|retryability|backend|dispatch|scheduler|stale "
                        + "|prerequisite|response slot|provisioning (?:retry|result|session|attempt|is incomplete)|bookmark|encode|App Group"
                        + "|safety list|credential|state-changing|embedded SideStore|sign-in session", options: .regularExpression) != nil
                // The second half of a sentence never stands alone. A question can begin with the name of an app.
                let torn = language == .english && origin != "question" && shown.first?.isLowercase == true
                if shown.contains(unavailable) || shown.contains("DEBUG") || half || technical || torn
                    || words.range(of: "\\b[a-z]+[A-Z]", options: .regularExpression) != nil {
                    unreadable.append("\(language) [\(origin)] \(text) -> \(shown)".replacingOccurrences(of: "\n", with: " / "))
                }
            }
        }
        demand(unreadable.isEmpty, "\(unreadable.count) unreadable, for example\n" + unreadable.sorted().prefix(12).joined(separator: "\n"))
        print("V3_FAILURE_TEXTS PASS \(texts.count)")
    }
}
