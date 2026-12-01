"""Invented data for the chapter 6 screenshots, written into an empty database.

run.sh calls it from src/backend/musikk, with the environment that points Django at the screenshot database:
    python seed.py seed <ids.json>   # everything, then the IDs that shots.js needs
    python seed.py friends_playing   # the Friends count as playing again, right before a screenshot
    python seed.py notifications     # Notifications for the User, right before the Notifications shot

All names, texts, and images are made up. The audio is a generated tone.
"""

import io
import math
import os
import random
import json
import shutil
import subprocess
import sys
import tempfile
import uuid
from datetime import timedelta

sys.path.insert(0, os.getcwd())
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "musikk.settings.local")

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.contrib.contenttypes.models import ContentType  # noqa: E402
from django.core.files import File  # noqa: E402
from django.db import transaction  # noqa: E402
from django.utils import timezone  # noqa: E402
from notifications.models import (  # noqa: E402
    ChatMessageNotification,
    FollowerNotification,
    NotificationProfile,
    ReplyNotification,
)
from PIL import Image, ImageDraw, ImageFilter, ImageFont  # noqa: E402
from social.models.chat import Chat, ChatMember  # noqa: E402
from social.models.publication import Publication  # noqa: E402
from streaming.audio.probes import get_audio_metadata  # noqa: E402
from streaming.audio.processing_pipeline import AudioProcessingPipeline  # noqa: E402
from streaming.audio.shaka_packager_conf.shaka_packager_wrapper import (  # noqa: E402
    ManifestType,
)
from streaming.models import (  # noqa: E402
    BaseSong,
    Collection,
    CollectionCredit,
    CollectionSong,
    SongCredit,
    StreamingProfile,
)
from streaming.models.collections import CollectionType  # noqa: E402
from streaming.models.songs import SongStatus  # noqa: E402
from users.models import BaseUser, UserRole  # noqa: E402
from users.models.connections import UserFollow  # noqa: E402
from utils.clock import now_server_ms  # noqa: E402

# a throwaway password of the invented accounts, which exist only in the screenshot database
PASSWORD = "screens-pass-1"
FONT = "/System/Library/Fonts/HelveticaNeue.ttc"
# the lengths of the generated Songs in seconds, so the Songs have the lengths of real ones
AUDIO_LENGTHS = [192, 245, 168, 217, 301, 235, 179, 262]

random.seed(7)

USERS = [
    # email, display name, bio, avatar colors
    ("lena@example.com", "Lena Novak", "Indie, folk, and anything for the tram.", ("#7c9cbf", "#3d5a80")),
    ("tomas@example.com", "Tomas Berg", "Mostly guitars. Sometimes jazz.", ("#e0a96d", "#b5651d")),
    ("mira@example.com", "Mira Kovac", "Rainy day playlists.", ("#9bc1a3", "#4f7c5a")),
    ("jonas@example.com", "Jonas Holm", "", ("#c49bbb", "#7d4e74")),
    ("sara@example.com", "Sara Lind", "Concerts every weekend.", ("#e6b3a3", "#b0614a")),
    ("eli@example.com", "Eli Varga", "", ("#a3b8e6", "#4a5fb0")),
    ("nightowl@example.com", "nightowl", "Awake when the music is better.", ("#5b5f97", "#2b2d55")),
]

ARTISTS = [
    ("glassorchard@example.com", "Glass Orchard", "A four-piece from the north coast.", ("#8ecae6", "#219ebc")),
    ("coppermoth@example.com", "Copper Moth", "Electronic music made from old radios.", ("#d4a373", "#7f4f24")),
    ("lowtide@example.com", "Low Tide Radio", "Slow songs about the sea.", ("#94b8b8", "#2f5d62")),
    ("palemeridian@example.com", "Pale Meridian", "", ("#f2cc8f", "#e07a5f")),
    ("velvetstatic@example.com", "Velvet Static", "Summer pop with too much reverb.", ("#f4acb7", "#9d4edd")),
    ("nightgarden@example.com", "Night Garden", "Ambient music for plants.", ("#90be6d", "#277da1")),
]

