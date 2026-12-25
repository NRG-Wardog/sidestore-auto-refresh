// Compiled together with the pinned SideSign request transport and the pinned SideStore
// identity attempt, record storage and retry loop. A scripted URL protocol stands in for
// Apple and an in-memory client for the identity server; no request leaves the process.
import Foundation
import CryptoKit
#if canImport(FoundationNetworking)
import FoundationNetworking
#endif

// MARK: Scripted Apple and identity server

struct AppleAnswer: Error { let code: Int }
struct ServerDown: Error {}

final class Script: @unchecked Sendable {
    static let shared = Script()
    private let lock = NSLock()
    private var identities: [String] = []
    private var steps: [String] = []
    private var rule: @Sendable (String, Int) -> (http: Int, code: Int) = { _, _ in (200, 0) }
    private var serverFailsAt: Int?
    // Runs when the opening reply has arrived, before the attempt looks at it.
    var onOpening: (@Sendable (Int) -> Void)?

    func reset(serverFailsAt: Int? = nil, _ rule: @escaping @Sendable (String, Int) -> (http: Int, code: Int)) {
        lock.withLock { identities = []; steps = []; self.rule = rule; self.serverFailsAt = serverFailsAt }
        onOpening = nil
    }
    // The ordinal of an identity is the order in which it was first used in this scenario.
    private func ordinal(_ identity: String) -> Int {
        if let index = identities.firstIndex(of: identity) { return index + 1 }
        identities.append(identity); return identities.count
    }
    func acquire(_ identity: Data) throws {
        try lock.withLock { if ordinal(identity.base64EncodedString()) == serverFailsAt { throw ServerDown() } }
    }
    func answer(step: String, identity: String) -> (http: Int, code: Int) {
        lock.withLock { steps.append(step); return rule(step, ordinal(identity)) }
    }
    var used: [String] { lock.withLock { identities } }
    func count(_ step: String) -> Int { lock.withLock { steps.filter { $0 == step }.count } }
}

final class ScriptedApple: URLProtocol {
    override class func canInit(with request: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }
    override func startLoading() {
        let (http, code) = Script.shared.answer(step: request.value(forHTTPHeaderField: "X-Test-Step") ?? "",
            identity: request.value(forHTTPHeaderField: "X-Test-Identity") ?? "")
        let body = try! PropertyListSerialization.data(
            fromPropertyList: ["Response": ["Status": ["ec": code, "hsc": code == 0 ? 200 : 433]]], format: .xml, options: 0)
        let response = HTTPURLResponse(url: request.url!, statusCode: http, httpVersion: "HTTP/1.1",
                                       headerFields: ["Content-Type": "text/x-xml-plist"])!
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: body)
        client?.urlProtocolDidFinishLoading(self)
    }
    override func stopLoading() {}
}
enum ILoaderRemoteTransport {
    static func makeSession() -> URLSession {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [ScriptedApple.self]
        return URLSession(configuration: configuration)
    }
}
public actor ILoaderRemoteAnisetteClient {
    public init(endpoint: ILoaderRemoteEndpoint) {}
    public nonisolated func invalidate() {}
    public func fetchProfile() async throws -> ILoaderRemoteProfile {
        ILoaderRemoteProfile(endpoint: .macJkcoxson, clientInfo: "synthetic", userAgent: "synthetic")
    }
    public func fetch(state: ILoaderRemoteState, sim: String?) async throws -> (AnisetteData, ILoaderRemoteState) {
        try Script.shared.acquire(state.identity)
        var next = state
        if next.adiPB == nil { next.adiPB = Data("blob".utf8 + next.identity).base64EncodedString() }
        return (AnisetteData(identity: next.identity, clientInfo: "synthetic"), next)
    }
}

// MARK: Observation types that carry no decision

