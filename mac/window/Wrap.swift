// The window as a record sleeve (windowed mode, Starky 2026-11-29; docs/DESIGN.md, "The window"). Out of full
// screen the Mac draws no frame at all: the frame page (ui/frame.html) draws the green bar with its sticker, the edge
// and the small form, and the app's page sits inside them. Shrunk past Wrap.smallest the window is the small form;
// the compact button jumps there and back; each form keeps its own size and place. In full screen the frame is
// gone: the bar waits in the Mac's own title bar, which comes down with the menu bar.
import AppKit
import WebKit

/// A window with no frame of the Mac's own that still takes the keyboard.
final class WrapWindow: NSWindow {
    override var canBecomeKey: Bool { true }
    override var canBecomeMain: Bool { true }
}

final class WrapController: NSObject, NSWindowDelegate, WKScriptMessageHandler {
    static let plain: NSWindow.StyleMask = [.borderless, .resizable, .miniaturizable]
    static let titled: NSWindow.StyleMask = [.titled, .closable, .miniaturizable, .resizable, .fullSizeContentView]
    static let green = NSColor(srgbRed: 0.075, green: 0.502, blue: 0.247, alpha: 1)     // #13803F

    let window = WrapWindow(contentRect: NSRect(origin: .zero, size: Wrap.normalSize),
                            styleMask: WrapController.plain, backing: .buffered, defer: false)
    let page = DropWebView(frame: .zero, configuration: WKWebViewConfiguration())
    private(set) var frame: FrameWebView!
    private(set) var form = Form.normal
    private var full = false
    private var afterFull: (() -> Void)?         // what a button pressed in full screen does once it is over
    private var beforeFill: NSRect?
    let kept: UserDefaults
    var animate = true

    init(kept: UserDefaults = .standard) {
        self.kept = kept
        super.init()
        let config = WKWebViewConfiguration()
        config.userContentController.add(self, name: "wrap")
        frame = FrameWebView(frame: .zero, configuration: config)
        frame.wrap = self
        for view in [frame!, page] as [WKWebView] {
            view.setValue(false, forKey: "drawsBackground")
            view.autoresizingMask = [.width, .height]
        }
        let box = NSView(frame: NSRect(origin: .zero, size: Wrap.normalSize))
        frame.frame = box.bounds
        box.addSubview(frame)
        box.addSubview(page)
        window.contentView = box
        window.isOpaque = false
        window.backgroundColor = .clear
        window.hasShadow = false
        window.titlebarAppearsTransparent = true                 // for the moments it has a title bar: full screen
        window.titleVisibility = .hidden
        window.title = "Live Album"
        window.minSize = Wrap.smallMin
        window.collectionBehavior = [.fullScreenPrimary]
        window.delegate = self
        apply(Wrap.form(window.frame.size, full: false))
    }

    /// Show the window where it was last, or in the middle of the screen.
    func show() {
        if !window.setFrameUsingName("LiveAlbumWrap") { window.center() }
        window.setFrameAutosaveName("LiveAlbumWrap")
        apply(Wrap.form(window.frame.size, full: false))
        window.makeKeyAndOrderFront(nil)
    }

    private var wanted: String?                  // a panel a link asked for before the page was there

    /// Open a side panel on the page (Link.places): now when the page is there, or as it loads.
    func goTo(_ place: String) {
        guard page.url != nil else { wanted = place; return }
        page.evaluateJavaScript("window.liveAlbumOpenAt && liveAlbumOpenAt('\(place)')")
    }

    /// The engine is ready: the app's page, and the frame page from the same place.
    func load(_ url: URL) {
        var asked = URLComponents(url: url, resolvingAgainstBaseURL: false)
        if let place = wanted { asked?.fragment = place; wanted = nil }
        page.load(URLRequest(url: asked?.url ?? url))
        var parts = URLComponents(url: url, resolvingAgainstBaseURL: false)
        parts?.path = "/frame.html"
        parts?.fragment = nil
        if let there = parts?.url { frame.load(URLRequest(url: there)) }
    }

    // MARK: the forms

    func apply(_ now: Form) {
        form = now
        let rect = Wrap.pageRect(now, in: window.frame.size)
        if let rect = rect { page.frame = rect }
        page.isHidden = rect == nil
        place()
        // The small form takes a pasted link, so it has the keyboard; otherwise the app's page does.
        window.makeFirstResponder(now == .small ? frame : page)
        frame.evaluateJavaScript("window.wrap && wrap.form('\(now.rawValue)')")
    }

