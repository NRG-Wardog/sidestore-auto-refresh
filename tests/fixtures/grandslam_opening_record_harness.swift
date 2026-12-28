// Compiled with the pinned SideSign request transport. A scripted URL protocol stands in
// for Apple's sign-in address; no request leaves the process.
import Foundation
#if canImport(FoundationNetworking)
import FoundationNetworking
#endif

public struct AnisetteData: Sendable, Equatable { let value: Int }
// Stands for the Remote Mac context. No request here belongs to one.
final class RemoteContext: Sendable { func checkActive() throws {} }
enum ILoaderRemoteAuthentication { @TaskLocal static var current: RemoteContext? }

struct Reply: Sendable {
    var status = 200
    var type = "text/x-xml-plist"
    var body: Data
}
final class Replies: @unchecked Sendable {
    static let shared = Replies()
    private let lock = NSLock()
    private var queue: [Reply] = []
    func set(_ replies: [Reply]) { lock.withLock { queue = replies } }
    func next() -> Reply { lock.withLock { queue.removeFirst() } }
}
final class ScriptedProtocol: URLProtocol {
    override class func canInit(with request: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }
    override func startLoading() {
        let reply = Replies.shared.next()
        client?.urlProtocol(self, didReceive: HTTPURLResponse(url: request.url!, statusCode: reply.status,
            httpVersion: "HTTP/1.1", headerFields: ["Content-Type": reply.type])!, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: reply.body)
        client?.urlProtocolDidFinishLoading(self)
    }
    override func stopLoading() {}
}
final class Noted: @unchecked Sendable {
    private let lock = NSLock()
    private var values: [Bool] = []
    func add(_ value: Bool) { lock.withLock { values.append(value) } }
    var all: [Bool] { lock.withLock { values } }
}
func plist(_ value: Any) -> Data { try! PropertyListSerialization.data(fromPropertyList: value, format: .xml, options: 0) }
func answer(_ code: Any, status: Int = 200, hsc: Int = 200) -> Reply {
    Reply(status: status, body: plist(["Response": ["Status": ["ec": code, "hsc": hsc]]]))
}

