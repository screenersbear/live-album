# Live Album

A Mac and Windows app that turns a concert video into an album. Drop in a video file or paste a link, and it:

1. pulls the sound out without converting it,
2. finds every song, and puts talking between songs and long stretches of crowd on their own tracks,
3. places each cut exactly, after a song's last note and before the next one's first, on a zero crossing,
4. lets you fix any cut, title or track type on the setlist screen, with a listen button at every cut,
5. presses FLAC and MP3 (VBR) at the setting best suited to the source, plus the untouched original stream,
6. writes titles, track numbers, album, album artist, artist, genre, date and cover art,
7. checks every file against the source and writes the result to `Quality check.txt` in the album folder.

**A show in parts.** When one concert is spread across a few videos or files, add each as a part (or drop
them together) and they're joined in order into one album. If a part repeats the end of the one before, the
repeat is found by its sound and left out, and a part that's only a repeat is left out whole. The same video
can't be added twice. A song that runs across a join is never cut there; it's marked so
you can listen at the join.

**Import a setlist.** On the setlist screen, where the songs are named, paste the setlist (one song per line, or a
setlist.fm link) and the song titles fill in order, with artist, venue and date from setlist.fm carried to the
sleeve. Parts with no music are skipped: they never get a song's title, and a piece of silence cut off a song
stops counting as a song. Then fix anything by hand. No cut moves.

**Talking between songs.** Talking under a minute stays on the end of the song before, never at the start of the
next one; a minute or more gets its own Speech track (both lengths are in Settings). Tick "Cut out the talking" on
the setlist screen and the talking on the end of each song is lifted out into its own Speech track, and every
Speech track is left off the album, including one made Speech after ticking it (unless you tick its Keep yourself);
each says "Left off: Cut out the talking is ticked". Untick it and everything goes back. Talking over the music itself stays in.

**Listen here** on the strip plays on from the spot until you stop it (the button again, or the space bar), with a
green line running across the strip; zoomed in, the strip moves along with it. Clicking the strip while it plays
carries on from there. Each cut's arrowhead at the top of the strip is a handle: drag it and the cut moves, with
its time shown as you drag (Undo takes it back); click it to hear the cut in the box.

**Hearing a cut.** "Hear where Song 1 ends and Song 2 starts" under each cut opens a box that shows what's playing:
the end of one track running into the start of the next, each named, the cut as an ink line with a mango tag, and a
green line running across as it plays 4 s either side. The 1 s and 0.1 s moves are in the box, so the cut can be
placed while watching and listening; it plays again after each move. Click the shape to play from any spot. Talking
on a song keeps its own row in the list: "Hear the talk", "Move onto" the next song, or "Its own track".

**Before it listens.** Under the link box: how long talking between songs can be before it gets its own Speech
track (60 s unless you change it), and "Cut out the talking", to start the show with every Speech track left off.
Both are kept for next time and are in Settings too; the setlist screen can still change either. First on that
list is the setlist, if you have it (one song per line, or a setlist.fm link): it looks for that many songs, joining
a quiet break inside a song or splitting where the music changes to match, then names them in order. Anything it
joined or split is marked on the setlist screen so you can hear it. The setlist is for that show only.

**Cuts that land.** A cut between two songs goes where the applause falls back to the room, so the last note
rings out in full and the next song doesn't open on stray claps. The sound model hears singing apart from talking,
so a stretch where the singer talks over the band noodling is taken as talk, not a song: under a minute it rides on
the end of the song before, longer it gets its own Speech track.

**It learns from your fixes.** When you keep fixing the same thing (cuts moved the same way, songs joined across
a short break, songs turned into Speech, talk moved onto the next song), new shows start that way, once you've done
it a few times. Settings lists what it learned in plain words, with "Forget what it learned". It's kept on the Mac.
**Listening to the words.** A free speech model (Whisper "base", about 145 MB, fetched once by Setup, then
offline) writes down what's said between songs, on the Mac. "This next one is called…" then starts the song it
brings on, riding on its start where "Cut out the talking" can still lift it off, while a thank-you stays on the
end of the song before. With no setlist, a title said out loud names its song. Both are switches in Settings.

