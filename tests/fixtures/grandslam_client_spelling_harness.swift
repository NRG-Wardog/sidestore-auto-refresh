// Compiled with the pinned SideSign transport wrapper. A scripted URL protocol
// stands in for Apple's sign-in front door; no request leaves the process.
import Foundation
#if canImport(FoundationNetworking)
import FoundationNetworking
#endif

public struct AnisetteData: Sendable, Equatable { let value: Int }
// Stands for the Remote Mac context, whose session Cancel ends.
struct Ended: Error {}
final class RemoteContext: @unchecked Sendable {
    private let lock = NSLock()
    private var ended = false
    func end() { lock.withLock { ended = true } }
    func checkActive() throws { if lock.withLock({ ended }) { throw Ended() } }
}
enum ILoaderRemoteAuthentication { @TaskLocal static var current: RemoteContext? }

final class FrontDoor: @unchecked Sendable {
    static let shared = FrontDoor()
    private let lock = NSLock()
    private var refused: [String] = []
    private var status = 503
    private var type = "text/html"
    private var seen: [String] = []
    private var names: [[String?]] = []
    private var times = Int.max
    func script(refusing: [String], status: Int = 503, type: String = "text/html", times: Int = .max) {
        lock.withLock { refused = refusing; self.status = status; self.type = type; self.times = times; seen = []; names = [] }
    }
    func answer(_ request: URLRequest) -> (Int, String) {
        let header = request.value(forHTTPHeaderField: "X-Mme-Client-Info") ?? ""
        return lock.withLock {
            seen.append(header)
            names.append([request.value(forHTTPHeaderField: "X-Apple-I-Client-Bundle-Id"),
                          request.value(forHTTPHeaderField: "X-Apple-Client-App-Name")])
            guard times > 0, refused.contains(where: { header.contains($0) }) else { return (200, "text/x-xml-plist") }
            times -= 1
            return (status, type)
        }
    }
    func headers() -> [String] { lock.withLock { seen } }
    func appNames() -> [[String?]] { lock.withLock { names } }
}

final class ScriptedProtocol: URLProtocol {
    override class func canInit(with request: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }
    override func startLoading() {
        let (status, type) = FrontDoor.shared.answer(request)
        let response = HTTPURLResponse(url: request.url!, statusCode: status, httpVersion: "HTTP/1.1",
                                       headerFields: ["Content-Type": type])!
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: Data("reply".utf8))
        client?.urlProtocolDidFinishLoading(self)
    }
    override func stopLoading() {}
}

let signInAddress = "https://gsa.apple.com/grandslam/GsService2"
let newSpelling = "<Mac15,7> <macOS;27.0;26A5378j> <com.apple.AuthKit/1 (com.apple.akd/1.0)>"
let oldSpelling = "<Mac15,7> <Mac OS X;27.0;26A5378j> <com.apple.AuthKit/1 (com.apple.akd/1.0)>"

func makeRequest(_ address: String, step: String, info: String) throws -> URLRequest {
    var request = URLRequest(url: URL(string: address)!)
    request.httpMethod = "POST"
    // The legacy sign-in path spells the header name this way.
    request.setValue(info, forHTTPHeaderField: "X-MMe-Client-Info")
    request.httpBody = try PropertyListSerialization.data(
        fromPropertyList: ["Header": ["Version": "1.0.1"], "Request": ["o": step]], format: .xml, options: 0)
    return request
}

