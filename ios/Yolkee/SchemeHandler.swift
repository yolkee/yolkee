// The web app runs at yolkee://app/. Every request it makes comes here:
//  - the page and its icons: the newest copy from your Mac, else the one built into the app
//  - /api/...: passed to your Mac over its private link; answers for pages are kept on the phone,
//    and when the Mac can't be reached the kept answer is served, marked with X-Yolkee-Saved
//    so the app can say "Mac offline · showing what this phone saved 12 min ago".
// Writes are never answered from the phone: they fail, and the web app queues the few that are safe to queue.
import Foundation
import WebKit

@MainActor
final class SchemeHandler: NSObject, WKURLSchemeHandler {
    private var live = Set<ObjectIdentifier>()

    func webView(_ webView: WKWebView, start task: WKURLSchemeTask) {
        live.insert(ObjectIdentifier(task))
        guard let url = task.request.url else { fail(task, URLError(.badURL)); return }
        let path = url.path.isEmpty ? "/" : url.path
        let full = path + (url.query.map { "?" + $0 } ?? "")
        if path.hasPrefix("/api/") || path.hasPrefix("/hook/") || path.hasPrefix("/connect/") {
            proxy(task, full: full, path: path)
        } else {
            serveStatic(task, path: path)
        }
    }

    func webView(_ webView: WKWebView, stop task: WKURLSchemeTask) {
        live.remove(ObjectIdentifier(task))
    }

    // MARK: the page

    private static let types = ["html": "text/html; charset=utf-8", "js": "text/javascript", "png": "image/png",
                                "json": "application/json", "webmanifest": "application/manifest+json", "svg": "image/svg+xml"]

    private func serveStatic(_ task: WKURLSchemeTask, path: String) {
        let name = (path as NSString).lastPathComponent
        let ext = (name as NSString).pathExtension.lowercased()
        let isPage = ext.isEmpty || name == "index.html"
        let file = isPage ? "index.html" : name
        let data = Store.shared.page(file) ?? Bundle.main.url(forResource: (file as NSString).deletingPathExtension,
                                                              withExtension: (file as NSString).pathExtension)
            .flatMap { try? Data(contentsOf: $0) }
        guard let body = data else {
            respond(task, code: 404, type: "text/plain", data: Data("Not here".utf8))
            return
        }
        respond(task, code: 200, type: Self.types[isPage ? "html" : ext] ?? "application/octet-stream", data: body)
        if isPage { refreshPage() }
    }

    /// Fetch the newest page from the Mac for next time (the Mac app updates it).
    private func refreshPage() {
        Task { @MainActor in
            guard let u = MacLink.shared.url("/") else { return }
            var req = URLRequest(url: u)
            req.timeoutInterval = 20
            guard let r = try? await MacLink.shared.session.data(for: req),
                  (r.1 as? HTTPURLResponse)?.statusCode == 200,
                  let text = String(data: r.0, encoding: .utf8), text.contains("<html") else { return }
            Store.shared.savePage("index.html", r.0)
        }
    }

    // MARK: the Mac

    private func proxy(_ task: WKURLSchemeTask, full: String, path: String) {
        let incoming = task.request
        let method = incoming.httpMethod ?? "GET"
        let isGet = method == "GET"
        let keep = isGet && Store.cacheable(path)
        let saved = keep ? Store.shared.get(full) : nil
        guard let target = MacLink.shared.url(full) else { fail(task, URLError(.cannotConnectToHost)); return }

        var req = URLRequest(url: target)
        req.httpMethod = method
        req.httpBody = incoming.httpBody ?? Self.read(incoming.httpBodyStream)
        for h in ["Content-Type", "X-Yolkee", "Accept", "Range"] {
            if let v = incoming.value(forHTTPHeaderField: h) { req.setValue(v, forHTTPHeaderField: h) }
        }
        // With a kept copy, don't make you wait long for a Mac that's off.
        req.timeoutInterval = saved != nil ? 6 : (isGet ? 60 : 300)
        let request = req

        Task { @MainActor in
            do {
                let (data, resp) = try await MacLink.shared.session.data(for: request)
                let http = resp as? HTTPURLResponse
                let code = http?.statusCode ?? 500
                if (502...504).contains(code) { throw URLError(.cannotConnectToHost) }   // the Mac is off behind Tailscale
                if code == 401 || path == "/api/logout" { Store.shared.clearData() }      // signed out: forget what was kept
                if keep && code == 200 { Store.shared.put(full, data) }
                if path == "/api/goals" && code == 200 { Reminders.schedule(goalsJSON: data) }
                self.respond(task, code: code, type: http?.value(forHTTPHeaderField: "Content-Type") ?? "application/json", data: data)
            } catch {
                if let s = saved {
                    self.respond(task, code: 200, type: "application/json", data: s.data,
                                 extra: ["X-Yolkee-Saved": String(Int(s.saved.timeIntervalSince1970 * 1000))])
                } else {
                    self.fail(task, error)
                }
            }
        }
    }

    nonisolated private static func read(_ stream: InputStream?) -> Data? {
        guard let s = stream else { return nil }
        s.open(); defer { s.close() }
        var out = Data()
        var buf = [UInt8](repeating: 0, count: 64 * 1024)
        while true {                                     // read to the end: the first look can say "nothing yet"
            let n = s.read(&buf, maxLength: buf.count)
            if n <= 0 { break }
            out.append(buf, count: n)
        }
        return out
    }

    // MARK: answering the page

    private func respond(_ task: WKURLSchemeTask, code: Int, type: String, data: Data, extra: [String: String] = [:]) {
        guard live.contains(ObjectIdentifier(task)), let url = task.request.url else { return }
        var headers = ["Content-Type": type, "Cache-Control": "no-store", "Content-Length": String(data.count)]
        extra.forEach { headers[$0.key] = $0.value }
        guard let r = HTTPURLResponse(url: url, statusCode: code, httpVersion: "HTTP/1.1", headerFields: headers) else { return }
        task.didReceive(r)
        task.didReceive(data)
        task.didFinish()
        live.remove(ObjectIdentifier(task))
    }

    private func fail(_ task: WKURLSchemeTask, _ error: Error) {
        guard live.contains(ObjectIdentifier(task)) else { return }
        task.didFailWithError(error)
        live.remove(ObjectIdentifier(task))
    }
}