ALBUMS = [
    # key, title, artist email, description, cover style, palette, song titles
    (
        "northern_lines",
        "Northern Lines",
        "glassorchard@example.com",
        "The second album of Glass Orchard, recorded in a cabin on the coast over one winter.",
        "sun",
        ("#0b2545", "#13315c", "#8da9c4", "#eef4ed"),
        ["First Light", "Harbour Walk", "Paper Boats", "Slow Tram", "Winter Window", "Static Bloom", "Last Ferry", "Northern Lines"],
    ),
    (
        "orchard_sessions",
        "Orchard Sessions",
        "glassorchard@example.com",
        "Four songs recorded live in one afternoon.",
        "rings",
        ("#283618", "#606c38", "#dda15e", "#fefae0"),
        ["Orchard Gate", "Kitchen Radio", "Blue Hour", "Small Hours"],
    ),
    (
        "quiet_machines",
        "Quiet Machines",
        "coppermoth@example.com",
        "",
        "grid",
        ("#1b1b1e", "#373f51", "#d8a47f", "#ef8354"),
        ["Night Shift", "Little Engines", "Rust and Rain", "Soft Circuit", "Overpass", "Lamp Light"],
    ),
    (
        "night_ferry",
        "Night Ferry",
        "lowtide@example.com",
        "Songs written on the late boat between two islands.",
        "waves",
        ("#012a4a", "#01497c", "#2a6f97", "#a9d6e5"),
        ["Night Bus", "Tidelines", "Lighthouse", "Salt Air", "Undertow", "Morning Port"],
    ),
    (
        "meridian",
        "Meridian",
        "palemeridian@example.com",
        "",
        "stripes",
        ("#3d405b", "#e07a5f", "#f2cc8f", "#f4f1de"),
        ["Equator", "Long Shadows", "Paper Moon", "Drift", "Afterglow"],
    ),
    (
        "summer_static",
        "Summer Static",
        "velvetstatic@example.com",
        "",
        "blobs",
        ("#ff99c8", "#fcf6bd", "#d0f4de", "#a9def9"),
        ["Heatwave", "Swimming Pool", "Polaroid", "Cherry Soda", "August"],
    ),
    (
        "garden_songs",
        "Garden Songs",
        "nightgarden@example.com",
        "",
        "leaves",
        ("#081c15", "#1b4332", "#52b788", "#d8f3dc"),
        ["Moss", "Greenhouse", "Fern", "Rain Garden", "Seedlings"],
    ),
]

PLAYLISTS = [
    # title, owner email, description, palette, list of (album key, song index)
    (
        "Morning Commute",
        "lena@example.com",
        "For the tram to work.",
        ("#ffb703", "#fb8500", "#023047", "#8ecae6"),
        [("northern_lines", 3), ("summer_static", 1), ("quiet_machines", 1), ("night_ferry", 5), ("meridian", 0), ("orchard_sessions", 1)],
    ),
    (
        "Late Night Focus",
        "lena@example.com",
        "",
        ("#10002b", "#3c096c", "#9d4edd", "#e0aaff"),
        [("quiet_machines", 0), ("garden_songs", 0), ("night_ferry", 0), ("meridian", 3), ("quiet_machines", 3)],
    ),
    (
        "Sunday Slow",
        "lena@example.com",
        "",
        ("#f6bd60", "#f7ede2", "#f5cac3", "#84a59d"),
        [("orchard_sessions", 2), ("night_ferry", 3), ("garden_songs", 3), ("northern_lines", 4), ("meridian", 4)],
    ),
    (
        "Road Trip",
        "tomas@example.com",
        "Songs for long drives.",
        ("#e63946", "#f1faee", "#a8dadc", "#457b9d"),
        [("summer_static", 0), ("northern_lines", 1), ("meridian", 1), ("night_ferry", 1), ("summer_static", 4), ("quiet_machines", 4)],
    ),
    (
        "Rainy Days",
        "mira@example.com",
        "",
        ("#5c677d", "#7d8597", "#979dac", "#d6e2e9"),
        [("quiet_machines", 2), ("garden_songs", 3), ("northern_lines", 2), ("night_ferry", 4), ("orchard_sessions", 3)],
    ),
]

SONG_COMMENTS = [
    # author email, text, minutes ago, reply (author, text, minutes ago) or None
    ("mira@example.com", "The guitar at the start sounds like rain on a window. Best song on the album.", 60 * 26, None),
    (
        "jonas@example.com",
        "I have had this on repeat all week.",
        60 * 9,
        ("lena@example.com", "Same here, it is perfect for the tram in the morning.", 60 * 8),
    ),
    ("sara@example.com", "Saw them play this live last month. The ending was even longer.", 60 * 3, None),
    ("tomas@example.com", "Sent this to everyone I know.", 25, None),
]