@main struct GrandSlamClientSpellingTests {
    static func main() async throws {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [ScriptedProtocol.self]
        let session = URLSession(configuration: configuration)

        func send(_ step: String, address: String = signInAddress, info: String = newSpelling, remote: Bool = false) async throws -> Int {
            let request = try makeRequest(address, step: step, info: info)
            let (_, response) = try await OwnedODAAuthentication.data(
                for: request, legacySession: session, remoteSelected: remote)
            return (response as! HTTPURLResponse).statusCode
        }
        // The remembered spelling is process state; return it to the default between cases.
        func reset() throws {
            let request = try makeRequest(signInAddress, step: "init", info: newSpelling)
            let accepted = HTTPURLResponse(url: request.url!, statusCode: 200, httpVersion: nil, headerFields: nil)!
            GrandSlamClientSpelling.shared.remember(.init(index: 0, request: request), response: accepted)
        }
        func expect(_ condition: Bool, _ label: String) {
            precondition(condition, label + ": " + FrontDoor.shared.headers().joined(separator: " | "))
        }

        // 1. Today: "macOS" is refused, so it is never sent.
        try reset(); FrontDoor.shared.script(refusing: ["<macOS;"])
        var status = try await send("init")
        expect(status == 200 && FrontDoor.shared.headers() == [oldSpelling], "today init")
        status = try await send("complete")
        expect(status == 200 && FrontDoor.shared.headers() == [oldSpelling, oldSpelling], "today complete")

        // 2. A reversal: one refused handshake, then the other spelling, kept for later steps.
        try reset(); FrontDoor.shared.script(refusing: ["<Mac OS X;"])
        status = try await send("init")
        expect(status == 200 && FrontDoor.shared.headers() == [oldSpelling, newSpelling], "reversed init")
        status = try await send("complete")
        expect(status == 200 && FrontDoor.shared.headers().count == 3
               && FrontDoor.shared.headers().last == newSpelling, "reversed complete")
        status = try await send("apptokens", info: oldSpelling)
        expect(status == 200 && FrontDoor.shared.headers().last == newSpelling, "reversed tokens")
        // And back again without a restart.
        FrontDoor.shared.script(refusing: ["<macOS;"])
        status = try await send("init")
        expect(status == 200 && FrontDoor.shared.headers() == [newSpelling, oldSpelling], "switch back")

        // 3. Both refused: the other spelling once, then the default again after each pause. In the
        // end the refusal is returned and the default stays.
        try reset(); FrontDoor.shared.script(refusing: ["<Mac OS X;", "<macOS;"])
        let began = ProcessInfo.processInfo.systemUptime
        status = try await send("init")
        expect(status == 503 && FrontDoor.shared.headers() == [oldSpelling, newSpelling] + Array(repeating: oldSpelling, count: 4), "both refused")
        let took = ProcessInfo.processInfo.systemUptime - began
        expect(took > 7.4 && took < 15, "seven and a half seconds, not \(took)")
        status = try await send("complete")
        expect(status == 503 && FrontDoor.shared.headers().count == 7
               && FrontDoor.shared.headers().last == oldSpelling, "default kept")

        // 4. Only the opening handshake ever changes the spelling.
        try reset(); FrontDoor.shared.script(refusing: ["<Mac OS X;"])
        status = try await send("complete")
        expect(status == 503 && FrontDoor.shared.headers() == [oldSpelling], "complete not retried")
        try reset(); FrontDoor.shared.script(refusing: ["<Mac OS X;"], times: 1)
        status = try await send("apptokens")
        expect(status == 200 && FrontDoor.shared.headers() == [oldSpelling, oldSpelling], "tokens in the same spelling")

        // 5. A busy server is asked the same again, in the same spelling. The password proof is sent once.
        for (code, type) in [(429, "text/html"), (500, "text/html"), (502, "text/html"), (503, "text/x-xml-plist")] {
            try reset(); FrontDoor.shared.script(refusing: ["<Mac OS X;"], status: code, type: type, times: 1)
            status = try await send("init")
            expect(status == 200 && FrontDoor.shared.headers() == [oldSpelling, oldSpelling], "asked again after \(code)")
            FrontDoor.shared.script(refusing: ["<Mac OS X;"], status: code, type: type, times: 1)
            status = try await send("complete")
            expect(status == code && FrontDoor.shared.headers() == [oldSpelling], "one proof, also after \(code)")
        }
        // Any other reply is an answer.
        for code in [400, 401, 403, 404] {
            try reset(); FrontDoor.shared.script(refusing: ["<Mac OS X;"], status: code)
            status = try await send("init")
            expect(status == code && FrontDoor.shared.headers() == [oldSpelling], "other reply \(code)")
        }
        // Cancel ends a pause long before the next request is due, which is two seconds after the third one,
        // and nothing more is sent. A busy computer can only add time: the quickest of three attempts counts.
        var quickest = TimeInterval.infinity
        for _ in 1...3 where quickest >= 1.2 {
            try reset(); FrontDoor.shared.script(refusing: ["<Mac OS X;"], status: 500)
            let context = RemoteContext()
            let cancel = Task { () async throws -> (sent: Int, at: TimeInterval) in
                while FrontDoor.shared.headers().count < 3 { try await Task.sleep(nanoseconds: 20_000_000) }
                try await Task.sleep(nanoseconds: 300_000_000) // The next request is due after two seconds.
                let now = (sent: FrontDoor.shared.headers().count, at: ProcessInfo.processInfo.systemUptime)
                context.end()
                return now
            }
            do {
                _ = try await ILoaderRemoteAuthentication.$current.withValue(context) { try await send("init", remote: true) }
                preconditionFailure("a cancelled sign-in went on")
            } catch { precondition(error is Ended, "\(error)") }
            let ended = ProcessInfo.processInfo.systemUptime, cancelled = try await cancel.value
            expect(FrontDoor.shared.headers().count == cancelled.sent, "sent after the cancel")
            quickest = min(quickest, ended - cancelled.at)
        }
        expect(quickest < 1.2, "a cancelled pause went on for \(quickest) seconds")

        // 6. No other address is rewritten.
        for address in ["https://developerservices2.apple.com/services/v1/certificates",
                        "https://gsa.apple.com/grandslam/GsService2/validate",
                        "https://gsa.apple.com/grandslam/GsService2/lookup"] {
            try reset(); FrontDoor.shared.script(refusing: [])
            status = try await send("init", address: address)
            expect(status == 200 && FrontDoor.shared.headers() == [newSpelling], "untouched " + address)
        }

        // 7. A client description without either spelling is passed through.
        let other = "<PC> <Windows;6.2;9200> <com.apple.AOSKit/1>"
        try reset(); FrontDoor.shared.script(refusing: ["<Windows;"], times: 1)
        status = try await send("init", info: other)
        expect(status == 200 && FrontDoor.shared.headers() == [other, other], "unknown spelling")

        // 8. The password exchange names this app; no other step or address does.
        let named: [String?] = ["com.SideStore.SideStore", "SideStore"], unnamed: [String?] = [nil, nil]
        for (step, wanted) in [("init", named), ("complete", named), ("apptokens", unnamed),
                               ("listDevices", unnamed)] {
            try reset(); FrontDoor.shared.script(refusing: [])
            status = try await send(step)
            expect(status == 200 && FrontDoor.shared.appNames() == [wanted], "app name in " + step)
        }
        // A repeated handshake keeps the name.
        try reset(); FrontDoor.shared.script(refusing: ["<Mac OS X;"])
        status = try await send("init")
        expect(status == 200 && FrontDoor.shared.appNames() == [named, named], "app name in the second handshake")
        try reset(); FrontDoor.shared.script(refusing: ["<Mac OS X;"], status: 500, times: 1)
        status = try await send("init")
        expect(status == 200 && FrontDoor.shared.appNames() == [named, named], "app name after a pause")
        // The name does not depend on the client description.
        try reset(); FrontDoor.shared.script(refusing: [])
        status = try await send("init", info: other)
        expect(status == 200 && FrontDoor.shared.appNames() == [named], "app name with another client")
        for address in ["https://developerservices2.apple.com/services/v1/certificates",
                        "https://gsa.apple.com/grandslam/GsService2/validate",
                        "https://gsa.apple.com/grandslam/GsService2/lookup",
                        "https://gsa.apple.com.attacker.invalid/grandslam/GsService2",
                        "http://gsa.apple.com/grandslam/GsService2"] {
            try reset(); FrontDoor.shared.script(refusing: [])
            status = try await send("init", address: address)
            expect(status == 200 && FrontDoor.shared.appNames() == [unnamed], "no app name for " + address)
        }

        print("GRANDSLAM_CLIENT_SPELLING PASS")
    }
}
