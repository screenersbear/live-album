// The window's checks (windowed mode, Starky 2026-11-29), run on a Mac by scripts/window-check.sh: its rules
// (mac/window/Rules.swift) and the real window (mac/window/Wrap.swift), made but never shown. (a) no part of the
// app's page sits under the four buttons, at the smallest and the usual size; (b) shrinking past the set size and
// growing back switches both ways and keeps the page as it was; (c) the compact button goes there and back to the
// same size and place; (d) full screen shows no frame: the bar comes down only with the menu bar. Prints one line,
// and exits 1 when anything is wrong.
import AppKit

var failures: [String] = []
var count = 0
func check(_ ok: Bool, _ what: String) {
    count += 1
    if !ok { failures.append(what) }
}

func rules() {
    let s = Wrap.smallest
    check(s == CGSize(width: 908, height: 676), "the set size is the page's smallest with the frame round it")
    check(Wrap.form(s, full: false) == .normal, "at the set size it is the normal window")
    check(Wrap.form(CGSize(width: s.width - 1, height: s.height), full: false) == .small, "a point narrower is small")
    check(Wrap.form(CGSize(width: 2000, height: s.height - 1), full: false) == .small, "a point lower is small")
    check(Wrap.form(Wrap.smallSize, full: true) == .full, "full screen is full at any size")
    for size in [s, Wrap.normalSize] {                                       // (a)
        let page = Wrap.pageRect(.normal, in: size)!
        check(page.maxY <= size.height - Wrap.edge - Wrap.bar, "nothing of the page under the bar at \(size)")
        check(page.minX == Wrap.edge && page.minY == Wrap.edge && page.maxX == size.width - Wrap.edge,
              "the page sits inside the edge at \(size)")
    }
    check(Wrap.pageRect(.normal, in: s)!.size == Wrap.page, "at the set size the page has its smallest size")
    check(Wrap.pageRect(.normal, in: Wrap.normalSize)!.size == CGSize(width: 1280, height: 860), "usual page size")
    check(Wrap.pageRect(.small, in: Wrap.smallSize) == nil, "the small form hides the page")
    check(Wrap.pageRect(.full, in: s) == CGRect(origin: .zero, size: s), "full screen: the page is the window")

    let screen = CGRect(x: 0, y: 0, width: 1440, height: 875)
    let normal = CGRect(x: 100, y: 0, width: 1288, height: 875)
    let first = Wrap.toward(.small, from: normal, kept: nil, screen: screen)
    check(first.size == Wrap.smallSize && first.minX == normal.minX && first.maxY == normal.maxY,
          "the first small form keeps the top left corner")
    let place = CGRect(x: 900, y: 300, width: 320, height: 260)
    check(Wrap.toward(.small, from: normal, kept: place, screen: screen) == place, "a kept small place is used")
    check(Wrap.toward(.small, from: normal, kept: normal, screen: screen).size == Wrap.smallSize,
          "a kept frame of the other form is not used")
    let off = Wrap.toward(.normal, from: CGRect(x: 1400, y: 10, width: 300, height: 250), kept: nil, screen: screen)
    check(screen.contains(off) && off.size == CGSize(width: 1288, height: 875), "a jump stays on the screen")

    check(Wrap.doubleClick("Minimize", minimiseOld: false) == .minimize, "double-click set to minimise")
    check(Wrap.doubleClick("None", minimiseOld: true) == .nothing, "double-click set to nothing")
    check(Wrap.doubleClick("Maximize", minimiseOld: false) == .fill, "double-click set to zoom")
    check(Wrap.doubleClick("Fill", minimiseOld: false) == .fill, "double-click set to fill")
    check(Wrap.doubleClick(nil, minimiseOld: true) == .minimize, "the old minimise setting")
    check(Wrap.doubleClick(nil, minimiseOld: false) == .fill, "nothing set: zoom, the Mac's own default")

    let bar = [CGRect(x: 0, y: 0, width: 1288, height: 32)], buttons = [CGRect(x: 8, y: 6, width: 90, height: 22)]
    check(Wrap.drags(CGPoint(x: 300, y: 12), drag: bar, keep: buttons), "a press on the bar moves the window")
    check(!Wrap.drags(CGPoint(x: 20, y: 12), drag: bar, keep: buttons), "a press on a button does not")
    check(!Wrap.drags(CGPoint(x: 300, y: 200), drag: bar, keep: buttons), "a press below the bar does not")

}

