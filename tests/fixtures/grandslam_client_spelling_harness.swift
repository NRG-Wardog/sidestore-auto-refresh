// Compiled with the pinned SideSign transport wrapper. A scripted URL protocol
// stands in for Apple's sign-in front door; no request leaves the process.
import Foundation
#if canImport(FoundationNetworking)
import FoundationNetworking
#endif

public struct AnisetteData: Sendable, Equatable { let value: Int }

final class FrontDoor: @unchecked Sendable {
    static let shared = FrontDoor()
    private let lock = NSLock()
    private var refused: [String] = []
    private var status = 503
    private var type = "text/html"
    private var seen: [String] = []
    private var names: [[String?]] = []
    func script(refusing: [String], status: Int = 503, type: String = "text/html") {
        lock.withLock { refused = refusing; self.status = status; self.type = type; seen = []; names = [] }
    }
    func answer(_ request: URLRequest) -> (Int, String) {
        let header = request.value(forHTTPHeaderField: "X-Mme-Client-Info") ?? ""
        return lock.withLock {
            seen.append(header)
            names.append([request.value(forHTTPHeaderField: "X-Apple-I-Client-Bundle-Id"),
                          request.value(forHTTPHeaderField: "X-Apple-Client-App-Name")])
            return refused.contains(where: { header.contains($0) }) ? (status, type) : (200, "text/x-xml-plist")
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

        func send(_ step: String, address: String = signInAddress, info: String = newSpelling) async throws -> Int {
            let request = try makeRequest(address, step: step, info: info)
            let (_, response) = try await OwnedODAAuthentication.data(
                for: request, legacySession: session, remoteSelected: false)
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

        // 3. Both refused: two sends at most, the refusal is returned, the default stays.
        try reset(); FrontDoor.shared.script(refusing: ["<Mac OS X;", "<macOS;"])
        status = try await send("init")
        expect(status == 503 && FrontDoor.shared.headers() == [oldSpelling, newSpelling], "both refused")
        status = try await send("complete")
        expect(status == 503 && FrontDoor.shared.headers().count == 3
               && FrontDoor.shared.headers().last == oldSpelling, "default kept")

        // 4. Only the opening handshake is ever sent twice.
        for step in ["complete", "apptokens"] {
            try reset(); FrontDoor.shared.script(refusing: ["<Mac OS X;"])
            status = try await send(step)
            expect(status == 503 && FrontDoor.shared.headers() == [oldSpelling], step + " not retried")
        }

        // 5. Other replies are not treated as the front-door refusal.
        for (code, type) in [(500, "text/html"), (503, "text/x-xml-plist"), (401, "text/html")] {
            try reset(); FrontDoor.shared.script(refusing: ["<Mac OS X;"], status: code, type: type)
            status = try await send("init")
            expect(status == code && FrontDoor.shared.headers() == [oldSpelling], "other reply \(code)")
        }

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
        try reset(); FrontDoor.shared.script(refusing: ["<Windows;"])
        status = try await send("init", info: other)
        expect(status == 503 && FrontDoor.shared.headers() == [other], "unknown spelling")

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
