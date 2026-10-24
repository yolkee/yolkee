// What this iPhone keeps so the app opens with the Mac off: the last answer for each page.
// Stored in the app's own protected folder (encrypted by iOS while the phone is locked after a restart),
// never uploaded. Not kept: passwords, wallet, money, the private-info vault, health documents, approvals.
import Foundation
import CryptoKit

final class Store: @unchecked Sendable {
    static let shared = Store()

    private let dir: URL
    private let web: URL
    private let queue = DispatchQueue(label: "yolkee.store")

    private init() {
        let support = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        dir = support.appendingPathComponent("Pages", isDirectory: true)
        web = support.appendingPathComponent("Web", isDirectory: true)
        for d in [dir, web] {
            try? FileManager.default.createDirectory(at: d, withIntermediateDirectories: true,
                                                     attributes: [.protectionKey: FileProtectionType.completeUntilFirstUserAuthentication])
        }
    }

    // Same list as the web app's (index.html, DEV.ok).
    private static let keep = try! NSRegularExpression(pattern:
        #"^/api/(state|tabs|chats|home|daily|weather|feed|mail-important|mail|messages|goals|food|shopping|purchases|travel|booking|news|briefing|notebook|calendar|health/(overview|meals|metric|me|wearables)|friends|people|style|snapshot)(/|\?|$)"#)
    private static let never = try! NSRegularExpression(pattern: #"/(search|stream|audio|photo)\b"#)

    static func cacheable(_ path: String) -> Bool {
        let r = NSRange(path.startIndex..., in: path)
        return keep.firstMatch(in: path, range: r) != nil && never.firstMatch(in: path, range: r) == nil
    }

    private func file(_ key: String) -> URL {
        let h = SHA256.hash(data: Data(key.utf8)).map { String(format: "%02x", $0) }.joined()
        return dir.appendingPathComponent(h + ".json")
    }

    func put(_ key: String, _ data: Data) {
        queue.async {
            try? data.write(to: self.file(key), options: [.atomic, .completeFileProtectionUntilFirstUserAuthentication])
        }
    }

    func get(_ key: String) -> (data: Data, saved: Date)? {
        queue.sync {
            let f = file(key)
            guard let d = try? Data(contentsOf: f) else { return nil }
            let attrs = try? FileManager.default.attributesOfItem(atPath: f.path)
            let saved = (attrs?[.modificationDate] as? Date) ?? Date()
            if Date().timeIntervalSince(saved) > 14 * 86400 {     // two weeks, then gone
                try? FileManager.default.removeItem(at: f)
                return nil
            }
            return (d, saved)
        }
    }

    // The page itself: the newest copy your Mac served, else the one inside the app.
    func savePage(_ name: String, _ data: Data) {
        queue.async { try? data.write(to: self.web.appendingPathComponent(name), options: [.atomic]) }
    }

    func page(_ name: String) -> Data? {
        queue.sync { try? Data(contentsOf: web.appendingPathComponent(name)) }
    }

    /// What was kept for offline (not the page itself): gone when you sign out or this phone is signed out from the Mac.
    func clearData() {
        queue.sync {
            (try? FileManager.default.contentsOfDirectory(at: dir, includingPropertiesForKeys: nil))?
                .forEach { try? FileManager.default.removeItem(at: $0) }
        }
    }

    func clear() {
        queue.sync {
            for d in [dir, web] {
                (try? FileManager.default.contentsOfDirectory(at: d, includingPropertiesForKeys: nil))?
                    .forEach { try? FileManager.default.removeItem(at: $0) }
            }
        }
    }
}
