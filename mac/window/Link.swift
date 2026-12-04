// App Hub's GO TO APP (App Hub Build 10, 2026-12-02): `open livealbum://brain` brings Live Album up with For the
// brain open (`livealbum://settings` opens Settings). Info.plist names the livealbum scheme; the app hands each link
// here, and the page opens the panel the link names (ui/js/app.js, liveAlbumOpenAt). Plain rules, checked by
// mac/checks/WindowCheck.swift.
import Foundation

enum Link {
    static let scheme = "livealbum"
    /// The places a link can open: the page's side panels, by the names it knows them by.
    static let places = ["brain": "brain", "settings/brain": "brain", "settings": "settings", "shows": "shows"]

    /// The panel a livealbum:// link opens, or nil for any other link (which only brings the window up).
    static func place(_ url: URL) -> String? {
        guard url.scheme?.lowercased() == scheme, let host = url.host?.lowercased() else { return nil }
        let path = url.path.lowercased().trimmingCharacters(in: CharacterSet(charactersIn: "/"))
        return places[path.isEmpty ? host : "\(host)/\(path)"]
    }
}
