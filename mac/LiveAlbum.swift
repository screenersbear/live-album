// Live Album's Mac window. It starts the engine (Python, on this Mac only), shows its page in the record-sleeve
// window (mac/window/), and passes files or links dropped on the window to that page.
// Built by Setup.command with: swiftc -parse-as-library LiveAlbum.swift window/*.swift -framework AppKit -framework WebKit
import AppKit
import WebKit

let support = FileManager.default.homeDirectoryForCurrentUser
    .appendingPathComponent("Library/Application Support/Live Album")
let python = support.appendingPathComponent("venv/bin/python3")
let resources = Bundle.main.resourceURL!

final class AppDelegate: NSObject, NSApplicationDelegate {
    var wrap: WrapController!
    var web: DropWebView { wrap.page }
    var engine: Process?

    func applicationDidFinishLaunching(_ note: Notification) {
        wrap = WrapController()
        wrap.show()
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
            DispatchQueue.main.async { self?.wrap.load(url) }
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

    // The window has no buttons of the Mac's own, so its own four are in the Window menu too, with their keys:
    // in full screen, where the frame is gone, the menu is the way out.
    @objc func hideWindow(_ sender: Any?) { wrap.hide() }
    @objc func smallWindow(_ sender: Any?) { wrap.compact() }
    @objc func fullScreen(_ sender: Any?) { wrap.fullScreen() }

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
        let windowItem = NSMenuItem()
        main.addItem(windowItem)
        let windowMenu = NSMenu(title: "Window")
        windowMenu.addItem(withTitle: "Minimise", action: #selector(hideWindow(_:)), keyEquivalent: "m").target = self
        let small = windowMenu.addItem(withTitle: "Small Window", action: #selector(smallWindow(_:)), keyEquivalent: "s")
        small.keyEquivalentModifierMask = [.command, .option]
        small.target = self
        let full = windowMenu.addItem(withTitle: "Full Screen", action: #selector(fullScreen(_:)), keyEquivalent: "f")
        full.keyEquivalentModifierMask = [.command, .control]
        full.target = self
        windowItem.submenu = windowMenu
        NSApp.mainMenu = main
    }

    /// A livealbum:// link (App Hub's GO TO APP): the window comes up, with the panel the link names.
    func application(_ application: NSApplication, open urls: [URL]) {
        wrap.show()
        NSApp.activate(ignoringOtherApps: true)
        if let place = urls.compactMap(Link.place).first { wrap.goTo(place) }
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ app: NSApplication) -> Bool { true }

    func applicationWillTerminate(_ note: Notification) { engine?.terminate() }
}

@main
enum LiveAlbumApp {
    static func main() {
        let app = NSApplication.shared
        let delegate = AppDelegate()
        app.delegate = delegate
        app.setActivationPolicy(.regular)
        app.activate(ignoringOtherApps: true)
        app.run()
    }
}
