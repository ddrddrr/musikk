import re
import shutil
import tempfile
import uuid
from pathlib import Path

from django.core.files.storage import default_storage
from django.test import TestCase, override_settings
from utils.storage import delete_django_storage_dir

from streaming.audio.ffmpeg_conf.converters import (
    AAC_320_CONVERTER,
    FLAC_CONVERTER,
    ConvertedFile,
)
from streaming.audio.shaka_packager_conf.shaka_packager_wrapper import (
    ManifestType,
    ShakaPackagerMPDAndM3U8,
)


# TODO: mark as integration
class TestShakaPackagerWrapper(TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.tmp_media_dir = tempfile.mkdtemp()

        cls.override = override_settings(
            DEFAULT_FILE_STORAGE="django.core.files.storage.FileSystemStorage",
            MEDIA_ROOT=cls.tmp_media_dir,
        )
        cls.override.enable()

        tests_dir = Path(__file__).parent
        cls.flac_mp4 = (
            tests_dir / "data" / "flac-None-7d83054b539f4e1ebfa772d2d609b0a0.mp4"
        )
        cls.aac_320_mp4 = (
            tests_dir / "data" / "libfdk_aac-320-080c93c30bcd48c2accef375dac2fc68.mp4"
        )

        assert cls.flac_mp4.exists(), f"Test input file not found: {cls.flac_mp4}"
        assert cls.aac_320_mp4.exists(), f"Test input file not found: {cls.aac_320_mp4}"

        cls.flac_file = ConvertedFile(path=str(cls.flac_mp4), converter=FLAC_CONVERTER)
        cls.aac_320_file = ConvertedFile(
            path=str(cls.aac_320_mp4), converter=AAC_320_CONVERTER
        )

    def test_package_flac_success(self):
        storage_subdir = uuid.uuid4().hex

        result = ShakaPackagerMPDAndM3U8.package_audio_files(
            converted_files=[self.flac_file], storage_dir=storage_subdir
        )

        self.assertIn(ManifestType.MPD, result.manifests)
        self.assertIn(ManifestType.M3U8, result.manifests)
        self.assertTrue(
            default_storage.exists(result.manifests[ManifestType.MPD]),
            "MPD manifest was not saved to storage",
        )
        self.assertTrue(
            default_storage.exists(result.manifests[ManifestType.M3U8]),
            "HLS master playlist was not saved to storage",
        )

        delete_django_storage_dir(storage_subdir)

    def test_package_multiple_success(self):
        storage_subdir = uuid.uuid4().hex

        result = ShakaPackagerMPDAndM3U8.package_audio_files(
            converted_files=[self.flac_file, self.aac_320_file],
            storage_dir=storage_subdir,
        )

        self.assertIn(ManifestType.MPD, result.manifests)
        self.assertIn(ManifestType.M3U8, result.manifests)
        self.assertTrue(default_storage.exists(result.manifests[ManifestType.MPD]))
        self.assertTrue(default_storage.exists(result.manifests[ManifestType.M3U8]))

        delete_django_storage_dir(storage_subdir)

    def test_flac_and_aac_get_different_labels(self):
        storage_subdir = uuid.uuid4().hex

        result = ShakaPackagerMPDAndM3U8.package_audio_files(
            converted_files=[self.flac_file, self.aac_320_file],
            storage_dir=storage_subdir,
        )

        with default_storage.open(result.manifests[ManifestType.MPD]) as f:
            manifest = f.read().decode()
        labels_by_codec = {
            codec: label
            for label, codec in re.findall(
                r'<Label>(\w+)</Label>.*?codecs="(\w+)', manifest, re.DOTALL
            )
        }
        self.assertEqual(labels_by_codec, {"flac": "lossless", "mp4a": "lossy"})

        delete_django_storage_dir(storage_subdir)

    @classmethod
    def tearDownClass(cls):
        cls.override.disable()
        shutil.rmtree(cls.tmp_media_dir)
        super().tearDownClass()
