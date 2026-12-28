// Compiled together with the pinned SideSign request transport and the pinned SideStore
// identity attempt, record storage, retry loop, computer file import and sign-in report. A
// scripted URL protocol stands in for Apple and an in-memory client for the identity server;
// no request leaves the process.
import Foundation
import CryptoKit
#if canImport(FoundationNetworking)
import FoundationNetworking
#endif

// MARK: Scripted Apple and identity server

enum ServerError: Error { case underlyingError(code: Int, message: String), invalidResponseFormat(httpStatus: Int) }
struct ServerDown: Error {}
let serverMac = "<Mac15,7> <macOS;27.0;26A5378j> <com.apple.AuthKit/1 (com.apple.akd/1.0)>"
let serverMacForApple = "<Mac15,7> <Mac OS X;27.0;26A5378j> <com.apple.AuthKit/1 (com.apple.akd/1.0)>"
let computerMac = "<MacBookPro17,1> <Mac OS X;27.2.1;26B131> <com.apple.AuthKit/1 (com.apple.akd/1.0)>"

final class Script: @unchecked Sendable {
    typealias Rule = @Sendable (String, Int) -> (http: Int, code: Int) // HTTP 0: the connection breaks, -1: no answer in time, -2: the socket fails.
    static let shared = Script()
    private let lock = NSLock()
    private var identities: [String] = []
    private var steps: [String] = []
    private var macs: [String] = []
    private var rule: Rule = { _, _ in (200, 0) }
    private var serverError: @Sendable (Int) -> Error? = { _ in nil }
    private var rejected = Data()
    private var rejection: Error = ILoaderRemoteError.reprovisionRequired
    private var lost: [Int: Int] = [:]
    private(set) var made = 0
    private(set) var profileRequests = 0
    private(set) var headerRequests = 0
    private(set) var madeAt: [TimeInterval] = []
    // Runs when the opening reply has arrived, before the attempt looks at it.
    var onOpening: (@Sendable (Int) -> Void)?
    // Runs before the server answers about an identity it has been given.
    var onUse: (@Sendable () -> Void)?

    // `serverError` gets the number of the new identity; `rejected` is one the server no longer takes,
    // or answers with another `rejection`; `lost` tells for the number of an identity how often the
    // connection breaks before Apple's first answer.
    func reset(serverError: @escaping @Sendable (Int) -> Error? = { _ in nil }, rejected: Data = Data(),
               rejection: Error = ILoaderRemoteError.reprovisionRequired, lost: [Int: Int] = [:], _ rule: @escaping Rule) {
        lock.withLock {
            identities = []; steps = []; macs = []; made = 0; profileRequests = 0; headerRequests = 0; madeAt = []
            self.rule = rule; self.serverError = serverError; self.rejected = rejected; self.rejection = rejection; self.lost = lost
        }
        onOpening = nil; onUse = nil
    }
    func provision() throws {
        try lock.withLock {
            made += 1; madeAt.append(ProcessInfo.processInfo.systemUptime)
            if let error = serverError(made) { throw error }
        }
    }
    func use(_ identity: Data) throws {
        onUse?()
        try lock.withLock { headerRequests += 1; if identity == rejected { throw rejection } }
    }
    func noteProfileRequest() { lock.withLock { profileRequests += 1 } }
    // The number of an identity is the order in which Apple first saw it in this scenario.
    func answer(step: String, identity: String, mac: String) -> (http: Int, code: Int) {
        lock.withLock {
            steps.append(step); macs.append(mac)
            if !identities.contains(identity) { identities.append(identity) }
            let number = identities.firstIndex(of: identity)! + 1
            if step == "init", let left = lost[number], left > 0 { lost[number] = left - 1; return (0, 0) }
            return rule(step, number)
        }
    }
    var used: [String] { lock.withLock { identities } }
    var shownMacs: Set<String> { lock.withLock { Set(macs) } }
    func count(_ step: String) -> Int { lock.withLock { steps.filter { $0 == step }.count } }
}

