# Checks only your Mac can do

The cloud tests cover the engine end to end on test shows built from real recordings (songs, talking,
clapping, a room murmur), as Opus, AAC and lossless sources. These need your Mac, your ears or the open web.

1. **Setup.** Double-click `Setup.command`. It should finish with "Done. Live Album is in your Applications folder" and open the app
   with the green record icon in the Dock.
2. **A real show from a file.** Drop one of your concert videos on the window. On the setlist screen, play
   every cut with "Listen to the cut". Note any that clip a note or let two songs touch.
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

