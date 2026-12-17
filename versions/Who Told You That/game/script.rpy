# Who Told You That - opening script.
#
# Route: the single menu in `label start` sets `did_route` to "mom" or "clara".
# Scenes 2, 3 and 4 read `did_route`; there is no second split.
#
# The phone feed in scene 3 is a group chat registered through the Better EMR
# Phone framework (see phone/definitions/01definitions.rpy for the demo).

# ---------------------------------------------------------------- art
# The real art lives in game/images/. The files in the zip do not have to be
# renamed: each one is matched by its filename stem, lowercased with every
# non-alphanumeric character removed, so "Cafe.png", "cafe.jpg",
# "Train anim.webm", "TrainStill.PNG" and "game cover.png" all find their slot.
# Matching is case-insensitive, which matters on Linux where paths are
# case-sensitive.
#
#   cafe         -> bg cafe (the Clara meeting), and the shared fallback
#                   background for every scene that has no art of its own:
#                   bedroom, mom and therapist all show the cafe file.
#   bedroom      -> bg bedroom, overrides the cafe fallback when present
#   mom          -> bg mom, overrides the cafe fallback when present
#   therapist    -> bg therapist, overrides the cafe fallback when present
#   trainanim    -> bg train, played as video only when the extension is .webm
#                   or .mp4; a .mov/.mkv is treated as an unusable file, and
#                   the still is shown instead
#   trainstill   -> bg train, still fallback
#   gamecover    -> main-menu background
#
# Because matching is by stem, dropping a bedroom/mom/therapist file into
# game/images/ - any extension, any case - is picked up automatically and
# replaces the cafe fallback in that scene.
#
# When no file is present at all the background is still a flat Solid()
# placeholder, so the game runs either way. Nothing here fails if a file is
# missing.
init -10 python:
    # Ren'Py's bundled ffmpeg plays .webm and .mp4 reliably. .mov and .mkv are
    # still listed in _VIDEO_EXTS so those files are recognised as video and
    # never handed to Image(), but they are not passed to Movie().
    _PLAYABLE_VIDEO_EXTS = (".webm", ".mp4")
    _VIDEO_EXTS = (".webm", ".mp4", ".mov", ".mkv")
    _ART_KEYS = (
        "cafe", "bedroom", "mom", "therapist",
        "trainanim", "trainstill", "gamecover",
    )

    def _stem_key(path):
        name = path.rsplit("/", 1)[-1].rsplit(".", 1)[0]
        return "".join(ch for ch in name.lower() if ch.isalnum())

    # renpy.list_files() works at init and returns "images/..." paths with /
    # separators, covering both the game directory and any archives.
    _art_index = {}
    for _path in renpy.list_files():
        if not _path.startswith("images/"):
            continue
        # Dot-prefixed files (._Cafe.png) are macOS metadata, not art: skip them.
        _base = _path.rsplit("/", 1)[-1]
        if _base.startswith("."):
            continue
        _key = _stem_key(_path)
        if _key in _ART_KEYS:
            _art_index.setdefault(_key, _path)

    def _find_art(key):
        return _art_index.get(key)

    _cafe_art = _find_art("cafe")
    _train_art = _find_art("trainanim")
    _train_still = _find_art("trainstill")
    _cover_art = _find_art("gamecover")

    def _is_video(path):
        return bool(path) and path.lower().endswith(_VIDEO_EXTS)

    def _is_playable_video(path):
        return bool(path) and path.lower().endswith(_PLAYABLE_VIDEO_EXTS)

    # Every background is wrapped in this so it is scaled to the 1280x720 screen
    # instead of being drawn at its native size (a 1920x1080 cover, say, would
    # otherwise be cropped). `cover` fills the screen and keeps aspect ratio.
    def _fit_bg(displayable):
        return Transform(displayable, fit="cover")

    def _train_bg():
        # Resolution order: playable video, then the Train still, then any
        # image file found under the train-animation stem, then a placeholder.
        #
        # Train anim.mov is QuickTime; this Ren'Py build renders it as nothing,
        # so the still is used until it is converted to .webm (or .mp4).
        # Converting the file and dropping the result in as "train anim.webm"
        # (any case or spacing, because matching is by filename stem) makes the
        # animation play with no code change: the playable-video branch then
        # matches. Remove the .mov so the two files cannot both claim the slot.
        if _is_playable_video(_train_art):
            _still = Image(_train_still) if _train_still else Solid("#243040")
            return Movie(play=_train_art, loop=True, image=_still)
        if _train_still:
            return Image(_train_still)
        if _train_art and not _is_video(_train_art):
            return Image(_train_art)
        return Solid("#243040")

    # The scene background for a key: its own art when a file exists, otherwise
    # the cafe art, and only a flat Solid() when even cafe is missing.
    def _scene_bg(key):
        for candidate in (_find_art(key), _cafe_art):
            if candidate:
                return Image(candidate)
        return Solid("#2a2a24")