public struct AnisetteData: Sendable, Equatable {
    struct Context: Sendable, Equatable { var generationBlobInput = Tag.notObserved }
    struct Provenance: Sendable, Equatable { var context = Context() }
    let identity: Data
    var clientInfo: String
    var diagnosticHeaderProvenance = Provenance()
    mutating func markDiagnosticCacheHit(age: TimeInterval, requestedClientInfo: String) {}
    public static func == (left: Self, right: Self) -> Bool { left.identity == right.identity }
}
typealias ALTAnisetteData = AnisetteData
enum Tag { case remote, cacheHit, provider, notObserved; static func classify(_ value: String) -> Self { .remote } }
struct AuthenticationProviderObservation {
    init(mode: Tag, stage: Tag, requestedClientInfoSource: Tag, requestedClientInfoFamily: Tag, adapter: Tag,
         librarySelection: Tag, libraryValidation: Tag, requestedBlobInput: Tag) {}
}
final class AuthenticationDiagnosticTrace: @unchecked Sendable {
    @TaskLocal static var current: AuthenticationDiagnosticTrace?
    func beginProviderObservation(_ observation: AuthenticationProviderObservation) {}
}
enum SideSign { enum AnisetteError: Error { case providerNotReady(String) } }
enum FixtureStage { case primaryProvider }
func v3LoginStage<T>(_ stage: FixtureStage, _ operation: () async throws -> T) async rethrows -> T { try await operation() }

// MARK: In-memory storage under the real record rules

enum KeychainAccess { final class Keychain {} }
struct V3PendingCertificateKeychainClient {
    init(service: String, accessGroup: String) {}
    func getData(_ key: String) throws -> Data? { Keychain.shared.remote[key] }
    func set(_ data: Data, key: String) throws { Keychain.shared.remote[key] = data; Keychain.shared.writes += 1 }
    func remove(_ key: String) throws { Keychain.shared.remote[key] = nil; Keychain.shared.writes += 1 }
}
enum LCEmbeddedSharedKeychain {
    static var installedGroup: String? { "group" }
    static var service: String { "service" }
    static func withSharedTransaction<T>(_ work: () throws -> T) throws -> T { try work() }
    static func authenticationValuesLocked(_ client: KeychainAccess.Keychain) throws -> [String: Data]? {
        guard let saved = Keychain.shared.credentials else { return nil }
        let pairs = [("appleIDEmailAddress", saved.appleIDEmailAddress), ("appleIDPassword", saved.appleIDPassword),
                     ("appleIDAdsid", saved.appleIDAdsid), ("appleIDXcodeToken", saved.appleIDXcodeToken)]
        return Dictionary(uniqueKeysWithValues: pairs.compactMap { key, value in value.map { (key, Data($0.utf8)) } })
    }
}
final class Keychain: @unchecked Sendable {
    static let shared = Keychain()
    let keychain = KeychainAccess.Keychain()
    var remote: [String: Data] = [:]
    var writes = 0
    var credentials: LCEmbeddedAuthenticationSnapshot?
    func authenticationSnapshot() throws -> LCEmbeddedAuthenticationSnapshot? { credentials }
}
final class AuthManager: @unchecked Sendable {
    static let shared = AuthManager()
    var v3IdentityStamp = UUID().uuidString
    var v3IdentityIsStable = true
    func v3BeginIdentityTransition() { v3IdentityIsStable = false; v3IdentityStamp = UUID().uuidString }
    func v3CompleteIdentityTransition() { v3IdentityStamp = UUID().uuidString; v3IdentityIsStable = true }
}
enum V3RemoteRequestLeases {
    static func registerManual(_ context: ILoaderRemoteAuthenticationContext, id: String) {}
    static func removeManual(_ id: String) {}
    static func invalidateManualAttempts() {}
}

// __PRODUCTION_DECLARATIONS__

// MARK: The sign-in operation around the real loop

