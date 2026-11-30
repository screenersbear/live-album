// Live Album's Mac window. It starts the engine (Python, on this Mac only), shows its page,
// and passes files or links dropped on the window to that page.
// Built by Setup.command with: swiftc LiveAlbum.swift -framework AppKit -framework WebKit
import AppKit
import WebKit

let support = FileManager.default.homeDirectoryForCurrentUser
    .appendingPathComponent("Library/Application Support/Live Album")
let python = support.appendingPathComponent("venv/bin/python3")
let resources = Bundle.main.resourceURL!
let paper = NSColor(srgbRed: 0.98, green: 0.98, blue: 0.97, alpha: 1)

// A web view that takes a video or sound file from Finder, or a link dragged from a browser.
final class DropWebView: WKWebView {
    override init(frame: CGRect, configuration: WKWebViewConfiguration) {
        super.init(frame: frame, configuration: configuration)
        registerForDraggedTypes([.fileURL, .URL, .string])
    }
    required init?(coder: NSCoder) { fatalError("not used") }

    /// Every file (not folders) or link being dropped, in the order Finder gives them. Several = parts of one show.
    private func dropped(_ info: NSDraggingInfo) -> [String] {
        let board = info.draggingPasteboard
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
        if let text = board.string(forType: .string)?.trimmingCharacters(in: .whitespacesAndNewlines) {
            let lines = text.split(whereSeparator: \.isNewline).map { $0.trimmingCharacters(in: .whitespaces) }
            let web = lines.filter { $0.hasPrefix("http") }
            if !web.isEmpty { return web }
        }
        return []
    }

    private func zone(_ on: Bool) {
        let js = "var z=document.getElementById('drop-zone'); if (z) z.classList.\(on ? "add" : "remove")('over')"
        evaluateJavaScript(js)
    }

    override func draggingEntered(_ info: NSDraggingInfo) -> NSDragOperation {
        let ok = !dropped(info).isEmpty
        zone(ok)
        return ok ? .copy : []
    }
    override func draggingUpdated(_ info: NSDraggingInfo) -> NSDragOperation { dropped(info).isEmpty ? [] : .copy }
    override func draggingExited(_ info: NSDraggingInfo?) { zone(false) }
    override func performDragOperation(_ info: NSDraggingInfo) -> Bool {
        let what = dropped(info)
        guard !what.isEmpty,
              let data = try? JSONSerialization.data(withJSONObject: what),
              let json = String(data: data, encoding: .utf8) else { return false }
        zone(false)
        evaluateJavaScript("window.liveAlbumDrop(\(json))")
        return true
    }
}

final class AppDelegate: NSObject, NSApplicationDelegate {
    var window: NSWindow!
    var web: DropWebView!
    var engine: Process?

