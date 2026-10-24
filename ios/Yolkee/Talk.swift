// "Hey Siri, talk to Yolkee": opens the app in the chat, already listening.
// It's an App Shortcut, so it also shows up for the Action button (Settings → Action Button → Shortcut)
// and in the Shortcuts app, with nothing to set up.
import AppIntents
import Foundation

struct TalkIntent: AppIntent {
    static let title: LocalizedStringResource = "Talk to Yolkee"
    static let description = IntentDescription("Opens Yolkee, listening.")
    static let openAppWhenRun = true

    @MainActor
    func perform() async throws -> some IntentResult {
        Talk.pending = true                                       // the page may still be loading: Bridge picks it up
        NotificationCenter.default.post(name: .yolkeeTalk, object: nil)
        return .result()
    }
}

struct YolkeeShortcuts: AppShortcutsProvider {
    static var appShortcuts: [AppShortcut] {
        AppShortcut(intent: TalkIntent(),
                    phrases: ["Talk to \(.applicationName)", "Ask \(.applicationName)", "Open \(.applicationName) and listen"],
                    shortTitle: "Talk",
                    systemImageName: "mic.fill")
    }
}

@MainActor
enum Talk {
    static var pending = false
}

extension Notification.Name {
    static let yolkeeTalk = Notification.Name("yolkeeTalk")
}