CHAT_MESSAGES = [
    # author email, text, minutes ago, attach the Song "Paper Boats" from Northern Lines
    ("tomas@example.com", "Have you heard the new Glass Orchard album? Start with this one", 12, True),
    ("lena@example.com", "Playing it now, the intro is lovely", 2, False),
]

FRIENDS_PLAYING = [
    # friend email, album key, song index, seconds into the song
    ("tomas@example.com", "quiet_machines", 1, 20),
    ("mira@example.com", "night_ferry", 2, 15),
    ("jonas@example.com", "northern_lines", 6, 10),
]


# images


def _hex(c: str) -> tuple[int, int, int]:
    c = c.lstrip("#")
    return tuple(int(c[i : i + 2], 16) for i in (0, 2, 4))


def _gradient(size: int, top: str, bottom: str) -> Image.Image:
    img = Image.new("RGB", (size, size))
    a, b = _hex(top), _hex(bottom)
    draw = ImageDraw.Draw(img)
    for y in range(size):
        t = y / (size - 1)
        draw.line([(0, y), (size, y)], fill=tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3)))
    return img


def make_cover(style: str, palette: tuple[str, ...], size: int = 900) -> Image.Image:
    c0, c1, c2, c3 = palette
    rnd = random.Random(style + c0)
    if style == "sun":
        img = _gradient(size, c0, c1)
        d = ImageDraw.Draw(img)
        r = size * 0.2
        cx, cy = size * 0.5, size * 0.52
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=_hex(c3))
        horizon = int(size * 0.6)
        d.rectangle([0, horizon, size, size], fill=_hex(c1))
        for i in range(9):
            y = horizon + 18 + i * (i + 4) * 3
            d.line([(size * 0.15, y), (size * 0.85, y)], fill=_hex(c2), width=max(2, 8 - i // 2))
    elif style == "rings":
        img = Image.new("RGB", (size, size), _hex(c0))
        d = ImageDraw.Draw(img)
        cx, cy = size * 0.42, size * 0.58
        for i, col in enumerate([c1, c2, c3, c2, c1, c3]):
            r = size * (0.55 - i * 0.085)
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=_hex(col))
    elif style == "grid":
        img = _gradient(size, c0, c1)
        d = ImageDraw.Draw(img)
        step = size // 12
        for gx in range(1, 12):
            for gy in range(1, 12):
                rr = step * (0.12 + 0.3 * rnd.random())
                col = c3 if rnd.random() < 0.18 else c2
                x, y = gx * step, gy * step
                d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=_hex(col))
    elif style == "waves":
        img = _gradient(size, c0, c2)
        d = ImageDraw.Draw(img)
        for k in range(14):
            y0 = size * (0.3 + k * 0.05)
            pts = [(x, y0 + math.sin(x / size * 2 * math.pi * 1.5 + k * 0.6) * size * 0.03) for x in range(0, size + 10, 10)]
            d.line(pts, fill=_hex(c3 if k % 3 == 0 else c1), width=6)
        r = size * 0.06
        d.ellipse([size * 0.72 - r, size * 0.16 - r, size * 0.72 + r, size * 0.16 + r], fill=_hex(c3))
    elif style == "stripes":
        img = Image.new("RGB", (size, size), _hex(c3))
        d = ImageDraw.Draw(img)
        cols = [c0, c1, c2]
        w = size // 9
        for i in range(-10, 20):
            pts = [(i * w, 0), (i * w + w * 0.6, 0), (i * w + w * 0.6 + size, size), (i * w + size, size)]
            d.polygon(pts, fill=_hex(cols[i % 3]))
        r = size * 0.22
        d.ellipse([size / 2 - r, size / 2 - r, size / 2 + r, size / 2 + r], fill=_hex(c3))
    elif style == "blobs":
        img = Image.new("RGB", (size, size), _hex(c1))
        d = ImageDraw.Draw(img)
        for i in range(9):
            r = size * (0.12 + 0.18 * rnd.random())
            x, y = size * rnd.random(), size * rnd.random()
            d.ellipse([x - r, y - r, x + r, y + r], fill=_hex([c0, c2, c3][i % 3]))
        img = img.filter(ImageFilter.GaussianBlur(size * 0.05))
    elif style == "leaves":
        img = _gradient(size, c0, c1)
        d = ImageDraw.Draw(img)
        for i in range(22):
            x, y = size * rnd.random(), size * (0.2 + 0.8 * rnd.random())
            w, h = size * 0.05, size * (0.12 + 0.12 * rnd.random())
            d.ellipse([x - w, y - h, x + w, y + h], fill=_hex(c2 if i % 4 else c3))
        img = img.filter(ImageFilter.GaussianBlur(1.5))
    else:
        raise ValueError(style)
    return img


