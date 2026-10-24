// Goal reminders scheduled on the iPhone itself, so they come on time even with the Mac off.
// Rebuilt every time the Goals page loads from your Mac.
import Foundation
import UserNotifications

enum Reminders {
    static func schedule(goalsJSON data: Data) {
        guard let root = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
              let goals = root["goals"] as? [[String: Any]] else { return }
        var requests: [UNNotificationRequest] = []
        for g in goals {
            guard let title = g["title"] as? String else { continue }
            let id = (g["id"] as? String) ?? (g["id"] as? NSNumber)?.stringValue ?? title
            var times = (g["times"] as? [String]) ?? []
            if times.isEmpty, let r = g["remind"] as? String, !r.isEmpty { times = [r] }
            let days = (g["days"] as? [Int]) ?? Array(0...6)          // 0 = Monday … 6 = Sunday
            for t in times {
                let hm = t.split(separator: ":").compactMap { Int($0) }
                guard hm.count == 2 else { continue }
                for d in days where (0...6).contains(d) {
                    var when = DateComponents()
                    when.hour = hm[0]
                    when.minute = hm[1]
                    when.weekday = d == 6 ? 1 : d + 2                 // iOS: 1 = Sunday
                    let c = UNMutableNotificationContent()
                    c.title = title
                    c.body = "Time for this one. Tap to check in."
                    c.sound = .default
                    c.threadIdentifier = "goals"
                    c.userInfo = ["url": "/#/goals"]
                    requests.append(UNNotificationRequest(identifier: "goal-\(id)-\(d)-\(t)", content: c,
                                                          trigger: UNCalendarNotificationTrigger(dateMatching: when, repeats: true)))
                }
            }
        }
        let wanted = Array(requests.prefix(60))                       // iOS keeps at most 64 waiting
        let center = UNUserNotificationCenter.current()
        center.getPendingNotificationRequests { pending in
            center.removePendingNotificationRequests(withIdentifiers: pending.map(\.identifier).filter { $0.hasPrefix("goal-") })
            guard !wanted.isEmpty else { return }
            center.requestAuthorization(options: [.alert, .sound, .badge]) { ok, _ in
                if ok { wanted.forEach { center.add($0) } }
            }
        }
    }

    static func clear() {
        let center = UNUserNotificationCenter.current()
        center.getPendingNotificationRequests { pending in
            center.removePendingNotificationRequests(withIdentifiers: pending.map(\.identifier).filter { $0.hasPrefix("goal-") })
        }
    }
}
