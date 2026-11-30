// The window's rules (windowed mode, Starky 2026-11-29; docs/DESIGN.md, "The window"): which form the window is in
// at a size, where the app's page sits in it, where the compact button takes it, and what a double-click on the bar
// does. Plain geometry, so mac/checks/WindowCheck.swift can test it. Sizes are in points; rectangles have their
// origin at the bottom left, as AppKit's do.
import CoreGraphics

enum Form: String { case normal, small, full }

enum DoubleClick { case fill, minimize, nothing }

enum Wrap {
    static let edge: CGFloat = 4                    // the print-green edge all the way round
    static let bar: CGFloat = 28                    // the green bar on top, inside the edge
    /// The page's smallest size, as the window always had it (900 by 640): every screen fits it.
    static let page = CGSize(width: 900, height: 640)
    /// The one number: any smaller than this, and the window is the small form. It is the page's smallest with
    /// the frame round it, so the page never has to squeeze.
    static let smallest = CGSize(width: page.width + 2 * edge, height: page.height + 2 * edge + bar)
    static let normalSize = CGSize(width: 1280 + 2 * edge, height: 860 + 2 * edge + bar)   // the page at 1280 by 860
    /// The small form: the sleeve (a square as tall as the window) with the record peeking out of its right side.
    static let smallSize = CGSize(width: 300, height: 250)
    static let smallMin = CGSize(width: 230, height: 190)

    static func form(_ size: CGSize, full: Bool) -> Form {
        if full { return .full }
        return size.width < smallest.width || size.height < smallest.height ? .small : .normal
    }

    /// Where the page sits in a window of this size, or nil when the small form hides it.
    static func pageRect(_ form: Form, in size: CGSize) -> CGRect? {
        switch form {
        case .full: return CGRect(origin: .zero, size: size)
        case .small: return nil
        case .normal: return CGRect(x: edge, y: edge, width: size.width - 2 * edge, height: size.height - 2 * edge - bar)
        }
    }

    /// Where the compact button takes the window: the other form's own size and place if it has kept one, or its
    /// usual size with the top left corner where it is now (it never jumps), kept on the screen.
    static func toward(_ want: Form, from frame: CGRect, kept: CGRect?, screen: CGRect) -> CGRect {
        let usual = want == .small ? smallSize : normalSize
        let mine = kept.flatMap { form($0.size, full: false) == want ? $0 : nil }
        var to = mine ?? CGRect(x: frame.minX, y: frame.maxY - usual.height, width: usual.width, height: usual.height)
        to.size.width = min(to.width, screen.width)
        to.size.height = min(to.height, screen.height)
        to.origin.x = min(max(to.minX, screen.minX), screen.maxX - to.width)
        to.origin.y = min(max(to.minY, screen.minY), screen.maxY - to.height)
        return to
    }

    /// A double-click on the bar does what his Mac is set to (Desktop & Dock: "Double-click a window's title bar
    /// to"): fill the screen (Zoom and Fill), minimise, or nothing.
    static func doubleClick(_ action: String?, minimiseOld: Bool) -> DoubleClick {
        switch action {
        case "Minimize": return .minimize
        case "None": return .nothing
        case nil: return minimiseOld ? .minimize : .fill
        default: return .fill
        }
    }

    /// A press on the frame moves the window when it lands on the bar (or the small form's sleeve) and not on
    /// one of its buttons. The frame page says where they are, from the top left of the window.
    static func drags(_ point: CGPoint, drag: [CGRect], keep: [CGRect]) -> Bool {
        drag.contains { $0.contains(point) } && !keep.contains { $0.contains(point) }
    }
}