func window() {
    let suite = "com.starky.livealbum.windowcheck"
    let kept = UserDefaults(suiteName: suite)!
    kept.removePersistentDomain(forName: suite)
    defer { kept.removePersistentDomain(forName: suite) }
    let wrap = WrapController(kept: kept)
    wrap.animate = false
    let w = wrap.window
    let visible = NSScreen.main?.visibleFrame ?? CGRect(x: 0, y: 0, width: 1440, height: 875)
    let size = CGSize(width: min(Wrap.normalSize.width, visible.width - 40),
                      height: min(Wrap.normalSize.height, visible.height - 40))
    guard Wrap.form(size, full: false) == .normal else { return print("The screen is too small for the window checks.") }
    let normal = CGRect(origin: CGPoint(x: visible.minX + 20, y: visible.minY + 20), size: size)
    let page = wrap.page

    w.setFrame(normal, display: false)
    check(wrap.form == .normal && !page.isHidden, "the usual size is the normal window")
    check(page.frame == Wrap.pageRect(.normal, in: size), "the page sits inside the bar and edge")
    w.setFrame(CGRect(origin: normal.origin, size: CGSize(width: Wrap.smallest.width - 1, height: size.height)), display: false)
    check(wrap.form == .small && page.isHidden && wrap.page === page, "(b) shrinking past the set size: small")
    w.setFrame(normal, display: false)
    check(wrap.form == .normal && !page.isHidden && wrap.page === page, "(b) growing back: the same page")
    check(page.frame == Wrap.pageRect(.normal, in: size), "(b) the page back in its place")

    wrap.compact()
    check(wrap.form == .small && w.frame.size == Wrap.smallSize, "(c) compact: the small form")
    check(w.frame.minX == normal.minX && w.frame.maxY == normal.maxY, "(c) the small form keeps the top left corner")
    wrap.compact()
    check(wrap.form == .normal && w.frame == normal, "(c) and back to the same size and place")
    wrap.compact()
    let moved = CGRect(x: w.frame.minX + 60, y: w.frame.minY - 40, width: 320, height: 260)
    w.setFrame(moved, display: false)
    wrap.keep()
    wrap.compact()
    check(w.frame == normal, "(c) the normal window keeps its place while the small one moves")
    wrap.compact()
    check(w.frame == moved, "(c) the small form keeps its own size and place")

    w.styleMask = WrapController.titled                     // as fullScreen() makes it, for the Mac's full screen
    wrap.apply(.full)
    let titlebar = w.standardWindowButton(.closeButton)?.superview
    check(page.frame == CGRect(origin: .zero, size: w.contentView!.bounds.size) && !page.isHidden,
          "(d) full screen: the page is the whole screen")
    check(titlebar != nil && wrap.frame.superview === titlebar && !wrap.frame.isHidden,
          "(d) no frame on it: the bar waits in the Mac's own title bar, to come down with the menu bar")
    w.styleMask = WrapController.plain
    wrap.apply(Wrap.form(w.frame.size, full: false))
    check(!wrap.frame.isHidden && wrap.form == .small, "out of full screen the frame is back")
    check(w.contentView!.subviews.first === wrap.frame && wrap.frame.frame == w.contentView!.bounds,
          "behind the page again, the whole size of the window")
}

// App Hub's GO TO APP: which livealbum:// links open which panel, and that any other link opens none.
func links() {
    let place = { (text: String) in Link.place(URL(string: text)!) }
    check(place("livealbum://brain") == "brain", "livealbum://brain opens For the brain")
    check(place("LIVEALBUM://Settings/Brain/") == "brain", "so does livealbum://settings/brain, whatever its case")
    check(place("livealbum://settings") == "settings", "livealbum://settings opens Settings")
    check(place("livealbum://shows") == "shows", "livealbum://shows opens Your shows")
    check(place("livealbum://nowhere") == nil, "a place it doesn't know opens none")
    check(place("https://brain") == nil, "another scheme opens none")
    check(place("livealbum:brain") == nil, "a link with no place opens none")
}

@main
enum WindowCheck {
    static func main() {
        _ = NSApplication.shared
        NSApp.setActivationPolicy(.prohibited)
        rules()
        links()
        window()
        if failures.isEmpty { return print("The window checks pass: \(count) checks.") }
        print("The window checks fail (\(failures.count) of \(count)):\n  " + failures.joined(separator: "\n  "))
        exit(1)
    }
}