def make_avatar(name: str, colors: tuple[str, str], size: int = 300) -> Image.Image:
    img = _gradient(size, colors[0], colors[1])
    d = ImageDraw.Draw(img)
    initials = "".join(part[0] for part in name.split()[:2]).upper()
    if os.path.exists(FONT):
        font = ImageFont.truetype(FONT, int(size * 0.4), index=0)
    else:
        font = ImageFont.load_default(size=int(size * 0.4))
    box = d.textbbox((0, 0), initials, font=font)
    w, h = box[2] - box[0], box[3] - box[1]
    d.text(((size - w) / 2 - box[0], (size - h) / 2 - box[1]), initials, font=font, fill="white")
    return img


def to_file(img: Image.Image, name: str) -> File:
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    buf.seek(0)
    return File(buf, name=name)


# audio


def generate_audio(audio_dir: str) -> None:
    """Two tones and a little noise for each length, made with the FFmpeg that the app uses."""
    os.makedirs(audio_dir, exist_ok=True)
    jobs = []
    for i, seconds in enumerate(AUDIO_LENGTHS, start=1):
        tone = 180 + i * 20
        jobs.append(
            subprocess.Popen(
                [
                    settings.FFMPEG_BIN, "-loglevel", "error", "-y",
                    "-f", "lavfi", "-i", f"sine=frequency={tone}:duration={seconds}",
                    "-f", "lavfi", "-i", f"sine=frequency={tone * 3 // 2}:duration={seconds}",
                    "-f", "lavfi", "-i", f"anoisesrc=color=pink:amplitude=0.05:duration={seconds}",
                    "-filter_complex",
                    "[0][1][2]amix=inputs=3,volume=0.6,aformat=sample_rates=44100:channel_layouts=stereo",
                    os.path.join(audio_dir, f"track{i}.flac"),
                ]
            )
        )
    for job in jobs:
        if job.wait() != 0:
            raise RuntimeError("FFmpeg could not generate the audio")


def process_audio(audio_dir: str) -> list[dict]:
    """Packages each generated audio file once. Songs share these packages."""
    reprs = []
    for fname in sorted(os.listdir(audio_dir)):
        src = os.path.join(audio_dir, fname)
        with tempfile.NamedTemporaryFile(delete=False, suffix=".flac") as tf:
            shutil.copyfile(src, tf.name)
            tmp = tf.name
        info = get_audio_metadata(tmp)
        result = AudioProcessingPipeline.run(
            source=tmp,
            final_storage_dir=os.path.join(settings.AUDIO_CONTENT_PATH, str(uuid.uuid4())),
            audio_info=info,
            work_dir=tempfile.mkdtemp(),
        )
        if os.path.exists(tmp):
            os.remove(tmp)
        reprs.append(
            {
                "content_path": result.song_repr.content_path,
                "mpd": result.song_repr.manifests[ManifestType.MPD],
                "m3u8": result.song_repr.manifests[ManifestType.M3U8],
                "duration_ms": int(info.duration_seconds * 1000),
                "source_codec": info.codec_name,
                "source_bitrate": info.bit_rate,
                "loudness_lufs": result.loudness_lufs,
                "true_peak_dbtp": result.true_peak_dbtp,
            }
        )
        print(f"packaged {fname}: {reprs[-1]['duration_ms'] // 1000} s")
    return reprs


# seed


def user(email: str) -> BaseUser:
    return BaseUser.objects.get(email=email)


def album(key: str) -> Collection:
    title = next(a[1] for a in ALBUMS if a[0] == key)
    return Collection.objects.get(type=CollectionType.ALBUM, title=title)


