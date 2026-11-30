"""Problems worded for the person using the app.

Only a Plain problem's own words are ever shown. Anything else (an ffmpeg or downloader error) is
replaced by a plain sentence for the step it happened in, and its full text goes to the log.
"""


class Plain(Exception):
    """A problem already in plain words."""


class NoSound(Plain):
    """The source has no audio that decodes."""


LINK_NO_SOUND = "That link gave no sound. Try again, or run Setup again to update the downloader."

BY_STAGE = {
    "read": "That link couldn't be read. Try again, or run Setup again to update the downloader.",
    "fetch": "The sound couldn't be pulled from that link. Try again, or run Setup again to update the downloader.",
    "join": "The parts couldn't be joined. Check that each part plays, then try again.",
    "copy": "The sound couldn't be read from this show. Try again; if it keeps happening, run Setup again.",
    "listen": "Listening stopped partway. Try again; if it keeps happening, run Setup again.",
    "cuts": "The cuts couldn't be placed. Try again; if it keeps happening, run Setup again.",
    "words": "The cuts couldn't be placed. Try again; if it keeps happening, turn off Listen to the words in Settings.",
    "covers": "The cover shots couldn't be taken. Try again.",
    "press": "The album couldn't be made. Try again; nothing you had was overwritten.",
    "tags": "The tags couldn't be written. Try again; nothing you had was overwritten.",
    "check": "The finished files couldn't be checked. Try again.",
}
FALLBACK = "Something went wrong. Try again; if it keeps happening, run Setup again."


def words_for(error, stage):
    """What he sees for `error`, which happened during `stage`."""
    if isinstance(error, Plain) and str(error):
        return str(error)
    return BY_STAGE.get(stage, FALLBACK)


def from_downloader(text):
    """A downloader error, in plain words. The raw text goes to the log, never to the screen."""
    t = (text or "").lower()
    rules = [
        (("private video",), "That video is private, so it can't be pulled."),
        (("confirm your age", "age-restricted", "inappropriate for some users"),
         "That video is age-restricted and needs a signed-in account, so it can't be pulled."),
        (("not a bot", "confirm you're not", "confirm you’re not"),
         "YouTube wants to check this computer isn't a bot. Wait a while and try again, "
         "or run Setup again to update the downloader."),
        (("members-only", "join this channel", "members only"), "That video is for channel members only."),
        (("drm",), "That video is copy-protected, so its sound can't be pulled."),
        (("unsupported url",), "That link isn't one Live Album can pull from."),
        (("premieres in", "live event will begin", "this live event"),
         "That stream hasn't started yet. Try again once it's live."),
        (("video unavailable", "not available", "has been removed", "no longer available", "does not exist",
          "404"), "That video isn't available anymore, or not where you are."),
        (("unable to connect", "timed out", "name or service not known", "network is unreachable",
          "connection reset", "temporary failure"), "The link couldn't be reached. Check the internet "
                                                    "connection and try again."),
    ]
    for keys, words in rules:
        if any(k in t for k in keys):
            return words
    return BY_STAGE["fetch"]
