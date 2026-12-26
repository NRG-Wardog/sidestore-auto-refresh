// Compiled with the pinned profile transaction lane and the pinned local library
// removal. The store, the two steps and the widget list are scripted doubles.
// There is no account, Anisette, certificate or device double: the production
// function would not compile if it referred to one.
import Foundation

let NSManagedObjectReferentialIntegrityError = 133000

final class NSManagedObjectID: @unchecked Sendable {
    let value: Int
    init(_ value: Int) { self.value = value }
}

final class InstalledApp: @unchecked Sendable {
    let id: Int
    let bundleIdentifier: String
    init(_ id: Int) { self.id = id; bundleIdentifier = "com.example.entry\(id)" }
}

final class NSManagedObjectContext: @unchecked Sendable {
    var stored: [Int: InstalledApp] = [:]
    var pendingDeletes: Set<Int> = []
    var journal: [String] = []
    var lookupFailure: NSError?
    var saveFailure: NSError?
    var backupFailure: NSError?

    func existingObject(with id: NSManagedObjectID) throws -> AnyObject {
        if let lookupFailure { throw lookupFailure }
        guard let app = stored[id.value] else {
            throw NSError(domain: NSCocoaErrorDomain, code: NSManagedObjectReferentialIntegrityError)
        }
        return app
    }
    func perform<T>(_ block: () throws -> T) async rethrows -> T { try block() }
    func save() throws {
        if let saveFailure { throw saveFailure }
        pendingDeletes.forEach { stored[$0] = nil }
        pendingDeletes = []
        journal.append("save")
    }
    func rollback() { pendingDeletes = []; journal.append("rollback") }
}

enum OperationError: Error { case invalidParameters(String) }
enum AppOperation { case removeApp(InstalledApp) }
enum PipelineStepDefinition { static func steps(for _: AppOperation) -> [Int] { [] } }
protocol PipelineExecutionHandler: AnyObject {}
final class Handler: PipelineExecutionHandler, @unchecked Sendable {}
final class SharedPipelineContext: @unchecked Sendable {}

final class RefreshGroup: @unchecked Sendable {
    let dbContext: NSManagedObjectContext
    let sharedContext = SharedPipelineContext()
    init(_ context: NSManagedObjectContext) { dbContext = context }
}

final class InstallAppOperationContext {
    let dbBackgroundContext: NSManagedObjectContext
    var installedApp: InstalledApp?
    init(pipelineSteps _: [Int], bundleIdentifier _: String, dbBackgroundContext: NSManagedObjectContext,
         sharedContext _: SharedPipelineContext, handler _: PipelineExecutionHandler) {
        self.dbBackgroundContext = dbBackgroundContext
    }
}

final class RemoveBackupDataOperation {
    let context: InstallAppOperationContext
    init(context: InstallAppOperationContext) throws { self.context = context }
    func execute() async throws -> Bool {
        await Task.yield()
        context.dbBackgroundContext.journal.append("backup")
        if let failure = context.dbBackgroundContext.backupFailure { throw failure }
        return true
    }
}

final class RemoveAppOperation {
    let context: InstallAppOperationContext
    init(context: InstallAppOperationContext) throws { self.context = context }
    func execute() async throws -> InstalledApp {
        await Task.yield()
        let app = context.installedApp!
        context.dbBackgroundContext.journal.append("record")
        context.dbBackgroundContext.pendingDeletes.insert(app.id)
        return app
    }
}

enum WidgetDataManager {
    static func publishCurrentInstalledApps(in context: NSManagedObjectContext) async {
        context.journal.append("widgets")
    }
}

@main
struct LibraryRemovalHarness {
    static func main() async {
        let runner = Runner()
        let handler = Handler()
        let store = NSManagedObjectContext()
        for id in 1...4 { store.stored[id] = InstalledApp(id) }

        func remove(_ id: Int) async throws {
            try await runner.removeFromLibrary(NSManagedObjectID(id), handler: handler, group: RefreshGroup(store))
        }
        func failure(_ id: Int) async -> NSError? {
            do { try await remove(id); return nil } catch { return error as NSError }
        }

        // A stale entry: backup, record, one durable save, then the widget list.
        let first = await failure(1)
        precondition(first == nil && store.stored[1] == nil)
        precondition(store.journal == ["backup", "record", "save", "widgets"], "\(store.journal)")

        // Removing it again is a finished removal, not an error.
        store.journal = []
        let again = await failure(1)
        precondition(again == nil && store.journal.isEmpty, "a removed entry must stay a success")

        // A backup that cannot be deleted keeps the record and reports why.
        store.backupFailure = NSError(domain: NSCocoaErrorDomain, code: 513)
        let denied = await failure(2)
        precondition(denied?.domain == NSCocoaErrorDomain && denied?.code == 513)
        precondition(store.stored[2] != nil && store.journal == ["backup"])
        store.backupFailure = nil

        // A failed save rolls back and keeps the store's own domain and code.
        store.journal = []
        store.saveFailure = NSError(domain: NSCocoaErrorDomain, code: 134030)
        let unsaved = await failure(2)
        precondition(unsaved?.domain == NSCocoaErrorDomain && unsaved?.code == 134030)
        precondition(store.stored[2] != nil && store.pendingDeletes.isEmpty)
        precondition(store.journal == ["backup", "record", "rollback"], "\(store.journal)")
        store.saveFailure = nil

        // The same entry can be removed afterwards: the lane was released.
        store.journal = []
        let retried = await failure(2)
        precondition(retried == nil && store.stored[2] == nil)

        // Only "object not found" means already removed.
        store.journal = []
        store.lookupFailure = NSError(domain: NSCocoaErrorDomain, code: 134060)
        let unreadable = await failure(3)
        precondition(unreadable?.code == 134060 && store.journal.isEmpty)
        store.lookupFailure = nil

        // Two requests for one entry serialize, so the steps run once.
        store.journal = []
        async let left = failure(4)
        async let right = failure(4)
        let both = await (left, right)
        precondition(both.0 == nil && both.1 == nil && store.stored[4] == nil)
        precondition(store.journal == ["backup", "record", "save", "widgets"], "\(store.journal)")
        print("V3_LIBRARY_REMOVAL_PASS")
    }
}