    /// The frame page fills the window behind the app's page. In full screen it is only the bar, in the Mac's own
    /// title bar (its buttons hidden), so it comes down with the menu bar and nothing of the Mac's covers it.
    private func place() {
        guard let box = window.contentView else { return }
        let titlebar = form == .full ? window.standardWindowButton(.closeButton)?.superview : nil
        let home = titlebar ?? box
        if frame.superview !== home { frame.removeFromSuperview() }
        frame.frame = home.bounds
        frame.autoresizingMask = [.width, .height]
        if titlebar == nil { box.addSubview(frame, positioned: .below, relativeTo: page) } else { home.addSubview(frame) }
        frame.isHidden = form == .full && titlebar == nil
    }

    func windowDidResize(_ note: Notification) {
        let now = Wrap.form(window.frame.size, full: full)
        if now != form { apply(now) }
        if let rect = Wrap.pageRect(now, in: window.frame.size) { page.frame = rect }
    }

    private func key(_ form: Form) -> String { "LiveAlbumWrap.\(form.rawValue)" }
    func keep() { if form != .full { kept.set(NSStringFromRect(window.frame), forKey: key(form)) } }
    func keptFrame(_ form: Form) -> NSRect? { kept.string(forKey: key(form)).map(NSRectFromString) }

    func windowWillStartLiveResize(_ note: Notification) { keep() }
    func windowDidEndLiveResize(_ note: Notification) { keep() }
    func windowDidMove(_ note: Notification) { if !window.inLiveResize { keep() } }

    /// The compact button: to the small form, or from it back to the size and place the window had before.
    func compact() {
        guard form != .full else { return outOfFull { [weak self] in self?.compact() } }
        keep()
        let want: Form = form == .small ? .normal : .small
        let screen = window.screen?.visibleFrame ?? NSScreen.main?.visibleFrame ?? window.frame
        let to = Wrap.toward(want, from: window.frame, kept: keptFrame(want), screen: screen)
        window.setFrame(to, display: true, animate: animate && !NSWorkspace.shared.accessibilityDisplayShouldReduceMotion)
        apply(Wrap.form(window.frame.size, full: false))
    }

    // MARK: full screen: the Mac's own, for which the window has a title bar of its own for a moment

    func fullScreen() {
        if full { return outOfFull(then: nil) }
        if form == .small {
            let was = animate
            animate = false
            compact()
            animate = was
        }
        window.styleMask = Self.titled
        for button in [NSWindow.ButtonType.closeButton, .miniaturizeButton, .zoomButton] {
            window.standardWindowButton(button)?.isHidden = true
        }
        window.toggleFullScreen(nil)
    }

    func windowWillEnterFullScreen(_ note: Notification) {
        full = true
        apply(.full)
    }
    func windowDidFailToEnterFullScreen(_ window: NSWindow) { framed() }
    func windowDidExitFullScreen(_ note: Notification) { framed() }

    private func framed() {
        full = false
        window.styleMask = Self.plain
        window.hasShadow = false
        apply(Wrap.form(window.frame.size, full: false))
        let then = afterFull
        afterFull = nil
        then?()
    }

    /// Out of full screen first, for the buttons the Mac won't do there (hide, compact), then do it.
    private func outOfFull(then: (() -> Void)?) {
        afterFull = then
        window.toggleFullScreen(nil)
    }

    func hide() {
        if full { return outOfFull { [weak self] in self?.window.miniaturize(nil) } }
        window.miniaturize(nil)
    }

    // MARK: what the frame page asks for

    func doubleClicked() {
        let defaults = UserDefaults.standard
        switch Wrap.doubleClick(defaults.string(forKey: "AppleActionOnDoubleClick"),
                                minimiseOld: defaults.bool(forKey: "AppleMiniaturizeOnDoubleClick")) {
        case .minimize: window.miniaturize(nil)
        case .nothing: break
        case .fill:
            guard let screen = window.screen?.visibleFrame else { return }
            if let back = beforeFill, window.frame == screen {
                beforeFill = nil
                window.setFrame(back, display: true, animate: animate)
            } else {
                beforeFill = window.frame
                window.setFrame(screen, display: true, animate: animate)
            }
        }
    }

    /// A show dropped or a link pasted on the small form: the app's page takes it, as a drop on it would. The small
    /// form stays small and shows the work; the page says in its stamp if it can't take one now.
    func dropped(_ what: [String]) {
        if let json = listed(what) { page.evaluateJavaScript("window.liveAlbumDrop(\(json))") }
    }

    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        guard let body = message.body as? [String: Any] else { return }
        let rects = { (name: String) in
            (body[name] as? [[Double]])?.filter { $0.count == 4 }.map { CGRect(x: $0[0], y: $0[1], width: $0[2], height: $0[3]) }
        }
        if let drag = rects("drag") { frame.drag = drag }
        if let keep = rects("keep") { frame.keep = keep }
        switch body["do"] as? String {
        case "close": window.close()
        case "hide": hide()
        case "compact": compact()
        case "full": fullScreen()
        case "paste": dropped(links(in: body["text"] as? String ?? ""))
        case "ready": apply(form)
        default: break
        }
    }
}
