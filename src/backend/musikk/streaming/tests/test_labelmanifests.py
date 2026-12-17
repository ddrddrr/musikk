import shutil
import tempfile
from io import StringIO

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management import call_command
from django.test import TestCase, override_settings

from streaming.tests.factories import BaseSongFactory

MANIFEST = """<?xml version="1.0" encoding="UTF-8"?>
<MPD type="static">
  <Period id="0">
    <AdaptationSet id="0" contentType="audio">
      <Representation id="0" codecs="flac"/>
    </AdaptationSet>
    <AdaptationSet id="1" contentType="audio">
      <Representation id="1" codecs="mp4a.40.2"/>
      <Representation id="2" codecs="mp4a.40.2"/>
    </AdaptationSet>
  </Period>
</MPD>
"""

LABELED_MANIFEST = """<?xml version="1.0" encoding="UTF-8"?>
<MPD type="static">
  <Period id="0">
    <AdaptationSet id="0" contentType="audio">
      <Label>lossless</Label>
      <Representation id="0" codecs="flac"/>
    </AdaptationSet>
    <AdaptationSet id="1" contentType="audio">
      <Label>lossy</Label>
      <Representation id="1" codecs="mp4a.40.2"/>
      <Representation id="2" codecs="mp4a.40.2"/>
    </AdaptationSet>
  </Period>
</MPD>
"""


class LabelManifestsTest(TestCase):
    def setUp(self):
        self.media_root = tempfile.mkdtemp()
        self.override = override_settings(MEDIA_ROOT=self.media_root)
        self.override.enable()
        self.path = default_storage.save(
            "audio/song/manifest.mpd", ContentFile(MANIFEST.encode())
        )
        BaseSongFactory(mpd=self.path)

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.media_root, ignore_errors=True)

    def _run(self, *args: str) -> str:
        out = StringIO()
        call_command("labelmanifests", *args, stdout=out)
        return out.getvalue()

    def _manifest(self) -> str:
        with default_storage.open(self.path) as file:
            return file.read().decode()

    def test_adds_a_label_to_each_adaptation_set(self):
        output = self._run()

        self.assertEqual(self._manifest(), LABELED_MANIFEST)
        self.assertIn("1 manifests got labels", output)

    def test_second_run_changes_nothing(self):
        self._run()

        output = self._run()

        self.assertEqual(self._manifest(), LABELED_MANIFEST)
        self.assertIn("0 manifests got labels", output)

    def test_dry_run_only_counts(self):
        output = self._run("--dry-run")

        self.assertEqual(self._manifest(), MANIFEST)
        self.assertIn("1 manifests need labels", output)

    def test_missing_file_is_counted_and_skipped(self):
        BaseSongFactory(mpd="audio/gone/manifest.mpd")

        output = self._run()

        self.assertEqual(self._manifest(), LABELED_MANIFEST)
        self.assertIn("1 files not found", output)
