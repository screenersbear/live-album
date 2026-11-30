// The window's two web views. The app's page (DropWebView) takes video and sound files from Finder, or links
// dragged from a browser, as it always has. The frame page behind it (FrameWebView, ui/frame.html) draws the bar,
// the edge and the small form: a press on the bar moves the window, and a show dropped on the small form goes to
// the app's page.
import AppKit
import WebKit

/// Every file (not folders) or link being dropped, in the order Finder gives them. Several = parts of one show.
func droppedShows(_ board: NSPasteboard) -> [String] {
    let files = (board.readObjects(forClasses: [NSURL.self], options: [.urlReadingFileURLsOnly: true]) as? [URL]) ?? []
    let paths = files.compactMap { file -> String? in
        var isDir: ObjCBool = false
        FileManager.default.fileExists(atPath: file.path, isDirectory: &isDir)
        return isDir.boolValue ? nil : file.path
    }
    if !paths.isEmpty { return paths.sorted { $0.localizedStandardCompare($1) == .orderedAscending } }
    if let links = board.readObjects(forClasses: [NSURL.self], options: nil) as? [URL] {
        let web = links.filter { $0.scheme == "https" || $0.scheme == "http" }.map { $0.absoluteString }
        if !web.isEmpty { return web }
    }
    return links(in: board.string(forType: .string) ?? "")
}

/// The web links in some text, one a line.
func links(in text: String) -> [String] {
    text.split(whereSeparator: \.isNewline).map { $0.trimmingCharacters(in: .whitespaces) }.filter { $0.hasPrefix("http") }
}

/// Files or links as a JavaScript list.
func listed(_ what: [String]) -> String? {
    guard let data = try? JSONSerialization.data(withJSONObject: what) else { return nil }
    return String(data: data, encoding: .utf8)
}

/// The app's page: a web view that takes a video or sound file from Finder, or a link dragged from a browser.
final class DropWebView: WKWebView {
    override init(frame: CGRect, configuration: WKWebViewConfiguration) {
        super.init(frame: frame, configuration: configuration)
        registerForDraggedTypes([.fileURL, .URL, .string])
    }
    required init?(coder: NSCoder) { fatalError("not used") }

    private func zone(_ on: Bool) {
        let js = "var z=document.getElementById('drop-zone'); if (z) z.classList.\(on ? "add" : "remove")('over')"
        evaluateJavaScript(js)
    }

    override func draggingEntered(_ info: NSDraggingInfo) -> NSDragOperation {
        let ok = !droppedShows(info.draggingPasteboard).isEmpty
        zone(ok)
        return ok ? .copy : []
    }
    override func draggingUpdated(_ info: NSDraggingInfo) -> NSDragOperation {
        droppedShows(info.draggingPasteboard).isEmpty ? [] : .copy
    }
    override func draggingExited(_ info: NSDraggingInfo?) { zone(false) }
    override func performDragOperation(_ info: NSDraggingInfo) -> Bool {
        let what = droppedShows(info.draggingPasteboard)
        guard !what.isEmpty, let json = listed(what) else { return false }
        zone(false)
        evaluateJavaScript("window.liveAlbumDrop(\(json))")
        return true
    }
}

/// The frame page: the bar and the small form's sleeve move the window, a double-click on them does what the Mac
/// is set to, and a show dropped anywhere on it goes to the app's page.
final class FrameWebView: WKWebView {
    weak var wrap: WrapController?
    var drag: [CGRect] = []      // where a press moves the window, from the top left (the frame page says)
    var keep: [CGRect] = []      // the buttons on it, which a press never moves

    override init(frame: CGRect, configuration: WKWebViewConfiguration) {
        super.init(frame: frame, configuration: configuration)
        registerForDraggedTypes([.fileURL, .URL, .string])
    }
    required init?(coder: NSCoder) { fatalError("not used") }

    override func mouseDown(with event: NSEvent) {
        let at = convert(event.locationInWindow, from: nil)
        let point = CGPoint(x: at.x, y: isFlipped ? at.y : bounds.height - at.y)
        guard Wrap.drags(point, drag: drag, keep: keep), let window = window else {
            return super.mouseDown(with: event)
        }
        if event.clickCount == 2 { wrap?.doubleClicked() } else { window.performDrag(with: event) }
    }

    override func draggingEntered(_ info: NSDraggingInfo) -> NSDragOperation {
        let ok = !droppedShows(info.draggingPasteboard).isEmpty
        evaluateJavaScript("window.wrap && wrap.over(\(ok))")
        return ok ? .copy : []
    }
    override func draggingUpdated(_ info: NSDraggingInfo) -> NSDragOperation {
        droppedShows(info.draggingPasteboard).isEmpty ? [] : .copy
    }
    override func draggingExited(_ info: NSDraggingInfo?) {
        evaluateJavaScript("window.wrap && wrap.over(false)")
    }
    override func performDragOperation(_ info: NSDraggingInfo) -> Bool {
        evaluateJavaScript("window.wrap && wrap.over(false)")
        let what = droppedShows(info.draggingPasteboard)
        guard !what.isEmpty else { return false }
        wrap?.dropped(what)
        return true
    }
}