def album_entry(key: str, index: int) -> CollectionSong:
    return CollectionSong.objects.filter(collection=album(key)).order_by("position")[index]


def set_date(obj, minutes_ago: float) -> None:
    type(obj).objects.filter(pk=obj.pk).update(date_added=timezone.now() - timedelta(minutes=minutes_ago))


def seed(ids_path: str) -> None:
    audio_dir = tempfile.mkdtemp(prefix="musikk-screens-audio-")
    generate_audio(audio_dir)
    reprs = process_audio(audio_dir)
    shutil.rmtree(audio_dir, ignore_errors=True)

    with transaction.atomic():
        for email, name, bio, colors in USERS:
            u = BaseUser.objects.create_user(email=email, password=PASSWORD, role=UserRole.BASE)
            u.display_name, u.bio = name, bio
            u.avatar = to_file(make_avatar(name, colors), "avatar.jpg")
            u.save()
        for email, name, bio, colors in ARTISTS:
            u = BaseUser.objects.create_user(email=email, password=PASSWORD, role=UserRole.ARTIST)
            u.display_name, u.bio = name, bio
            u.avatar = to_file(make_avatar(name, colors), "avatar.jpg")
            u.save()

        r = 0
        for i, (key, title, artist_email, desc, style, palette, songs) in enumerate(ALBUMS):
            artist = user(artist_email)
            cover = make_cover(style, palette)
            col = Collection.objects.create(
                type=CollectionType.ALBUM,
                title=title,
                description=desc,
                image=to_file(cover, "cover.jpg"),
            )
            CollectionCredit.objects.create(collection=col, author=artist, author_priority=0)
            set_date(col, 60 * 24 * (40 - i * 5))
            for pos, song_title in enumerate(songs):
                rep = reprs[r % len(reprs)]
                r += 1
                song = BaseSong.objects.create(
                    title=song_title,
                    image=to_file(cover.resize((400, 400)), "cover.jpg"),
                    status=SongStatus.READY,
                    **rep,
                )
                SongCredit.objects.create(song=song, author=artist, author_priority=0)
                CollectionSong.objects.create(collection=col, song=song, position=pos)

        for title, owner_email, desc, palette, items in PLAYLISTS:
            owner = user(owner_email)
            col = Collection.objects.create(
                type=CollectionType.PLAYLIST,
                title=title,
                description=desc,
                image=to_file(make_cover("stripes" if len(title) % 2 else "rings", palette), "cover.jpg"),
            )
            CollectionCredit.objects.create(collection=col, author=owner, author_priority=0)
            for pos, (key, idx) in enumerate(items):
                CollectionSong.objects.create(collection=col, song=album_entry(key, idx).song, position=pos)

        # Friends are Users who follow each other
        lena = user("lena@example.com")
        for email in ["tomas@example.com", "mira@example.com", "jonas@example.com", "sara@example.com"]:
            UserFollow.objects.create(from_user=lena, to_user=user(email))
            UserFollow.objects.create(from_user=user(email), to_user=lena)
        UserFollow.objects.create(from_user=user("tomas@example.com"), to_user=user("mira@example.com"))
        for email in ["glassorchard@example.com", "coppermoth@example.com", "lowtide@example.com"]:
            UserFollow.objects.create(from_user=lena, to_user=user(email))

        profile = StreamingProfile.objects.get(user=lena)
        profile.liked_collections.add(
            album("northern_lines"),
            album("quiet_machines"),
            album("night_ferry"),
            album("meridian"),
            Collection.objects.get(title="Road Trip"),
        )

        # Comments on the Song "Paper Boats" of the running example Album
        song_ct = ContentType.objects.get_for_model(BaseSong)
        paper_boats = album_entry("northern_lines", 2).song
        for author_email, text, minutes, reply in SONG_COMMENTS:
            pub = Publication.objects.create(
                author=user(author_email), content=text, created_for_type=song_ct, created_for_id=paper_boats.pk
            )
            set_date(pub, minutes)
            if reply:
                rep = Publication.objects.create(
                    author=user(reply[0]),
                    content=reply[1],
                    created_for_type=song_ct,
                    created_for_id=paper_boats.pk,
                    parent=pub,
                )
                set_date(rep, reply[2])

        # the Chat of the running example
        chat_ct = ContentType.objects.get_for_model(Chat)
        cs_ct = ContentType.objects.get_for_model(CollectionSong)
        chat = Chat.objects.create(is_direct=True)
        tomas = user("tomas@example.com")
        ChatMember.objects.create(chat=chat, member=lena)
        ChatMember.objects.create(chat=chat, member=tomas)
        last = None
        for author_email, text, minutes, attach in CHAT_MESSAGES:
            kwargs = {}
            if attach:
                kwargs = {"attachment_type": cs_ct, "attachment_id": album_entry("northern_lines", 2).pk}
            last = Publication.objects.create(
                author=user(author_email), content=text, created_for_type=chat_ct, created_for_id=chat.pk, **kwargs
            )
            set_date(last, minutes)
        ChatMember.objects.filter(chat=chat).update(last_read_message=last)

        # a second Chat, so the list of Chats is not empty
        chat2 = Chat.objects.create(is_direct=True)
        mira = user("mira@example.com")
        ChatMember.objects.create(chat=chat2, member=lena)
        ChatMember.objects.create(chat=chat2, member=mira)
        m = Publication.objects.create(
            author=mira, content="Are we still going to the concert on Friday?", created_for_type=chat_ct, created_for_id=chat2.pk
        )
        set_date(m, 60 * 5)
        ChatMember.objects.filter(chat=chat2).update(last_read_message=m)

    posts()
    queue()
    draft = upload_draft()
    friends_playing()

    ids = {
        "password": PASSWORD,
        "user": "lena@example.com",
        "artist": "glassorchard@example.com",
        "artist_uuid": str(user("glassorchard@example.com").pk),
        "album": str(album("northern_lines").pk),
        "paper_boats_song": str(album_entry("northern_lines", 2).song_id),
        "chat": str(chat.pk),
        "upload_draft": str(draft.pk),
    }
    with open(ids_path, "w") as f:
        json.dump(ids, f, indent=2)
    print(f"seeded, the IDs are in {ids_path}")


