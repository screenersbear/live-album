# Checks only your Mac can do

The cloud tests cover the engine end to end on test shows built from real recordings (songs, talking,
clapping, a room murmur), as Opus, AAC and lossless sources. These need your Mac, your ears or the open web.

1. **Setup.** Double-click `Setup.command`. It should finish with "Done. Live Album is in your Applications folder" and open the app
   with the green record icon in the Dock.
2. **A real show from a file.** Drop one of your concert videos on the window. On the setlist screen, play
   every cut with "Hear where … ends and … starts". Note any that clip a note or let two songs touch.
3. **A real show from a link.** Paste a full-concert link from a video site. It should pull the sound, read
   the title into artist and album, and use the description's setlist for titles where there is one.
   (Video sites block the cloud, so this has never run from a link.)
4. **Drag and drop.** Drag a video from Finder, and a link from Safari or Chrome's address bar, onto the
   drop area. Both should start.
5. **Pickers.** "Pick a file", "Use your own picture" and Settings > Change should each open the Mac's
   own Open panel.
6. **Listening.** Play buttons on the setlist screen should sound right away, and stop cleanly.
7. **Show in Finder** on the last screen opens the new album folder.
8. **In other apps.** Open the album in Music, VLC or Doppler: titles, numbers, cover, gapless playback.
9. **Heat.** During a long show, if the Mac gets hot the working screen should say "Paused while the Mac
   cools down" and carry on afterwards.
10. **For the brain.** With shakusky's brain installed, the For the brain panel should list five switches,
    all on. Move a cut, then look in `~/Library/Application Support/shakusky-brain/connected/live-album/`
    for `actions.jsonl`. Switch a kind off and check nothing new of that kind is written.
11. **A show in parts.** Drop two or three videos of one concert on the window together (or use "Pick files"
    and pick several). They should list in name order as parts, with Up and Remove. "Pull 3 parts" should make
    one setlist, with "Part 2" lines on the strip and a note on any song that runs across a join.
12. **Links as parts.** Paste a link, press "Another part" (just left of "Pull it"), paste the next one, then
    "Pull 2 parts". Pasting the same video again should say "That's already part 1." and not add it.
13. **A real YouTube playlist.** Paste a playlist link. It should ask "One album from the whole playlist" or
    "One album per video" and list the videos. Try one of each: one album, then one per video with
    "Next video" on the last screen.
14. **A Mix link.** Paste a link with `&list=RD` in it (a YouTube Mix). It should pull only that video and
    say so in one line under the steps, with no playlist question.
15. **The first run.** Paste a plain YouTube link, then drop a video from the Mac. Both should get past
    "Copy every sample" and "Listen for songs" to the setlist. (Every run stopped there before: this Mac's
    ffmpeg has no soxr resampler.) Setup's last lines should say which resampler is used.
16. **Stop.** Press Stop while it listens: a note says "Stopped. Nothing was kept." and OK goes back to the start.
17. **Import a setlist.** On the sleeve, press "Import a setlist", paste a setlist.fm link for the show (or the
    songs as text), press Apply. Song titles fill in order, talk and crowd keep their names, and artist,
    venue and date fill from setlist.fm. A different count is said plainly. (setlist.fm couldn't be reached
    from where this was built, so a real page is checked here first.)
18. **Details.** If anything fails, the message is one plain sentence; "Details" shows the full log to copy.
19. **Zoom the strip.** On the setlist, press Zoom in a few times, pinch on the trackpad, swipe sideways, and
    drag the strip: it should follow smoothly and the "Showing" line should say what's on screen. "See in timeline" on
    a cut should show 4 s either side. Click a spot, Add a cut here, then Hear where … ends.
20. **Frame the cover.** On the sleeve, press "Crop and zoom", drag the picture, pinch to zoom, press
    "Whole picture" then zoom out once more: white shows around it. "Use this crop", press it, and check the
    album's `cover.jpg` and the art in Music match the square you framed.
21. **Cover in Apple Music.** Press any show with a cover, add an MP3 to Music (or play it there): the art
    should show. Copy one MP3 and one FLAC to the Windows PC: Explorer's Details and Media Player should show
    the title, album, album artist and cover.
22. **First run.** On the next launch, the "How Live Album works" page should show once. "Choose a folder"
    opens the Mac's folder picker; Start saves it, and the page doesn't show again.
