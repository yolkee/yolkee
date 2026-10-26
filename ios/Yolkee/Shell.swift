// The web app inside the native app, and the bridge between them:
//  - live updates from the Mac (the page's EventSource is handed to the app, which keeps the stream)
//  - "Ask iPhone": Apple's on-device AI, answer straight back into the page
//  - links to other apps (Phone, Mail, Maps, websites) open in those apps
import LocalAuthentication
import Security
import SwiftUI
import WebKit

struct ShellView: UIViewRepresentable {
    func makeCoordinator() -> Bridge { Bridge() }

    func makeUIView(context: Context) -> WKWebView {
        let bridge = context.coordinator
        let cfg = WKWebViewConfiguration()
        cfg.setURLSchemeHandler(bridge.scheme, forURLScheme: "yolkee")
        cfg.allowsInlineMediaPlayback = true
        cfg.mediaTypesRequiringUserActionForPlayback = []
        let ucc = WKUserContentController()
        ucc.add(bridge, name: "yolkee")
        ucc.addUserScript(WKUserScript(source: Bridge.script(ai: OnDeviceAI.available),
                                       injectionTime: .atDocumentStart, forMainFrameOnly: true))
        cfg.userContentController = ucc
        if #available(iOS 18.0, *) { cfg.writingToolsBehavior = .none }   // no Writing Tools bar over the keyboard

        let web = WKWebView(frame: .zero, configuration: cfg)
        web.scrollView.contentInsetAdjustmentBehavior = .never
        web.isOpaque = false
        web.backgroundColor = UIColor { $0.userInterfaceStyle == .dark ?   // the page's paper, so the status bar matches it
            UIColor(red: 0x11/255, green: 0x12/255, blue: 0x14/255, alpha: 1) : UIColor(red: 0xf6/255, green: 0xf6/255, blue: 0xf3/255, alpha: 1) }
        if #available(iOS 15.0, *) { web.underPageBackgroundColor = web.backgroundColor }   // shows when the page shifts (a bounce, a field scrolled into view): paper, not grey
        web.navigationDelegate = bridge
        web.uiDelegate = bridge
        #if DEBUG
        if #available(iOS 16.4, *) { web.isInspectable = true }       // Safari → Develop, only in builds made for fixing things
        #endif
        web.hideKeyboardBar()                                             // no ⌃ ⌄ ✓ bar above the keyboard, like a native app
        web.ignoreKeyboard()                                              // the page moves its own field (Bridge tells it the keyboard height)
        bridge.web = web
        web.load(URLRequest(url: URL(string: "yolkee://app/")!))
        return web
    }

    func updateUIView(_ uiView: WKWebView, context: Context) {}
}

@MainActor
final class Bridge: NSObject, WKScriptMessageHandler, WKNavigationDelegate, WKUIDelegate {
    let scheme = SchemeHandler()
    weak var web: WKWebView?
    private var streams: [Int: Task<Void, Never>] = [:]
    private var observers: [NSObjectProtocol] = []

    override init() {
        super.init()
        observers.append(NotificationCenter.default.addObserver(forName: .yolkeeOpen, object: nil, queue: .main) { [weak self] n in
            guard let u = n.object as? String, let i = u.firstIndex(of: "#") else { return }
            let js = "location.hash=\(Bridge.json(String(u[i...])))"
            Task { @MainActor in self?.run(js) }
        })
        observers.append(NotificationCenter.default.addObserver(forName: UIApplication.didBecomeActiveNotification, object: nil, queue: .main) { _ in
            Task { await Prefetch.run() }
        })
        // The keyboard is about to move: the page hears its height now, so the field rises with the keys in one go
        observers.append(NotificationCenter.default.addObserver(forName: UIResponder.keyboardWillChangeFrameNotification, object: nil, queue: .main) { [weak self] n in
            guard let end = (n.userInfo?[UIResponder.keyboardFrameEndUserInfoKey] as? NSValue)?.cgRectValue else { return }
            let time = (n.userInfo?[UIResponder.keyboardAnimationDurationUserInfoKey] as? NSNumber)?.doubleValue ?? 0.25
            Task { @MainActor in self?.keyboard(end, time) }
        })
        observers.append(NotificationCenter.default.addObserver(forName: .yolkeeTalk, object: nil, queue: .main) { [weak self] _ in
            Task { @MainActor in self?.talk() }
        })
    }