def friends_playing() -> None:
    for email, key, idx, seconds in FRIENDS_PLAYING:
        state = StreamingProfile.objects.get(user=user(email)).stored_playback_state
        entry = album_entry(key, idx)
        if state.current_collection_song_id != entry.pk:
            state.play_song(entry)
        state.last_known_is_playing = True
        state.last_known_song_pos_ms = seconds * 1000
        state.last_known_song_pos_updated_at_server_ms = now_server_ms()
        state.save()
    print("friends playing")



POSTS = [
    # author email, text, minutes ago, attachment: ("album", key) or ("playlist", title) or None
    (
        "glassorchard@example.com",
        "Northern Lines is out today. We recorded it in a small cabin on the coast over one winter. We hope you like it.",
        60 * 24 * 2,
        ("album", "northern_lines"),
    ),
    ("glassorchard@example.com", "Two more concerts this month. See you there!", 60 * 24 * 6, None),
    ("tomas@example.com", "This album got me through a long week", 60 * 6, ("album", "quiet_machines")),
    ("mira@example.com", "Made a playlist for the grey weather", 60 * 20, ("playlist", "Rainy Days")),
    ("sara@example.com", "Saw Glass Orchard live yesterday. Still thinking about the last song.", 60 * 3, None),
    ("jonas@example.com", "Any tips for something calm to work to?", 40, None),
    ("lena@example.com", "Late Night Focus is finally finished", 60 * 24 * 2 + 30, ("playlist", "Late Night Focus")),
]


def posts() -> None:
    """Posts on the Feeds of their authors."""
    user_ct = ContentType.objects.get_for_model(BaseUser)
    col_ct = ContentType.objects.get_for_model(Collection)
    for author_email, text, minutes, attach in POSTS:
        author = user(author_email)
        kwargs = {}
        if attach:
            kind, ref = attach
            col = album(ref) if kind == "album" else Collection.objects.get(type=CollectionType.PLAYLIST, title=ref)
            kwargs = {"attachment_type": col_ct, "attachment_id": col.pk}
        pub = Publication.objects.create(
            author=author, content=text, created_for_type=user_ct, created_for_id=author.pk, **kwargs
        )
        set_date(pub, minutes)
    # one Reply, so the Feed shows that Posts can have them
    jonas_post = Publication.objects.get(created_for_type=user_ct, author=user("jonas@example.com"))
    reply = Publication.objects.create(
        author=user("lena@example.com"),
        content="Garden Songs by Night Garden, it has no words at all",
        created_for_type=user_ct,
        created_for_id=jonas_post.created_for_id,
        parent=jonas_post,
        attachment_type=col_ct,
        attachment_id=album("garden_songs").pk,
    )
    set_date(reply, 25)