final class ScriptedApple: URLProtocol {
    override class func canInit(with request: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }
    override func startLoading() {
        func header(_ name: String) -> String { request.value(forHTTPHeaderField: name) ?? "" }
        let (http, code) = Script.shared.answer(step: header("X-Test-Step"), identity: header("X-Test-Identity"),
                                                mac: header("X-Mme-Client-Info"))
        guard http > 0 else {
            client?.urlProtocol(self, didFailWithError: http == -2 ? POSIXError(.ECONNABORTED) : URLError(http == 0 ? .networkConnectionLost : .timedOut))
            return
        }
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
    private let known: ILoaderRemoteProfile?
    public init(endpoint: ILoaderRemoteEndpoint, acquisitionTimeoutNanoseconds: UInt64 = 0, profile: ILoaderRemoteProfile? = nil) {
        known = profile
    }
    public nonisolated func invalidate() {}
    public func fetchProfile() async throws -> ILoaderRemoteProfile {
        if let known { return known }
        Script.shared.noteProfileRequest()
        return try .describing(clientInfo: serverMac, userAgent: "akd/1.0", endpoint: .macJkcoxson)
    }
    public func fetch(state: ILoaderRemoteState, sim: String?) async throws -> (AnisetteData, ILoaderRemoteState) {
        var next = state
        if next.adiPB == nil {
            try Script.shared.provision()
            next.adiPB = Data("blob".utf8 + next.identity).base64EncodedString()
        } else { try Script.shared.use(state.identity) }
        return (AnisetteData(identity: next.identity, clientInfo: next.profile.clientInfo), next)
    }
    // __PRODUCTION_PROFILE_RULES__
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
final class LoginDiagnosticTrace: @unchecked Sendable { @TaskLocal static var current: LoginDiagnosticTrace? }
enum SideSign { enum AnisetteError: Error { case providerNotReady(String) } }
enum FixtureStage { case primaryProvider }
func v3LoginStage<T>(_ stage: FixtureStage, _ operation: () async throws -> T) async rethrows -> T { try await operation() }
final class Log: @unchecked Sendable {
    static let shared = Log()
    private let lock = NSLock()
    private var lines: [String] = []
    func add(_ line: String) { lock.withLock { lines.append(line) } }
    var all: [String] { lock.withLock { lines } }
}
func debugLog(_ message: String) { Log.shared.add(message) }

// MARK: In-memory storage under the real record rules

enum KeychainAccess { final class Keychain {} }
struct V3PendingCertificateKeychainClient {
    init(service: String, accessGroup: String) {}
    func getData(_ key: String) throws -> Data? { Keychain.shared.remote[key] }
    func set(_ data: Data, key: String) throws {
        if Keychain.shared.refusesWrites || Keychain.shared.refusedKey == key { throw ServerDown() }
        Keychain.shared.remote[key] = data; Keychain.shared.writes += 1
    }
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
    var refusesWrites = false
    var refusedKey: String?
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

// MARK: SideStore's Documents folder. The real bounded reader needs Darwin and has its own suite.

let documents = FileManager.default.temporaryDirectory.appendingPathComponent("ssa-identity-" + UUID().uuidString)
extension FileManager { var documentsDirectory: URL { documents } }
struct V3PlacedPairingDirectory {
    let root: URL
    init(root: URL) throws { self.root = root }
    func read(_ name: String) throws -> (data: Data, size: Int)? {
        guard let data = FileManager.default.contents(atPath: root.appendingPathComponent(name).path) else { return nil }
        return (data, data.count)
    }
}

// __PRODUCTION_DECLARATIONS__

// MARK: The sign-in operation around the real loop

enum OperationError: Error { case cancelled }
// The app's own classification has its own suite. This one knows what is thrown here, by the real kinds.
func v3ClassifyAuthError(_ error: Error) -> V3AuthFailureKind? {
    if error is CancellationError || (error as? URLError)?.code == .cancelled { return nil }
    if error is ILoaderRemoteError { return .anisette }
    if error is URLError { return .network }
    if case .invalidResponseFormat(let status)? = error as? ServerError { return status == 429 ? .rateLimited : status >= 500 ? .serviceUnavailable : .unknown }
    switch code(error) {
    case -29004: return .anisetteIdentityRefused
    case -20970: return .signInRefusedBeforePassword
    case -22411: return .rateLimited
    case -22406: return .invalidCredentials
    default: return .unknown
    }
}
func v3AccountUnderlyingError(_ error: Error) -> Error { error }
struct ALTAccount { let appleID: String }
struct ALTAppleAPISession { let dsid: String; let authToken: String }
@MainActor final class V3HeadlessRuntime { static let shared = V3HeadlessRuntime(); let auth = V3AuthCenter() }
@MainActor final class V3AuthCenter {
    struct Session { var signInReport = SignInReport() }
    var sessions = ["session": Session()]
    // __PRODUCTION_REPORT__
}
@MainActor final class V3HeadlessAuthHandler {
    let sessionID = "session"
    private func center() throws -> V3AuthCenter { V3HeadlessRuntime.shared.auth }
    // __PRODUCTION_REPORTING__
}
final class SignInOperation: @unchecked Sendable {
    var v3RequireInteractiveCredentials = true
    var v3ReauthenticateAppleID: String?
    var v3ForceProvisioningRetry = false
    var isCancelled = false
    var failsAfterProof: Error?
    let signInHandler: AnyObject
    var v3DiagnosticAttemptClock: V3DiagnosticAttemptClock?
    private let v3RemoteAnisetteLock = NSLock()
    private(set) var v3RemoteAnisetteAttempt: V3RemoteAnisetteAttempt?
    private var v3RemoteAnisetteContext: ILoaderRemoteAuthenticationContext?
    @MainActor init(_ attempt: V3RemoteAnisetteAttempt?) {
        signInHandler = V3HeadlessAuthHandler()
        v3RemoteAnisetteAttempt = attempt; v3RemoteAnisetteContext = attempt?.context
    }
    func debugLog(_ text: String) { Log.shared.add(text) }
    func cancel() { isCancelled = true; v3RemoteContextSnapshot()?.invalidate() }

    // One ordinary attempt: opening request, password proof, then the credential commit.
    private func signIn(appleID: String, password: String) async throws -> (ALTAccount, ALTAppleAPISession) {
        let remote = v3RemoteContextSnapshot()
        await v3SignInHandler?.signInReached(.prepare)
        let data = try await remote?.fetch() ?? AnisetteData(identity: Data("on this device".utf8), clientInfo: computerMac)
        await v3SignInHandler?.signInReached(.opening)
        await v3DiagnosticAttemptClock?.willAuthenticate()
        for step in ["init", "complete"] {
            var request = URLRequest(url: URL(string: "https://gsa.apple.com/grandslam/GsService2")!)
            request.httpMethod = "POST"
            request.setValue(step, forHTTPHeaderField: "X-Test-Step")
            request.setValue(data.identity.base64EncodedString(), forHTTPHeaderField: "X-Test-Identity")
            request.setValue(data.clientInfo, forHTTPHeaderField: "X-Mme-Client-Info")
            request.httpBody = try PropertyListSerialization.data(fromPropertyList: ["Request": ["o": step]], format: .xml, options: 0)
            let (body, response) = try await ILoaderRemoteAuthentication.$current.withValue(remote) {
                try await OwnedODAAuthentication.data(for: request, legacySession: remote?.session ?? ILoaderRemoteTransport.makeSession(),
                                                      remoteSelected: remote != nil)
            }
            if step == "init" { Script.shared.onOpening?(Script.shared.count("init")) }
            let status = (response as! HTTPURLResponse).statusCode
            guard status == 200 else { throw ServerError.invalidResponseFormat(httpStatus: status) }
            let root = try PropertyListSerialization.propertyList(from: body, format: nil) as! [String: [String: [String: Int]]]
            let code = root["Response"]!["Status"]!["ec"]!
            if code != 0 { throw apple(code) }
        }
        if let failsAfterProof { throw failsAfterProof }
        guard let remote else { return (ALTAccount(appleID: appleID), ALTAppleAPISession(dsid: "dsid", authToken: "token")) }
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

final class Counter: @unchecked Sendable {
    private let lock = NSLock()
    private var value = 0
    func next() -> Int { lock.withLock { value += 1; return value } }
}
let identityKey = "mac-jkcoxson-v1", keptKey = "mac-jkcoxson-kept-v1", savedMacKey = "mac-jkcoxson-saved-mac-v1"
let savedIdentity = Data(repeating: 7, count: 16)
func savedRecord() throws -> V3RemoteIdentityRecord? { try Keychain.shared.remoteIdentityRecord() }
func kept() throws -> V3KeptRemoteIdentity? { try Keychain.shared.keptRemoteIdentity() }
func check(_ condition: Bool, _ label: String) { precondition(condition, label) }
func fresh(saved: Bool) throws -> Data? {
    Keychain.shared.remote = [:]; Keychain.shared.credentials = nil; Keychain.shared.writes = 0
    AuthManager.shared.v3CompleteIdentityTransition()
    guard saved else { return nil }
    let record = V3RemoteIdentityRecord(schemaVersion: 1, identityID: UUID().uuidString,
        endpoint: V3RemoteIdentityRecord.allowedEndpoint, identity: savedIdentity,
        adiPB: Data("saved".utf8).base64EncodedString(), routeBinding: nil)
    try V3RemoteIdentityRecordIO.write(record, replacing: nil,
        load: { Keychain.shared.remote[identityKey] }, save: { Keychain.shared.remote[identityKey] = $0 })
    return Keychain.shared.remote[identityKey]
}
func failure(_ operation: SignInOperation) async -> Error? {
    do { try await operation.run(); return nil } catch { return error }
}
func apple(_ code: Int) -> ServerError { .underlyingError(code: code, message: "") }
func code(_ error: Error?) -> Int? {
    guard case .underlyingError(let code, _)? = error as? ServerError else { return nil }
    return code
}
func http(_ error: Error?) -> Int? {
    guard case .invalidResponseFormat(let status)? = error as? ServerError else { return nil }
    return status
}
func remote(_ state: V3RemoteIdentityError, _ label: String, _ work: () throws -> Void) {
    do { try work(); preconditionFailure(label) }
    catch let error as V3RemoteIdentityError { precondition(error == state, label) }
    catch { preconditionFailure(label) }
}
func commit(_ operation: SignInOperation) async throws {
    let handoff = try await operation.v3RemoteAnisetteAttempt!.handoff()
    try V3RemoteIdentityContinuity.commit(handoff, credentials: Keychain.shared.credentials!)
}

@main struct RemoteIdentityRetryTests {
    @MainActor static func start() throws -> SignInOperation { SignInOperation(try V3RemoteIdentityContinuity.manualAttempt()) }
    @MainActor static func first() -> String { report()["first"] as? String ?? "" }
    @MainActor static func last() -> String { report()["current"] as? String ?? "" }
    // What the host is told, checked against the only keys it may contain.
    @MainActor static func report(_ now: TimeInterval = ProcessInfo.processInfo.systemUptime) -> [String: Any] {
        let wire = V3HeadlessRuntime.shared.auth.sessions["session"]!.signInReport.wire(at: now) ?? [:]
        let allowed: Set = ["version", "step", "seconds", "tries", "limit", "first", "current", "refused", "serverFailures"]
        check(Set(wire.keys).isSubset(of: allowed) && PropertyListSerialization.propertyList(wire, isValidFor: .binary), "report keys")
        let read = V3SignInReport(wire)
        check(read?.step.rawValue == wire["step"] as? Int && read?.search?.refused == wire["refused"] as? Int, "the host reads the same")
        return wire
    }
    @MainActor static func reported(_ key: String) -> Int { report()[key] as? Int ?? -1 }

    @MainActor static func main() async throws {
        try FileManager.default.createDirectory(at: documents, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: documents) }
        try await search()
        try await limitsAndRules()
        try await keptIdentity()
        try await neverInTheWay()
        try await fromComputer()
        hostReport()
        check(Log.shared.all.allSatisfy { !$0.contains("example") && !$0.contains("secret") && !$0.contains("blob") }, "log carries no account data")
        print("V3_REMOTE_IDENTITY_RETRY PASS")
    }

    @MainActor static func search() async throws {
        // 1. Nothing saved: three refusals, the fourth identity signs in. One password proof in all.
        _ = try fresh(saved: false)
        Script.shared.reset { step, number in (200, step == "init" && number < 4 ? -29004 : 0) }
        var operation = try start()
        try await operation.run()
        check(Script.shared.used.count == 4 && Set(Script.shared.used).count == 4, "four different identities")
        check(Script.shared.count("init") == 4 && Script.shared.count("complete") == 1, "one password proof")
        check(Script.shared.made <= 7 && Script.shared.profileRequests == 1, "a few made ahead, the server's Mac asked once")
        check(reported("tries") == 4 && reported("refused") == 3 && reported("limit") == 200 && reported("step") == 3
              && report()["first"] as? String == "new" && report()["current"] as? String == "new", "progress is reported")
        check(try savedRecord() == nil, "nothing is saved before the sign-in is committed")
        try await commit(operation)
        check(try savedRecord()?.identity.base64EncodedString() == Script.shared.used[3], "the accepted identity is saved")
        check(try V3RemoteIdentityContinuity.admittedRecord()?.identity == savedRecord()?.identity, "refresh may use it")

        // 2. The accepted identity is reused: the next sign-in makes no new one.
        Script.shared.reset { _, _ in (200, 0) }
        operation = try start()
        let savedID = try savedRecord()!.identityID
        try await operation.run()
        try await commit(operation)
        check(try savedRecord()?.identityID == savedID && Script.shared.made == 0 && reported("tries") == 1
              && report()["first"] as? String == "saved", "a saved identity stays")

        // 3. A saved identity Apple refuses is replaced only by one that completed the sign-in.
        let saved = try fresh(saved: true)
        Script.shared.reset { step, number in (200, step == "init" && number < 3 ? -29004 : 0) }
        operation = try start()
        try await operation.run()
        check(Script.shared.used.count == 3, "saved identity first, then new ones")
        check(Script.shared.used[0] == savedIdentity.base64EncodedString(), "the saved one is tried first")
        check(Keychain.shared.remote[identityKey] == saved, "the saved identity is untouched until the commit")
        check(report()["first"] as? String == "saved" && report()["current"] as? String == "new", "the report names both")
        try await commit(operation)
        check(try savedRecord()?.identity.base64EncodedString() == Script.shared.used[2], "then it is replaced")

        // 4. Apple refuses every identity: two hundred at most, no password proof, nothing changed.
        let before = try fresh(saved: true)
        Script.shared.reset { _, _ in (200, -29004) }
        operation = try start()
        check(code(await failure(operation)) == -29004, "the refusal is reported")
        check(Script.shared.used.count == 200 && Script.shared.count("init") == 200, "two hundred identities at most")
        check(Script.shared.made == 199, "never more made than used")
        check(Script.shared.count("complete") == 0 && reported("step") == 2 && reported("refused") == 200, "no password proof")
        check(Keychain.shared.remote[identityKey] == before && Keychain.shared.credentials == nil
              && Keychain.shared.writes == 0, "saved identity and account untouched")

        // 5. Any other answer ends the attempt at once.
        for answer in [-20970, -22406, -20209, -22411, -29005, 29004] {
            _ = try fresh(saved: false)
            Script.shared.reset { _, _ in (200, answer) }
            operation = try start()
            check(code(await failure(operation)) == answer && Script.shared.count("init") == 1, "no retry for \(answer)")
            check(try kept() == nil && Script.shared.made == 1, "only an accepted identity is kept")
        }
        // The same number after the password proof, or outside a normal reply, is not that refusal.
        _ = try fresh(saved: false)
        Script.shared.reset { step, _ in (200, step == "complete" ? -29004 : 0) }
        operation = try start()
        check(code(await failure(operation)) == -29004 && Script.shared.count("complete") == 1
              && Script.shared.used.count == 1, "never repeated after a password proof")
        _ = try fresh(saved: false)
        Script.shared.reset { _, _ in (403, -29004) }
        operation = try start()
        check(http(await failure(operation)) == 403 && Script.shared.count("init") == 1, "not without a normal reply")

        // 6. Only a sign-in the person started.
        for configure in [{ (o: SignInOperation) in o.v3RequireInteractiveCredentials = false },
                          { $0.v3ReauthenticateAppleID = "a@example.invalid" }, { $0.v3ForceProvisioningRetry = true }] {
            _ = try fresh(saved: false)
            Script.shared.reset { _, _ in (200, -29004) }
            operation = try start(); configure(operation)
            check(code(await failure(operation)) == -29004 && Script.shared.used.count == 1 && Script.shared.made == 1, "only interactive sign-in")
        }
        // On-Device and a configured server have no other identity to go on with. Whoever tries them in
        // order brings the record of the opening and reads there whether a password proof was sent.
        let untouched = try fresh(saved: true)
        for (step, answer, proof) in [("init", -22410, false), ("init", -29004, false), ("complete", -22406, true), ("complete", 0, true)] {
            Script.shared.reset { $1 == 1 && $0 == step ? (200, answer) : (200, 0) }
            operation = SignInOperation(nil)
            let record = GrandSlamOpeningRecord()
            let ended = await GrandSlamOpeningRecord.$current.withValue(record) { await failure(operation) }
            check(code(ended) == (answer == 0 ? nil : answer) && (ended == nil) == (answer == 0), "the answer to \(step) stays")
            check(record.proofSent == proof && Script.shared.count("complete") == (proof ? 1 : 0), "a proof after \(step) \(answer)")
            check(Script.shared.count("init") == 1 && Script.shared.made == 0 && Script.shared.headerRequests == 0, "asked once, nothing made")
        }
        check(Keychain.shared.remote[identityKey] == untouched && Keychain.shared.writes == 0, "the saved Remote Mac identity is left alone")
        // Without such a record the steps on the page still move on.
        Script.shared.reset { _, _ in (200, 0) }
        operation = SignInOperation(nil)
        check(await failure(operation) == nil && reported("step") == 3, "the page reaches the password step")
        // Refresh and continuation attempts cannot take another identity at all.
        _ = try fresh(saved: true)
        remote(.manualSignInRequired, "a refresh attempt never rotates") {
            _ = try V3RemoteAnisetteAttempt(record: try savedRecord(), mayProvision: false,
                authorization: V3RemoteAttemptAuthorization(previous: try savedRecord())).replaced(by: .saved(nil))
        }
        remote(.manualSignInRequired, "a lease never rotates") {
            _ = try V3RemoteAnisetteAttempt(record: try savedRecord()).replaced(by: .saved(nil))
        }
    }

    @MainActor static func limitsAndRules() async throws {
        // 7. Cancelling stops before the next identity.
        _ = try fresh(saved: false)
        Script.shared.reset { _, _ in (200, -29004) }
        let cancelled = try start()
        Script.shared.onOpening = { if $0 == 3 { cancelled.cancel() } }
        check(await failure(cancelled) != nil && Script.shared.used.count == 3, "cancel stops the attempts")
        // Another account change does too.
        _ = try fresh(saved: false)
        Script.shared.reset { _, _ in (200, -29004) }
        var operation = try start()
        Script.shared.onOpening = { if $0 == 2 { AuthManager.shared.v3CompleteIdentityTransition() } }
        check(await failure(operation) != nil && Script.shared.used.count == 2, "an account change stops the attempts")
        // Cancelled just after Apple let the identity in: the ended session sends no password proof.
        _ = try fresh(saved: false)
        Script.shared.reset { _, _ in (200, 0) }
        let accepted = try start()
        Script.shared.onOpening = { _ in accepted.cancel() }
        check(await failure(accepted) != nil && Script.shared.count("init") == 1 && Script.shared.count("complete") == 0, "nothing is sent after a cancel")

        // 8. The server skipping one identity costs nothing but that one.
        _ = try fresh(saved: false)
        Script.shared.reset(serverError: { $0 == 2 ? ServerDown() : nil }) { step, number in (200, step == "init" && number < 5 ? -29004 : 0) }
        operation = try start()
        try await operation.run()
        check(Script.shared.used.count == 5 && reported("serverFailures") == 1, "one server failure is passed over")
        // A server that keeps failing ends the search with Apple's own refusal, and the report says both.
        let untouched = try fresh(saved: true)
        Script.shared.reset(serverError: { _ in ServerDown() }) { _, _ in (200, -29004) }
        operation = try start()
        let began = ProcessInfo.processInfo.systemUptime
        check(code(await failure(operation)) == -29004 && Script.shared.count("init") == 1, "the refusal stays the error")
        check(reported("serverFailures") == 8 && reported("refused") == 1 && Script.shared.made <= 12, "two rounds, then it stops")
        // Making one starts at Apple, so the first ones do not start in the same instant.
        let waits = Script.shared.madeAt.prefix(3).map { $0 - began }
        check(waits[1] >= 0.45 && waits[2] >= 0.95, "started apart, not after \(waits)")
        check(Keychain.shared.remote[identityKey] == untouched, "saved identity untouched")

        // A busy Apple is asked again about the same identity, and each time is counted.
        _ = try fresh(saved: false)
        let busy = Counter()
        Script.shared.reset { step, number in
            guard step == "init", number == 2, busy.next() <= 2 else { return (200, step == "init" && number < 3 ? -29004 : 0) }
            return (503, 0)
        }
        operation = try start()
        try await operation.run()
        check(Script.shared.used.count == 3 && Script.shared.count("init") == 5 && Script.shared.count("complete") == 1
              && reported("tries") == 3 && reported("refused") == 2 && reported("serverFailures") == 2, "a busy Apple ends nothing")

        // 9. No answer says nothing about an identity: the same one is asked about again.
        let broken: [Error] = [URLError(.networkConnectionLost), POSIXError(.ENOTCONN),
                               ILoaderRemoteError.httpStatus(502), ILoaderRemoteError.invalidResponse]
        for error in broken {
            _ = try fresh(saved: false)
            Script.shared.reset(serverError: { $0 == 1 ? error : nil }) { _, _ in (200, 0) }
            operation = try start()
            try await operation.run()
            check(Script.shared.made == 2 && Script.shared.used.count == 1 && reported("tries") == 1
                  && reported("serverFailures") == 1, "the first identity gets made after \(error)")
        }
        _ = try fresh(saved: false)
        Script.shared.reset(lost: [2: 2]) { step, number in (200, step == "init" && number < 3 ? -29004 : 0) }
        operation = try start()
        try await operation.run()
        check(Script.shared.used.count == 3 && Script.shared.count("init") == 5 && reported("tries") == 3
              && reported("refused") == 2 && reported("serverFailures") == 2, "a search goes on where it was")
        // Three times in all. Then that failure is the error, and nothing has been given up.
        _ = try fresh(saved: false)
        Script.shared.reset(serverError: { _ in ILoaderRemoteError.httpStatus(502) }) { _, _ in (200, 0) }
        operation = try start()
        guard case .httpStatus(502)? = await failure(operation) as? ILoaderRemoteError else { preconditionFailure("the server's failure is the error") }
        check(Script.shared.made == 3 && reported("step") == 1 && reported("serverFailures") == 3, "three times in all")
        // A spare goes first in every sign-in, so one without an answer gives way in the end. Nobody
        // refused it: next to a saved identity it stays, and only a newly accepted one takes its place.
        let unanswered = try fresh(saved: true)
        try Keychain.shared.keepRemoteIdentity(spare(6))
        Script.shared.reset(rejected: spare(6).record.identity, rejection: ILoaderRemoteError.invalidResponse) { _, _ in (200, 0) }
        operation = try start()
        try await operation.run()
        check(Script.shared.used == [savedIdentity.base64EncodedString()] && Script.shared.made == 0 && Script.shared.headerRequests == 4
              && reported("tries") == 2 && reported("refused") == 0 && reported("serverFailures") == 3, "a spare the server cannot use")
        check(try kept()?.record.identity == spare(6).record.identity && Keychain.shared.remote[identityKey] == unanswered, "which stays")
        _ = try fresh(saved: false)
        try Keychain.shared.keepRemoteIdentity(spare(6))
        Script.shared.reset(lost: [1: 9]) { _, _ in (200, 0) }
        operation = try start()
        try await operation.run()
        check(try Script.shared.count("init") == 4 && Script.shared.used.count == 2
              && kept()?.record.identity.base64EncodedString() == Script.shared.used[1], "a spare Apple never answers about")
        // Without any connection the sign-in still ends soon, and says so.
        let offline = URLError(.notConnectedToInternet), since = ProcessInfo.processInfo.systemUptime
        _ = try fresh(saved: false)
        try Keychain.shared.keepRemoteIdentity(spare(6))
        Script.shared.reset(serverError: { _ in offline }, rejected: spare(6).record.identity, rejection: offline) { _, _ in (200, 0) }
        operation = try start()
        check((await failure(operation) as? URLError)?.code == .notConnectedToInternet && Script.shared.count("init") == 0
              && Script.shared.made <= 12 && ProcessInfo.processInfo.systemUptime - since < 15, "no connection")
        check(try kept()?.record.identity == spare(6).record.identity, "and the spare is still there")
        // Never after the password proof, and not for a timeout or a cancellation.
        _ = try fresh(saved: false)
        Script.shared.reset { step, _ in (step == "complete" ? 0 : 200, 0) }
        operation = try start()
        check(await failure(operation) is URLError && Script.shared.count("complete") == 1 && Script.shared.count("init") == 1, "one password proof")
        for error in [URLError(.timedOut), URLError(.cancelled), CancellationError()] as [Error] {
            _ = try fresh(saved: false)
            Script.shared.reset(serverError: { _ in error }) { _, _ in (200, 0) }
            operation = try start()
            check(await failure(operation) != nil && Script.shared.made == 1, "no repeat after \(error)")
        }
        _ = try fresh(saved: false)
        Script.shared.reset(lost: [1: 9]) { _, _ in (200, 0) }
        let waiting = try start()
        Task { try await Task.sleep(nanoseconds: 300_000_000); waiting.cancel() }
        check(await failure(waiting) != nil && Script.shared.count("init") == 1, "cancelled while it waits")
        _ = try fresh(saved: false)
        try Keychain.shared.keepRemoteIdentity(spare(6))
        Script.shared.reset(rejected: spare(6).record.identity, rejection: ILoaderRemoteError.invalidResponse) { _, _ in (200, 0) }
        let stopped = try start(), at = ProcessInfo.processInfo.systemUptime
        Script.shared.onUse = { stopped.cancel() }
        check(await failure(stopped) != nil && Script.shared.made == 0 && Script.shared.headerRequests == 1
              && ProcessInfo.processInfo.systemUptime - at < 0.9, "cancelled while a spare fails, without another wait")

        // 10. A reset during the sign-in wins over the new identity, and removes the kept one too.
        _ = try fresh(saved: true)
        Script.shared.reset { step, number in (200, step == "init" && number < 2 ? -29004 : 0) }
        operation = try start()
        try await operation.run()
        check(try kept() != nil, "the accepted identity was kept")
        let late = try await operation.v3RemoteAnisetteAttempt!.handoff()
        try V3RemoteIdentityContinuity.resetExplicitly()
        remote(.stateChanged, "a reset is not undone") {
            try V3RemoteIdentityContinuity.commit(late, credentials: Keychain.shared.credentials!)
        }
        check(try savedRecord() == nil && kept() == nil, "the reset stays")
        _ = try fresh(saved: false)
        Script.shared.reset { _, _ in (200, 0) }
        operation = try start()
        try await operation.run()
        try await commit(operation)
        check(try Keychain.shared.savedIdentityMac()?.identityID == savedRecord()?.identityID, "a saved identity has its Mac")
        try V3RemoteIdentityContinuity.resetExplicitly()
        check(try savedRecord() == nil && Keychain.shared.remote[savedMacKey] == nil, "a reset removes both")

        // 11. Storage: rotation needs the explicit flag and a really different identity.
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

        // 12. The limits themselves.
        var budget = V3RemoteIdentityRetryBudget(startedAt: 100)
        check(budget.admitAnother(at: 399.9) && !budget.admitAnother(at: 400), "five minutes")
        check(!budget.admitAnother(at: 99) && !budget.admitAnother(at: .nan) && budget.identities == 2, "broken clock")
        for _ in 0..<250 { _ = budget.admitAnother(at: 101) }
        check(budget.identities == 200 && budget.wantedAhead == 1, "two hundred")
        budget = V3RemoteIdentityRetryBudget(startedAt: 100)
        check(budget.admitRepeat(at: 101) && budget.admitRepeat(at: 101) && !budget.admitRepeat(at: 101), "one identity, three times")
        check(budget.admitAnother(at: 101) && budget.admitRepeat(at: 101) && !budget.admitRepeat(at: 400), "the next one too, within the same time")

        // 13. With an ordered provider list, each identity gets its own time and clean request state.
        let clock = V3DiagnosticAttemptClock()
        await clock.willAuthenticate(); await clock.identityRefused()
        let restarted = await clock.appleRequestStarted, expired = await clock.expired()
        check(!restarted && !expired, "a refusal is a definite answer")
        _ = try fresh(saved: false)
        Script.shared.reset { step, number in (200, step == "init" && number < 3 ? -29004 : 0) }
        operation = try start()
        operation.v3DiagnosticAttemptClock = clock
        try await operation.run()
        let started = await clock.appleRequestStarted
        check(started && Script.shared.used.count == 3, "the accepted attempt counts as started")

        // Its headers carry a one-time password: used while fresh, asked for again when not.
        for (age, requests) in [(0.0, 0), (9, 0), (11, 1), (-5, 1)] {
            _ = try fresh(saved: false)
            Script.shared.reset { _, _ in (200, 0) }
            let made = try await V3PreparedRemoteIdentity.make(profile: nil)
            let aged = V3PreparedRemoteIdentity(state: made.state, headers: made.headers, madeAt: ProcessInfo.processInfo.systemUptime - age)
            let headers = try await start().v3RemoteAnisetteAttempt!.replaced(by: .prepared(aged)).context.fetch()
            check(headers == made.headers && Script.shared.headerRequests == requests && Script.shared.made == 1, "headers \(age) seconds old")
        }

        // 14. The report: steps only go forward within a try, a new attempt starts over, time stops at the end.
        var report = V3AuthCenter.SignInReport()
        check(report.wire(at: 5) == nil, "nothing to report yet")
        report.reached(.prepare, at: 10); report.reached(.opening, at: 11)
        check(report.wire(at: 14)?.count == 3 && report.wire(at: 14)?["seconds"] as? Int == 4, "no Remote Mac numbers without Remote Mac")
        report.reached(.code, at: 12); report.reached(.password, at: 13)
        check(report.wire(at: 14)?["step"] as? Int == 4, "a repeated proof is not a step back")
        report.ended(at: 20); report.ended(at: 30)
        check(report.wire(at: 99)?["seconds"] as? Int == 10, "time stops at the end")
        report.reached(.prepare, at: 40)
        check(report.wire(at: 40)?["step"] as? Int == 1, "another attempt starts over")
        report.trying(2, of: 200, origin: "new"); report.reached(.prepare, at: 41)
        check(report.wire(at: 41)?["step"] as? Int == 2, "the next try belongs to the same step")
    }

    @MainActor static func keptIdentity() async throws {
        // 15. A wrong password does not cost the identity Apple has just accepted.
        _ = try fresh(saved: false)
        Script.shared.reset { step, number in (200, step == "complete" ? -22406 : number < 3 ? -29004 : 0) }
        var operation = try start()
        check(code(await failure(operation)) == -22406 && reported("step") == 3, "the wrong password is the error")
        let accepted = Script.shared.used[2]
        check(try kept()?.record.identity.base64EncodedString() == accepted && savedRecord() == nil, "kept, not saved")
        check(try kept()?.source == .accepted && kept()?.clientInfo == serverMac, "with the Mac it was made as")
        Script.shared.reset { _, _ in (200, 0) }
        operation = try start()
        try await operation.run()
        check(Script.shared.used == [accepted] && Script.shared.made == 0 && Script.shared.profileRequests == 0
              && report()["first"] as? String == "kept", "the next sign-in starts with it")
        try await commit(operation)
        check(try savedRecord()?.identity.base64EncodedString() == accepted && kept() == nil, "and saves it once it has signed in")
        // From now on it is the saved identity, still described as the same Mac.
        Script.shared.reset { _, _ in (200, 0) }
        operation = try start()
        try await operation.run()
        check(report()["first"] as? String == "saved" && Script.shared.profileRequests == 0, "no second copy is tried")

        // 16. A kept identity Apple refuses goes, then the saved one gets its turn, then new ones.
        let saved = try fresh(saved: true)
        try Keychain.shared.keepRemoteIdentity(spare(3))
        Script.shared.reset { step, number in (200, step == "init" && number < 4 ? -29004 : 0) }
        operation = try start()
        try await operation.run()
        check(Array(Script.shared.used.prefix(2)) == [spare(3), nil].map { ($0?.record.identity ?? savedIdentity).base64EncodedString() }
              && Script.shared.used.count == 4, "kept, saved, then new")
        check(try kept()?.record.identity.base64EncodedString() == Script.shared.used[3], "the accepted one is kept instead")
        check(Keychain.shared.remote[identityKey] == saved, "the saved one is still untouched")

        // 17. The server no longer takes the kept one: the same, without asking Apple about it.
        _ = try fresh(saved: true)
        try Keychain.shared.keepRemoteIdentity(spare(4))
        Script.shared.reset(rejected: spare(4).record.identity) { _, _ in (200, 0) }
        operation = try start()
        try await operation.run()
        check(try Script.shared.used == [savedIdentity.base64EncodedString()] && kept() == nil, "it is dropped for the saved one")
        // The saved one stays the person's own decision, as before.
        let own = try fresh(saved: true)
        Script.shared.reset(rejected: savedIdentity) { _, _ in (200, 0) }
        operation = try start()
        guard case .reprovisionRequired? = await failure(operation) as? ILoaderRemoteError else { preconditionFailure("the server's answer is the error") }
        check(Script.shared.made == 0 && Keychain.shared.remote[identityKey] == own && Keychain.shared.writes == 0, "nothing is replaced")

        // 18. A spare goes first every time, so one that can never work must not stay. Apple says so
        // with other numbers as well: before the password proof the search goes on, later it ends.
        for answer in [-22410, -80045] {
            let own = try fresh(saved: true)
            try Keychain.shared.keepRemoteIdentity(spare(5))
            Script.shared.reset { step, number in (200, step == "init" && number == 1 ? answer : 0) }
            operation = try start()
            try await operation.run()
            check(try Script.shared.used.count == 2 && kept() == nil && reported("refused") == 1, "\(answer) gives way to the saved one")
            check(Keychain.shared.remote[identityKey] == own && Script.shared.made == 0, "which is untouched")
            try Keychain.shared.keepRemoteIdentity(spare(5))
            Script.shared.reset { step, _ in (200, step == "complete" ? answer : 0) }
            operation = try start()
            check(code(await failure(operation)) == answer && Script.shared.count("complete") == 1, "no second password proof")
            check(try kept() == nil && Keychain.shared.remote[identityKey] == own, "but the spare is gone")
            // The same answer about a saved or a new identity ends the sign-in, as before.
            Script.shared.reset { _, _ in (200, answer) }
            operation = try start()
            check(code(await failure(operation)) == answer && Script.shared.count("init") == 1, "only a spare is given up")
        }
        // A mistyped address, a wrong password and a busy server say nothing about the spare.
        for (step, answer) in [("init", -20970), ("complete", -22406), ("init", -22411)] {
            _ = try fresh(saved: true)
            try Keychain.shared.keepRemoteIdentity(spare(5))
            Script.shared.reset { now, _ in (200, now == step ? answer : 0) }
            operation = try start()
            check(code(await failure(operation)) == answer && Script.shared.used.count == 1, "\(answer) ends the sign-in")
            check(try kept()?.record.identity == spare(5).record.identity, "and the spare stays")
        }

    }

    // A spare goes first in every sign-in, so however it fails, it must never bar the way.
    @MainActor static func neverInTheWay() async throws {
        // 19. Nobody has refused it and nobody says what is wrong. Before the password proof the same
        // sign-in goes on with the saved identity, and the spare stays: it may not have been at fault.
        var operation: SignInOperation
        let unexplained: [(error: Error?, answer: Int)] = [(ILoaderRemoteError.resyncUnavailable, 0), (ILoaderRemoteError.invalidState, 0),
                                                           (URLError(.timedOut), 0), (nil, -29005)]
        for (error, answer) in unexplained {
            let own = try fresh(saved: true)
            try Keychain.shared.keepRemoteIdentity(spare(5))
            for _ in 1...2 {
                Script.shared.reset(rejected: error == nil ? Data() : spare(5).record.identity, rejection: error ?? ServerDown()) { step, number in
                    (200, step == "init" && number == 1 && error == nil ? answer : 0)
                }
                operation = try start()
                try await operation.run()
                check(first() == "kept" && last() == "saved" && Script.shared.made == 0, "the saved one signs in after \(error ?? apple(answer))")
                check(reported("refused") == (error == nil ? 1 : 0) && reported("serverFailures") == (error == nil ? 0 : 1), "the report says who")
                check(try kept()?.record.identity == spare(5).record.identity && Keychain.shared.remote[identityKey] == own, "both stay")
            }
        }
        // Apple's front door may refuse to look at one at all. That one gives way as well.
        let front = try fresh(saved: true)
        try Keychain.shared.keepRemoteIdentity(spare(5))
        Script.shared.reset { _, number in (number == 1 ? 503 : 200, 0) }
        operation = try start()
        try await operation.run()
        check(try first() == "kept" && last() == "saved" && Script.shared.count("init") == 6 && reported("serverFailures") == 5
              && kept()?.record.identity == spare(5).record.identity && Keychain.shared.remote[identityKey] == front, "a spare that gets no look")
        // Without a saved identity the search begins.
        _ = try fresh(saved: false)
        try Keychain.shared.keepRemoteIdentity(spare(5))
        Script.shared.reset { step, number in (200, step == "init" && number < 4 ? (number == 1 ? -29005 : -29004) : 0) }
        operation = try start()
        try await operation.run()
        check(first() == "kept" && last() == "new" && Script.shared.used.count == 4 && reported("refused") == 3, "or a new one")

        // 20. After a refused password proof the sign-in ends. The next one goes without the spare, the
        // one after that starts with it again.
        let own = try fresh(saved: true)
        try Keychain.shared.keepRemoteIdentity(spare(5))
        for begins in ["kept", "saved", "kept", "saved"] {
            Script.shared.reset { step, _ in (200, step == "complete" && begins == "kept" ? -29005 : 0) }
            operation = try start()
            check(code(await failure(operation)) == (begins == "kept" ? -29005 : nil) && first() == begins
                  && Script.shared.count("complete") == 1 && Script.shared.used.count == 1, "every other sign-in begins with the spare")
            check(try kept()?.record.identity == spare(5).record.identity && Keychain.shared.remote[identityKey] == own, "nothing is lost")
        }
        // One the person has just brought goes first at once.
        Script.shared.reset { step, _ in (200, step == "complete" ? -29005 : 0) }
        operation = try start()
        check(code(await failure(operation)) == -29005 && first() == "kept", "it fails again")
        try V3RemoteIdentityContinuity.keep(spare(5))
        check(try V3RemoteIdentityContinuity.manualAttempt().origin == .kept, "a new copy does not wait")
        // Without a saved identity the next sign-in searches, and an accepted identity takes its place.
        _ = try fresh(saved: false)
        try V3RemoteIdentityContinuity.keep(spare(5))
        Script.shared.reset { step, _ in (200, step == "complete" ? -29005 : 0) }
        operation = try start()
        check(code(await failure(operation)) == -29005 && first() == "kept", "the spare fails")
        Script.shared.reset { _, _ in (200, 0) }
        operation = try start()
        try await operation.run()
        check(try first() == "new" && kept()?.record.identity.base64EncodedString() == Script.shared.used[0], "the new one is kept now")

        // 21. These say nothing about the spare, so it goes first again next time: a connection that
        // breaks or a reply that takes too long after the proof, whatever fails after an accepted proof,
        // an answer about the account, and a sign-in the person ended.
        func again(_ label: String, _ http: Int = 200, _ step: String = "", _ answer: Int = 0, later: Error? = nil, cancel: Bool = false) async throws {
            _ = try fresh(saved: true)
            try V3RemoteIdentityContinuity.keep(spare(5))
            Script.shared.reset { now, _ in now == step ? (http, answer) : (200, 0) }
            let operation = try start()
            operation.failsAfterProof = later
            if cancel { Script.shared.onUse = { operation.cancel() } }
            check(await failure(operation) != nil && Script.shared.used.count <= 1, label)
            check(try V3RemoteIdentityContinuity.manualAttempt().origin == .kept, "the spare goes first after \(label)")
        }
        try await again("a broken connection", 0, "complete")
        try await again("a failed socket", -2, "complete")
        try await again("a busy Apple", 503, "complete")
        try await again("no reply in time", -1, "complete")
        for error in [apple(-29005), ILoaderRemoteError.resyncUnavailable, ServerDown()] as [Error] { try await again("a later failure", later: error) }
        for (step, answer) in [("init", -20970), ("init", -22411), ("complete", -22406)] { try await again("\(answer)", 200, step, answer) }
        try await again("a cancel", cancel: true)
        // Apple turning it away for good after the proof gives it up, as before the proof.
        _ = try fresh(saved: true)
        try V3RemoteIdentityContinuity.keep(spare(5))
        Script.shared.reset { step, _ in (200, step == "complete" ? -29004 : 0) }
        operation = try start()
        check(code(await failure(operation)) == -29004 && Script.shared.count("complete") == 1, "no second password proof")
        check(try kept() == nil, "the spare is gone")
        // A new or saved identity never gives way like that.
        for saved in [false, true] {
            _ = try fresh(saved: saved)
            Script.shared.reset(serverError: { _ in ILoaderRemoteError.resyncUnavailable }, rejected: savedIdentity,
                                rejection: ILoaderRemoteError.resyncUnavailable) { _, _ in (200, 0) }
            operation = try start()
            guard case .resyncUnavailable? = await failure(operation) as? ILoaderRemoteError else { preconditionFailure("the failure is the error") }
            check(Script.shared.made + Script.shared.headerRequests == 1, "only a spare gives way")
        }

        // 22. A spare or a description that cannot be read or used changes nothing: the saved identity
        // signs in and refreshes as the server's own Mac.
        let windows = "<PC> <Windows;6.2(0,0);9200> <com.apple.akd/1.0>"
        let broken: [(V3RemoteIdentityRecord) throws -> Void] = [
            { _ in Keychain.shared.remote[keptKey] = Data("broken".utf8) },
            { _ in try Keychain.shared.keepRemoteIdentity(V3KeptRemoteIdentity(source: .accepted, record: spare(3).record, clientInfo: windows, userAgent: "akd/1.0")) },
            { _ in Keychain.shared.remote[savedMacKey] = Data("broken".utf8) },
            { try Keychain.shared.describeSavedIdentity(V3SavedIdentityMac(identityID: $0.identityID, clientInfo: windows, userAgent: "akd/1.0")) },
            { _ in try Keychain.shared.describeSavedIdentity(V3SavedIdentityMac(identityID: spare(3).record.identityID, clientInfo: computerMac, userAgent: "akd/1.0")) }]
        for breaking in broken {
            _ = try fresh(saved: true)
            try breaking(savedRecord()!)
            Script.shared.reset { _, _ in (200, 0) }
            operation = try start()
            try await operation.run()
            check(first() == "saved" && Script.shared.shownMacs == [serverMacForApple], "the saved identity is used")
            try await commit(operation)
            let refreshed = try await V3RemoteIdentityContinuity.continuationAttempt()!.context.fetch()
            check(refreshed.identity == savedIdentity && refreshed.clientInfo == serverMac, "refresh as well")
        }
        // An identity from an older build is described once it has signed in again. Failing to write
        // that down fails nothing.
        for refused in [nil, savedMacKey] {
            _ = try fresh(saved: true)
            Script.shared.reset { _, _ in (200, 0) }
            operation = try start()
            try await operation.run()
            Keychain.shared.refusedKey = refused
            try await commit(operation)
            Keychain.shared.refusedKey = nil
            check(try V3RemoteIdentityContinuity.admittedRecord()?.identity == savedIdentity && Script.shared.profileRequests == 1, "it is saved")
            _ = try await V3RemoteIdentityContinuity.continuationAttempt()!.context.fetch()
            check(Script.shared.profileRequests == (refused == nil ? 1 : 2), "the server is asked only without a description")
        }
    }

    @MainActor static func fromComputer() async throws {
        let file = documents.appendingPathComponent(V3ComputerIdentityFile.name)
        // Written by scripts/copy_iloader_sign_in.py from a synthetic iLoader entry.
        let copied = try Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[1]))
        func content(_ change: ((inout [String: Any]) -> Void)? = nil) throws -> Data {
            guard let change else { return copied }
            var value = try JSONSerialization.jsonObject(with: copied) as! [String: Any]
            change(&value)
            return try JSONSerialization.data(withJSONObject: value)
        }
        // 23. No file, no offer.
        _ = try fresh(saved: true)
        check(V3ComputerIdentityFile.state() == nil, "nothing to offer")
        V3ComputerIdentityFile.take()
        check(Keychain.shared.writes == 0, "nothing to take")

        // 24. A good file is offered, taken once, used first and described as the computer's Mac.
        try content().write(to: file)
        check(V3ComputerIdentityFile.state() == .ready && FileManager.default.fileExists(atPath: file.path), "looking does not take it")
        V3ComputerIdentityFile.take()
        check(!FileManager.default.fileExists(atPath: file.path) && V3ComputerIdentityFile.state() == nil, "the file is gone once stored")
        check(try kept()?.source == .computer && savedRecord()?.identity == savedIdentity, "the saved identity stays")
        Script.shared.reset { _, _ in (200, 0) }
        var operation = try start()
        try await operation.run()
        let id = try kept()!.record.identityID
        check(Script.shared.used == [Data(repeating: 5, count: 16).base64EncodedString()] && Script.shared.made == 0
              && report()["first"] as? String == "computer", "it signs in")
        check(Script.shared.shownMacs == [computerMac] && Script.shared.profileRequests == 0, "as the Mac it was made as")
        try await commit(operation)
        check(try savedRecord()?.identityID == id, "and becomes the saved identity")
        // Refresh keeps describing it the same way.
        let continued = try await V3RemoteIdentityContinuity.continuationAttempt()!.context.fetch()
        check(continued.clientInfo == computerMac && Script.shared.profileRequests == 0, "refresh as well")
        // Copying the same one again is not a second identity.
        try content().write(to: file); V3ComputerIdentityFile.take()
        operation = try start()
        try await operation.run()
        try await commit(operation)
        check(try savedRecord()?.identityID == id && report()["first"] as? String == "saved", "the same identity, the same record")
        // Another identity kept next to it changes neither, even though Apple refuses this one now.
        Script.shared.reset { step, number in (200, step == "complete" ? -22406 : number == 1 ? -29004 : 0) }
        operation = try start()
        check(code(await failure(operation)) == -22406 && first() == "saved" && last() == "new", "a new one was accepted")
        check(try kept()?.clientInfo == serverMac && savedRecord()?.identityID == id, "and is only kept")
        let refreshed = try await V3RemoteIdentityContinuity.continuationAttempt()!.context.fetch()
        check(refreshed.identity == Data(repeating: 5, count: 16) && refreshed.clientInfo == computerMac, "refresh still shows its own Mac")
        // Then the kept one completes, and refresh shows that one's Mac.
        Script.shared.reset { _, _ in (200, 0) }
        operation = try start()
        try await operation.run()
        try await commit(operation)
        let replaced = try await V3RemoteIdentityContinuity.continuationAttempt()!.context.fetch()
        check(try first() == "kept" && replaced.identity == savedRecord()?.identity && replaced.clientInfo == serverMac && kept() == nil, "each with its own Mac")

        // 25. Anything else is named and left alone.
        let bad: [(inout [String: Any]) -> Void] = [
            { $0["format"] = "other" }, { $0["version"] = 2 }, { $0["server"] = "https://ani.example.invalid" },
            { $0["identifier"] = Data(repeating: 5, count: 15).base64EncodedString() }, { $0["identifier"] = "not base64" },
            { $0["adi_pb"] = "" }, { $0["client_info"] = "<PC> <Windows;6.2(0,0);9200> <com.apple.akd/1.0>" },
            { $0["client_info"] = computerMac + "\r\nX: y" }, { $0["user_agent"] = "" }, { $0["adi_pb"] = nil }]
        for change in bad {
            _ = try fresh(saved: true)
            try content(change).write(to: file)
            check(V3ComputerIdentityFile.state() == .unusable, "unusable")
            V3ComputerIdentityFile.take()
            check(FileManager.default.fileExists(atPath: file.path) && Keychain.shared.writes == 0, "left alone")
        }
        // A failed save keeps the file, so nothing is lost.
        _ = try fresh(saved: true)
        try content().write(to: file)
        Keychain.shared.refusesWrites = true
        V3ComputerIdentityFile.take()
        Keychain.shared.refusesWrites = false
        check(try FileManager.default.fileExists(atPath: file.path) && kept() == nil, "the file stays until it is stored")
        try FileManager.default.removeItem(at: file)
    }

    // 26. What the host shows and copies.
    static func hostReport() {
        let wire: [String: Any] = ["version": 1, "step": 2, "seconds": 296, "tries": 200, "limit": 200, "refused": 200,
                                   "serverFailures": 2, "first": "computer", "current": "new"]
        let report = V3SignInReport(wire)!
        check(V3SignInReport.Step.allCases.map { report.mark($0, state: "working") } == [.done, .current, .waiting, .waiting, .waiting], "working")
        for state in ["failed", "timedOut", "promptExpired", "cancelled", "awaitingPrompt"] { check(report.mark(.opening, state: state) == .stopped, state) }
        check(report.text(state: "failed", reason: "Apple turned this sign-in away.\nError ID: SS-1", advice: "Start later.",
                          build: "abc", system: "27.2") == """
            SIGN-IN REPORT
            Stopped at step 2 of 5: Apple lets the app in
              1. Prepare the sign-in: Done
              2. Apple lets the app in: Stopped here
              3. Apple checks your Apple ID and password: Not reached
              4. Verification code, if Apple asks for one: Not reached
              5. Save and finish setup: Not reached
            Reason: Apple turned this sign-in away.
            Error ID: SS-1
            What to do: Start later.
            Tries: 200 of up to 200, turned away by Apple: 200, connection or server problems: 2
            Data used: first copied from the computer, last new
            Time: 296 seconds
            App build: abc, iOS 27.2
            """, "the copied report")
        let short = V3SignInReport(["version": 1, "step": 3, "seconds": 4])!.text(state: "cancelled", reason: "Sign-in was cancelled.",
                                                                                  advice: nil, build: "abc", system: "27.2")
        check(short.contains("Cancelled at step 3 of 5") && !short.contains("Tries") && !short.contains("What to do"), "without Remote Mac")
        // Anything the service never sends is no report at all.
        let wrong: [(String, Any)] = [("version", 2), ("step", 0), ("step", 6), ("step", "2"), ("seconds", -1), ("tries", 201), ("tries", 0),
            ("limit", 0), ("refused", 201), ("refused", -1), ("serverFailures", -1), ("first", "other"), ("current", 3), ("limit", "200")]
        for (key, value) in wrong {
            var changed = wire; changed[key] = value
            check(V3SignInReport(changed) == nil, "\(key) \(value)")
        }
        check(V3SignInReport(nil) == nil && V3SignInReport("text") == nil && V3SignInReport([String: Any]()) == nil, "no report")
    }

    static func spare(_ byte: UInt8) -> V3KeptRemoteIdentity {
        V3KeptRemoteIdentity(source: .accepted, record: V3RemoteIdentityRecord(schemaVersion: 1,
            identityID: "00000000-0000-0000-0000-0000000000A\(byte)", endpoint: V3RemoteIdentityRecord.allowedEndpoint,
            identity: Data(repeating: byte, count: 16), adiPB: Data("spare".utf8).base64EncodedString(), routeBinding: nil),
            clientInfo: serverMac, userAgent: "akd/1.0")
    }
}