**Joining, and talk that rides on a song.** Every track has buttons for the track before and the track after that
name it; when one of them is a song and the other isn't, the song keeps its name and the speech or applause rides on
it. The buttons name the track they join ("Join onto 4. Night Drive", or "Add 5. Speech 2
to this" on a song), so talk that introduces the next song can go onto that song. A track made by joining has
"Split back into 2" (or 3…) to put back the cuts first found inside it, and "Reset all cuts" beside Undo puts every
cut back as first found, keeping titles you typed and types you chose.

**The setlist moves along.** Once a setlist is in, the songs keep its titles in order whatever you fix: make a
titled track Speech and its title goes to the next song; join two songs and the titles after move up. A title you
typed stays where you put it. A track called a song that is mostly talking (talk over a band tuning or vamping can
sound like music) says "Sounds more like talking", with Listen and Make it Speech. Talk riding on a song shows in mango under a green bracket on the strip, and in
the list ("0:40 of talking on the end, from 4:12") with Listen, Move onto the next track and Its own track.

**Undo.** Every fix on the setlist screen (cuts, joins, types, titles, Keep, the setlist, Cut out the talking) can
be undone and redone: the Undo and Redo buttons, or Command-Z and Shift-Command-Z (in a text box those undo the
typing). The note beside the buttons says what was undone.

**Names for parts with no music.** Talking is "Speech 1, Speech 2…", applause and crowd noise "Audience 1…", and
dead air "Silence 1…". Each can be renamed like any title, and a typed name is never changed.

**Fades.** On a show with more than one song, the first track fades in over 2 seconds and the last fades out over
5, so the album starts and ends cleanly; a single song gets none. Under "Cut out the talking", the Fades picks
change either one or switch it off, and "Every track" fades every track in and out (off at first, so the run
between songs stays seamless). Each track has its own Fade in and Fade out on its row. The fades show on the
strip as a ramp, play as they'll sound, are pressed into the MP3 and FLAC, and Undo covers them. Settings sets
the album's lengths for new shows. The Original files are copied untouched, so they never fade.

**Zoom in on the strip.** Zoom in, Zoom out and Whole show sit under the strip, or pinch (Ctrl+scroll) on it.
Zoomed in, drag the strip or swipe sideways to move along, and every cut row has "See in timeline" for 4 seconds
either side of that cut. Every track has "See in timeline" under its title, and talking on a song has one
beside it: the page scrolls up to the strip, zoomed in on it, with that stretch shaded mango until the strip is
clicked. Every play button on the list plays the whole track (or the whole bit of talking) start to end, with
the line running across the strip; press it again, or the space bar, to stop. The close-up is drawn from the sound itself, down to 2 seconds across, so a click
places the spot to the hundredth of a second.

**Frame the cover.** On the sleeve, "Crop and zoom" opens the chosen cover over the whole uncropped picture.
Drag to move it, zoom with the slider, the buttons or a pinch, and zoom out past the picture for white around
it ("Whole picture" fits it all). "Use this crop" adds it as a new cover, "Your crop", and picks it. The fields
run Album, Album artist, Artist, Date, Genre, Venue; Album artist stays empty unless it differs from the artist.

**Level, if you want it louder.** Off by default: the album sounds exactly like the source. On the sleeve,
"Raise the level" makes one volume change for the whole album toward -14 LUFS (streaming level), stopping before
any peak passes -1 dBTP, and changes nothing else. "Louder, gentle limiter" goes up to 3 dB further, with a
limiter holding only the loudest peaks under -1 dBTP. Every track gets the same change, the Original files are
never touched, and the quality check says exactly what was done. No EQ, compression or noise removal.
You can pick the level before it listens too, beside the talk choices. On the sleeve, each way up says whether it's
advised for this show, measured from its sound: not when the show is already near streaming level, when its
loudest moments already reach the top so it could hardly rise, or when the limiter would flatten too much.

**Your shows.** Every show is kept as you work: the link or file, the cuts, titles, setlist, covers, fades and
choices, saved after each change. "Your shows" at the top (or "Open a show from before" on the first screen)
lists them; open one to carry on, recut or press it again. Each keeps a full-quality copy of its sound so it opens
straight away; Remove frees that space and leaves the album alone. If the sound copy is gone, opening the show
pulls it again and puts your cuts back when it's the same length.

**Fix something after pressing.** On the finished album, "Fix something" takes you back to the setlist with
everything as you left it. Rename or recut, then press again: by default it replaces the album it made before
(the tick on the sleeve), so you don't end up with two copies.

**Tags that travel.** Titles, album, album artist, artist, date, genre, track numbers and the cover live inside
each file, nowhere else: ID3v2.3 for MP3 (the form Apple Music and Windows read best), Vorbis comments and a
picture block for FLAC. The art inside is a plain 1600 px JPEG; the full-size picture sits beside the songs as
`cover.jpg`. Every file's tags are read back after pressing.

**The first time it opens** it shows how it works in five steps and asks where pressed albums should go.

**A playlist.** Paste a YouTube playlist link and it asks once: one album from the whole playlist (suggested),
or one album per video, one after another. You can untick videos you don't want. Private and deleted videos
are counted and left out. A YouTube Mix (an endless radio, `list=RD...`) isn't a playlist: only its video is pulled.

Everything runs on this computer with free tools: ffmpeg, yt-dlp, LAME, FLAC, mutagen and Google's free YAMNet
sound model. No Apple Music, no accounts, nothing uploaded.

## Install

Double-click `Setup.command`. It installs the free tools (with Homebrew, asking first if Homebrew is missing),
builds the app into `~/Applications/Live Album.app` and opens it. Run it again any time to update.

### On Windows

Paste this line into PowerShell once and press Enter:

```
irm https://raw.githubusercontent.com/screenersbear/live-album/main/windows/install.ps1 | iex
```

It installs the free tools (Python, ffmpeg, deno) with winget if they aren't there, puts the app in
`Developer\live-album` in your home folder, adds Live Album to the Start menu and the desktop, and opens it. Nothing
to run again after that: each time Live Album opens it fetches the newest version first, and an open window looks
every few hours and restarts into a new version once no show is open. The app's settings, saved shows and speech
model live in `%LOCALAPPDATA%\Live Album`.

Windows has everything the Mac app has. Two differences: the window keeps Windows' own title bar (green on
Windows 11) instead of the sleeve frame and its small form, and the keys are Ctrl-Z and Ctrl-Y (or Ctrl-Shift-Z).

