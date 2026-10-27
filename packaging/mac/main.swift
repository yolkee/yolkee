// Yolkee for Mac: one native window onto the Yolkee service on this Mac.
//
// Double-click Yolkee: this runs the launcher (packaging/launcher.sh, now Contents/MacOS/yolkee-launcher) with
// YOLKEE_NATIVE=1, which does what it always did (first-run setup, the background service) and then hands back the
// signed-in address instead of opening a browser. The window loads it. Opening Yolkee again brings this same window
// forward: never a second window or a pile of browser tabs. The page comes from the service, so every update shows
// up here by itself; this shell rarely changes. Closing the window leaves the service running (Quit stops only this).
//
// Built by packaging/build_mac_app.py with swiftc (Apple's command line tools; no Xcode project).

import AppKit
import WebKit

let port = 8787
let home = "http://127.0.0.1:\(port)"

// The Dock icon in the colour you picked in Profile: the page sends it, and it's kept for the next launch. The app in
// Applications keeps the colour it was downloaded in (changing the bundle itself would break its signature).
let dockIconFile = FileManager.default.homeDirectoryForCurrentUser
    .appendingPathComponent("Library/Application Support/Yolkee/dock-icon.png")

final class AppDelegate: NSObject, NSApplicationDelegate, WKNavigationDelegate, WKUIDelegate, WKDownloadDelegate,
                         WKScriptMessageHandler {
    var window: NSWindow!
    var web: WKWebView!
    var spinner: NSProgressIndicator!

    func userContentController(_ c: WKUserContentController, didReceive message: WKScriptMessage) {
        guard let from = message.frameInfo.request.url, isYolkee(from), let body = message.body as? [String: Any],
              let b64 = body["icon"] as? String, let data = Data(base64Encoded: b64), data.count < 4_000_000,
              let img = NSImage(data: data) else { return }
        NSApp.applicationIconImage = img
        try? FileManager.default.createDirectory(at: dockIconFile.deletingLastPathComponent(), withIntermediateDirectories: true)
        try? data.write(to: dockIconFile, options: .atomic)
    }

    func applicationDidFinishLaunching(_ note: Notification) {
        buildMenu()
        if let img = NSImage(contentsOf: dockIconFile) { NSApp.applicationIconImage = img }
        let cfg = WKWebViewConfiguration()
        cfg.userContentController.add(self, name: "yolkeeMac")
        cfg.websiteDataStore = .default()                 // keeps you signed in between launches
        if ProcessInfo.processInfo.environment["YOLKEE_INSPECT"] == "1" {   // Web Inspector only when a developer asks
            cfg.preferences.setValue(true, forKey: "developerExtrasEnabled")
        }
        cfg.mediaTypesRequiringUserActionForPlayback = []
        web = WKWebView(frame: .zero, configuration: cfg)
        web.navigationDelegate = self
        web.uiDelegate = self
        web.allowsBackForwardNavigationGestures = false
        web.setValue(false, forKey: "drawsBackground")
        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1180, height: 820),
                          styleMask: [.titled, .closable, .miniaturizable, .resizable, .fullSizeContentView],
                          backing: .buffered, defer: false)
        window.title = "Yolkee"
        window.titlebarAppearsTransparent = true
        window.isReleasedWhenClosed = false
        window.minSize = NSSize(width: 380, height: 560)
        window.contentView = web
        window.setFrameAutosaveName("YolkeeMain")       // where you left it
        if !window.setFrameUsingName("YolkeeMain") { window.center() }
        spinner = NSProgressIndicator()
        spinner.style = .spinning
        spinner.translatesAutoresizingMaskIntoConstraints = false
        web.addSubview(spinner)
        NSLayoutConstraint.activate([spinner.centerXAnchor.constraint(equalTo: web.centerXAnchor),
                                     spinner.centerYAnchor.constraint(equalTo: web.centerYAnchor)])
        spinner.startAnimation(nil)
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
        start()
    }

    /// Run the launcher (setup and the service), then load the address it hands back.
    func start() {
        DispatchQueue.global().async {
            let launcher = Bundle.main.bundleURL.appendingPathComponent("Contents/MacOS/yolkee-launcher")
            var url: URL? = nil
            let p = Process()
            p.executableURL = launcher
            var env = ProcessInfo.processInfo.environment
            env["YOLKEE_NATIVE"] = "1"
            p.environment = env
            let out = Pipe()
            p.standardOutput = out
            do {
                try p.run()
                p.waitUntilExit()
                let text = String(data: out.fileHandleForReading.readDataToEndOfFile(), encoding: .utf8) ?? ""
                if let line = text.split(separator: "\n").last(where: { $0.hasPrefix("YOLKEE_URL=") }) {
                    url = URL(string: String(line.dropFirst("YOLKEE_URL=".count)))
                }
            } catch {}
            DispatchQueue.main.async {
                if let u = url ?? URL(string: home + "/") { self.web.load(URLRequest(url: u)) }
            }
        }
    }

    // Opening Yolkee again (Dock, Finder, Spotlight): the same window comes forward.
    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool {
        window.makeKeyAndOrderFront(nil)
        return true
    }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { false }

    // ---- links: Yolkee's own pages stay here; everything else opens in your browser or its app
    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let u = action.request.url else { return decisionHandler(.cancel) }
        if isYolkee(u) || ["about", "blob", "data"].contains(u.scheme ?? "") {
            if action.shouldPerformDownload { return decisionHandler(.download) }
            return decisionHandler(.allow)
        }
        decisionHandler(.cancel)
        NSWorkspace.shared.open(u)                        // websites, mailto:, tel:, maps, shortcuts:
    }

    func webView(_ webView: WKWebView, decidePolicyFor response: WKNavigationResponse,
                 decisionHandler: @escaping (WKNavigationResponsePolicy) -> Void) {
        let disposition = (response.response as? HTTPURLResponse)?.value(forHTTPHeaderField: "Content-Disposition") ?? ""
        decisionHandler(disposition.lowercased().hasPrefix("attachment") || !response.canShowMIMEType ? .download : .allow)
    }

    func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration,
                 for action: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
        if let u = action.request.url {                   // target=_blank: a file of yours opens here, the rest outside
            if isYolkee(u) { webView.load(action.request) } else { NSWorkspace.shared.open(u) }
        }
        return nil
    }

    func isYolkee(_ u: URL) -> Bool {
        (u.host == "127.0.0.1" || u.host == "localhost") && u.port == port
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        spinner.stopAnimation(nil)
        spinner.isHidden = true
    }

    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        DispatchQueue.main.asyncAfter(deadline: .now() + 2) { webView.load(URLRequest(url: URL(string: home + "/")!)) }
    }

    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) { webView.reload() }

    // ---- the microphone and camera (voice, meeting notes): only for Yolkee's own page
    func webView(_ webView: WKWebView, requestMediaCapturePermissionFor origin: WKSecurityOrigin,
                 initiatedByFrame frame: WKFrameInfo, type: WKMediaCaptureType,
                 decisionHandler: @escaping (WKPermissionDecision) -> Void) {
        decisionHandler(origin.host == "127.0.0.1" && origin.port == port ? .grant : .deny)
    }

    // ---- choosing files (photos, PDFs for a chat)
    func webView(_ webView: WKWebView, runOpenPanelWith parameters: WKOpenPanelParameters,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping ([URL]?) -> Void) {
        let panel = NSOpenPanel()
        panel.allowsMultipleSelection = parameters.allowsMultipleSelection
        panel.canChooseDirectories = false
        panel.beginSheetModal(for: window) { r in completionHandler(r == .OK ? panel.urls : nil) }
    }

    // ---- alerts and confirms the page asks for
    func webView(_ webView: WKWebView, runJavaScriptAlertPanelWithMessage message: String,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping () -> Void) {
        let a = NSAlert(); a.messageText = message; a.runModal(); completionHandler()
    }
    func webView(_ webView: WKWebView, runJavaScriptConfirmPanelWithMessage message: String,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping (Bool) -> Void) {
        let a = NSAlert(); a.messageText = message; a.addButton(withTitle: "OK"); a.addButton(withTitle: "Cancel")
        completionHandler(a.runModal() == .alertFirstButtonReturn)
    }

    // ---- downloads: into Downloads, then shown in Finder
    func webView(_ webView: WKWebView, navigationResponse: WKNavigationResponse, didBecome download: WKDownload) {
        download.delegate = self
    }
    func webView(_ webView: WKWebView, navigationAction: WKNavigationAction, didBecome download: WKDownload) {
        download.delegate = self
    }
    func download(_ download: WKDownload, decideDestinationUsing response: URLResponse, suggestedFilename: String,
                  completionHandler: @escaping (URL?) -> Void) {
        let dir = FileManager.default.urls(for: .downloadsDirectory, in: .userDomainMask)[0]
        var dest = dir.appendingPathComponent(suggestedFilename)
        var n = 2
        while FileManager.default.fileExists(atPath: dest.path) {
            let base = (suggestedFilename as NSString).deletingPathExtension, ext = (suggestedFilename as NSString).pathExtension
            dest = dir.appendingPathComponent(ext.isEmpty ? "\(base) \(n)" : "\(base) \(n).\(ext)")
            n += 1
        }
        completionHandler(dest)
        DispatchQueue.main.asyncAfter(deadline: .now() + 1.5) { NSWorkspace.shared.activateFileViewerSelecting([dest]) }
    }

    // ---- the menu bar: the usual Mac keys (copy, paste, reload, close, quit)
    func buildMenu() {
        let main = NSMenu()
        let appItem = NSMenuItem(); main.addItem(appItem)
        let app = NSMenu()
        app.addItem(withTitle: "About Yolkee", action: #selector(NSApplication.orderFrontStandardAboutPanel(_:)), keyEquivalent: "")
        app.addItem(.separator())
        app.addItem(withTitle: "Hide Yolkee", action: #selector(NSApplication.hide(_:)), keyEquivalent: "h")
        app.addItem(.separator())
        app.addItem(withTitle: "Quit Yolkee Window", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        appItem.submenu = app
        let editItem = NSMenuItem(); main.addItem(editItem)
        let edit = NSMenu(title: "Edit")
        edit.addItem(withTitle: "Undo", action: Selector(("undo:")), keyEquivalent: "z")
        edit.addItem(withTitle: "Redo", action: Selector(("redo:")), keyEquivalent: "Z")
        edit.addItem(.separator())
        edit.addItem(withTitle: "Cut", action: #selector(NSText.cut(_:)), keyEquivalent: "x")
        edit.addItem(withTitle: "Copy", action: #selector(NSText.copy(_:)), keyEquivalent: "c")
        edit.addItem(withTitle: "Paste", action: #selector(NSText.paste(_:)), keyEquivalent: "v")
        edit.addItem(withTitle: "Select All", action: #selector(NSText.selectAll(_:)), keyEquivalent: "a")
        editItem.submenu = edit
        let viewItem = NSMenuItem(); main.addItem(viewItem)
        let view = NSMenu(title: "View")
        view.addItem(withTitle: "Reload", action: #selector(reload), keyEquivalent: "r")
        viewItem.submenu = view
        let winItem = NSMenuItem(); main.addItem(winItem)
        let win = NSMenu(title: "Window")
        win.addItem(withTitle: "Close", action: #selector(NSWindow.performClose(_:)), keyEquivalent: "w")
        win.addItem(withTitle: "Minimize", action: #selector(NSWindow.performMiniaturize(_:)), keyEquivalent: "m")
        winItem.submenu = win
        NSApp.mainMenu = main
        NSApp.windowsMenu = win
    }

    @objc func reload() { web.reload() }
}

let app = NSApplication.shared
let delegate = AppDelegate()
app.delegate = delegate
app.setActivationPolicy(.regular)
app.run()