enum OperationError: Error { case cancelled }
enum FixtureKind: String { case anisetteIdentityRefused, other }
func v3ClassifyAuthError(_ error: Error) -> FixtureKind? {
    (error as? AppleAnswer)?.code == -29004 ? .anisetteIdentityRefused : .other
}
struct ALTAccount { let appleID: String }
struct ALTAppleAPISession { let dsid: String; let authToken: String }
final class V3HeadlessAuthHandler: @unchecked Sendable {
    var notices = 0
    func setTryingNewIdentity(_ trying: Bool) async { precondition(trying); notices += 1 }
}
final class SignInOperation: @unchecked Sendable {
    var v3RequireInteractiveCredentials = true
    var v3ReauthenticateAppleID: String?
    var v3ForceProvisioningRetry = false
    var isCancelled = false
    var log: [String] = []
    let signInHandler: AnyObject = V3HeadlessAuthHandler()
    var v3DiagnosticAttemptClock: V3DiagnosticAttemptClock?
    private let v3RemoteAnisetteLock = NSLock()
    private(set) var v3RemoteAnisetteAttempt: V3RemoteAnisetteAttempt?
    private var v3RemoteAnisetteContext: ILoaderRemoteAuthenticationContext?
    init(_ attempt: V3RemoteAnisetteAttempt?) { v3RemoteAnisetteAttempt = attempt; v3RemoteAnisetteContext = attempt?.context }
    func debugLog(_ text: String) { log.append(text) }
    func cancel() { isCancelled = true; v3RemoteContextSnapshot()?.invalidate() }
    var notices: Int { (signInHandler as! V3HeadlessAuthHandler).notices }

    // One ordinary attempt: opening request, password proof, then the credential commit.
    private func signIn(appleID: String, password: String) async throws -> (ALTAccount, ALTAppleAPISession) {
        guard let remote = v3RemoteContextSnapshot() else { throw AppleAnswer(code: -1) }
        let data = try await remote.fetch()
        await v3DiagnosticAttemptClock?.willAuthenticate()
        for step in ["init", "complete"] {
            var request = URLRequest(url: URL(string: "https://gsa.apple.com/grandslam/GsService2")!)
            request.httpMethod = "POST"
            request.setValue(step, forHTTPHeaderField: "X-Test-Step")
            request.setValue(data.identity.base64EncodedString(), forHTTPHeaderField: "X-Test-Identity")
            request.httpBody = try PropertyListSerialization.data(fromPropertyList: ["Request": ["o": step]], format: .xml, options: 0)
            let (body, response) = try await OwnedODAAuthentication.data(for: request, legacySession: remote.session, remoteSelected: true)
            if step == "init" { Script.shared.onOpening?(Script.shared.count("init")) }
            guard (response as? HTTPURLResponse)?.statusCode == 200 else { throw AppleAnswer(code: -29004) }
            let root = try PropertyListSerialization.propertyList(from: body, format: nil) as! [String: [String: [String: Int]]]
            let code = root["Response"]!["Status"]!["ec"]!
            if code != 0 { throw AppleAnswer(code: code) }
        }
        try remote.checkActive()
        try installCredentials(appleID, password)
        v3RemoteAnisetteAttempt?.authorization?.adoptOwnedTransition(appleID: appleID, dsid: "dsid", token: "token")
        return (ALTAccount(appleID: appleID), ALTAppleAPISession(dsid: "dsid", authToken: "token"))
    }

    // __PRODUCTION_OPERATION__

    func run() async throws { _ = try await replacingRefusedIdentities { try await self.signIn(appleID: "a@example.invalid", password: "secret") } }
}
func installCredentials(_ appleID: String, _ password: String) throws {
    AuthManager.shared.v3BeginIdentityTransition()
    defer { AuthManager.shared.v3CompleteIdentityTransition() }
    let credentials = LCEmbeddedAuthenticationSnapshot(appleIDEmailAddress: appleID, appleIDPassword: password,
                                                       appleIDAdsid: "dsid", appleIDXcodeToken: "token")
    Keychain.shared.credentials = credentials
    Keychain.shared.remote["mac-jkcoxson-route-v1"] = try V3RemoteRouteMarker(mode: .pendingRemote,
        binding: V3RemoteIdentityContinuity.binding(credentials)).encoded
}