    // Siri or the Action button asked to talk: once the page is there, it starts listening
    private func talk() {
        guard Talk.pending, let web, !web.isLoading else { return }
        Talk.pending = false
        run("window.__yolkeeTalkPending=true;window.__yolkeeTalk&&window.__yolkeeTalk()")
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        talk()
    }

    // the page also hears how long the keys take, so the field and the chat move in step with them
    private func keyboard(_ end: CGRect, _ time: Double) {
        guard let web, let screen = web.window?.screen else { return }
        let r = web.convert(end, from: screen.coordinateSpace)
        let docked = r.width >= web.bounds.width * 0.9                  // a floating iPad keyboard covers nothing to make room for
        call("__yolkeeKeyboard", docked ? Double(max(0, web.bounds.maxY - r.minY)) : 0.0, time)
    }

    // MARK: messages from the page

    func userContentController(_ ucc: WKUserContentController, didReceive message: WKScriptMessage) {
        guard let body = message.body as? [String: Any], let op = body["op"] as? String else { return }
        let id = (body["id"] as? NSNumber)?.intValue ?? 0
        switch op {
        case "sse_open":
            openStream(id, path: body["path"] as? String ?? "/api/stream")
        case "sse_close":
            streams[id]?.cancel()
            streams[id] = nil
        case "ask":
            let prompt = body["prompt"] as? String ?? ""
            Task { @MainActor in
                let r = await OnDeviceAI.ask(prompt)
                self.call("__yolkeeAnswer", id, r.text, r.error)
            }
        case "icon":      // the Home Screen icon follows Yolkee's color
            var c = (body["color"] as? String) ?? ""
            if c == "teal" { c = "green" }
            let name: String? = (c.isEmpty || c == "yellow") ? nil : "AppIcon-\(c)"
            if UIApplication.shared.supportsAlternateIcons && UIApplication.shared.alternateIconName != name {
                UIApplication.shared.setAlternateIconName(name) { _ in }
            }
        case "forget":
            Task { @MainActor in MacLink.shared.forget() }
        case "face_save":      // after a passkey unlock: keep the Mac's unlock key behind Face ID on this iPhone
            let ok = FaceKey.save(body["secret"] as? String ?? "")
            call("__yolkeeFace", id, ok ? "ok" : "", ok ? nil : "Couldn't keep it")
        case "face_unlock":    // one Face ID, no passkey sheet: the key goes to the Mac, which unlocks
            Task {
                let s = await FaceKey.read(reason: "Open Yolkee")
                await MainActor.run { self.call("__yolkeeFace", id, s ?? "", s == nil ? "No key" : nil) }
            }
        case "face_forget":
            FaceKey.delete()
        default:
            break
        }
    }

    // MARK: live updates

    private func openStream(_ id: Int, path: String) {
        streams[id]?.cancel()
        let p = path.hasPrefix("yolkee://app") ? String(path.dropFirst("yolkee://app".count)) : path
        Task { @MainActor in
            guard let u = MacLink.shared.url(p.hasPrefix("/") ? p : "/" + p) else { self.call("__yolkeeSSE", id, "error", nil); return }
            var req = URLRequest(url: u)
            req.setValue("text/event-stream", forHTTPHeaderField: "Accept")
            let request = req
            self.streams[id] = Task { @MainActor [weak self] in
                do {
                    let (bytes, resp) = try await MacLink.shared.streamSession.bytes(for: request)
                    guard (resp as? HTTPURLResponse)?.statusCode == 200 else { throw URLError(.badServerResponse) }
                    self?.call("__yolkeeSSE", id, "open", nil)
                    for try await line in bytes.lines {
                        if line.hasPrefix("data:") {
                            self?.call("__yolkeeSSE", id, "message", String(line.dropFirst(5)).trimmingCharacters(in: .whitespaces))
                        }
                    }
                    self?.call("__yolkeeSSE", id, "error", nil)
                } catch {
                    if !Task.isCancelled { self?.call("__yolkeeSSE", id, "error", nil) }
                }
            }
        }
    }

    // MARK: talking to the page

    nonisolated static func json(_ v: Any) -> String {
        guard let d = try? JSONSerialization.data(withJSONObject: [v], options: [.fragmentsAllowed]),
              let s = String(data: d, encoding: .utf8) else { return "null" }
        return String(s.dropFirst().dropLast())
    }

