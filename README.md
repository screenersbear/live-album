# Live Album

A Mac app that turns a concert video into an album. Drop in a video file or paste a link, and it:

1. pulls the sound out without converting it,
2. finds every song, and puts talking between songs and long stretches of crowd on their own tracks,
3. places each cut exactly, after a song's last note and before the next one's first, on a zero crossing,
4. lets you fix any cut, title or track type on the setlist screen, with a listen button at every cut,
5. presses FLAC and MP3 (VBR) at the setting best suited to the source, plus the untouched original stream,
6. writes titles, track numbers, album, artist, genre, date and cover art,
7. checks every file against the source and writes the result to `Quality check.txt` in the album folder.

**A show in parts.** When one concert is spread across a few videos or files, add each as a part (or drop
them together) and they're joined in order into one album. If a part repeats the end of the one before, the
repeat is found by its sound and left out, and a part that's only a repeat is left out whole. The same video
can't be added twice. A song that runs across a join is never cut there; it's marked so
you can listen at the join.

**Import a setlist.** On the sleeve, paste the setlist (one song per line, or a setlist.fm link) and the
song titles fill in order, with artist, venue and date from setlist.fm. Then fix anything by hand. No cut moves.

**A playlist.** Paste a YouTube playlist link and it asks once: one album from the whole playlist (suggested),
or one album per video, one after another. You can untick videos you don't want. Private and deleted videos
are counted and left out. A YouTube Mix (an endless radio, `list=RD...`) isn't a playlist: only its video is pulled.

Everything runs on this Mac with free tools: ffmpeg, yt-dlp, LAME, FLAC, mutagen and Google's free YAMNet
sound model. No Apple Music, no accounts, nothing uploaded.

## Install

Double-click `Setup.command`. It installs the free tools (with Homebrew, asking first if Homebrew is missing),
builds the app into `~/Applications/Live Album.app` and opens it. Run it again any time to update.

## Quality, in short

- **FLAC:** the source's own sample rate. 24-bit for a lossy source (its decoded sound holds more than 16 bits),
  the source's own depth for a lossless one. Checked sample for sample against the source.
- **MP3:** LAME VBR V0 by default (about 245 kb/s), with V1, V2, CBR 320, CBR 256 or your own (V0 to V9 or a
  bitrate). Checked for length and bandwidth.
- **Original:** for a lossy source, the exact stream it came in, cut without re-encoding.
- If a lossy source's sound goes over full scale, the whole album is lowered by the smallest step that keeps
  every peak, the same for every track, so nothing clips.

## For the brain

When shakusky's brain is installed on this Mac, Live Album writes short notes about the fixes you make (cuts
you move, tracks you retype, titles, quality settings, covers) to the brain's connected folder, in its
lesson format. Each kind has its own switch under **For the brain**, all on to start. No brain, no notes,
and the app works the same.

## For developers

- `engine/` Python engine. `python3 -m livealbum serve` starts the local server the window shows.
  `python3 -m livealbum run <file or link>` makes an album with the suggested settings, no window.
- `ui/` the screens (HTML, CSS, JavaScript), shown in the Mac window.
- `mac/` the Swift window, menu and drag and drop.
- `tests/` the three checks: cuts, quality, full run, plus the brain notes. `python3 -m pytest tests/`.
  Test shows are built from free recordings downloaded on first run. Tests pause while the Mac runs hot.
- `docs/DESIGN.md` how it works. `docs/mac-next.md` what only a Mac can check.
