import Foundation

// What the app puts on the screen, with its own code and its own texts in its five languages.
@main struct OnScreenTextHarness {
    static func row(_ outcome: String, _ reason: String) -> V3RefreshAllTargetRow {
        V3RefreshAllTargetRow(id: 1, bundleID: "org.example.app", name: "Example", outcome: outcome, reason: reason,
                              expiration: "", previousExpiration: "")
    }

    static func main() throws {
        let data = try Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[1]))
        let texts = try JSONSerialization.jsonObject(with: data) as! [String: [String]]
        let mark = "\u{200F}"
        for language in V3AppLanguage.allCases {
            let unavailable = V3Localization.string("Some details are unavailable in the selected language.", language: language)
            precondition(language == .english || unavailable != "Some details are unavailable in the selected language.",
                         "the texts of \(language) are missing")
            // The words stay as they are. "Wi-Fi" is not split at the end of a line, and a line with Hebrew
            // letters runs from right to left, also when it starts with an English name.
            for key in texts["keys"]! {
                let text = V3Localization.string(key, language: language)
                let shown = V3OnScreenText.of(text, language: language)
                precondition(!shown.contains("Wi-Fi"), key)
                let lines = text.components(separatedBy: "\n"), shownLines = shown.components(separatedBy: "\n")
                precondition(lines.count == shownLines.count, key)
                for (line, shownLine) in zip(lines, shownLines) {
                    let whole = line.replacingOccurrences(of: "Wi-Fi", with: "Wi\u{2011}Fi")
                    let hebrew = line.unicodeScalars.contains { (0x05D0...0x05EA).contains($0.value) }
                    precondition(shownLine == (hebrew && language == .hebrew ? mark + whole : whole), "\(language): \(line)")
                }
            }
            // The language decides, not a name: a Hebrew one does not turn an English line around.
            let named = "Example מחשבון"
            precondition(V3OnScreenText.of(named, language: language) == (language == .hebrew ? mark + named : named))
            // iOS puts every inserted value between two invisible marks; Linux does not, so they stand here. A part
            // with Hebrew letters runs like the line, also when the letters are only in the parts inside it: the comma
            // of a list was on the wrong side. An English name and an error ID keep their own direction.
            func part(_ text: String, _ start: String = "\u{2068}") -> String { start + text + "\u{2069}" }
            let hebrew = "\u{2067}", english = "\u{2066}"
            for (before, after) in [
                (part("אחת") + ", " + part("שתיים"), part("אחת", hebrew) + ", " + part("שתיים", hebrew)),
                ("סיבה: " + part(part("אחת") + ", " + part("Example")), "סיבה: " + part(part("אחת", hebrew) + ", " + part("Example"), hebrew)),
                ("סיבה: " + part(part(part("אחת")) + "."), "סיבה: " + part(part(part("אחת", hebrew), hebrew) + ".", hebrew)),
                ("סיבה: " + part("Example: אחת"), "סיבה: " + part("Example: אחת", hebrew)),
                ("השם: " + part("Example") + ", " + part("org.example.app"), "השם: " + part("Example") + ", " + part("org.example.app")),
                ("מזהה שגיאה: " + part("SS-CMD-C11", english), "מזהה שגיאה: " + part("SS-CMD-C11", english)),
                ("אחת\u{2069} \u{2068}שתיים", "אחת\u{2069} \u{2067}שתיים")] {
                let lines = before + "\n" + part("Example")
                precondition(V3OnScreenText.of(lines, language: language)
                             == (language == .hebrew ? mark + after + "\n" + part("Example") : lines), "\(language): \(before.debugDescription)")
            }
            // A finished sentence is never replaced by "Some details are unavailable", in no language.
            func translated(_ shown: String, _ english: String) {
                precondition(!shown.contains(unavailable) && !shown.isEmpty, "\(language): \(english)")
                precondition(language == .english ? shown == english : shown != english, "\(language): \(english): \(shown)")
            }
            for (sentence, told) in zip(texts["sentences"]!, texts["told"]!) { translated(V3Localization.prose(sentence, language: language), told) }
            // The result of a refresh, app by app. Two reasons have plainer words, in English too.
            for outcome in texts["outcomes"]! {
                translated(V3RefreshResultText.outcome(row(outcome, ""), language: language), outcome.capitalized)
            }
            for (reason, words) in zip(texts["reasons"]! + ["Failed: signing"], texts["words"]! + ["Failed: signing"]) {
                let shown = V3RefreshResultText.reason(row("failed", reason), language: language)
                translated(shown, words)
                precondition(shown.hasPrefix(mark) == (language == .hebrew), shown)
            }
            precondition(V3RefreshResultText.reason(row("verified", ""), language: language).isEmpty)
            var counts = V3RefreshAllOutcomeCounts()
            counts.expected = 7
            counts.verified = 7
            translated(V3RefreshResultText.counts(counts, language: language), counts.summary)
            precondition(!V3RefreshResultText.counts(counts, language: language).contains("·"))
            (counts.verified, counts.failed, counts.unconfirmed, counts.skipped) = (1, 2, 4, 3)
            let result = V3RefreshResultText.counts(counts, language: language)
            translated(result, counts.summary)
            let numbers = result.unicodeScalars.filter { ("0"..."9").contains($0) }.map(String.init)
            precondition(numbers == ["1", "7", "2", "4", "3"], result)
            func onlyTheirOwnWords(_ shown: String) {
                precondition(!shown.contains(unavailable) && !shown.contains("%"), shown)
                precondition(language == .english || shown.range(of: "[A-Za-z]", options: .regularExpression) == nil, shown)
            }
            onlyTheirOwnWords(result)
            onlyTheirOwnWords(V3RefreshResultText.spokenCounts(counts, language: language))
            // iOS puts its two invisible marks around the inserted result, so they are left out here.
            func unmarked(_ text: String) -> String {
                String(String.UnicodeScalarView(text.unicodeScalars.filter { !("\u{2066}"..."\u{2069}").contains($0) }))
            }
            precondition(unmarked(V3RefreshResultText.spokenCounts(counts, language: language)).hasSuffix(unmarked(result)))
            // An entry of the refresh history: how it started and how it ended, each part with its own direction.
            for (source, words) in LiveContainerRefreshHistoryPresentation.sources {
                for (result, end) in LiveContainerRefreshHistoryPresentation.results {
                    let entry = LiveContainerRefreshHistoryPresentation.title(source: source, result: result, language: language)
                    let parts = unmarked(entry).replacingOccurrences(of: mark, with: "").components(separatedBy: " - ")
                    precondition(parts.count == 2, entry)
                    // Some words have plainer ones, in English too.
                    translated(parts[0], V3Localization.prose(words, language: .english))
                    translated(parts[1], V3Localization.prose(end, language: .english))
                    let start = language == .hebrew ? mark + "\u{2067}" : "\u{2068}"
                    precondition(entry.hasPrefix(start) && entry.hasSuffix("\u{2069}"), entry.debugDescription)
                    precondition(language != .hebrew || !entry.contains("\u{2068}"), entry.debugDescription)
                }
            }
            // An alert has one text for everything: what happened, and what to do about it.
            let happened = "The embedded SideStore process could not be launched.\nError ID: SS-LAUNCH-C11-L12"
            let advice = "Reload the current status to check the result. If the cause remains unclear, copy Diagnostics before deciding whether to try again."
            let alert = V3IssueAlertText.message(happened, advice: advice, language: language)
            let paragraphs = alert.components(separatedBy: "\n\n"), told = "SideStore could not be started inside this app.\nError ID: SS-LAUNCH-C11-L12"
            precondition(paragraphs.count == 2 && !alert.contains(unavailable), alert)
            precondition(paragraphs[0].contains("SS-LAUNCH-C11-L12") && paragraphs[0].components(separatedBy: "\n").count == 2, alert)
            let title = V3Localization.string("What you can do", language: language), todo = paragraphs[1].components(separatedBy: "\n")
            precondition(todo.count == 2 && todo[0].hasSuffix(title) && todo[1].hasSuffix(V3Localization.string(advice, language: language)), alert)
            precondition(alert.components(separatedBy: "\n").allSatisfy { $0.isEmpty || $0.hasPrefix(mark) == (language == .hebrew) }, alert)
            precondition(language != .english || alert == told + "\n\nWhat you can do\n" + advice, alert)
            // Without advice, there is no empty heading.
            precondition(V3IssueAlertText.message(happened, advice: "", language: language) == paragraphs[0])
            // The new expiration date, and the one before it.
            let before = Date(timeIntervalSince1970: 1_797_000_000), after = before.addingTimeInterval(7 * 86_400)
            func day(_ date: Date) -> String { V3Localization.date(date, date: .abbreviated, time: .shortened, language: language) }
            precondition(day(before) != day(after))
            let renewed = V3RefreshResultText.expires(after, before: before, language: language)
            precondition(renewed.contains(day(after)) && renewed.contains(day(before)), renewed)
            let lines = [renewed, V3RefreshResultText.expires(after, before: nil, language: language),
                         V3RefreshResultText.expired(after, language: language),
                         V3RefreshResultText.onlyReported(after, language: language),
                         V3RefreshResultText.onlyBefore(after, language: language)]
            precondition(Set(lines).count == lines.count, "\(lines)")
            for line in lines {
                precondition(line.contains(day(after)), line)
                onlyTheirOwnWords(line.replacingOccurrences(of: day(after), with: "").replacingOccurrences(of: day(before), with: ""))
            }
            if language == .english {
                precondition(renewed == "Expires \(day(after)) (was \(day(before)))", renewed)
                precondition(lines[3] == "Reported expiration \(day(after)) (not verified)", lines[3])
            }
        }
        print("V3_ON_SCREEN_TEXT PASS")
    }
}
