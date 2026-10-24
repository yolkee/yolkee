// Yolkee's first-launch window: a small native window with a web view, so waiting is pleasant.
// Run by the launcher with:  osascript -l JavaScript setup_window.js <progress file> <page.html>
// The launcher writes "percent|title|detail" lines to the progress file; "quit" closes the window.
ObjC.import('Cocoa');
ObjC.import('WebKit');

function run(argv) {
  const progressFile = argv[0], pageFile = argv[1];
  try { show(progressFile, pageFile); }
  catch (e) {   // tell the launcher why, so it can fall back and log it
    $.NSString.alloc.initWithUTF8String(String(e)).writeToFileAtomicallyEncodingError(progressFile + '.err', true, $.NSUTF8StringEncoding, null);
  }
}

function show(progressFile, pageFile) {
  const app = $.NSApplication.sharedApplication;
  app.setActivationPolicy(1);                        // accessory: a window, no extra Dock icon
  const W = 400, H = 470;
  const rect = $.NSMakeRect(0, 0, W, H);
  const win = $.NSWindow.alloc.initWithContentRectStyleMaskBackingDefer(rect, 1 | 2 | 32768, 2, false);
  win.titlebarAppearsTransparent = true;
  win.titleVisibility = 1;
  win.movableByWindowBackground = true;
  win.releasedWhenClosed = false;
  win.title = 'Yolkee';
  const wv = $.WKWebView.alloc.initWithFrameConfiguration(rect, $.WKWebViewConfiguration.alloc.init);
  const html = $.NSString.stringWithContentsOfFileEncodingError(pageFile, $.NSUTF8StringEncoding, null);
  wv.loadHTMLStringBaseURL(html, $.nil);
  win.contentView = wv;
  win.center;

  let last = '';
  ObjC.registerSubclass({
    name: 'YolkeeSetupTicker',
    protocols: ['NSWindowDelegate'],
    methods: {
      'tick:': {
        types: ['void', ['id']],
        implementation: function (timer) {
          const s = $.NSString.stringWithContentsOfFileEncodingError(progressFile, $.NSUTF8StringEncoding, null);
          const txt = (s && !s.isNil()) ? s.js.trim() : '';
          if (txt && txt !== last) {
            last = txt;
            wv.evaluateJavaScriptCompletionHandler('window.update && update(' + JSON.stringify(txt) + ')', $.nil);
          }
          if (txt.indexOf('quit') === 0) app.terminate($.nil);
        }
      },
      'windowWillClose:': {
        types: ['void', ['id']],
        implementation: function (n) { app.terminate($.nil); }
      }
    }
  });
  const ticker = $.YolkeeSetupTicker.alloc.init;
  win.delegate = ticker;
  $.NSTimer.scheduledTimerWithTimeIntervalTargetSelectorUserInfoRepeats(0.3, ticker, 'tick:', $.nil, true);
  win.makeKeyAndOrderFront($.nil);
  app.activateIgnoringOtherApps(true);
  $.NSString.alloc.initWithUTF8String('shown').writeToFileAtomicallyEncodingError(progressFile + '.shown', true, $.NSUTF8StringEncoding, null);
  app.run;
}