// MARK: Scenarios

let identityKey = "mac-jkcoxson-v1"
func savedRecord() throws -> V3RemoteIdentityRecord? { try Keychain.shared.remoteIdentityRecord() }
func check(_ condition: Bool, _ label: String) { precondition(condition, label) }
func fresh(saved: Bool) throws -> Data? {
    Keychain.shared.remote = [:]; Keychain.shared.credentials = nil; Keychain.shared.writes = 0
    AuthManager.shared.v3CompleteIdentityTransition()
    guard saved else { return nil }
    let record = V3RemoteIdentityRecord(schemaVersion: 1, identityID: UUID().uuidString,
        endpoint: V3RemoteIdentityRecord.allowedEndpoint, identity: Data(repeating: 7, count: 16),
        adiPB: Data("saved".utf8).base64EncodedString(), routeBinding: nil)
    try V3RemoteIdentityRecordIO.write(record, replacing: nil,
        load: { Keychain.shared.remote[identityKey] }, save: { Keychain.shared.remote[identityKey] = $0 })
    return Keychain.shared.remote[identityKey]
}
func failure(_ operation: SignInOperation) async -> Error? {
    do { try await operation.run(); return nil } catch { return error }
}
func code(_ error: Error?) -> Int? { (error as? AppleAnswer)?.code }
func remote(_ state: V3RemoteIdentityError, _ label: String, _ work: () throws -> Void) {
    do { try work(); preconditionFailure(label) }
    catch let error as V3RemoteIdentityError { precondition(error == state, label) }
    catch { preconditionFailure(label) }
}

