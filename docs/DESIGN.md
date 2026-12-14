# How Live Album works

## The path a show takes

| Step | Module | What happens |
| --- | --- | --- |
| Pull | `fetch.py` | yt-dlp saves the best audio stream exactly as the site serves it, plus the page's title, date, chapters and description. A file is read where it is. |
| Playlist | `fetch.py`, `jobs.py` | A playlist link is read first (titles only) and waits for his answer: one album from all of it, or one per video, queued. |
| Join | `joins.py` | Several parts become one show at the highest rate and channel count among them, never resampled down. A part that repeats the end of the one before is matched by sound to the exact sample; the earlier part's last 0.1 s (where encoder padding hides) is let go and the next part carries on. Each join is kept, and a song across a join is marked for a listen. |
| Copy | `extract.py` | One working copy of every sample (`master.wav`: 32-bit float for lossy sources, the source's own depth for lossless), and a 16 kHz mono copy for listening. |
| Listen | `listen.py` | YAMNet scores every 0.48 s for music, singing, talking, crowd and silence. `fallback.py` takes over if the model can't load. |
| Songs | `segment.py` | Steady music is a song. A break only splits songs when it is real: long enough and full of crowd, talk or near silence, or a stretch where the music stops dead and the crowd takes over. A quiet bar inside a song never splits it. Talking under a minute stays on the end of the song before; a minute or more becomes a Speech track, and 20 s or more of crowd or silence an Audience or Silence track. |
| Segues | `seams.py` | Inside one long stretch of music, where the key and the instruments both change and stay changed, a new song has likely begun. Always marked for a listen. |
| Cuts | `cutpoint.py` | Each cut goes after the last ringing note and before the next first note, at the quietest 50 ms between, on a zero crossing. |
| Titles | `setlist.py` | Chapters or a timed setlist in the description name the songs. |
| Press | `export.py`, `quality.py` | FLAC, MP3 (VBR) and the original stream, from the same exact sample edges. |
| Tags | `tags.py` | Title, track number, album, artist, album artist, genre, date, comment and cover. |
| Fixes | `edits.py`, `jobs.py` | His fixes on the setlist screen: move, add or remove a cut, join a track onto either neighbour (a song always keeps its name), move or lift out the talk riding on a song (`talk_at` / `talk_until`). Each fix is kept as a step that Undo and Redo walk back and forth. |
| Setlist moves along | `reflow.py` | Keeps the setlist's titles in order on the songs after any fix that changes which tracks are songs (typed titles stay and are taken out of the list); keeps the cuts as first found for Split back and Reset all cuts; points out a "song" that is mostly talking. |
| Check | `verify.py` | FLAC compared sample for sample with the source, MP3 length and bandwidth, original codec, and the FLAC tracks together equal the whole show. |

## Rules that never bend

- A cut never lands inside a song. When the app isn't sure, it says "Hear where … ends and … starts" rather than guess.
- Every sample of the show is in exactly one track: none lost, none doubled.
- No file is ever worse than the source.
- Nothing about a show leaves the computer. The network is used only to pull a link he gave it, to fetch the free
  speech model once, and on Windows to install the free tools and Python parts (winget, pip) and to ask GitHub
  every few hours whether there's a newer Live Album (`engine/livealbum/updates.py`, `windows/start.pyw`).

## The window

**On the Mac.** The Swift shell (`mac/LiveAlbum.swift`) starts the engine, reads its one-time address and shows the screens
in a web view. Every request carries a secret token, and the server only listens on this Mac.

**Its own window (windowed mode, Starky 2026-11-29).** Out of full screen the Mac draws no frame: the window is
frameless and see-through, and a frame page (`ui/frame.*`) behind the app's page draws a 4 px print-green edge and a
28 px green bar: the four ring buttons (close, hide, compact, full screen; hover words), the name on a mango sticker
like the one on a sleeve's shrink wrap, and at the right how the show stands ("7 songs · 3 talks", or what it is
doing). The page inside is untouched. Smaller than 908 by 676 (the page's own smallest with the frame round it,
`mac/window/Rules.swift`) the window is the small form: the worn green sleeve alone, LIVE ALBUM big, the mango record
sliding out of its right side as the work goes, a mango bar that never starts empty and one line of what's left
("Splitting · 2 to go", `ui/frame_words.js`). It takes a dropped show or a pasted link and shows the work; the line
opens the normal window, where titles, tags and the cover are named. The compact button (an arrow dropping into a
small box) jumps there and back, each form keeping its own size and place. Full screen is the Mac's own, with no
frame; the bar waits in the Mac's title bar and comes down with the menu bar. The Window menu has the same three
(Minimise ⌘M, Small Window ⌥⌘S, Full Screen ⌃⌘F). Checks: `tests/test_frame_window.py` (the frame page) and
`scripts/window-check.sh` (the real window on a Mac: nothing under the buttons, shrink and grow, compact there and
back, no frame in full screen).

**On Windows.** `engine/livealbum/winapp.py` opens the same screens in Windows' own web view (pywebview), with
Windows' own title bar, its own Open panels and Explorer drops. `windows/start.pyw` opens it (or brings up the one
already open, with the place a `livealbum://` link names), and keeps the app up to date: a newer version is fetched
into `versions\<id>`, its Python parts installed if they changed, the two newest kept. The open window looks every
few hours and restarts into a new version only when no show is open and nothing is typed on the first screen.
Hands-on checks only a Windows PC can do (GitHub's Windows run covers the install and the screens):
- drop a video from Explorer, and a link from Edge or Chrome's address bar, onto the drop area: both start;
- the pickers (a show, a cover picture, the albums folder) are Windows' own and give back the right files;
- a `livealbum://brain` link opens Live Album with For the brain open, or brings up the open window there;
- after a new version lands, the window restarts into it once nothing is open, and parts typed first are kept.

Screens: drop a show (or its parts), a playlist's one-or-each question, listening, setlist (waveform, cuts, tracks), sleeve (titles, tags, cover, formats),
pressing, pressed (with the quality check), plus Settings and For the brain panels.

## Design

A bootleg live record sleeve. Print green `#13803F` leads (buttons, marks, small text), mango `#FFD100`
supports as a fill only (the record, the pulled-out track), never as text on paper. A deeper mango `#B87A00`
draws banter on the waveform. Ink `#313D45`, paper `#FAFAF7`.
The big green (the sleeve on the first screens, the empty cover) is a worn record sleeve: `ui/wear.svg` draws
grain, faded patches, scuffs, the ring a record rubs through and rubbed edges from noise, in paper and a little ink.
It stays almost flat under the small caps line and the middle, so words keep 4.5:1. Buttons, small marks, the
waveform and photos stay flat.
Big Shoulders Display for titles, Figtree for words, IBM Plex Mono for times. Every button flashes and the
stamp at the top says what happened. Rows of controls keep their places even when a button is hidden.