## Quality, in short

- **FLAC:** the source's own sample rate. 24-bit for a lossy source (its decoded sound holds more than 16 bits),
  the source's own depth for a lossless one. Checked sample for sample against the source.
- **MP3:** LAME VBR V0 by default (about 245 kb/s), with V1, V2, CBR 320, CBR 256 or your own (V0 to V9 or a
  bitrate). Checked for length and bandwidth.
- **Original:** for a lossy source, the exact stream it came in, cut without re-encoding.
- If a lossy source's sound goes over full scale, the whole album is lowered by the smallest step that keeps
  every peak, the same for every track, so nothing clips.

## For the brain

The link `livealbum://brain` opens Live Album with **For the brain** open (App Hub's GO TO APP uses it).

When shakusky's brain is installed on this computer, Live Album writes short notes about the fixes you make (cuts
you move, tracks you retype, titles, quality settings, covers) to the brain's connected folder, in its
lesson format. Each kind has its own switch under **For the brain**, all on to start. No brain, no notes,
and the app works the same.

## For developers

- `engine/` Python engine. `python3 -m livealbum serve` starts the local server the window shows.
  `python3 -m livealbum run <file or link>` makes an album with the suggested settings, no window.
- `ui/` the screens (HTML, CSS, JavaScript), shown in the Mac window.
- `mac/` the Swift window, menu and drag and drop.
- `windows/` the Windows install line (`install.ps1`), `start.pyw` (keeps the app up to date, then opens it) and
  `check.py`. The Windows window itself is `engine/livealbum/winapp.py` (pywebview, Windows' own web view).
  GitHub checks every change on Windows too: the tests, a real install, and the app opened and walked with a test
  show (`tests/tools/screens_windows.py`), with pictures of each screen.
- `mac/window/` the window's own frame and small form (docs/DESIGN.md, "The window"); `scripts/window-check.sh`
  checks the real window on a Mac.
- `tests/` the three checks: cuts, quality, full run, plus the brain notes. `python3 -m pytest tests/`.
  Test shows are built from free recordings downloaded on first run. Tests pause while the Mac runs hot.
- `docs/DESIGN.md` how it works. `docs/mac-next.md` what only a Mac can check.
- `secondlook.json` Second Look's check set: every build is checked against it before it merges (docs/mac-next.md, item 44).