23. **Level.** Press a quiet phone recording with "Louder, gentle limiter". The last screen and
    `Quality check.txt` should say how much it was raised and that the loudest peak is at or under -1.0 dBTP.
24. **Setlist while naming.** On the setlist screen (before the sleeve), press "Import a setlist", paste the
    songs and Apply. Only songs take titles; talking shows as Speech 1, applause as Audience 1, dead air as
    Silence 1. Rename one of them, apply the setlist again: your name stays. On the sleeve, artist, venue and
    date from a setlist.fm link should be filled in.
25. **Talking.** Pull a show where the singer talks for under a minute between songs: the talk should play at
    the end of the song before, and the next song should start on its first note. Tick "Cut out the talking":
    each bit of talk becomes a Speech track, unticked "Keep". Press it and check no talking is in the files.
    Untick it and the tracks go back as they were.
26. **Undo in the app.** On the setlist screen, join two tracks, then press Command-Z: the join comes back
    apart and the note says "Undid joining…". Shift-Command-Z puts it back. Click into a title, type, press
    Command-Z: only the typing is undone, not the last fix. Edit > Undo and Edit > Redo in the menu bar do the same.
27. **Talk on a song.** Find a song whose list row says "of talking on the end". Press "Hear the talk", then press "Move
    onto" the next song: the talk should now play at the start of that song, shaded on the strip under its green
    bracket. "Its own track" lifts it out as a Speech track.
28. **Setlist moves along.** Import a setlist, then make a titled track Speech (its type menu, or "Make it Speech"
    where it says "Sounds more like talking"): its title should go to the next song and every title after move down.
    Command-Z puts it back. Join two titled songs: the titles after move up.
29. **Split back and reset.** Join two songs, then press "Split back into 2" on the joined track: the first cut
    comes back. Join a few, press "Reset all cuts": every cut is back as first found; Command-Z undoes the reset.
30. **The listening box.** Press "Hear where … ends and … starts" under a cut: a box opens showing that stretch, the
    cut as an ink line with a mango tag, and a green line running across as it plays. Press "1s ▶" in the box: the
    cut moves, the box redraws and plays again, and the list behind shows the new time. Press Escape or Close: the
    sound stops. "Hear the talk" plays in the list, beside Move onto and Its own track.
31. **Talk choices before it listens.** On the drop screen, set "Talking shorter than" to 90 and tick "Cut out the
    talking", then pull a show: the setlist opens with the box ticked and talk under 90 s riding on songs before
    it was lifted. Make a song Speech: it is unticked and says "Left off: Cut out the talking is ticked". Settings
    shows the same two choices.
32. **Listen here plays on.** Click the strip near the start of a song and press Listen here: it should play on past
    30 s and across songs with no gap or click every 20 s, a green line running across. Press Space: it stops and
    the spot is where it stopped; Space again carries on. Zoom in while it plays: the strip moves along with it.
33. **Drag a cut.** Hover a cut's arrowhead at the top of the strip: the pointer becomes a sideways arrow. Drag it a
    little: the cut follows with a mango tag showing its time, and on letting go the list below shows the new time.
    Command-Z puts it back. A plain click on the arrowhead opens the box for that cut.
34. **Whole tracks play.** Press a track's play button: it should play the whole track to its end, with the line
    running across the strip and the button saying Stop. Press it again, or the space bar, to stop. "Hear it"
    and "Hear the talk" do the same for their stretch.
35. **See in timeline.** Under a track's title, press "See in timeline": the page scrolls up to the strip, zoomed
    in on that track, shaded mango. Do the same beside some talking on a song. Click the strip and the shade goes.
36. **Fades.** On a show of several songs, the Fades line says the album fades in 2 s and out 5 s, and the strip
    shows a ramp at the very start and end. Press Listen here at the start: it should rise from silence. Set a
    track's Fade out to 3 s, play its end, then press Next and make the album: in Music the first track fades in,
    that track and the last one fade out. The quality check should say "outside its fade" for those files.
37. **Level advice.** On the first screen, set Level to "Raise the level", then start a show: the sleeve has it
    picked. Under each way up there's a line saying whether it's advised for this show; on a loud show both
    should say "Not advised" with the reason.
