# Checks only your Mac can do

The cloud tests cover the engine end to end on test shows built from real recordings (songs, talking,
clapping, a room murmur), as Opus, AAC and lossless sources. These need your Mac, your ears or the open web.

1. **Setup.** Double-click `Setup.command`. It should finish with "Done. Live Album is in your Applications folder" and open the app
   with the cobalt record icon in the Dock.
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