def queue() -> None:
    """Fills the Playback Queue of the User with two Songs and one Album."""
    pq = StreamingProfile.objects.get(user=user("lena@example.com")).stored_playback_state.playback_queue
    pq.append_song(album_entry("northern_lines", 6))
    pq.append_song(album_entry("meridian", 1))
    pq.append_collection(album("night_ferry"))


UPLOAD_DRAFT_TITLE = "Northern Lines (upload screenshot)"


def upload_draft() -> Collection:
    """A draft Album of the Artist with the first three Songs of the running example, in three statuses.

    The upload page does not show the Album title, so it looks like the start of the upload of Northern Lines.
    """
    artist = user("glassorchard@example.com")
    source = album("northern_lines")
    col = Collection.objects.create(
        type=CollectionType.ALBUM, title=UPLOAD_DRAFT_TITLE, draft=True, image=source.image.name
    )
    CollectionCredit.objects.create(collection=col, author=artist, author_priority=0)
    statuses = [
        (SongStatus.READY, ""),
        (SongStatus.PROCESSING, ""),
        (SongStatus.FAILED, "Audio processing failed"),
    ]
    for pos, (status, detail) in enumerate(statuses):
        original = album_entry("northern_lines", pos).song
        song = BaseSong.objects.create(title=original.title, image=original.image.name, status=status, status_detail=detail)
        if status == SongStatus.READY:
            for field in ["content_path", "mpd", "m3u8", "duration_ms", "source_codec", "source_bitrate", "loudness_lufs", "true_peak_dbtp"]:
                setattr(song, field, getattr(original, field))
            song.save()
        SongCredit.objects.create(song=song, author=artist, author_priority=0)
        CollectionSong.objects.create(collection=col, song=song, position=pos)
    return col


def notifications() -> None:
    """One Notification of each type for the User: a Reply, a Chat message, and a new Follower.

    shots.js calls it right before the Notifications shot, so the other shots show no unread count in the header.
    The Notifications are written with bulk_create, which sends no WebSocket event.
    """
    lena = user("lena@example.com")
    mira = user("mira@example.com")
    nightowl = user("nightowl@example.com")
    user_ct = ContentType.objects.get_for_model(BaseUser)

    post = Publication.objects.get(created_for_type=user_ct, author=lena, parent__isnull=True)
    reply = Publication.objects.create(
        author=mira,
        content="Saved it, Moss is perfect for reading.",
        created_for_type=user_ct,
        created_for_id=lena.pk,
        parent=post,
    )
    set_date(reply, 35)
    reply_n = ReplyNotification.objects.bulk_create(
        [ReplyNotification(orig_publication=post, reply_publication=reply)]
    )[0]
    set_date(reply_n, 35)

    # the message of the running example, in which Tomas sends "Paper Boats"
    chat_ct = ContentType.objects.get_for_model(Chat)
    message = Publication.objects.get(created_for_type=chat_ct, author=user("tomas@example.com"))
    chat_n = ChatMessageNotification.objects.bulk_create(
        [ChatMessageNotification(message=message, chat_id=message.created_for_id, receiver=lena)]
    )[0]
    set_date(chat_n, CHAT_MESSAGES[0][2])

    UserFollow.objects.get_or_create(from_user=nightowl, to_user=lena)
    follow_n = FollowerNotification.objects.bulk_create([FollowerNotification(sender=nightowl, receiver=lena)])[0]
    set_date(follow_n, 4)

    # the User last opened the Notifications 20 minutes ago, so only the Reply counts as read
    NotificationProfile.objects.filter(user=lena).update(read_at=timezone.now() - timedelta(minutes=20))
    print("notifications")


if __name__ == "__main__":
    if sys.argv[1] == "seed":
        seed(sys.argv[2])
    elif sys.argv[1] == "friends_playing":
        friends_playing()
    elif sys.argv[1] == "notifications":
        notifications()
    else:
        raise SystemExit(f"unknown command {sys.argv[1]}")
