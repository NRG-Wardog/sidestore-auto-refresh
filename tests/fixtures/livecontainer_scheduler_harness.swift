extension LiveContainerAutoRefreshScheduler {
    static func clearTestState() {
        for key in defaults.dictionaryRepresentation().keys where key.hasPrefix("liveContainerAutoRefresh") { defaults.removeObject(forKey: key) }
        activeRun = nil
        LiveContainerRefreshBridge.calls = 0
        LiveContainerRefreshBridge.fails = false
        LiveContainerRefreshBridge.incomplete = false
        LiveContainerRefreshBridge.verificationEvidence = LiveContainerRefreshBridge.renewedEvidence
        LiveContainerRefreshBridge.uncertain = false
        LiveContainerRefreshBridge.resultFailure = nil
        LiveContainerRefreshBridge.resultRetryable = nil
        LiveContainerRefreshBridge.staleFailure = false
        LiveContainerRefreshBridge.malformedFailure = false
        LiveContainerRefreshBridge.during = nil
        LiveContainerRefreshBridge.after = nil
        DataManager.shared.model.apps = []
        LCSharedUtils.password = "fixture"
        LiveContainerNetworkPreflight.during = nil
        LiveContainerNetworkPreflight.returnsFromVPN = false
        LiveContainerNetworkPreflight.error = nil
        LiveContainerNetworkPreflight.checks = 0
        LiveContainerNetworkPreflight.runIDs = []
        BGTaskScheduler.shared.requests = []
        BGTaskScheduler.shared.handlers = [:]
        BGTaskScheduler.shared.cancelled = []
        LCUtils.scheme = "livecontainer"
        LiveContainerAutoRefreshAlarmProvider.withdrawals = 0
        UNUserNotificationCenter.shared.removed = []
        UNUserNotificationCenter.shared.requests = []
        UNUserNotificationCenter.shared.onAdd = nil
        UNUserNotificationCenter.shared.settings = UNNotificationSettings()
        UIApplication.shared.openedURLs = []
        UIApplication.shared.applicationState = .active
        UIApplication.shared.backgroundRefreshStatus = .available
        UIApplication.shared.extraTime = [:]
        V3ServiceBridge.shared.isMutating = false
        LiveContainerAutoRefreshAlarmProvider.alarms = []
        cancelWaitingStart()
        activeWork = nil
        openScreenDelay = 0
    }
    /// Everything the containers of one App Group share about refreshes.
    static func sharedRefreshState() -> NSDictionary {
        NSDictionary(dictionary: defaults.dictionaryRepresentation().filter {
            $0.key.hasPrefix("liveContainerAutoRefresh")
        })
    }

    /// What a new process does when its LiveContainer opens and comes forward.
    static func openAnotherLiveContainer(scheme: String) async {
        LCUtils.scheme = scheme
        registered = false
        launch()
        openScreen()
        await settle()
    }

    /// What the app does when iOS or a person starts it, and what it does when its screen comes forward.
    static func launch() {
        register()
        recoverAfterLaunchOrResume()
        schedule()
    }
    static func openScreen() {
        UIApplication.shared.applicationState = .active
        recoverAfterLaunchOrResume()
        screenBecameActive()
    }
    /// Lets other work go on for a moment.
    static func pause() async {
        for _ in 0..<5 {
            for _ in 0..<50 { await Task.yield() }
            try? await Task.sleep(nanoseconds: 1_000_000)
        }
    }
    /// Waits until every refresh is over, also one that has not begun yet.
    static func settle() async {
        for _ in 0..<200 {
            await pause()
            await latestWork?.running?.value
            await activeWork?.running?.value
            if activeRun == nil && waitingStart == nil { break }
        }
        await pause()
    }

    static func exerciseSecondaryContainer() async {
        // Each situation belongs to the primary. The same start as the primary
        // is run last and really changes it, so an unchanged store for LC2 and
        // LC3 is not the result of an idle path.
        let situations: [(name: String, prepare: () -> Void, primaryChanged: () -> Bool)] = [
            ("a refresh is running", {
                let live = UUID().uuidString
                defaults.set(true, forKey: enabledKey)
                defaults.set(Date().addingTimeInterval(3600), forKey: earliestEligibleKey)
                defaults.set(live, forKey: activeRunKey)
                defaults.set(live, forKey: expectedRunKey)
                saveRunRecord(["run_id": live, "request_id": "", "origin": "home", "source": "manual",
                               "state": "refreshing", "started_at": Date().timeIntervalSince1970], runID: live)
            }, { defaults.string(forKey: uncertainMutationKey) != nil && defaults.string(forKey: activeRunKey) == nil }),
            ("a host replacement waits for its check", {
                let pending = UUID().uuidString
                saveRunRecord(["run_id": pending, "request_id": "", "origin": "home", "source": "manual",
                               "state": "verifying", "started_at": Date().timeIntervalSince1970], runID: pending)
                defaults.set(true, forKey: hostHandoffKey)
                defaults.set(pending, forKey: hostHandoffRunKey)
                defaults.set(Date().addingTimeInterval(-181), forKey: hostHandoffStartedKey)
            }, { !defaults.bool(forKey: hostHandoffKey) }),
            ("a refresh is due", {
                defaults.set(true, forKey: enabledKey)
                defaults.set(Date().addingTimeInterval(-60), forKey: earliestEligibleKey)
                defaults.set(Date().addingTimeInterval(-60), forKey: deadlineKey)
            }, { LiveContainerRefreshBridge.calls == 1 }),
        ]
        for situation in situations {
            for scheme in ["livecontainer2", "livecontainer3"] {
                clearTestState()
                situation.prepare()
                let before = sharedRefreshState()
                precondition(before.count > 0)
                await openAnotherLiveContainer(scheme: scheme)
                precondition(sharedRefreshState() == before,
                             "opening \(scheme) changed the primary's refresh state while \(situation.name)")
                precondition(LiveContainerRefreshBridge.calls == 0 && LiveContainerNetworkPreflight.checks == 0 &&
                             BGTaskScheduler.shared.requests.isEmpty && UNUserNotificationCenter.shared.requests.isEmpty,
                             "opening \(scheme) started or scheduled a refresh while \(situation.name)")
            }
            clearTestState()
            situation.prepare()
            await openAnotherLiveContainer(scheme: "livecontainer")
            precondition(situation.primaryChanged(), "the primary's own start no longer acts while \(situation.name)")
        }

        // Every other way into the scheduler is closed in LC2 as well, also
        // while the primary still has a host replacement to check.
        clearTestState()
        situations[1].prepare()
        defaults.set(true, forKey: enabledKey)
        defaults.set(Date().addingTimeInterval(-60), forKey: earliestEligibleKey)
        LCUtils.scheme = "livecontainer2"
        let untouched = sharedRefreshState()
        let delivered = BGTask()
        await execute(source: "bgprocessing", task: delivered)
        precondition(delivered.completions == [true], "iOS still has to be told that its task ended")
        runNow(requestID: UUID().uuidString, origin: "home")
        await requestRefreshNow()
        scheduleChanged()
        record(source: "manual_selected_app", result: "verified", detail: "another container")
        for _ in 0..<200 { await Task.yield() }
        precondition(sharedRefreshState() == untouched && LiveContainerRefreshBridge.calls == 0 &&
                     BGTaskScheduler.shared.requests.isEmpty && UNUserNotificationCenter.shared.requests.isEmpty,
                     "a second LiveContainer still reached the primary's refresh state")

        // iOS keeps requests of an earlier version across an update and ends an
        // app it starts for a task without a handler. Both identifiers therefore
        // keep a handler that finishes, and only LC2's own work is withdrawn.
        clearTestState()
        LCUtils.scheme = "livecontainer2"
        let processing = "com.kdt.livecontainer.FIXTURE.sidestore.automatic-refresh"
        withdrawSecondaryBackgroundWork(info: ["BGTaskSchedulerPermittedIdentifiers": [processing, processing + ".watchdog"],
                                               "UIBackgroundModes": ["processing", "fetch"]])
        let both: Set<String> = [processing, processing + ".watchdog"]
        precondition(Set(BGTaskScheduler.shared.handlers.keys) == both && Set(BGTaskScheduler.shared.cancelled) == both)
        for handler in BGTaskScheduler.shared.handlers.values {
            let leftover = BGTask()
            handler(leftover)
            precondition(leftover.completions == [true] && LiveContainerRefreshBridge.calls == 0)
        }
        precondition(UNUserNotificationCenter.shared.removed == [warningIdentifier] &&
                     LiveContainerAutoRefreshAlarmProvider.withdrawals == 1 && sharedRefreshState().count == 0,
                     "LC2 must withdraw exactly its own reminder and alarm and write nothing")
        clearTestState()
        print("SECONDARY_CONTAINER_LEAVES_REFRESH_STATE_ALONE")
    }

    /// Automatic refresh as iOS and people really use the app: started without a screen, opened, left in the
    /// middle, and closed by an app that opens.
    static func exerciseAutomaticRefresh() async {
        typealias Bridge = LiveContainerRefreshBridge
        typealias Check = LiveContainerNetworkPreflight
        let hour: TimeInterval = 60 * 60
        let ids = LiveContainerRefreshTaskIdentifiers(processing: "fixture.refresh", watchdog: "fixture.refresh.watchdog")
        func begin(due: Bool = true, frequency: String = "interval", deadline: TimeInterval = 50 * 60) {
            clearTestState()
            identifiers = ids; processingRegistered = true; watchdogRegistered = true
            defaults.set(true, forKey: enabledKey)
            defaults.set(frequency, forKey: frequencyKey)
            defaults.set(Date().addingTimeInterval(due ? -60 : hour), forKey: earliestEligibleKey)
            defaults.set(Date().addingTimeInterval(deadline), forKey: deadlineKey)
        }
        func history() -> [String] {
            // This program has no list of allowed tasks, which register() writes down as well.
            (defaults.array(forKey: historyKey) as? [[String: String]] ?? []).filter { $0["source"] != "scheduler" }
                .map { "\($0["source"] ?? "")/\($0["result"] ?? "")" }
        }
        func messages() -> [UNNotificationRequest] {
            UNUserNotificationCenter.shared.requests.filter { $0.identifier != warningIdentifier }
        }
        func kinds() -> [String] { messages().map { $0.content.userInfo["kind"] as? String ?? "" } }
        func plannedStart() -> TimeInterval? {
            BGTaskScheduler.shared.requests.last { $0 is BGProcessingTaskRequest }?.earliestBeginDate?.timeIntervalSinceNow
        }
        func sent() { defaults.set(defaults.string(forKey: activeRunKey), forKey: uncertainMutationKey) }
        // SideStore's part of the app removes the mark as soon as a result that it can trust has arrived.
        func answered() { defaults.removeObject(forKey: uncertainMutationKey) }

        // iOS starts the closed app for its task. The refresh belongs to that task, and iOS hears that it is
        // done only after the result is written down and the next task is requested.
        for closed in [true, false] {
            begin()
            UIApplication.shared.applicationState = .background
            if closed { registered = false; launch() }
            await settle()
            precondition(Bridge.calls == 0, "a refresh began outside the time that iOS gives with its task")
            let task = BGProcessingTask()
            var toldEarly = true, standby: TimeInterval?, atEnd: (String?, TimeInterval?)?
            Bridge.during = {
                await pause()
                toldEarly = !task.completions.isEmpty
                standby = plannedStart()
                precondition(V3ScreenAwake.holds == 0, "a refresh at night keeps the screen on")
            }
            task.whenCompleted = { atEnd = (defaults.string(forKey: lastResultKey), plannedStart()) }
            handle(task, source: "bgprocessing")
            await settle()
            precondition(Bridge.calls == 1 && !toldEarly && task.completions == [true], "iOS was told too early that the refresh is done")
            precondition(history() == ["bgprocessing/verified"], "the refresh was not written down as iOS's own: \(history())")
            precondition(atEnd?.0 == "verified" && (atEnd?.1 ?? 0) > 5 * hour, "the app may be suspended before the next refresh is planned")
            precondition((standby ?? 0) > 25 * 60, "no request stands by in case iOS ends the app during the refresh")
            precondition(kinds() == ["verified"] && messages()[0].content.sound == nil &&
                         messages()[0].content.interruptionLevel == .passive, "an automatic refresh at night has to be quiet")
            precondition(UIApplication.shared.extraTime.isEmpty)
        }

        // A task that finds another refresh running keeps the app awake for it and answers with its result.
        // The mark of that refresh only says that it has sent something. It is no open question.
        for (expires, afterSending) in [(false, false), (true, false), (false, true), (true, true)] {
            begin()
            let task = BGProcessingTask()
            var whileRunning: [Bool]?
            Bridge.during = {
                if afterSending { sent() }
                if case .proceed = uncertaintyAdmission() {} else { preconditionFailure("a running refresh is shown as one that was cut off") }
                handle(task, source: "bgprocessing")
                runNow(requestID: UUID().uuidString, origin: "refreshManager")
                await pause()
                whileRunning = task.completions
                precondition(V3ScreenAwake.holds == 1, "locking the phone cuts this refresh off")
                if expires { task.expirationHandler?(); await pause() }
            }
            runNow(requestID: UUID().uuidString, origin: "home")
            await settle()
            precondition(Bridge.calls == 1 && whileRunning == [] && task.completions == [!expires],
                         "sent \(afterSending): iOS was told \(task.completions), \(whileRunning ?? []) while the refresh was running")
            precondition(history() == ["manual/verified", "manual/coalesced"],
                         "the end of iOS's time, or a second request, was written into a refresh that is not its own: \(history())")
            precondition(V3ScreenAwake.holds == 0)
        }

        // iOS takes its time back. Before anything was sent the refresh is simply tried again. After that its
        // result is unknown, and only a person can settle it.
        for afterSending in [false, true] {
            begin()
            UIApplication.shared.applicationState = .background
            let task = BGProcessingTask()
            var atEnd: String?
            task.whenCompleted = { atEnd = defaults.string(forKey: lastResultKey) }
            let hold: @MainActor () async throws -> Void = {
                if afterSending { sent() }
                task.expirationHandler?()
                try Task.checkCancellation()
            }
            if afterSending { Bridge.during = hold } else { Check.during = hold }
            handle(task, source: "bgprocessing")
            await settle()
            precondition(task.completions == [false] && atEnd == "expired" && history() == ["bgprocessing/expired"])
            precondition(defaults.string(forKey: activeRunKey) == nil && activeRun == nil && activeWork == nil)
            precondition((defaults.string(forKey: uncertainMutationKey) != nil) == afterSending)
            if afterSending { precondition(defaults.bool(forKey: retryExhaustedKey)) }
            else { precondition(plannedStart().map { $0 > 200 && $0 < 400 } == true, "the refresh is not tried again soon") }
        }

        // The result is already here when iOS takes its time back, or when somebody opens an app. It counts, and
        // nothing is repeated.
        for ending in ["iOS", "app"] {
            begin()
            let task = BGProcessingTask()
            Bridge.during = { sent() }
            Bridge.after = {
                answered()
                if ending == "iOS" { task.expirationHandler?() } else { precondition(!mayCloseForAnApp()); closeForAnApp() }
                try Task.checkCancellation()
            }
            if ending == "iOS" { handle(task, source: "bgprocessing") } else { openScreen() }
            await settle()
            precondition(history() == [(ending == "iOS" ? "bgprocessing" : "launch_or_resume") + "/verified"], "\(ending): \(history())")
            precondition(task.completions == (ending == "iOS" ? [true] : []) && plannedStart().map { $0 > 5 * hour } == true)
        }
        for reopen in [false, true] {
            begin()
            let task = BGProcessingTask()
            if !reopen { Bridge.resultFailure = .installation }
            Bridge.after = {
                if reopen { defaults.set(true, forKey: hostHandoffKey); defaults.set(defaults.string(forKey: activeRunKey), forKey: hostHandoffRunKey) }
                task.expirationHandler?()
                try Task.checkCancellation()
            }
            handle(task, source: "bgprocessing")
            await settle()
            precondition(history() == ["bgprocessing/" + (reopen ? "host_handoff_awaiting_relaunch" : "failure")] && task.completions == [false], "\(history())")
            precondition(activeRun == nil && defaults.object(forKey: nextRetryKey) == nil && defaults.bool(forKey: retryExhaustedKey) == !reopen)
        }

        // An app inside LiveContainer with a wrong signature is news of its own. The refresh stays confirmed and
        // does not start again. Apps that LiveContainer does not sign are no news.
        for (guest, password, reported) in [(FakeGuest(), "fixture", true), (FakeGuest(appInfo: FakeAppInfo(dontSign: true)), "fixture", false),
                                            (FakeGuest(appInfo: FakeAppInfo(is32bit: true)), "fixture", false), (FakeGuest(), nil, false)] as [(FakeGuest, String?, Bool)] {
            begin()
            DataManager.shared.model.apps = [guest]
            LCSharedUtils.password = password
            openScreen()
            await settle()
            precondition(history() == (reported ? ["launch_or_resume/guest_signature_invalid"] : []) + ["launch_or_resume/verified"], "\(history())")
            precondition(plannedStart().map { $0 > 5 * hour } == true, "one app with a wrong signature starts the whole refresh again")
        }

        // By day the VPN is often off. A try on the open screen does not use up the ones for the night.
        begin()
        Check.error = NSError(domain: "LiveContainerRefresh.Network", code: 2)
        for _ in 0..<5 {
            defaults.removeObject(forKey: nextRetryKey)
            defaults.removeObject(forKey: lastAttemptKey)
            openScreen()
            await settle()
        }
        precondition(Check.checks == 5 && defaults.integer(forKey: retryCountKey) == 0 && !defaults.bool(forKey: retryExhaustedKey))
        precondition(plannedStart().map { $0 > 50 * 60 && $0 < 70 * 60 } == true, "every look into the app starts a try that fails")

        // "Last started by iOS" is a refresh, not every moment in which iOS woke the app.
        begin(due: false)
        let early = BGProcessingTask()
        handle(early, source: "bgprocessing")
        await settle()
        precondition(early.completions == [true] && defaults.object(forKey: lastTaskKey) == nil && defaults.object(forKey: lastWakeKey) != nil)

        // LiveContainer's own screen. A refresh that is due starts, but not before the screen stayed open.
        begin()
        registered = false
        launch()
        openScreen()
        await settle()
        precondition(Bridge.calls == 1 && history() == ["launch_or_resume/verified"] && kinds() == ["started", "verified"])
        precondition(UIApplication.shared.extraTime.isEmpty, "the time iOS gave for leaving the app was not given back")
        precondition(messages().allSatisfy { $0.content.sound == nil } && Set(messages().map(\.identifier)).count == 1)
        for leave in [{ cancelWaitingStart() }, { precondition(mayCloseForAnApp()) }, { UIApplication.shared.applicationState = .inactive }] {
            begin()
            openScreenDelay = 0.02
            openScreen()
            leave()
            await settle()
            precondition(Bridge.calls == 0 && history().isEmpty, "a refresh began although the person had left the screen")
        }
        // While SideStore is busy, an app is being opened, or the last try is less than a minute ago, the refresh
        // waits for its turn and uses up no try.
        for reason in ["SideStore", "app", "minute"] {
            begin()
            openScreenDelay = 0.005
            V3ServiceBridge.shared.isMutating = reason == "SideStore"
            if reason == "app" { DataManager.shared.model.apps = [FakeGuest(isAppRunning: true)] }
            if reason == "minute" { defaults.set(Date(), forKey: lastAttemptKey) }
            openScreen()
            for _ in 0..<10 { await pause() }
            precondition(Bridge.calls == 0 && Check.checks == 0 && history().isEmpty && waitingStart != nil, reason)
            V3ServiceBridge.shared.isMutating = false
            DataManager.shared.model.apps = []
            defaults.removeObject(forKey: lastAttemptKey)
            await settle()
            precondition(Bridge.calls == 1 && history() == ["launch_or_resume/verified"], reason)
        }
        // Outside the time for it nothing starts, unless the refresh is already missing.
        for (frequency, deadline, starts) in [("daily", 13 * hour, false), ("daily", 11 * hour, true), ("weekly", 25 * hour, false),
                                              ("weekly", 23 * hour, true), ("interval", 2 * hour, false), ("daily", -hour, true)] {
            begin(frequency: frequency, deadline: deadline)
            openScreen()
            await settle()
            precondition((Bridge.calls == 1) == starts, "\(frequency) with \(deadline / hour) hours left")
        }
        begin(frequency: "daily", deadline: 13 * hour)
        defaults.set(Date().addingTimeInterval(-3 * hour), forKey: wantedKey)
        openScreen()
        await settle()
        precondition(Bridge.calls == 1, "a refresh that is already missing waited for the next night")
        begin(due: false)
        openScreen()
        await settle()
        precondition(Bridge.calls == 0)

        // A person opens an app, which ends LiveContainer. A refresh that started by itself and has sent nothing
        // steps aside and stays due. Every other one is a question for the person.
        for (asked, step) in [(false, "check"), (false, "start"), (false, "sent"), (true, "check"), (true, "start"), (true, "sent")] {
            begin()
            let afterSending = step == "sent"
            var may: Bool?, stopped = false, goesOn = true
            let hold: @MainActor () async throws -> Void = {
                if afterSending { sent() }
                may = mayCloseForAnApp()
                if may == false { closeForAnApp() }
                stopped = activeRun == nil
                goesOn = !Task.isCancelled
                try Task.checkCancellation()
            }
            if step == "check" { Check.during = hold } else { Bridge.during = hold }
            if asked { runNow(requestID: UUID().uuidString, origin: "home") } else { openScreen() }
            await settle()
            precondition(may == (!asked && !afterSending) && stopped == !afterSending, "asked \(asked), \(step)")
            precondition(goesOn == afterSending, "a refresh that was put off could still send something")
            if afterSending {
                precondition(history() == ["\(asked ? "manual" : "launch_or_resume")/verified"], "a refresh that was sent has to go on")
            } else {
                precondition(history() == ["\(asked ? "manual" : "launch_or_resume")/postponed"])
                precondition(defaults.string(forKey: uncertainMutationKey) == nil && !defaults.bool(forKey: retryExhaustedKey) &&
                             defaults.string(forKey: lastErrorKey) == nil && !kinds().contains("failed"))
                registered = false
                register()
                precondition(defaults.string(forKey: uncertainMutationKey) == nil && compactWorkIsDue(now: Date()),
                             "opening an app paused automatic refresh")
            }
        }

        // The app was closed in the middle. Only a refresh that had reached SideStore leaves something to check.
        for checked in ["pending", "passed", "deferred_to_owned_probe", nil] {
            for marked in [false, true] {
                begin()
                let run = UUID().uuidString
                var record: [String: Any] = ["run_id": run, "request_id": "", "origin": "scheduler", "source": "bgprocessing",
                                             "state": "running", "started_at": Date().timeIntervalSince1970]
                record["network_preflight"] = checked
                saveRunRecord(record, runID: run)
                defaults.set(run, forKey: activeRunKey)
                if marked { defaults.set(run, forKey: uncertainMutationKey) }
                registered = false
                register()
                precondition((defaults.string(forKey: uncertainMutationKey) == run) == (marked || checked != "pending"))
                precondition(runLedger()[run]?["state"] as? String == "failed" && defaults.string(forKey: activeRunKey) == nil)
            }
        }
        // The same when LiveContainer was closed while LocalDevVPN was open: the refresh goes on after the return.
        begin()
        Check.returnsFromVPN = true
        openScreenDelay = 60
        openScreen()
        await settle()
        precondition(Bridge.calls == 1 && history() == ["vpn_return/verified"])

        // Whoever leaves LiveContainer leaves the refresh some time. It is given back, and when it is used up,
        // only a refresh that nobody asked for and that has sent nothing stops.
        for asked in [false, true] {
            begin()
            var extra = 0
            Check.during = { precondition(UIApplication.shared.extraTime.isEmpty, "extra time began before there was anything to finish") }
            Bridge.during = {
                extra = UIApplication.shared.extraTime.count
                UIApplication.shared.extraTime.values.forEach { $0() }
                precondition(UIApplication.shared.extraTime.isEmpty, "iOS ends an app that keeps its extra time")
                try Task.checkCancellation()
            }
            if asked { runNow(requestID: UUID().uuidString, origin: "home") } else { openScreen() }
            await settle()
            precondition(extra == 1 && UIApplication.shared.extraTime.isEmpty)
            precondition(history() == [asked ? "manual/verified" : "launch_or_resume/postponed"])
        }

        // Someone can stop a refresh, also after a second request came in.
        begin()
        var second = ""
        Check.during = {
            second = UUID().uuidString
            runNow(requestID: second, origin: "home")
            await pause()
            requestCancellation(runID: UUID().uuidString, requestID: UUID().uuidString)
            precondition(!Task.isCancelled, "a request for another refresh stopped this one")
            requestCancellation(runID: defaults.string(forKey: activeRunKey) ?? "", requestID: "")
            try Task.checkCancellation()
        }
        openScreen()
        await settle()
        precondition(Bridge.calls == 0 && history().first == "launch_or_resume/failure" && history().contains("manual/coalesced"),
                     "the running refresh could not be stopped: \(history())")
        precondition(messages().first { $0.content.userInfo["request_id"] as? String == second }?.content.sound != nil,
                     "the answer to a person has to be heard")

        await exercisePlanning()

        // The page says what is really going on, and what it copies for a helper says so too.
        func state() -> V3AutomaticRefreshState { V3AutomaticRefreshState(.now()) }
        func told() -> String { planDiagnostics().joined(separator: "\n") }
        clearTestState()
        precondition(state() == .off && told().contains("scheduled_enabled=false") && told().contains("next_start=none"))
        begin()
        precondition(state() == .on && V3AutomaticRefreshFacts.now().nextStart != nil)
        for (status, expected) in [(UIBackgroundRefreshStatus.denied, V3AutomaticRefreshState.notAllowed), (.restricted, .restricted)] {
            UIApplication.shared.backgroundRefreshStatus = status
            precondition(state() == expected)
        }
        UIApplication.shared.backgroundRefreshStatus = .available
        processingRegistered = false
        BGTaskScheduler.shared.requests = []
        schedule()
        precondition(state() == .impossible && V3AutomaticRefreshFacts.now().nextStart == nil && BGTaskScheduler.shared.requests.isEmpty,
                     "the page promises a refresh that iOS will never start")
        processingRegistered = true
        defaults.set(Date().addingTimeInterval(-23 * hour), forKey: wantedKey)
        precondition(state() == .on)
        defaults.set(Date().addingTimeInterval(-37 * hour), forKey: wantedKey)
        precondition(state() == .missing)
        begin()
        let cutOff = BGProcessingTask()
        var whileRunning: V3AutomaticRefreshState?
        Bridge.during = {
            sent()
            whileRunning = state()
            cutOff.expirationHandler?()
            try Task.checkCancellation()
        }
        handle(cutOff, source: "bgprocessing")
        await settle()
        precondition(whileRunning == .running && state() == .unknownResult && V3AutomaticRefreshFacts.now().lastStartByIOS != nil)
        let line = told().components(separatedBy: "\n").first { $0.hasPrefix("run=") } ?? ""
        for part in ["source=bgprocessing", "state=failed", "result=expired", "network=passed", "error_id=SS-VERIFY-C04"] {
            precondition(line.contains(part), "\(part) is missing in: \(line)")
        }
        precondition(told().contains("waits_for_check=true") && told().contains("next_start=none"))
        Bridge.during = nil
        precondition(acknowledgeUncertaintyAfterUserDeviceCheck(uncertaintyTicket()!))
        precondition(state() == .refreshByHand)
        runNow(requestID: UUID().uuidString, origin: "refreshManager")
        await settle()
        precondition(state() == .on && V3AutomaticRefreshFacts.now().lastConfirmed != nil && plannedStart().map { $0 > 5 * hour } == true,
                     "after a confirmed refresh by hand automatic refresh does not go on")
        precondition(!told().contains("spotify"), "the copied text names an app")
        defaults.set(true, forKey: hostHandoffKey)
        precondition(state() == .reopen)
        clearTestState()
        print("AUTOMATIC_REFRESH_KEEPS_ITS_TIME")
    }

    /// When a refresh is wanted, from when iOS may do it, and when a missing one is worth a warning.
    static func exercisePlanning() async {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = TimeZone(identifier: "UTC")!
        func day(_ day: Int, _ hour: Int, _ minute: Int = 0) -> Date {
            calendar.date(from: DateComponents(year: 2026, month: 12, day: day, hour: hour, minute: minute))!
        }
        for (wanted, first) in [(day(10, 10), day(11, 10)), (day(10, 3), day(11, 9)), (day(10, 22), day(12, 9)), (day(10, 20, 59), day(11, 20, 59))] {
            precondition(LiveContainerRefreshPolicy.overdueDate(wanted: wanted, calendar: calendar) == first)
            // Looking into the app again and again must not push the warning away.
            var now = wanted
            while now < first {
                precondition(LiveContainerRefreshPolicy.warningDate(wanted: wanted, now: now, calendar: calendar) == first)
                now.addTimeInterval(37 * 60)
            }
            let next = LiveContainerRefreshPolicy.warningDate(wanted: wanted, now: first, calendar: calendar)
            precondition(next > first && next.timeIntervalSince(first) <= 25 * 60 * 60 && (9..<21).contains(calendar.component(.hour, from: next)))
        }

        func plan(_ frequency: String, now: Date, confirmed: Date? = nil) -> Date {
            clearTestState()
            defaults.set(true, forKey: enabledKey)
            defaults.set(frequency, forKey: frequencyKey)
            defaults.set(600, forKey: minutesKey)
            defaults.set(6, forKey: weekdayKey)
            if let confirmed {
                let target = nextDate(after: confirmed)
                defaults.set(target, forKey: deadlineKey)
                defaults.set(target, forKey: satisfiedDeadlineKey)
                defaults.set(confirmed, forKey: lastSuccessfulKey)
                precondition(warningDate(now: now) == nil, "a confirmed refresh still counts as missing")
            }
            let target = advanceTarget(now: now)
            precondition(defaults.object(forKey: wantedKey) as? Date == target && defaults.object(forKey: satisfiedDeadlineKey) == nil)
            return target
        }
        let zone = Calendar.autoupdatingCurrent
        func local(_ day: Int, _ hour: Int) -> Date {
            zone.date(from: DateComponents(year: 2026, month: 12, day: day, hour: hour))!
        }
        // Every day at 10:00: the first night counts, and so does a refresh in the night or shortly before.
        precondition(plan("daily", now: local(10, 20)) == local(11, 10))
        precondition(plan("daily", now: local(11, 3), confirmed: local(11, 3)) == local(12, 10))
        precondition(plan("daily", now: local(11, 9), confirmed: local(11, 9)) == local(12, 10))
        precondition(plan("daily", now: local(11, 12), confirmed: local(11, 12)) == local(12, 10))
        // Every week on Friday (day 11 is one): the night before counts, and a refresh in the week changes nothing.
        precondition(plan("weekly", now: local(8, 12)) == local(11, 10))
        precondition(plan("weekly", now: local(10, 23), confirmed: local(10, 23)) == local(18, 10))
        precondition(plan("weekly", now: local(8, 12), confirmed: local(8, 12)) == local(11, 10))
        precondition(plan("interval", now: local(8, 12), confirmed: local(8, 12)) == local(8, 18))

        // Tries that are used up: the target moves on when it has passed, but the refresh is missing since then.
        clearTestState()
        identifiers = LiveContainerRefreshTaskIdentifiers(processing: "fixture.refresh", watchdog: "fixture.refresh.watchdog")
        processingRegistered = true; watchdogRegistered = true
        defaults.set(true, forKey: enabledKey)
        defaults.set("daily", forKey: frequencyKey)
        let parts = zone.dateComponents([.hour, .minute], from: Date().addingTimeInterval(7 * 60 * 60))
        defaults.set(parts.hour! * 60 + parts.minute!, forKey: minutesKey)
        let target = advanceTarget(now: Date())
        defaults.set(true, forKey: retryExhaustedKey)
        schedule()
        let request = BGTaskScheduler.shared.requests.last { $0 is BGProcessingTaskRequest }?.earliestBeginDate
        precondition(request.map { $0 > target && $0 < target.addingTimeInterval(24 * 60 * 60) } == true,
                     "after its tries were used up nothing is planned until somebody opens the app")
        precondition(defaults.bool(forKey: retryExhaustedKey) && !compactWorkIsDue(now: Date()))
        let moved = advanceTarget(now: target.addingTimeInterval(60))
        precondition(moved > target && !defaults.bool(forKey: retryExhaustedKey) && defaults.object(forKey: wantedKey) as? Date == target)
        // It waits for the person while something has to be checked by hand.
        for key in [uncertainMutationKey, manualOnlyAfterUncertaintyKey, hostHandoffKey] {
            BGTaskScheduler.shared.requests = []
            if key == uncertainMutationKey { defaults.set(UUID().uuidString, forKey: key) } else { defaults.set(true, forKey: key) }
            schedule()
            precondition(BGTaskScheduler.shared.requests.isEmpty, "\(key) did not hold automatic refresh back")
            defaults.removeObject(forKey: key)
        }

        // The reminder and the alarm come when a whole day has passed, not at the time iOS was asked for.
        clearTestState()
        defaults.set(true, forKey: enabledKey)
        schedule()
        for _ in 0..<50 { await Task.yield() }
        let reminder = UNUserNotificationCenter.shared.requests.last { $0.identifier == warningIdentifier }?.trigger?.timeInterval
        precondition(reminder.map { $0 > 29 * 60 * 60 } == true, "a refresh that is only waiting for iOS is reported as a problem")
        precondition(LiveContainerAutoRefreshAlarmProvider.alarms.allSatisfy { $0.timeIntervalSinceNow > 29 * 60 * 60 })
        for (since, reported) in [(-23.0, false), (-37.0, true), (-37.0, true)] {
            defaults.set(Date().addingTimeInterval(since * 60 * 60), forKey: wantedKey)
            defaults.removeObject(forKey: historyKey)
            if reported { defaults.removeObject(forKey: warnedDeadlineKey) }
            schedule(); schedule(); recoverAfterLaunchOrResume()
            let reports = (defaults.array(forKey: historyKey) as? [[String: String]] ?? []).filter { $0["result"] == "missed_window" }
            precondition(reports.count == (reported ? 1 : 0), "\(since) hours: \(reports.count)")
        }
    }

    static func exercise() async {
        // Before any store access: every key below is cross-process state, and
        // the runner has no App Group entitlement to resolve one.
        HarnessContainerFileManager.install()
        // This executable's own Info.plist declares no ALTAppGroups, so with
        // nothing published the resolver has no group and correctly reports an
        // unavailable shared store. Publish one, which is what the host does
        // before the scheduler ever runs.
        V3SharedAppGroup.publishRuntimeGroup(V3SharedAppGroup.packagedGroup)
        clearTestState()
        UNUserNotificationCenter.shared.settings = UNNotificationSettings(authorizationStatus: .denied)
        await LiveContainerAutoRefreshScheduler.requestNotificationPermissionFromUserAction()
        precondition(UIApplication.shared.openedURLs.contains(URL(string: UIApplication.openSettingsURLString)!))
        clearTestState()
        let noOp = BGTask()
        defaults.set(true, forKey: enabledKey)
        defaults.set(Date().addingTimeInterval(3600), forKey: earliestEligibleKey)
        await execute(source: "bgprocessing", task: noOp)
        precondition(LiveContainerRefreshBridge.calls == 0 && noOp.completions == [true])
        precondition(LiveContainerNetworkPreflight.checks == 0)

        for (code, state) in [(1, "WIFI_UNAVAILABLE"), (2, "VPN_UNAVAILABLE")] {
            clearTestState()
            defaults.set(true, forKey: enabledKey)
            LiveContainerNetworkPreflight.error = NSError(domain: "LiveContainerRefresh.Network", code: code)
            let blocked = BGTask()
            await execute(source: "bgprocessing", task: blocked)
            precondition(LiveContainerRefreshBridge.calls == 0 && blocked.completions == [false])
            precondition(defaults.string(forKey: healthStateKey) == state)
            precondition(defaults.object(forKey: nextRetryKey) is Date)
        }

        clearTestState()
        let disabled = BGTask()
        await execute(source: "bgprocessing", task: disabled)
        precondition(LiveContainerRefreshBridge.calls == 0 && disabled.completions == [true])

        // The success bit alone, ACK alone, or unchanged validity cannot establish renewal.
        let unverifiedEvidence: [[String: Any]?] = [nil,
            ["version": 1, "mutationDispatched": true, "installAcknowledged": true,
             "profileStore": "unavailable", "renewal": "unknown", "certificate": "valid"],
            ["version": 1, "mutationDispatched": true, "installAcknowledged": true,
             "profileStore": "matched", "renewal": "unchanged", "certificate": "valid"],
            ["version": 1, "mutationDispatched": false, "installAcknowledged": true,
             "profileStore": "matched", "renewal": "extended", "certificate": "valid"]]
        for evidence in unverifiedEvidence {
            clearTestState()
            LiveContainerRefreshBridge.verificationEvidence = evidence
            let unverified = BGTask()
            await execute(source: "manual", task: unverified)
            precondition(LiveContainerRefreshBridge.calls == 1 && unverified.completions == [false],
                         "unverified or contradictory producer observations reported success")
            precondition(defaults.object(forKey: lastSuccessfulKey) == nil && defaults.object(forKey: nextRetryKey) == nil,
                         "unverified renewal marked success or scheduled replay")
        }

        clearTestState()
        let successful = BGTask()
        var completionNotificationObservedAfterCommit = false
        UNUserNotificationCenter.shared.onAdd = { notification in
            // Titles are localized presentation, not the notification protocol.
            // This CLI harness has no .lproj bundle, so prose correctly fails closed.
            guard notification.content.userInfo["kind"] as? String == "verified",
                  let runID = notification.content.userInfo["run_id"] as? String,
                  let requestID = notification.content.userInfo["request_id"] as? String,
                  let terminal = runLedger()[runID] else { return }
            precondition(notification.content.title == V3Localization.prose("Refresh completed"),
                         "success notification bypassed the production localization policy")
            var attempt = V3RefreshAllAttemptState()
            attempt.begin(requestID: requestID)
            let homeObservedCompletion = attempt.observe(terminal)
            let verifiedSummary = V3RefreshAllTerminalEvidencePolicy.verifiedSummary(
                terminal["manifest_summary"] as? [String: Any], record: terminal, runID: runID)
            completionNotificationObservedAfterCommit =
                defaults.string(forKey: activeRunKey) == nil &&
                defaults.string(forKey: activeManualRequestKey) == nil &&
                terminal["run_id"] as? String == runID &&
                terminal["request_id"] as? String == requestID &&
                terminal["state"] as? String == "completed" &&
                verifiedSummary && homeObservedCompletion && attempt.phase == .completed &&
                defaults.dictionary(forKey: verificationKey)?["run_id"] as? String == runID
        }
        await execute(source: "manual", task: successful)
        precondition(LiveContainerRefreshBridge.calls == 1 && successful.completions == [true])
        guard let successfulRunID = defaults.dictionary(forKey: verificationKey)?["run_id"] as? String else {
            preconditionFailure("successful refresh must persist its run identity")
        }
        precondition(LiveContainerNetworkPreflight.runIDs == [successfulRunID],
                     "preflight must be owned by the same run that reaches the refresh bridge")
        precondition(defaults.string(forKey: lastResultKey) == "verified")
        precondition(defaults.string(forKey: activeRunKey) == nil)
        precondition(defaults.string(forKey: expectedRunKey) == nil)
        precondition(completionNotificationObservedAfterCommit,
                     "success notification preceded the same run's terminal commit and ownership clear")

        // Manager Manual Refresh and a later Home Refresh All keep distinct
        // request/run identities; the old successful manifest cannot satisfy the new request.
        clearTestState()
        let managerRequest = UUID().uuidString
        await execute(source: "manual", manualRequestID: managerRequest, manualOrigin: "refreshManager")
        let managerRecord = runLedger().values.first { $0["request_id"] as? String == managerRequest }!
        let managerRun = managerRecord["run_id"] as! String
        let homeRequest = UUID().uuidString
        let oldManifest = defaults.dictionary(forKey: verificationKey)!
        precondition(managerRecord["manifest"] == nil &&
                     (managerRecord["manifest_summary"] as? [String: Any])?["run_id"] as? String == managerRun,
                     "completed ledger history should retain a compact proof summary, not a full manifest")
        defaults.set(oldManifest, forKey: verificationKey)
        await execute(source: "manual", manualRequestID: homeRequest, manualOrigin: "home")
        let homeRecord = runLedger().values.first { $0["request_id"] as? String == homeRequest }!
        let homeRun = homeRecord["run_id"] as! String
        precondition(managerRecord["origin"] as? String == "refreshManager")
        precondition(homeRecord["origin"] as? String == "home")
        precondition(homeRun != managerRun, "new manual request reused an earlier run ID")
        precondition(homeRecord["state"] as? String == "completed")
        precondition((homeRecord["manifest_summary"] as? [String: Any])?["run_id"] as? String == homeRun &&
                     defaults.dictionary(forKey: verificationKey)?["run_id"] as? String == homeRun,
                     "old manifest satisfied the new request")
        precondition(runLedger()[managerRun]?["state"] as? String == "completed")

        clearTestState()
        LiveContainerRefreshBridge.fails = true
        let failed = BGTask()
        await execute(source: "manual", task: failed)
        precondition(failed.completions == [false])
        precondition(defaults.string(forKey: lastResultKey) == "failure")
        precondition(defaults.object(forKey: nextRetryKey) == nil,
                     "unknown post-dispatch failure cannot authorize automatic replay")
        let currentFailure = defaults.dictionary(forKey: currentRunFailureKey)!
        precondition(currentFailure["run_id"] as? String == currentFailure["correlation"] as? String)
        precondition(currentFailure["operation"] as? String == "refresh")
        precondition(currentFailure["stage"] as? String == "command")
        precondition(currentFailure["code"] as? String == "failed")
        precondition(currentFailure["safe_message"] as? String ==
                     "Refresh failed during command, but no safe underlying cause was available.\nError ID: SS-CMD-C11")
        precondition(currentFailure["retryable"] as? String == "unknown")
        let failedRunID = currentFailure["run_id"] as! String
        let failedLedgerRecord = runLedger()[failedRunID]!
        precondition(failedLedgerRecord["manifest"] == nil &&
                     (failedLedgerRecord["manifest_summary"] as? [String: Any])?["run_id"] as? String == failedRunID,
                     "failed history should be bounded to the structured failure and manifest summary")
        precondition(UNUserNotificationCenter.shared.requests.contains {
            $0.content.userInfo["kind"] as? String == "failed" &&
            $0.content.userInfo["run_id"] as? String == failedRunID &&
            $0.content.title == V3Localization.prose("Refresh failed")
        }, "failed run did not emit its correlated, localized notification")

        clearTestState()
        LiveContainerRefreshBridge.incomplete = true
        
        let omitted = BGTask()
        await execute(source: "manual", task: omitted)
        precondition(omitted.completions == [false])
        precondition(defaults.string(forKey: lastErrorKey) ==
                     "Refresh failed during refreshVerification, but no safe underlying cause was available.\nError ID: SS-VERIFY-C12")
        let omittedFailure = defaults.dictionary(forKey: currentRunFailureKey)!
        precondition(omittedFailure["operation"] as? String == "refresh")
        precondition(omittedFailure["stage"] as? String == "refreshVerification")
        precondition(omittedFailure["code"] as? String == "missingResult")
        precondition(omittedFailure["correlation"] as? String == omittedFailure["run_id"] as? String)
        precondition(omittedFailure["retryable"] as? String == "unknown")

        for stage in [CombinedFailure.Stage.authentication, .signing, .installation, .uniqueDeviceID] {
            clearTestState()
            LiveContainerRefreshBridge.resultFailure = stage
            let failed = BGTask()
            await execute(source: "manual", task: failed)
            precondition(failed.completions == [false])
            let terminal = defaults.dictionary(forKey: currentRunFailureKey)!
            let failure = terminal["failure"] as! [String: Any]
            precondition(failure["stage"] as? String == stage.rawValue &&
                         terminal["underlying_code"] as? Int == 77)
            precondition(terminal["retryable"] as? String == "unknown")
            precondition((terminal["safe_message"] as? String ?? "").contains(stage.rawValue))
            precondition(!String(describing: terminal).contains("SECRET_TOKEN"))
            precondition(defaults.object(forKey: nextRetryKey) == nil,
                         "a stage without proven pre-mutation evidence cannot authorize replay")
        }
        clearTestState()
        LiveContainerRefreshBridge.resultFailure = .installation
        LiveContainerRefreshBridge.resultRetryable = false
        await execute(source: "manual", task: BGTask())
        precondition(defaults.object(forKey: nextRetryKey) == nil)
        precondition(defaults.dictionary(forKey: currentRunFailureKey)?["retryable"] as? Bool == false)
        let mixedRun = UUID().uuidString
        defaults.set(["version": 2, "schema": "LiveContainerRefreshManifestV2",
                      "run_id": mixedRun, "expected_ids": ["first", "second"], "results": [
            ["bundle_id": "first", "success": false, "failure": CombinedFailure(operation: "refresh", stage: .uniqueDeviceID, id: mixedRun).wire],
            ["bundle_id": "second", "success": false, "failure": CombinedFailure(operation: "refresh", stage: .authentication, id: mixedRun).wire]]],
            forKey: verificationKey)
        precondition(verifyRefreshManifest(runID: mixedRun).failure?.stage == .authentication)
        for stale in [true, false] {
            clearTestState()
            LiveContainerRefreshBridge.resultFailure = .signing
            LiveContainerRefreshBridge.staleFailure = stale
            LiveContainerRefreshBridge.malformedFailure = !stale
            await execute(source: "manual", task: BGTask())
            let terminal = defaults.dictionary(forKey: currentRunFailureKey)!
            precondition(terminal["stage"] as? String == "refreshVerification" &&
                         terminal["code"] as? String == "missingResult")
            precondition((terminal["safe_message"] as? String ?? "").contains("no safe underlying cause"))
            precondition(!String(describing: terminal).contains("SECRET_TOKEN") &&
                         !String(describing: terminal).contains("stage=signing"))
        }

        clearTestState()
        defaults.set(true, forKey: enabledKey)
        LiveContainerRefreshBridge.uncertain = true
        await execute(source: "manual", task: BGTask())
        precondition(defaults.string(forKey: uncertainMutationKey) != nil)
        precondition(defaults.object(forKey: nextRetryKey) == nil, "uncertain mutation scheduled an automatic retry")
        let priorCalls = LiveContainerRefreshBridge.calls
        defaults.set(Date.distantPast, forKey: deadlineKey)
        schedule() // Advancing a schedule must not erase uncertainty.
        await execute(source: "bgprocessing", task: BGTask())
        precondition(LiveContainerRefreshBridge.calls == priorCalls, "uncertain mutation was replayed automatically")
        LiveContainerRefreshBridge.uncertain = false
        await execute(source: "manual", task: BGTask())
        precondition(LiveContainerRefreshBridge.calls == priorCalls,
                     "manual refresh is not an acknowledgment of an uncertain installation")
        guard let ticket = uncertaintyTicket() else { preconditionFailure("missing exact failed-run acknowledgment ticket") }
        precondition(acknowledgeUncertaintyAfterUserDeviceCheck(ticket))
        precondition(LiveContainerRefreshBridge.calls == priorCalls && defaults.object(forKey: lastSuccessfulKey) == nil,
                     "acknowledgment must not dispatch or claim successful renewal")
        await execute(source: "bgprocessing", task: BGTask())
        precondition(LiveContainerRefreshBridge.calls == priorCalls,
                     "acknowledgment must preserve the automatic-work hold")
        await execute(source: "manual", task: BGTask())
        precondition(LiveContainerRefreshBridge.calls == priorCalls + 1)
        precondition(defaults.string(forKey: uncertainMutationKey) == nil)

        clearTestState()
        let oldRun = UUID().uuidString, currentRun = UUID().uuidString
        defaults.set(currentRun, forKey: uncertainMutationKey)
        defaults.set("REFRESH_INTERRUPTED", forKey: healthStateKey)
        precondition(!markVerified(runID: oldRun, source: "relaunch", detail: "old result"))
        precondition(defaults.string(forKey: uncertainMutationKey) == currentRun)
        precondition(defaults.string(forKey: healthStateKey) == "REFRESH_INTERRUPTED")
        precondition(defaults.object(forKey: lastSuccessfulKey) == nil)
        defaults.set(true, forKey: hostHandoffKey)
        defaults.set(oldRun, forKey: hostHandoffRunKey)
        verifyPendingHostHandoff()
        precondition(defaults.bool(forKey: hostHandoffKey), "stale handoff mutated current state")
        precondition(defaults.string(forKey: uncertainMutationKey) == currentRun)
        defaults.set(["run_id": currentRun, "version": 2, "schema": "LiveContainerRefreshManifestV2",
                      "expected_ids": ["fixture.app"],
                      "results": [LiveContainerRefreshBridge.successfulResult("fixture.app")]], forKey: verificationKey)
        saveRunRecord(["run_id": currentRun, "request_id": UUID().uuidString,
                       "source": "manual", "state": "verifying",
                       "started_at": Date().timeIntervalSince1970], runID: currentRun)
        precondition(markVerified(runID: currentRun, source: "manual", detail: "current authoritative result"))
        precondition(defaults.string(forKey: uncertainMutationKey) == nil)
        precondition(runLedger()[currentRun]?["state"] as? String == "completed")

        // A missing handoff baseline is terminal for this exact run. It must
        // not leave the Refresh All UI stuck at Verifying indefinitely.
        clearTestState()
        let noBaselineRun = UUID().uuidString
        saveRunRecord(["run_id": noBaselineRun, "request_id": "", "origin": "unknown",
                       "source": "relaunch", "state": "verifying",
                       "started_at": Date().timeIntervalSince1970], runID: noBaselineRun)
        defaults.set(true, forKey: hostHandoffKey)
        defaults.set(noBaselineRun, forKey: hostHandoffRunKey)
        defaults.set(Date().addingTimeInterval(-240), forKey: hostHandoffStartedKey)
        verifyPendingHostHandoff()
        let noBaselineTerminal = runLedger()[noBaselineRun]!
        precondition(noBaselineTerminal["state"] as? String == "failed" &&
                     noBaselineTerminal["terminal_intent"] as? String == "failed" &&
                     noBaselineTerminal["result"] as? String == "host_baseline_unavailable",
                     "missing host baseline must terminalize the correlated run")
        precondition(defaults.dictionary(forKey: currentRunFailureKey)?["run_id"] as? String == noBaselineRun)
        precondition(!defaults.bool(forKey: hostHandoffKey) &&
                     defaults.string(forKey: hostHandoffRunKey) == nil &&
                     defaults.object(forKey: hostBaselineKey) == nil,
                     "terminal missing-baseline recovery must release its handoff metadata")

        // Simulate process death after a terminal failure was written but before
        // handoff metadata cleanup. Recovery restores the ledger's health/copy.
        clearTestState()
        let terminalHandoffRun = UUID().uuidString
        let terminalFailureMessage = "The installed host profile did not advance after replacement."
        saveRunRecord(["run_id": terminalHandoffRun, "request_id": "", "origin": "unknown",
                       "source": "relaunch", "state": "failed", "health": "HOST_REFRESH_FAILED",
                       "message": terminalFailureMessage,
                       "terminal_intent": "failed"], runID: terminalHandoffRun)
        defaults.set(true, forKey: hostHandoffKey)
        defaults.set(terminalHandoffRun, forKey: hostHandoffRunKey)
        defaults.set(["run_id": terminalHandoffRun], forKey: hostBaselineKey)
        defaults.set("HOST_REFRESH_AWAITING_RELAUNCH", forKey: healthStateKey)
        defaults.set("Stale awaiting message", forKey: lastErrorKey)
        verifyPendingHostHandoff()
        precondition(defaults.string(forKey: healthStateKey) == "HOST_REFRESH_FAILED" &&
                     defaults.string(forKey: lastErrorKey) == terminalFailureMessage,
                     "a leftover handoff marker must not overwrite a committed terminal failure")
        precondition(!defaults.bool(forKey: hostHandoffKey) &&
                     defaults.string(forKey: hostHandoffRunKey) == nil &&
                     defaults.object(forKey: hostBaselineKey) == nil)

        // Recreate the iOS bundle/profile read with a temporary app bundle.
        // A renewed host profile alone is not batch success when the exact run
        // has no complete app-result manifest.
        clearTestState()
        let fixtureRoot = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        let fixtureApp = fixtureRoot.appendingPathComponent("Host.app", isDirectory: true)
        try! FileManager.default.createDirectory(at: fixtureApp, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: fixtureRoot) }
        let fixtureBundleID = "com.example.LiveContainer"
        let info = ["CFBundleIdentifier": fixtureBundleID, "CFBundlePackageType": "APPL"]
        let infoData = try! PropertyListSerialization.data(fromPropertyList: info, format: .xml, options: 0)
        try! infoData.write(to: fixtureApp.appendingPathComponent("Info.plist"))
        hostBundle = Bundle(url: fixtureApp)
        precondition(hostBundle?.bundleIdentifier == fixtureBundleID,
                     "the profile fixture must use the same host bundle identity as production")
        let renewedExpiration = Date().addingTimeInterval(86_400 * 90)
        let profile = ["UUID": "FIXTURE-PROFILE-UUID",
                       "ApplicationIdentifierPrefix": ["ABCDE12345"],
                       "Entitlements": ["application-identifier": "ABCDE12345." + fixtureBundleID],
                       "ExpirationDate": renewedExpiration] as [String: Any]
        let profilePlist = try! PropertyListSerialization.data(fromPropertyList: profile, format: .xml, options: 0)
        let profileData = Data([0x30, 0x82, 0x01, 0x02]) + profilePlist + Data([0x01, 0x02])
        try! profileData.write(to: fixtureApp.appendingPathComponent("embedded.mobileprovision"))
        let incompleteBatchRun = UUID().uuidString
        saveRunRecord(["run_id": incompleteBatchRun, "request_id": "", "origin": "home",
                       "source": "manual", "state": "verifying",
                       "started_at": Date().timeIntervalSince1970], runID: incompleteBatchRun)
        defaults.set(true, forKey: hostHandoffKey)
        defaults.set(incompleteBatchRun, forKey: hostHandoffRunKey)
        defaults.set(Date().addingTimeInterval(-240), forKey: hostHandoffStartedKey)
        defaults.set(["run_id": incompleteBatchRun, "expiration": Date().addingTimeInterval(-86_400),
                      "installed_bundle_id": fixtureBundleID,
                      "identifier": "ABCDE12345." + fixtureBundleID,
                      "uuid": "OLD-PROFILE-UUID"], forKey: hostBaselineKey)
        defaults.removeObject(forKey: verificationKey)
        verifyPendingHostHandoff()
        let incompleteBatchTerminal = runLedger()[incompleteBatchRun]!
        precondition(incompleteBatchTerminal["state"] as? String == "failed" &&
                     incompleteBatchTerminal["result"] as? String == "host_baseline_unavailable" &&
                     incompleteBatchTerminal["health"] as? String == "HOST_REFRESH_UNVERIFIED",
                     "host profile renewal cannot report success without this run's complete batch manifest")
        precondition(defaults.dictionary(forKey: currentRunFailureKey)?["run_id"] as? String == incompleteBatchRun)
        precondition(!defaults.bool(forKey: hostHandoffKey) &&
                     defaults.string(forKey: hostHandoffRunKey) == nil)

        // A complete host mapping can establish host renewal while a guest failed.
        // Exercise the later batch-failure branch separately from missing metadata.
        clearTestState()
        let failedGuestRun = UUID().uuidString
        saveRunRecord(["run_id": failedGuestRun, "request_id": "", "origin": "home",
                       "source": "manual", "state": "verifying",
                       "started_at": Date().timeIntervalSince1970], runID: failedGuestRun)
        defaults.set(true, forKey: hostHandoffKey)
        defaults.set(failedGuestRun, forKey: hostHandoffRunKey)
        defaults.set(["run_id": failedGuestRun, "expiration": Date().addingTimeInterval(-86_400),
                      "installed_bundle_id": fixtureBundleID,
                      "identifier": "ABCDE12345." + fixtureBundleID,
                      "uuid": "OLD-PROFILE-UUID"], forKey: hostBaselineKey)
        let guestFailure = CombinedFailure(operation: "refresh", stage: .signing, id: failedGuestRun)
        defaults.set(["version": 2, "schema": "LiveContainerRefreshManifestV2", "run_id": failedGuestRun,
                      "host_handoff": true, "expected_ids": ["com.kdt.livecontainer", "fixture.app"],
                      "results": [["bundle_id": "com.kdt.livecontainer", "success": true],
                                  ["bundle_id": "fixture.app", "success": false, "failure": guestFailure.wire]]],
                     forKey: verificationKey)
        verifyPendingHostHandoff()
        let failedGuestTerminal = runLedger()[failedGuestRun]!
        precondition(failedGuestTerminal["state"] as? String == "failed" &&
                     failedGuestTerminal["result"] as? String == "host_verified_batch_unconfirmed" &&
                     failedGuestTerminal["health"] as? String == "REFRESH_FAILED" &&
                     defaults.object(forKey: lastSuccessfulKey) == nil,
                     "verified host renewal must not hide a guest failure")
        precondition(!defaults.bool(forKey: hostHandoffKey) && defaults.string(forKey: hostHandoffRunKey) == nil)

        // The 180-second non-advanced-profile timeout is also exercised
        // against the actual profile reader and terminal failure writer.
        clearTestState()
        let timedOutHandoffRun = UUID().uuidString
        saveRunRecord(["run_id": timedOutHandoffRun, "request_id": "", "origin": "home",
                       "source": "manual", "state": "verifying",
                       "started_at": Date().timeIntervalSince1970], runID: timedOutHandoffRun)
        defaults.set(true, forKey: hostHandoffKey)
        defaults.set(timedOutHandoffRun, forKey: hostHandoffRunKey)
        defaults.set(Date().addingTimeInterval(-181), forKey: hostHandoffStartedKey)
        defaults.set(["run_id": timedOutHandoffRun, "expiration": renewedExpiration,
                      "installed_bundle_id": fixtureBundleID,
                      "identifier": "ABCDE12345." + fixtureBundleID,
                      "uuid": "FIXTURE-PROFILE-UUID"], forKey: hostBaselineKey)
        verifyPendingHostHandoff()
        let timedOutTerminal = runLedger()[timedOutHandoffRun]!
        precondition(timedOutTerminal["state"] as? String == "failed" &&
                     timedOutTerminal["result"] as? String == "host_refresh_failed" &&
                     timedOutTerminal["health"] as? String == "HOST_REFRESH_FAILED",
                     "the expired handoff timeout must write one terminal failure for its run")
        precondition(defaults.dictionary(forKey: currentRunFailureKey)?["run_id"] as? String == timedOutHandoffRun)
        precondition(!defaults.bool(forKey: hostHandoffKey) &&
                     defaults.string(forKey: hostHandoffRunKey) == nil)

        // Execute the actual launch-time ledger recovery writer with the two
        // durable terminal-intent states that can be left by process death.
        clearTestState()
        let interruptedFailureRun = UUID().uuidString
        let interruptedFailure = CombinedFailure(operation: "refresh", stage: .signing,
            id: interruptedFailureRun, safeCause: .developerPortalRejectedRequest)
        saveRunRecord(["run_id": interruptedFailureRun, "request_id": "", "origin": "home",
                       "source": "manual", "state": "failing", "terminal_intent": "failed",
                       "health": "REFRESH_FAILED", "message": interruptedFailure.safeMessage,
                       "failure": interruptedFailure.wire, "result": "failure",
                       "started_at": Date().timeIntervalSince1970], runID: interruptedFailureRun)
        recoverOrphanedRunLedger()
        let recoveredFailure = runLedger()[interruptedFailureRun]!
        precondition(recoveredFailure["state"] as? String == "failed" &&
                     recoveredFailure["health"] as? String == "REFRESH_FAILED" &&
                     (recoveredFailure["failure"] as? [String: Any])?["stage"] as? String == "signing",
                     "a failed terminal intent must preserve the current run's typed failure on recovery")
        precondition(defaults.dictionary(forKey: currentRunFailureKey)?["run_id"] as? String == interruptedFailureRun)

        clearTestState()
        let unprovenRecoveryRun = UUID().uuidString
        let unprovenManifest: [String: Any] = ["version": 2, "schema": "LiveContainerRefreshManifestV2",
            "run_id": unprovenRecoveryRun, "expected_ids": ["fixture.app"],
            "results": [["bundle_id": "fixture.app", "success": true]]]
        saveRunRecord(["run_id": unprovenRecoveryRun, "request_id": "", "origin": "home",
                       "source": "manual", "state": "verifying", "terminal_intent": "verified",
                       "manifest": unprovenManifest,
                       "started_at": Date().timeIntervalSince1970], runID: unprovenRecoveryRun)
        recoverOrphanedRunLedger()
        precondition(runLedger()[unprovenRecoveryRun]?["state"] as? String == "failed" &&
                     defaults.object(forKey: lastSuccessfulKey) == nil && defaults.object(forKey: nextRetryKey) == nil,
                     "recovery must not promote a success bit without renewal evidence")

        clearTestState()
        let interruptedSuccessRun = UUID().uuidString
        let recoveredManifest: [String: Any] = ["version": 2, "schema": "LiveContainerRefreshManifestV2",
            "run_id": interruptedSuccessRun, "expected_ids": ["fixture.app"],
            "results": [LiveContainerRefreshBridge.successfulResult("fixture.app")]]
        saveRunRecord(["run_id": interruptedSuccessRun, "request_id": "", "origin": "home",
                       "source": "manual", "state": "verifying", "terminal_intent": "verified",
                       "manifest": recoveredManifest,
                       "started_at": Date().timeIntervalSince1970], runID: interruptedSuccessRun)
        recoverOrphanedRunLedger()
        precondition(runLedger()[interruptedSuccessRun]?["state"] as? String == "completed" &&
                     defaults.string(forKey: healthStateKey) == "REFRESH_SUCCEEDED" &&
                     defaults.string(forKey: activeRunKey) == nil,
                     "a verified terminal intent must recover from its exact committed manifest")

        clearTestState()
        activeRun = UUID()
        let coalesced = BGTask()
        await execute(source: "manual", task: coalesced)
        precondition(coalesced.completions == [true] && LiveContainerRefreshBridge.calls == 0)
        precondition(defaults.string(forKey: lastResultKey) == "coalesced")
        precondition(UNUserNotificationCenter.shared.requests.count == 1)

        clearTestState()
        let ended = BGTask()
        let gate = LiveContainerRefreshCompletionGate()
        precondition(gate.claim())
        ended.setTaskCompleted(success: false)
        await execute(source: "manual", task: ended, gate: gate)
        precondition(ended.completions == [false])
        precondition(defaults.string(forKey: lastResultKey) != "verified")
        await exerciseSecondaryContainer()
        await exerciseAutomaticRefresh()
        clearTestState()
        print("SCHEDULER_BEHAVIOR_TESTS_PASSED")
    }
}

@main
struct SchedulerTestMain {
    @MainActor static func main() async { await LiveContainerAutoRefreshScheduler.exercise() }
}