    func applicationDidFinishLaunching(_ note: Notification) {
        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1280, height: 860),
                          styleMask: [.titled, .closable, .miniaturizable, .resizable],
                          backing: .buffered, defer: false)
        window.title = "Live Album"
        window.backgroundColor = paper
        window.minSize = NSSize(width: 900, height: 640)
        window.setFrameAutosaveName("LiveAlbumWindow")
        web = DropWebView(frame: .zero, configuration: WKWebViewConfiguration())
        web.setValue(false, forKey: "drawsBackground")
        window.contentView = web
        window.center()
        window.makeKeyAndOrderFront(nil)
        makeMenu()
        startEngine()
    }

    func startEngine() {
        guard FileManager.default.fileExists(atPath: python.path) else { return needsSetup() }
        let process = Process()
        process.executableURL = python
        process.arguments = ["-m", "livealbum", "serve"]
        var env = ProcessInfo.processInfo.environment
        // Where Homebrew's ffmpeg and deno (for YouTube) live.
        env["PATH"] = ["/opt/homebrew/bin", "/usr/local/bin", env["PATH"] ?? "/usr/bin:/bin"].joined(separator: ":")
        env["PYTHONPATH"] = resources.appendingPathComponent("engine").path
        env["LIVEALBUM_UI"] = resources.appendingPathComponent("ui").path
        process.environment = env
        let out = Pipe()
        process.standardOutput = out
        let log = support.appendingPathComponent("engine.log")
        FileManager.default.createFile(atPath: log.path, contents: nil)
        process.standardError = FileHandle(forWritingAtPath: log.path)
        var buffer = ""
        out.fileHandleForReading.readabilityHandler = { [weak self] handle in
            guard let text = String(data: handle.availableData, encoding: .utf8) else { return }
            buffer += text
            guard let line = buffer.split(separator: "\n").first(where: { $0.hasPrefix("READY ") }),
                  let url = URL(string: String(line.dropFirst(6))) else { return }
            handle.readabilityHandler = nil
            DispatchQueue.main.async { self?.web.load(URLRequest(url: url)) }
        }
        do { try process.run(); engine = process } catch { needsSetup() }
    }

    func needsSetup() {
        let alert = NSAlert()
        alert.messageText = "Live Album needs a one-time setup"
        alert.informativeText = "Double-click Setup in the Live Album folder. It takes a few minutes, then open Live Album again."
        alert.addButton(withTitle: "OK")
        alert.runModal()
        NSApp.terminate(nil)
    }

    @objc func openSettings() { web.evaluateJavaScript("window.liveAlbumMenu('settings')") }
    @objc func openBrain() { web.evaluateJavaScript("window.liveAlbumMenu('brain')") }
    // Undo and Redo go to the page: inside a text box it undoes the typing, elsewhere the last fix to the setlist.
    @objc func undoEdit() { web.evaluateJavaScript("window.liveAlbumMenu('undo')") }
    @objc func redoEdit() { web.evaluateJavaScript("window.liveAlbumMenu('redo')") }

    func makeMenu() {
        let main = NSMenu()
        let appItem = NSMenuItem()
        main.addItem(appItem)
        let appMenu = NSMenu()
        let settings = NSMenuItem(title: "Settings…", action: #selector(openSettings), keyEquivalent: ",")
        settings.target = self
        appMenu.addItem(settings)
        let brain = NSMenuItem(title: "For the brain…", action: #selector(openBrain), keyEquivalent: "b")
        brain.target = self
        appMenu.addItem(brain)
        appMenu.addItem(.separator())
        appMenu.addItem(withTitle: "Quit Live Album", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        appItem.submenu = appMenu
        let editItem = NSMenuItem()
        main.addItem(editItem)
        let edit = NSMenu(title: "Edit")
        let undo = NSMenuItem(title: "Undo", action: #selector(undoEdit), keyEquivalent: "z")
        undo.target = self
        edit.addItem(undo)
        let redo = NSMenuItem(title: "Redo", action: #selector(redoEdit), keyEquivalent: "z")
        redo.keyEquivalentModifierMask = [.command, .shift]
        redo.target = self
        edit.addItem(redo)
        edit.addItem(.separator())
        edit.addItem(withTitle: "Cut", action: #selector(NSText.cut(_:)), keyEquivalent: "x")
        edit.addItem(withTitle: "Copy", action: #selector(NSText.copy(_:)), keyEquivalent: "c")
        edit.addItem(withTitle: "Paste", action: #selector(NSText.paste(_:)), keyEquivalent: "v")
        edit.addItem(withTitle: "Select All", action: #selector(NSText.selectAll(_:)), keyEquivalent: "a")
        editItem.submenu = edit
        NSApp.mainMenu = main
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ app: NSApplication) -> Bool { true }

    func applicationWillTerminate(_ note: Notification) { engine?.terminate() }
}

let app = NSApplication.shared
let delegate = AppDelegate()
app.delegate = delegate
app.setActivationPolicy(.regular)
app.activate(ignoringOtherApps: true)
app.run()