# Placeholders until the real art lands: scenes without their own file show the
# cafe art, so nothing renders as a flat colour while Cafe.png is present. Each
# one is cover-fitted, so it always fills the screen whatever size the file is.
image bg bedroom = _fit_bg(_scene_bg("bedroom"))
image bg mom = _fit_bg(_scene_bg("mom"))
image bg cafe = _fit_bg(_scene_bg("cafe"))
image bg therapist = _fit_bg(_scene_bg("therapist"))
image bg train = _fit_bg(_train_bg())   # TODO(mat): replace with the "Train anim" background

# Use the cover art for the main menu only when it is present, cover-fitted so the
# 1920x1080 file fills the 1280x720 menu instead of being cropped. This is a plain
# assignment, not a second `define`, so gui.rpy:90 keeps the default when it is absent.
init 1 python:
    if _cover_art:
        gui.main_menu_background = Transform(_cover_art, fit="cover")

# The therapist's statistic, spoken in scene 4. Edit the wording here only.
define therapist_stat = "According to some studies it affects about 1.5% of the population, which would be roughly one in seventy people."

# ---------------------------------------------------------------- cast
# The player types their name at the start; `default` keeps it valid before then.
default player_name = "Alex"

define p = Character("[player_name]", color="#e6e6e6")
define mom = Character("Mom", color="#c9a27a")
define clara = Character("Clara", color="#8fb3c9")
define charlotte = Character("Charlotte", color="#b8a5d9")

# Set once in scene 1, never again. "mom" or "clara".
default did_route = None

# ------------------------------------------------- phone feed characters
# One phone Character per poster in the scene 3 feed. The icon is the framework's
# placeholder icon for all of them.
default pc_truth = phone.character.Character("not_a_trend", phone.asset("default_icon.png"), "truth", 60, "#6fa8dc")
default pc_skeptic = phone.character.Character("skeptic_sam", phone.asset("default_icon.png"), "skeptic", 55, "#e6b422")
default pc_support = phone.character.Character("system_support", phone.asset("default_icon.png"), "support", 55, "#8fce8f")
default pc_system = phone.character.Character("the_collective_37", phone.asset("default_icon.png"), "system", 45, "#c98fd6")
default pc_trauma = phone.character.Character("trauma_informed", phone.asset("default_icon.png"), "trauma", 50, "#7fd6c9")
default pc_scaredmom = phone.character.Character("worried_mom_98", phone.asset("default_icon.png"), "scaredmom", 45, "#e08f8f")
default pc_drwho = phone.character.Character("dr_who_cares", phone.asset("default_icon.png"), "drwho", 50, "#b0b0b0")
default pc_switcher = phone.character.Character("lost_four_hours", phone.asset("default_icon.png"), "switcher", 45, "#d6a06f")

init phone register:
    define "DID talk":
        add "truth" add "skeptic" add "support" add "system"
        add "trauma" add "scaredmom" add "drwho" add "switcher"
        icon phone.asset("default_icon.png")
        as did_feed key "didtalk"

# ---------------------------------------------------------------- scene 1
label start:
    scene bg bedroom

    $ player_name = renpy.input("What's your name?", default="Alex", length=32).strip()
    if not player_name:
        $ player_name = "Alex"

    p "Now that I've been diagnosed with Dissociative Identity Disorder, I should probably talk to someone about it…"
    p "I need to actually talk to my mom in person about everything that's happened, even though I really don't want to… But I should also meet up with Clara. She's my best friend, and she's a lot easier to talk to. So maybe that'll be a better practice run?"

    menu:
        "Meet with Mom":
            $ did_route = "mom"
            jump scene_2_mom
        "Meet with Clara":
            $ did_route = "clara"
            jump scene_2_clara

# ---------------------------------------------------------------- scene 2a
label scene_2_mom:
    scene bg mom

    p "After we got through all of the obligatory casual talk, I finally worked up the nerve to tell my mom about the diagnosis."
    mom "Multiple personality disorder? I don't like the sound of that. Like schizophrenia?"
    p "Not really, it's pretty different."
    mom "Still. That can't be – I believe that there's something. But multiple personalities? That's…"
    mom "You don't see or hear things that aren't there, you've struggled but you've never said you were a different person. I just can't see it being right. We would know something was wrong if you really had other personalities."
    p "…Yeah, you're right. They could always be wrong. But I just wanted to share the news with you when I got it."

    jump scene_3_train