    func call(_ fn: String, _ args: Any?...) {
        let list = args.map { $0 ?? NSNull() }
        guard let d = try? JSONSerialization.data(withJSONObject: list), let s = String(data: d, encoding: .utf8) else { return }
        run("window.\(fn)&&window.\(fn).apply(null,\(s))")
    }

    private func run(_ js: String) {
        DispatchQueue.main.async { self.web?.evaluateJavaScript(js, completionHandler: nil) }
    }

    // MARK: links and permissions

    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping @MainActor @Sendable (WKNavigationActionPolicy) -> Void) {
        guard let u = action.request.url else { decisionHandler(.cancel); return }
        if ["yolkee", "about", "blob", "data"].contains(u.scheme ?? "") {
            decisionHandler(.allow)
            return
        }
        decisionHandler(.cancel)
        UIApplication.shared.open(u)             // tel:, mailto:, maps, shortcuts:, websites
    }

    func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration,
                 for action: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
        if let u = action.request.url { UIApplication.shared.open(u) }
        return nil
    }

    // The microphone (voice messages, meeting notes): iOS asks once for the app; don't ask again per page.
    func webView(_ webView: WKWebView, requestMediaCapturePermissionFor origin: WKSecurityOrigin,
                 initiatedByFrame frame: WKFrameInfo, type: WKMediaCaptureType,
                 decisionHandler: @escaping @MainActor @Sendable (WKPermissionDecision) -> Void) {
        decisionHandler(.grant)
    }

    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
        webView.reload()
    }

    // MARK: what the page sees

    nonisolated static func script(ai: Bool) -> String {
        #"""
        (function(){
          var post=function(m){window.webkit.messageHandlers.yolkee.postMessage(m);};
          window.YOLKEE_NATIVE={platform:"ios",ai:__AI__};
          // live updates: the app keeps the stream to the Mac
          var n=0,S={};
          function NativeES(url){this.id=++n;this.url=String(url);this.readyState=0;this.onopen=null;this.onmessage=null;this.onerror=null;this._l={};
            S[this.id]=this;post({op:"sse_open",id:this.id,path:this.url});}
          NativeES.prototype.addEventListener=function(t,f){(this._l[t]=this._l[t]||[]).push(f);};
          NativeES.prototype.removeEventListener=function(t,f){this._l[t]=(this._l[t]||[]).filter(function(x){return x!==f;});};
          NativeES.prototype._emit=function(t,e){var h=this["on"+t];if(h)h.call(this,e);(this._l[t]||[]).forEach(function(f){f.call(this,e);},this);};
          NativeES.prototype.close=function(){this.readyState=2;delete S[this.id];post({op:"sse_close",id:this.id});};
          window.EventSource=NativeES;
          window.__yolkeeSSE=function(id,kind,data){var s=S[id];if(!s)return;
            if(kind==="open"){s.readyState=1;s._emit("open",{});}else if(kind==="message"){s._emit("message",{data:data});}else{s.readyState=2;s._emit("error",{});}};
          // Ask iPhone: Apple's on-device AI
          var W={},k=0;
          window.YOLKEE_NATIVE.ask=function(prompt){return new Promise(function(res,rej){var id=++k;W[id]={res:res,rej:rej};post({op:"ask",id:id,prompt:String(prompt)});});};
          window.__yolkeeAnswer=function(id,text,err){var w=W[id];if(!w)return;delete W[id];if(err)w.rej(new Error(err));else w.res(text);};
          window.YOLKEE_NATIVE.forget=function(){post({op:"forget"});};
          // one Face ID to unlock (the key lives in this iPhone's Keychain, behind Face ID)
          var F={},f=0,face=function(op,extra){return new Promise(function(res,rej){var id=++f;F[id]={res:res,rej:rej};var m={op:op,id:id};for(var k2 in extra)m[k2]=extra[k2];post(m);});};
          window.__yolkeeFace=function(id,val,err){var w=F[id];if(!w)return;delete F[id];if(err)w.rej(new Error(err));else w.res(val);};
          window.YOLKEE_NATIVE.faceUnlock=function(){return face("face_unlock",{});};
          window.YOLKEE_NATIVE.faceSave=function(s){return face("face_save",{secret:String(s)});};
          window.YOLKEE_NATIVE.faceForget=function(){post({op:"face_forget"});};
          window.YOLKEE_NATIVE.icon=function(c){post({op:"icon",color:String(c||"")});};
        })();
        """#.replacingOccurrences(of: "__AI__", with: ai ? "true" : "false")
    }
}

/// When the app opens and the Mac is reachable, keep the main pages fresh on the phone,
/// so even pages you haven't opened lately are there with the Mac off.
enum Prefetch {
    static let pages = ["/api/state", "/api/tabs", "/api/chats", "/api/goals",
                        "/api/food", "/api/shopping", "/api/travel/trips", "/api/news", "/api/briefing",
                        "/api/notebook", "/api/feed", "/api/health/overview", "/api/snapshot"]

    @MainActor static func run() async {
        for p in pages {
            guard Store.cacheable(p) else { continue }            // only what the phone may keep
            guard let u = MacLink.shared.url(p) else { return }
            var req = URLRequest(url: u)
            req.timeoutInterval = 15
            guard let r = try? await MacLink.shared.session.data(for: req) else { return }   // Mac off: stop
            if (r.1 as? HTTPURLResponse)?.statusCode == 200 {
                Store.shared.put(p, r.0)
                if p == "/api/goals" { Reminders.schedule(goalsJSON: r.0) }
            }
        }
    }
}


// The bar WebKit puts above the keyboard (previous / next field, Done) is for web forms; Yolkee is an app, so it goes.
// Done by giving the web view's content view a subclass whose inputAccessoryView is nil.
extension WKWebView {
    func hideKeyboardBar() {
        guard let content = scrollView.subviews.first(where: { String(describing: type(of: $0)).hasPrefix("WKContent") })
        else { return }
        let base: AnyClass = type(of: content)
        let name = "\(NSStringFromClass(base))_YolkeeNoBar"
        if NSStringFromClass(base) == name { return }
        var cls: AnyClass? = NSClassFromString(name)
        if cls == nil, let made = objc_allocateClassPair(base, name, 0) {
            let none: @convention(block) (AnyObject) -> UIView? = { _ in nil }
            class_addMethod(made, #selector(getter: UIResponder.inputAccessoryView),
                            imp_implementationWithBlock(none), "@@:")
            objc_registerClassPair(made)
            cls = made
        }
        if let cls { object_setClass(content, cls) }
    }

    // WebKit slides the whole page up under the keyboard, and then the page had to put its title bar and field back:
    // two moves for one tap. With WebKit not listening, nothing slides; the page lifts just its field (see Bridge).
    func ignoreKeyboard() {
        for name in [UIResponder.keyboardWillShowNotification, UIResponder.keyboardDidShowNotification,
                     UIResponder.keyboardWillHideNotification, UIResponder.keyboardWillChangeFrameNotification,
                     UIResponder.keyboardDidChangeFrameNotification] {
            NotificationCenter.default.removeObserver(self, name: name, object: nil)
        }
    }
}

/// One Face ID to open Yolkee: a key from the Mac, kept in this iPhone's Keychain so it can only be read after Face ID
/// (and never leaves the device in a backup). The Mac checks it and unlocks, instead of a passkey sheet each time.
enum FaceKey {
    static let service = "Yolkee unlock"
    static let account = "mac"

    static func save(_ secret: String) -> Bool {
        guard !secret.isEmpty,
              let ac = SecAccessControlCreateWithFlags(nil, kSecAttrAccessibleWhenPasscodeSetThisDeviceOnly, .biometryCurrentSet, nil)
        else { return false }
        delete()
        let q: [String: Any] = [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: service,
                                kSecAttrAccount as String: account, kSecValueData as String: Data(secret.utf8),
                                kSecAttrAccessControl as String: ac]
        return SecItemAdd(q as CFDictionary, nil) == errSecSuccess
    }

    static func read(reason: String) async -> String? {
        await withCheckedContinuation { cont in
            DispatchQueue.global(qos: .userInitiated).async {
                let ctx = LAContext()
                ctx.localizedReason = reason
                let q: [String: Any] = [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: service,
                                        kSecAttrAccount as String: account, kSecReturnData as String: true,
                                        kSecUseAuthenticationContext as String: ctx]
                var out: CFTypeRef?
                let ok = SecItemCopyMatching(q as CFDictionary, &out) == errSecSuccess
                cont.resume(returning: ok ? (out as? Data).flatMap { String(data: $0, encoding: .utf8) } : nil)
            }
        }
    }

    static func delete() {
        let q: [String: Any] = [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: service,
                                kSecAttrAccount as String: account]
        SecItemDelete(q as CFDictionary)
    }
}
