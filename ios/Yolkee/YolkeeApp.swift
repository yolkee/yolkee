// Yolkee for iPhone: the same app as the Home Screen version, plus what only a native app can do —
// it keeps everything on the phone so it works with the Mac off, runs Apple's on-device AI, and
// schedules goal reminders on the phone itself.
import SwiftUI
import UserNotifications

@main
struct YolkeeApp: App {
    @UIApplicationDelegateAdaptor(AppDelegate.self) private var delegate
    @StateObject private var link = MacLink.shared

    var body: some Scene {
        WindowGroup {
            Group {
                if link.baseURL == nil {
                    PairView()
                } else {
                    ShellView().ignoresSafeArea()
                }
            }
            .environmentObject(link)
        }
    }
}

extension Notification.Name {
    static let yolkeeOpen = Notification.Name("yolkeeOpen")   // open a page in the app, e.g. "/#/goals"
}

final class AppDelegate: NSObject, UIApplicationDelegate, UNUserNotificationCenterDelegate {
    func application(_ application: UIApplication,
                     didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]? = nil) -> Bool {
        UNUserNotificationCenter.current().delegate = self
        return true
    }

    // A reminder while the app is open: still show it.
    func userNotificationCenter(_ center: UNUserNotificationCenter, willPresent notification: UNNotification,
                                withCompletionHandler completionHandler: @escaping (UNNotificationPresentationOptions) -> Void) {
        completionHandler([.banner, .sound])
    }

    // Tapping a reminder opens the page it is about.
    func userNotificationCenter(_ center: UNUserNotificationCenter, didReceive response: UNNotificationResponse,
                                withCompletionHandler completionHandler: @escaping () -> Void) {
        if let url = response.notification.request.content.userInfo["url"] as? String {
            DispatchQueue.main.async { NotificationCenter.default.post(name: .yolkeeOpen, object: url) }
        }
        completionHandler()
    }
}