# ---------------------------------------------------------------- scene 2b
label scene_2_clara:
    scene bg cafe

    p "It was my first time meeting with Clara in a while, so we caught up on the usual stuff for a while. Inevitably, though, I had to commit to telling her about my diagnosis."
    clara "What, you have like, multiple personalities? That's really possible?"
    p "Apparently. I thought it was just like… memory issues and some bad childhood experiences, but they said it was something else."
    # TODO(mat): the source line was cut off after "but they said it was"; the ending above is a stopgap.
    clara "What are their names? Do I know them? Man, that's gotta be scary, what if one of them is violent?"
    p "Uhm, I don't really know. I just found out about it. I thought it was just something from movies, really."
    clara "I thought so, too. Have you actually spoken to anyone about it yet?"
    p "Not much, but I'm meant to meet with someone to talk more about it tomorrow. It'll be my first session since the diagnosis."
    clara "Well, keep me posted! I'm really glad we got to meet up."

    jump scene_3_train

# ---------------------------------------------------------------- scene 3
label scene_3_train:
    scene bg train

    if did_route == "mom":
        p "The meeting with my mom yesterday didn't go as well as I'd hoped. Maybe I should've waited… It's always hard to share information like that with her."
        p "But I guess now it's over with. Maybe she'll open up to the thought given time."
        p "In the meantime, I couldn't help but fall down a rabbit hole of posts on social media about Dissociative Identity Disorder. I didn't expect there to be so many…"

        call did_social_feed

        p "A lot of them about if it's real or not, and the fact that there are just too many people saying they have it for them to all be honest."
        p "And all the people who talk about having it have alters with names, and all this evidence of switches."
        p "Maybe I got ahead of myself with all of this, like Mom said it could always be a misdiagnosis."
        p "I have memory issues and I dissociate some, I'm sure there are other explanations for that. Like the PTSD. It's not like anyone's noticed that my personality has changed, or I've gone by different names, or anything…"
    else:
        p "Talking with Clara went… okay, I guess. I mean, she's open, like I'd expected."
        p "It turns out there are a lot of people talking about this disorder online. She sent me some posts last night and there's just so much…"

        call did_social_feed

        p "Especially about if it's real or not, and the fact that there are just too many people saying they have it for them to all be honest."
        p "And all the people who talk about having it have alters with names, and all this evidence of switches."
        p "Maybe I got ahead of myself with all of this, it could always be a misdiagnosis."
        p "I have memory issues and I dissociate some, I'm sure there are other explanations for that. Like the PTSD. It's not like I know any personalities' names, and I've never been violent…"

    jump scene_4_therapist

# The social-media feed itself. Played from scene 3, whichever route was taken.
label did_social_feed:
    # The phone discussion screen reads store.pov_key; the framework demo defines
    # it as "mc" in phone/definitions/01definitions.rpy. Set it here too so this
    # file still works if that demo data is ever removed.
    $ pov_key = "mc"
    phone discussion did_feed:
        time year 2026 month 5 day 12 hour 8 minute 40 delay -1
        "system" "Meet our system! These are all 37 of us and what we like!! #DID #systemtok"
        "truth" "DID isn't real. It's kids on TikTok roleplaying for clout. Real trauma survivors don't make it their whole personality."
        "skeptic" "There are WAY too many people suddenly claiming they have DID. Statistically impossible. They're just confusing it with normal mood swings."
        "support" "Real talk: most people with DID don't even know they have it. It's designed to be hidden — even from the person who has it."
        "scaredmom" "What if one of your alters is violent?? I saw a movie where the alter was a killer. Terrifying."
        "trauma" "DID develops from repeated childhood trauma and dissociation. It's a survival response, not a trend. Here's what the research says…"
        "drwho" "1.5% of the population? Please. If that were true every classroom would have a kid with DID. The numbers are inflated."
        "switcher" "My alter fronted and I lost four hours. Switches aren't always dramatic — usually nobody can even tell."
    phone end discussion

    return

# ---------------------------------------------------------------- scene 4
label scene_4_therapist:
    scene bg therapist

    p "So… I was diagnosed with DID a few days ago, and I don't really know what that means yet."
    # TODO(mat): the source line was empty; the opening above is a stopgap.

    jump therapist_questions

# The question menu loops back here after each answer.
label therapist_questions:
    charlotte "Do you have any questions for me?"

    menu:
        "Is it even real?":
            p "I mean, I know it's real if it's able to be diagnosed, but at the same time so many people seem to be saying that it isn't."
            charlotte "The validity of it as a condition is debated – some professionals believe it's real, some don't. But currently it's a diagnosable condition with evidence to back its existence up."
            jump therapist_questions

        "What about switches?":
            p "I don't remember having any switches, and none of my friends or family said they've picked up on any obvious differences in my personality."
            charlotte "Most people with DID don't have switches that are easily recognizable. DID is meant to be hard to detect so that even the person who has it can't tell."
            jump therapist_questions

        "Isn't DID rare?":
            p "If it's so rare, isn't it unlikely that I have it?"
            charlotte "[therapist_stat]"
            charlotte "It's less about rarity and more about the conditions. DID is a disorder that forms after repeated childhood trauma, when the mind dissociates and puts up extreme dissociative barriers between memories."
            jump therapist_questions

        "I don't have any more questions.":
            jump ending

# ---------------------------------------------------------------- ending
label ending:
    return
