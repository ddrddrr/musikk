import re

from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand

from streaming.audio.shaka_packager_conf.shaka_packager_wrapper import (
    AdaptationSetLabel,
)
from streaming.models import BaseSong

ADAPTATION_SET_WITHOUT_LABEL = re.compile(
    r"(?P<start><AdaptationSet\b[^>]*>)(?P<body>(?:(?!<Label>|</AdaptationSet>).)*</AdaptationSet>)",
    re.DOTALL,
)


def add_missing_labels(manifest: str) -> str:
    def _add_label(match: re.Match[str]) -> str:
        label = (
            AdaptationSetLabel.LOSSLESS
            if 'codecs="flac"' in match["body"]
            else AdaptationSetLabel.LOSSY
        )
        return f"{match['start']}\n      <Label>{label}</Label>{match['body']}"

    return ADAPTATION_SET_WITHOUT_LABEL.sub(_add_label, manifest)


class Command(BaseCommand):
    """
    Songs packaged before the labels existed would lose their FLAC version in the player
    (see `AdaptationSetLabel`). This command adds the labels to their manifests, so the
    audio does not have to be encoded again. It is safe to run more than once.
    """

    help = "Add the lossless and lossy labels to DASH manifests that do not have them"

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Only count the manifests that need labels",
        )

    def handle(self, *args, **options):
        changed = 0
        missing = 0
        paths = BaseSong.objects.exclude(mpd="").values_list("mpd", flat=True)
        for path in paths.distinct():
            if not default_storage.exists(path):
                missing += 1
                continue
            with default_storage.open(path) as file:
                manifest = file.read().decode()
            labeled = add_missing_labels(manifest)
            if labeled == manifest:
                continue
            changed += 1
            if not options["dry_run"]:
                with default_storage.open(path, "wb") as file:
                    file.write(labeled.encode())

        action = "need labels" if options["dry_run"] else "got labels"
        self.stdout.write(f"{changed} manifests {action}, {missing} files not found")
