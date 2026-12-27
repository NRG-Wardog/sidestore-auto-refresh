import Foundation

// Concrete external error types are read from their pinned owners by the test.
@main
struct AuthClassificationHarness {
    static func main() {
        precondition(v3ClassifyAuthError(DeveloperPortalError.incorrectCredentials()) == .invalidCredentials)
        precondition(v3ClassifyAuthError(DeveloperPortalError.appSpecificPasswordRequired()) == .appSpecificPasswordRequired)
        precondition(v3ClassifyAuthError(DeveloperPortalError.incorrectVerificationCode()) == .invalidCode)
        precondition(v3ClassifyAuthError(DeveloperPortalError.tooManyAttempts(cause: "PRIVATE_RATE_LIMIT")) == .rateLimited)
        precondition(v3ClassifyAuthError(ServerError.underlyingError(
            code: -22411, message: "PRIVATE_RATE_LIMIT_BODY")) == .rateLimited)
        // Turned away before the password: never "unknown", never blamed on the password, and each with
        // a number of its own in the words that a person copies.
        let earlyRefusals: [(Error, V3AuthFailureKind, String)] = [
            (ServerError.underlyingError(code: -20970, message: "PRIVATE_BODY"), .signInRefusedBeforePassword, "A17"),
            (ServerError.underlyingError(code: -29004, message: "PRIVATE_BODY"), .anisetteIdentityRefused, "A18"),
            (ServerError.underlyingError(code: -22410, message: "PRIVATE_BODY"), .anisetteIdentityNotAccepted, "A19"),
            (ServerError.underlyingError(code: -80045, message: "PRIVATE_BODY"), .anisetteIdentityNotAccepted, "A19"),
            (OwnedODAInitialProviderRejection(context: OwnedODAAuthenticationContext()), .anisetteIdentityNotAccepted, "A19")
        ]
        for (refusal, kind, token) in earlyRefusals {
            precondition(v3ClassifyAuthError(refusal) == kind && v3AuthFailureStage(kind) == .authentication, token)
            var wire = CombinedFailure.capture(refusal, operation: "signIn", stage: .authentication, id: UUID().uuidString).wire
            wire["kind"] = kind.rawValue
            let message = v3HostAuthFailureMessage(from: wire)
            precondition(message.hasSuffix("\nError ID: SS-AUTH-C11-" + token) && !message.contains("PRIVATE_BODY"), message)
            precondition(message.contains("before checking your") || message.contains("Your password is not the problem."), message)
        }
        precondition(v3ClassifyAuthError(ServerError.underlyingError(code: 22410, message: "PRIVATE_BODY")) == .unknown)
        let invalidResponses: [ServerError] = [
            .badServerResponse(reason: "unreadable", jsonPayload: "PRIVATE_SERVER_BODY"),
            .invalidResponseFormat(rawPayload: "PRIVATE_SERVER_BODY"),
            .missingKey(key: "Status", jsonPayload: "PRIVATE_SERVER_BODY")
        ]
        for invalidResponse in invalidResponses {
            precondition(v3ClassifyAuthError(invalidResponse) == .unknown,
                         "a malformed or incomplete response does not prove service outage")
        }
        precondition(v3ClassifyAuthError(DeveloperPortalError.invalidAnisetteData(cause: "PRIVATE_ANIS")) == .anisette)
        precondition(v3ClassifyAuthError(SideSign.AnisetteError.noServersConfigured) == .anisette)
        precondition(v3ClassifyAuthError(SideSign.AnisetteError.allServersFailed) == .anisette)
        precondition(v3ClassifyAuthError(SideSign.AnisetteError.badServerResponse(
            statusCode: 503, payload: "PRIVATE_PROVIDER_BODY")) == .anisette)
        precondition(v3ClassifyAuthError(DeveloperPortalError.accountRepairRequired(url: nil, message: "PRIVATE_ACCOUNT_REPAIR")) == .accountRepairRequired)
        precondition(v3AuthFailureStage(.anisette) == .authentication,
            "Anisette failures retain the broad wire authentication stage")
        precondition(v3AuthFailureStage(.network) == .network,
            "network failures during provisioning retry retain the network stage")
        precondition(v3ClassifyAuthError(NSError(domain: NSURLErrorDomain, code: -1009)) == .network)
        precondition(v3ClassifyAuthError(URLError(.networkConnectionLost)) == .network)
        precondition(v3ClassifyAuthError(NSError(domain: "kCFErrorDomainCFNetwork",
            code: URLError.Code.dnsLookupFailed.rawValue)) == .network,
            "the canonical CFNetwork domain keeps known transport guidance")

        let connectionLost = URLError(.networkConnectionLost)
        let connectionLostKind = v3ClassifyAuthError(connectionLost)!
        var networkWire = CombinedFailure.capture(connectionLost,
            operation: "signIn", stage: .authentication, id: UUID().uuidString).wire
        networkWire["kind"] = connectionLostKind.rawValue
        let networkHostMessage = v3HostAuthFailureMessage(from: networkWire)
        precondition(networkWire["stage"] as? String == CombinedFailure.Stage.network.rawValue)
        precondition(networkHostMessage.contains("could not reach the required service"))
        precondition(!networkHostMessage.contains("LocalDevVPN"))

        let badServerResponse = ServerError.invalidResponseFormat(rawPayload: "PRIVATE_BAD_RESPONSE")
        let badServerKind = v3ClassifyAuthError(badServerResponse)!
        var badResponseWire = CombinedFailure.capture(badServerResponse,
            operation: "signIn", stage: .authentication, id: UUID().uuidString).wire
        badResponseWire["kind"] = badServerKind.rawValue
        let badResponseHostMessage = v3HostAuthFailureMessage(from: badResponseWire)
        precondition(badServerKind == .unknown)
        precondition(badResponseHostMessage ==
            "Sign-in failed before completion. Copy Details to help identify the cause.\nError ID: SS-AUTH-C11-A00")
        precondition(!badResponseHostMessage.contains("PRIVATE_BAD_RESPONSE"))

        // Apple's sign-in server says it is busy with an HTTP status and no
        // answer to read. That status alone may name an outage or a limit.
        func unreadable(_ status: Int) -> ServerError {
            .invalidResponseFormat(rawPayload: "PRIVATE_BUSY_BODY", responseContext: AuthenticationResponseContext(
                data: Data("PRIVATE_BUSY_BODY".utf8), httpStatus: status, mimeType: "text/html"))
        }
        let messages: [V3AuthFailureKind: String] = [
            .serviceUnavailable: "Apple's authentication service did not return a valid response. Try again later.\nError ID: SS-AUTH-C11-A05",
            .rateLimited: "Too many authentication attempts. Apple is temporarily rate-limiting requests. Wait before trying again.\nError ID: SS-AUTH-C11-A04",
            .unknown: "Sign-in failed before completion. Copy Details to help identify the cause.\nError ID: SS-AUTH-C11-A00"]
        for (status, expected) in [(500, V3AuthFailureKind.serviceUnavailable), (502, .serviceUnavailable),
                                   (503, .serviceUnavailable), (599, .serviceUnavailable), (429, .rateLimited),
                                   (0, .unknown), (200, .unknown), (403, .unknown), (404, .unknown),
                                   (499, .unknown), (600, .unknown)] as [(Int, V3AuthFailureKind)] {
            let busy = unreadable(status)
            precondition(v3ClassifyAuthError(busy) == expected, "HTTP \(status) is \(expected)")
            let failure = CombinedFailure.capture(busy,
                operation: "signIn", stage: .authentication, id: UUID().uuidString)
            var busyWire = failure.wire
            busyWire["kind"] = expected.rawValue
            let busyMessage = v3HostAuthFailureMessage(from: busyWire)
            precondition(busyMessage == messages[expected], busyMessage)
            precondition(!(busyMessage + failure.technicalDetails + String(describing: busyWire)).contains("PRIVATE_BUSY_BODY"))
        }

        // Cancellation is lifecycle evidence and URLSession uses this domain
        // code for it. It must not become a network retry or a displayed auth error.
        let urlCancellation = URLError(.cancelled)
        precondition(v3IsAuthCancellation(urlCancellation))
        precondition(v3ClassifyAuthError(urlCancellation) == nil)
        precondition(v3ClassifyAuthError(DeveloperPortalError.userCancelled) == nil)
        let cancelledFailure = CombinedFailure.capture(urlCancellation,
            operation: "signIn", stage: .authentication, id: UUID().uuidString)
        precondition(cancelledFailure.code == .cancelled && cancelledFailure.retryable == false)
        let cfNetworkCancellation = NSError(domain: "kCFErrorDomainCFNetwork",
            code: URLError.Code.cancelled.rawValue)
        precondition(v3IsAuthCancellation(cfNetworkCancellation))
        precondition(v3ClassifyAuthError(cfNetworkCancellation) == nil)
        precondition(CombinedFailure.capture(cfNetworkCancellation,
            operation: "signIn", stage: .authentication, id: UUID().uuidString).code == .cancelled)

        // URL-loading file I/O and other unrecognized URL errors remain an
        // honest auth-stage failure. They carry no network or LocalDevVPN advice.
        for localCode in [URLError.Code.cannotCreateFile, .cannotOpenFile,
                          .cannotWriteToFile, .cannotMoveFile,
                          .cannotCloseFile, .cannotRemoveFile] {
            let localFileError = URLError(localCode)
            precondition(v3ClassifyAuthError(localFileError) == .unknown,
                         "local URL file error is not an auth network failure: \(localCode)")
            let failure = CombinedFailure.capture(localFileError,
                operation: "signIn", stage: .authentication, id: UUID().uuidString)
            precondition(failure.stage == .authentication && failure.safeCause == nil)
            precondition(!failure.recovery.contains("LocalDevVPN"))
            var localWire = failure.wire
            localWire["kind"] = v3ClassifyAuthError(localFileError)!.rawValue
            let localHostMessage = v3HostAuthFailureMessage(from: localWire)
            precondition(localWire["stage"] as? String == CombinedFailure.Stage.authentication.rawValue)
            precondition(localHostMessage ==
                "Sign-in failed before completion. Copy Details to help identify the cause.\nError ID: SS-AUTH-C11-A00")
            precondition(!localHostMessage.contains("required Apple service"))
            precondition(!localHostMessage.contains("LocalDevVPN"))
        }
        let unknownURL = NSError(domain: NSURLErrorDomain, code: -9999)
        precondition(v3ClassifyAuthError(unknownURL) == .unknown)
        let unknownURLFailure = CombinedFailure.capture(unknownURL,
            operation: "signIn", stage: .authentication, id: UUID().uuidString)
        precondition(unknownURLFailure.stage == .authentication && unknownURLFailure.safeCause == nil)
        var unknownWire = unknownURLFailure.wire
        unknownWire["kind"] = V3AuthFailureKind.unknown.rawValue
        precondition(v3HostAuthFailureMessage(from: unknownWire) ==
            "Sign-in failed before completion. Copy Details to help identify the cause.\nError ID: SS-AUTH-C11-A00")

        precondition(v3ClassifyAuthError(NSError(domain: "SideSignErrorDomain", code: 20)) == .unknown)
        precondition(v3ClassifyAuthError(NSError(domain: "ALTServerErrorDomain", code: 20)) == .unknown)

        let id = UUID().uuidString
        let provisioning = CombinedFailure.capture(
            NSError(domain: "SideSignErrorDomain", code: 20),
            operation: "install", stage: .installation, id: id)
        precondition(provisioning.stage == .installation, "provisioning was mislabeled as authentication")

        precondition(V3SignInFailureRoutingPolicy.shouldOpenSignIn(
            stage: .authentication, safeCause: nil),
            "an authentication failure should return the user to credentials")
        precondition(!V3SignInFailureRoutingPolicy.shouldOpenSignIn(
            stage: .authentication, safeCause: .keychainSignOutFailed),
            "a failed sign-out must surface its error without reopening sign-in")
        precondition(!V3SignInFailureRoutingPolicy.shouldOpenSignIn(
            stage: .command, safeCause: nil),
            "non-auth failures must not route to credentials")

        let validPPQ = CombinedFailure.capture(
            NSError(domain: "IdeviceGatewayError", code: 0,
                userInfo: [NSLocalizedDescriptionKey: "ApplicationVerificationFailed: Failed to verify code signature of /Payload/App.app: 0xE8008024 (The provisioning profile is banned.)"]),
            operation: "install", stage: .installation, id: id)
        precondition(validPPQ.stage == .installation &&
                     validPPQ.technicalDetails.contains("installVerdict=profileBanned"))
        precondition(validPPQ.technicalDetails.contains("installVerdict=profileBanned"))

        let unrelatedText = CombinedFailure.capture(
            NSError(domain: "ExampleDomain", code: 20,
                userInfo: [NSLocalizedDescriptionKey: "ApplicationVerificationFailed 0xE8008024"]),
            operation: "refresh", stage: .refreshVerification, id: id)
        precondition(unrelatedText.stage == .refreshVerification)
        precondition(!unrelatedText.technicalDetails.contains("installVerdict="))
        let unrelatedStage = CombinedFailure.capture(
            NSError(domain: "IdeviceGatewayError", code: 0,
                userInfo: [NSLocalizedDescriptionKey: "ApplicationVerificationFailed 0xE8008018"]),
            operation: "install", stage: .command, id: id)
        precondition(unrelatedStage.stage == .command)
        precondition(!unrelatedStage.technicalDetails.contains("installVerdict="))
        print("V3_AUTH_AND_PPQ_CLASSIFICATION_PASS")
    }
}