38. **Fix something.** Make an album, play a track in Music, then press "Fix something". Rename a song, press it
    again with "Replace the album made before" ticked: Finder should show one album, with the new name, and
    Music should show it once after you add it again.
39. **Your shows.** Quit the app, open it again and press "Your shows": the show is listed. Open it: the cuts and
    titles are as you left them. Remove an old show: its album stays in your Music folder.
40. **Setlist first.** Paste a setlist into "Setlist (if you have it)" on the first screen, then start the show.
    The setlist screen should have that many songs, named in order, with a line saying anything it joined or
    split to match. A setlist.fm link that can't be read says so and the show goes on without it.
41. **Talk over the band.** On a show where the singer chats over the band between songs, that stretch should be
    talk (on the end of the song before, or its own Speech track), not a song.
42. **Learning.** On one show, move three cuts between songs about half a second later. Settings should list
    "Cuts between songs go 0.5 s later…". The next show's setlist screen says "As you usually fix it: …".
    "Forget what it learned" empties the list.
43. **Words.** Run the update line: Setup should show "Fetching the free speech model" with a progress bar the
    first time, and "Speech model already here" after. On a show where the singer says "this next one is…",
    that line should start the next song (the row says "of talking at the start"). Turn off Wi-Fi and run a show:
    it should still listen to the words.
44. **Second Look on every build (13 Dec 2026).** His words: "send it to all my current projects including mother
    and have it apply it to the last build it had or whatever it's currently working on". Second Look now checks
    each Live Album build against `secondlook.json`: the tests, the Swift window, `scripts/window-check.sh`, a
    secret check, no call to a model company, no skipped tests, then a fresh look at the change against the rules
    here (cuts never inside a song, every sample once, nothing worse than the source, nothing new leaves the
    computer, the sleeve colours). Install it into the app's own Python once:
    `"$HOME/Library/Application Support/Live Album/venv/bin/python" -m pip install pytest "git+https://github.com/screenersbear/second-look@32d59a6d4af2944e2aeaedb0fadb5f0294b47b87"`.
    Then, in the repo, check the last build with
    `echo '{}' | PATH="$HOME/Library/Application Support/Live Album/venv/bin:$PATH" python -m secondlook run secondlook.json --card .second-look/report-card.html`
    (or `{"branch": "...", "base": "main"}` for a branch). The Mac runs everything: the tests, the Swift check and
    the window check the cloud can't. On the Windows PC (PowerShell, in the repo) the tests run the same way:
    `& "$env:LOCALAPPDATA\Live Album\venv\Scripts\python.exe" -m pip install pytest "git+https://github.com/screenersbear/second-look@32d59a6d4af2944e2aeaedb0fadb5f0294b47b87"`
    once, then `$env:PATH = "$env:LOCALAPPDATA\Live Album\venv\Scripts;$env:PATH"; '{}' | python -m secondlook run secondlook.json`;
    there the Mac's two checks stay unchecked, so a build is shipped from the Mac. In the cloud, every test passed on
    build #10 except `test_words_real`, which needs the speech model the cloud can't download: check it passes here.
    A fresh look at build #10 (the Windows app) found these, to fix in a build of their own once he says yes:
    - `docs/DESIGN.md` line 27 still says nothing leaves the Mac; it should name the Windows update check (GitHub)
      and the Python packages it installs. "The window" describes only the Mac, and there is no list of
      hands-on Windows checks (dropping from Explorer, the pickers, `livealbum://` links, restarting into an update).
    - `windows/install.ps1` line 30: `py -3.12 ... 2>$null` under `$ErrorActionPreference = "Stop"` can end the
      script on Windows PowerShell 5.1 when 3.12 isn't there. Lines 47 and 62 never check winget's result, and
      line 121 ignores check.py's, so it can say "installed" when check.py says "Not ready".
    - `engine/livealbum/winapp.py` line 120 reads the running show without its lock, so an update restart can
      stop a show that just started, and drops parts typed on the first screen.
    - `windows/start.pyw` line 233 can hold the window up to 15 s when the network hangs, and the splash isn't
      refreshed during a package update; lines 198 to 205 can bring up the old window instead of the new one.
    - `engine/livealbum/updates.py` lines 40 and 49: the notes say "None when GitHub can't be reached" but it raises.