@main struct GrandSlamOpeningRecordTests {
    static func main() async throws {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [ScriptedProtocol.self]
        let session = URLSession(configuration: configuration)
        let signIn = "https://gsa.apple.com/grandslam/GsService2"

        func send(_ step: String, _ replies: [Reply], address: String = "https://gsa.apple.com/grandslam/GsService2") async throws {
            Replies.shared.set(replies)
            var request = URLRequest(url: URL(string: address)!)
            request.httpMethod = "POST"
            request.setValue("<Mac15,7> <Mac OS X;27.0;26A5378j>", forHTTPHeaderField: "X-Mme-Client-Info")
            request.httpBody = plist(["Request": ["o": step]])
            _ = try await OwnedODAAuthentication.data(for: request, legacySession: session, remoteSelected: false)
        }
        func refused(_ work: () async throws -> Void) async throws -> Bool {
            let record = GrandSlamOpeningRecord()
            try await GrandSlamOpeningRecord.$current.withValue(record, operation: work)
            return record.identityRefusedBeforeProof
        }
        func expect(_ value: Bool, _ wanted: Bool, _ label: String) { precondition(value == wanted, label) }

        expect(GrandSlamOpeningRecord().identityRefusedBeforeProof, false, "empty record")
        expect(try await refused { try await send("init", [answer(-29004)]) }, true, "the refusal")
        for code in [0, -20970, -22406, -20209, 29004, -45061] {
            expect(try await refused { try await send("init", [answer(code)]) }, false, "other answer \(code)")
        }
        // Only Apple's normal reply in its normal shape.
        expect(try await refused { try await send("init", [answer(-29004, status: 403)]) }, false, "status 403")
        // A busy server has not looked at the request. The reply after it decides, and each one is told.
        for status in [429, 500, 503] {
            expect(try await refused { try await send("init", [answer(-29004, status: status), answer(0)]) }, false, "status \(status)")
        }
        let busy = Noted(), waited = GrandSlamOpeningRecord(onBusy: { busy.add(GrandSlamOpeningRecord.current?.proofSent ?? true) })
        try await GrandSlamOpeningRecord.$current.withValue(waited) {
            try await send("init", [answer(0, status: 503), answer(0, status: 502), answer(-29004)])
        }
        precondition(busy.all == [false, false] && waited.identityRefusedBeforeProof, "asked until there is an answer")
        let shapes: [Any] = [["Status": ["ec": -29004]], ["Response": ["ec": -29004]], ["Response": ["Status": ["ec": "-29004"]]],
                             ["Response": ["Status": ["hsc": -29004]]], ["-29004"]]
        for shape in shapes {
            expect(try await refused { try await send("init", [Reply(body: plist(shape))]) }, false, "shape \(shape)")
        }
        expect(try await refused { try await send("init", [Reply(body: Data("-29004".utf8))]) }, false, "not a plist")
        // Never once a later step has been sent, whatever the order of the replies.
        expect(try await refused { try await send("complete", [answer(-29004)]) }, false, "password proof")
        expect(try await refused {
            try await send("init", [answer(0)]); try await send("complete", [answer(-22406)]); try await send("init", [answer(-29004)])
        }, false, "after a password proof")
        expect(try await refused { try await send("init", [answer(-29004)]); try await send("apptokens", [answer(0)]) }, false, "after tokens")
        // The latest opening reply decides, including the one repeated for a resync or the client spelling.
        expect(try await refused { try await send("init", [answer(-22421)]); try await send("init", [answer(-29004)]) }, true, "after a resync")
        expect(try await refused { try await send("init", [answer(-29004)]); try await send("init", [answer(0)]) }, false, "accepted later")
        let frontDoor = Reply(status: 503, type: "text/html", body: Data("<html>".utf8))
        expect(try await refused { try await send("init", [frontDoor, answer(-29004)]) }, true, "after the other spelling")
        // No other address, and no other attempt.
        for address in [signIn + "/validate", "http://gsa.apple.com/grandslam/GsService2",
                        "https://gsa.apple.com.attacker.invalid/grandslam/GsService2"] {
            expect(try await refused { try await send("init", [answer(-29004)], address: address) }, false, address)
        }
        let outer = GrandSlamOpeningRecord()
        try await GrandSlamOpeningRecord.$current.withValue(outer) {
            expect(try await refused { try await send("init", [answer(-29004)]) }, true, "inner attempt")
        }
        expect(outer.identityRefusedBeforeProof, false, "attempts do not share a record")
        // An accepted identity is told once Apple's reply is there and before the password proof goes out.
        func accepted(_ replies: [(String, Reply)]) async throws -> (times: Int, proofBefore: Bool, proofAfter: Bool, proofPassed: Bool) {
            let noted = Noted()
            let record = GrandSlamOpeningRecord(onAccepted: { noted.add(GrandSlamOpeningRecord.current?.proofSent ?? true) })
            try await GrandSlamOpeningRecord.$current.withValue(record) {
                for (step, reply) in replies { try await send(step, [reply]) }
            }
            return (noted.all.count, noted.all.contains(true), record.proofSent, record.proofAccepted)
        }
        var told = try await accepted([("init", answer(0)), ("complete", answer(-22406))])
        precondition(told.times == 1 && !told.proofBefore && told.proofAfter && !told.proofPassed, "accepted, then a wrong password")
        told = try await accepted([("init", answer(-29004)), ("init", answer(0))])
        precondition(told.times == 1 && !told.proofAfter, "accepted at the second reply")
        for code in [-29004, -20970, -22410, -80045, 1] {
            told = try await accepted([("init", answer(code))])
            precondition(told.times == 0 && !told.proofAfter, "\(code) is not accepted")
        }
        told = try await accepted([("init", answer(0, status: 403)), ("complete", answer(0)), ("apptokens", answer(0))])
        precondition(told.times == 0 && told.proofAfter && told.proofPassed, "only a normal opening reply counts")
        // A request for a resync is no answer yet, whatever number comes with it.
        told = try await accepted([("init", answer(0, hsc: 434)), ("complete", answer(0, hsc: 434))])
        precondition(told.times == 0 && told.proofAfter && !told.proofPassed, "a resync accepts nothing")
        told = try await accepted([("init", answer(0, hsc: 434)), ("init", answer(0)), ("complete", answer(0))])
        precondition(told.times == 1 && told.proofPassed, "accepted after the resync")
        // Only the reply to the proof itself tells whether that was accepted.
        for replies in [[("complete", answer(0, status: 500))], [("complete", answer(-22410))], [("apptokens", answer(0))], [("init", answer(0))]] {
            told = try await accepted(replies)
            precondition(!told.proofPassed, "no accepted proof")
        }
        try await send("init", [answer(-29004)])
        precondition(GrandSlamOpeningRecord.current == nil, "no record is made without an attempt")
        print("GRANDSLAM_OPENING_RECORD PASS")
    }
}
