// The link to your Mac: its private address (Tailscale), and the sign-in cookie, kept by iOS for this app only.
import Foundation
import WebKit

enum PairError: LocalizedError {
    case badLink
    case refused(String)
    var errorDescription: String? {
        switch self {
        case .badLink: return "That isn't a Yolkee link. Scan the code your Mac shows, or paste its link."
        case .refused(let m): return m
        }
    }
}

@MainActor
final class MacLink: ObservableObject {
    static let shared = MacLink()

    @Published private(set) var baseURL: URL?
    let session: URLSession          // ordinary requests
    let streamSession: URLSession    // the live updates stream: stays open

    private init() {
        func config(_ timeout: TimeInterval) -> URLSessionConfiguration {
            let c = URLSessionConfiguration.default
            c.httpCookieStorage = .shared
            c.httpShouldSetCookies = true
            c.httpCookieAcceptPolicy = .always
            c.requestCachePolicy = .reloadIgnoringLocalCacheData
            c.urlCache = nil
            c.timeoutIntervalForRequest = timeout
            c.waitsForConnectivity = false
            return c
        }
        session = URLSession(configuration: config(60))
        streamSession = URLSession(configuration: config(120))
        if let s = UserDefaults.standard.string(forKey: "macURL"), let u = URL(string: s) {
            baseURL = u
        }
    }

    /// The Mac's address for a path like "/api/goals?x=1".
    func url(_ pathAndQuery: String) -> URL? {
        guard let b = baseURL else { return nil }
        var s = b.absoluteString
        while s.hasSuffix("/") { s.removeLast() }
        return URL(string: s + (pathAndQuery.hasPrefix("/") ? pathAndQuery : "/" + pathAndQuery))
    }

    /// Sign in with the one-time code in the link your Mac shows (".../login?code=...").
    func pair(with link: String) async throws {
        let raw = link.trimmingCharacters(in: .whitespacesAndNewlines)
        guard let u = URL(string: raw), let host = u.host, u.scheme == "https",
              let code = URLComponents(url: u, resolvingAgainstBaseURL: false)?
                .queryItems?.first(where: { $0.name == "code" })?.value, !code.isEmpty
        else { throw PairError.badLink }
        var comps = URLComponents()
        comps.scheme = "https"
        comps.host = host
        comps.port = u.port
        guard let base = comps.url, let login = URL(string: base.absoluteString + "/api/login") else { throw PairError.badLink }

        var req = URLRequest(url: login)
        req.httpMethod = "POST"
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.setValue("1", forHTTPHeaderField: "X-Yolkee")
        req.httpBody = try JSONSerialization.data(withJSONObject: ["code": code, "device": "iPhone app"])
        guard let reply = await reach(req) else {
            throw PairError.refused("Couldn't reach your Mac. Is it awake, and is Tailscale on for this iPhone?")
        }
        guard (reply.1 as? HTTPURLResponse)?.statusCode == 200 else {
            let msg = (try? JSONSerialization.jsonObject(with: reply.0) as? [String: Any])?["error"] as? String
            throw PairError.refused(msg ?? "Your Mac didn't accept that code. Show a new one and try again.")
        }
        UserDefaults.standard.set(base.absoluteString, forKey: "macURL")
        baseURL = base
    }

    private func reach(_ req: URLRequest) async -> (Data, URLResponse)? {
        do { return try await session.data(for: req) } catch { return nil }
    }

    /// Forget this Mac: sign-in, saved pages, reminders.
    func forget() {
        if let host = baseURL?.host, let cookies = HTTPCookieStorage.shared.cookies {
            cookies.filter { $0.domain.contains(host) }.forEach { HTTPCookieStorage.shared.deleteCookie($0) }
        }
        UserDefaults.standard.removeObject(forKey: "macURL")
        Store.shared.clear()
        Reminders.clear()
        FaceKey.delete()                                   // the old Mac's unlock key goes with it
        WKWebsiteDataStore.default().removeData(ofTypes: WKWebsiteDataStore.allWebsiteDataTypes(),
                                                modifiedSince: .distantPast) {}   // and its chats kept in the page
        baseURL = nil
    }
}