@main struct RemoteIdentityRetryTests {
    static func main() async throws {
        // 1. Nothing saved: three refusals, the fourth identity signs in. One password proof in all.
        _ = try fresh(saved: false)
        Script.shared.reset { step, number in (200, step == "init" && number < 4 ? -29004 : 0) }
        var operation = SignInOperation(try V3RemoteIdentityContinuity.manualAttempt())
        try await operation.run()
        check(Script.shared.used.count == 4 && Set(Script.shared.used).count == 4, "four different identities")
        check(Script.shared.count("init") == 4 && Script.shared.count("complete") == 1, "one password proof")
        check(operation.notices == 3 && operation.log.count == 3, "progress is reported")
        check(operation.log.allSatisfy { !$0.contains("example") && !$0.contains("secret") }, "log carries no account data")
        check(try savedRecord() == nil, "nothing is saved before the sign-in is committed")
        var handoff = try await operation.v3RemoteAnisetteAttempt!.handoff()
        try V3RemoteIdentityContinuity.commit(handoff, credentials: Keychain.shared.credentials!)
        check(try savedRecord()?.identity.base64EncodedString() == Script.shared.used[3], "the accepted identity is saved")
        check(try V3RemoteIdentityContinuity.admittedRecord()?.identityID == handoff.identityID, "refresh may use it")

        // 2. The accepted identity is reused: the next sign-in makes no new one.
        Script.shared.reset { _, _ in (200, 0) }
        operation = SignInOperation(try V3RemoteIdentityContinuity.manualAttempt())
        let keptID = try savedRecord()!.identityID
        try await operation.run()
        handoff = try await operation.v3RemoteAnisetteAttempt!.handoff()
        try V3RemoteIdentityContinuity.commit(handoff, credentials: Keychain.shared.credentials!)
        check(try savedRecord()?.identityID == keptID && operation.notices == 0, "a saved identity stays")

        // 3. A saved identity Apple refuses is replaced only by one that completed the sign-in.
        let saved = try fresh(saved: true)
        Script.shared.reset { step, number in (200, step == "init" && number < 3 ? -29004 : 0) }
        operation = SignInOperation(try V3RemoteIdentityContinuity.manualAttempt())
        try await operation.run()
        check(Script.shared.used.count == 3, "saved identity first, then new ones")
        check(Script.shared.used[0] == Data(repeating: 7, count: 16).base64EncodedString(), "the saved one is tried first")
        check(Keychain.shared.remote[identityKey] == saved, "the saved identity is untouched until the commit")
        handoff = try await operation.v3RemoteAnisetteAttempt!.handoff()
        try V3RemoteIdentityContinuity.commit(handoff, credentials: Keychain.shared.credentials!)
        check(try savedRecord()?.identity.base64EncodedString() == Script.shared.used[2], "then it is replaced")

        // 4. Apple refuses every identity: twenty at most, no password proof, nothing changed.
        let before = try fresh(saved: true)
        Script.shared.reset { _, _ in (200, -29004) }
        operation = SignInOperation(try V3RemoteIdentityContinuity.manualAttempt())
        check(code(await failure(operation)) == -29004, "the refusal is reported")
        check(Script.shared.used.count == 20 && Script.shared.count("init") == 20, "twenty identities at most")
        check(Script.shared.count("complete") == 0, "no password proof")
        check(Keychain.shared.remote[identityKey] == before && Keychain.shared.credentials == nil
              && Keychain.shared.writes == 0, "saved identity and account untouched")

        // 5. Any other answer ends the attempt at once.
        for answer in [-20970, -22406, -20209, -22411, -29005, 29004] {
            _ = try fresh(saved: false)
            Script.shared.reset { _, _ in (200, answer) }
            operation = SignInOperation(try V3RemoteIdentityContinuity.manualAttempt())
            check(code(await failure(operation)) == answer && Script.shared.count("init") == 1, "no retry for \(answer)")
        }
        // The same number after the password proof, or outside a normal reply, is not that refusal.
        _ = try fresh(saved: false)
        Script.shared.reset { step, _ in (200, step == "complete" ? -29004 : 0) }
        operation = SignInOperation(try V3RemoteIdentityContinuity.manualAttempt())
        check(code(await failure(operation)) == -29004 && Script.shared.count("complete") == 1
              && Script.shared.used.count == 1, "never repeated after a password proof")
        _ = try fresh(saved: false)
        Script.shared.reset { _, _ in (500, -29004) }
        operation = SignInOperation(try V3RemoteIdentityContinuity.manualAttempt())
        check(code(await failure(operation)) == -29004 && Script.shared.used.count == 1, "not without a normal reply")

        // 6. Only a sign-in the person started.
        for configure in [{ (o: SignInOperation) in o.v3RequireInteractiveCredentials = false },
                          { $0.v3ReauthenticateAppleID = "a@example.invalid" }, { $0.v3ForceProvisioningRetry = true }] {
            _ = try fresh(saved: false)
            Script.shared.reset { _, _ in (200, -29004) }
            operation = SignInOperation(try V3RemoteIdentityContinuity.manualAttempt()); configure(operation)
            check(code(await failure(operation)) == -29004 && Script.shared.used.count == 1, "only interactive sign-in")
        }
        // Refresh and continuation attempts cannot make a new identity at all.
        _ = try fresh(saved: true)
        remote(.manualSignInRequired, "a refresh attempt never rotates") {
            _ = try V3RemoteAnisetteAttempt(record: try savedRecord(), mayProvision: false,
                authorization: V3RemoteAttemptAuthorization(previous: try savedRecord())).withNewIdentity()
        }
        remote(.manualSignInRequired, "a lease never rotates") {
            _ = try V3RemoteAnisetteAttempt(record: try savedRecord()).withNewIdentity()
        }

        // 7. Cancelling stops before the next identity.
        _ = try fresh(saved: false)
        Script.shared.reset { _, _ in (200, -29004) }
        let cancelled = SignInOperation(try V3RemoteIdentityContinuity.manualAttempt())
        Script.shared.onOpening = { if $0 == 3 { cancelled.cancel() } }
        check(await failure(cancelled) != nil && Script.shared.used.count == 3, "cancel stops the attempts")
        // Another account change does too.
        _ = try fresh(saved: false)
        Script.shared.reset { _, _ in (200, -29004) }
        operation = SignInOperation(try V3RemoteIdentityContinuity.manualAttempt())
        Script.shared.onOpening = { if $0 == 2 { AuthManager.shared.v3CompleteIdentityTransition() } }
        check(await failure(operation) != nil && Script.shared.used.count == 2, "an account change stops the attempts")

        // 8. The identity server failing is its own error, not another try.
        let kept = try fresh(saved: true)
        Script.shared.reset(serverFailsAt: 2) { _, _ in (200, -29004) }
        operation = SignInOperation(try V3RemoteIdentityContinuity.manualAttempt())
        check(await failure(operation) is ServerDown && Script.shared.count("init") == 1, "server failure surfaces")
        check(Keychain.shared.remote[identityKey] == kept, "saved identity untouched")

        // 9. A reset during the sign-in wins over the new identity.
        _ = try fresh(saved: true)
        Script.shared.reset { step, number in (200, step == "init" && number < 2 ? -29004 : 0) }
        operation = SignInOperation(try V3RemoteIdentityContinuity.manualAttempt())
        try await operation.run()
        let late = try await operation.v3RemoteAnisetteAttempt!.handoff()
        try V3RemoteIdentityContinuity.resetExplicitly()
        remote(.stateChanged, "a reset is not undone") {
            try V3RemoteIdentityContinuity.commit(late, credentials: Keychain.shared.credentials!)
        }
        check(try savedRecord() == nil, "the reset stays")

        // 10. Storage: rotation needs the explicit flag and a really different identity.
        _ = try fresh(saved: true)
        let old = try savedRecord()!
        func write(_ next: V3RemoteIdentityRecord, _ rotating: Bool) throws {
            try V3RemoteIdentityRecordIO.write(next, replacing: old, rotatingRefused: rotating,
                load: { Keychain.shared.remote[identityKey] }, save: { Keychain.shared.remote[identityKey] = $0 })
        }
        func record(_ id: String, _ identity: UInt8) -> V3RemoteIdentityRecord {
            V3RemoteIdentityRecord(schemaVersion: 1, identityID: id, endpoint: old.endpoint,
                identity: Data(repeating: identity, count: 16), adiPB: old.adiPB, routeBinding: nil)
        }
        remote(.stateChanged, "no silent rotation") { try write(record(UUID().uuidString, 9), false) }
        remote(.stateChanged, "same record id") { try write(record(old.identityID, 9), true) }
        remote(.stateChanged, "same identity") { try write(record(UUID().uuidString, 7), true) }
        check(try savedRecord() == old, "refused writes change nothing")

        // 11. The limits themselves.
        var budget = V3RemoteIdentityRetryBudget(startedAt: 100)
        check(budget.admitAnother(at: 279.9) && !budget.admitAnother(at: 280), "three minutes")
        check(!budget.admitAnother(at: 99) && !budget.admitAnother(at: .nan) && budget.identities == 2, "broken clock")
        for _ in 0..<40 { _ = budget.admitAnother(at: 101) }
        check(budget.identities == 20, "twenty")

        // 12. With an ordered provider list, each identity gets its own time and clean request state.
        let clock = V3DiagnosticAttemptClock()
        await clock.willAuthenticate(); await clock.identityRefused()
        let restarted = await clock.appleRequestStarted, expired = await clock.expired()
        check(!restarted && !expired, "a refusal is a definite answer")
        _ = try fresh(saved: false)
        Script.shared.reset { step, number in (200, step == "init" && number < 3 ? -29004 : 0) }
        operation = SignInOperation(try V3RemoteIdentityContinuity.manualAttempt())
        operation.v3DiagnosticAttemptClock = clock
        try await operation.run()
        let started = await clock.appleRequestStarted
        check(started && Script.shared.used.count == 3, "the accepted attempt counts as started")

        print("V3_REMOTE_IDENTITY_RETRY PASS")
    }
}
