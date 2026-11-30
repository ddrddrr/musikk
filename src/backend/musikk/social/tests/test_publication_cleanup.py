from django.contrib.contenttypes.fields import GenericRelation
from django.test import SimpleTestCase, TestCase
from streaming.tests.factories import BaseSongFactory, CollectionFactory

from social.api.v1.tests.factories import ChatFactory, PublicationFactory
from social.models import Publication
from social.publication_access_policies import PUBLICATION_ACCESS_POLICY_BY_MODEL


def _deletes_its_publications(model) -> bool:
    for field in model._meta.private_fields:
        if (
            isinstance(field, GenericRelation)
            and field.related_model is Publication
            and field.object_id_field_name == "created_for_id"
        ):
            return True
    return False


class TestPublicationTargetModels(SimpleTestCase):
    def test_every_created_for_model_has_a_generic_relation(self):
        """
        Without the relation, deleting the object leaves its publications
        pointing to nothing, so a new kind of target must not forget it.
        """
        for model in PUBLICATION_ACCESS_POLICY_BY_MODEL:
            with self.subTest(model=model.__name__):
                self.assertTrue(_deletes_its_publications(model))


class TestPublicationCleanupOnDelete(TestCase):
    def _assert_attachment_cleared(self, message):
        message.refresh_from_db()
        self.assertIsNone(message.attachment_type)
        self.assertIsNone(message.attachment_id)

    def test_deleting_a_playlist_deletes_its_comments_and_clears_its_attachments(
        self,
    ):
        playlist = CollectionFactory(type="playlist", songs__songs_count=0)
        other_playlist = CollectionFactory(type="playlist", songs__songs_count=0)
        comment = PublicationFactory(created_for_object=playlist)
        reply = PublicationFactory(parent=comment, created_for_object=playlist)
        chat = ChatFactory()
        message = PublicationFactory(
            created_for_object=chat, attachment_object=playlist
        )
        other_message = PublicationFactory(
            created_for_object=chat, attachment_object=other_playlist
        )

        playlist.delete()

        self.assertFalse(
            Publication.objects.filter(pk__in=[comment.pk, reply.pk]).exists()
        )
        self._assert_attachment_cleared(message)
        other_message.refresh_from_db()
        self.assertEqual(other_message.attachment_object, other_playlist)

    def test_deleting_an_album_deletes_all_its_comments_and_clears_song_attachments(
        self,
    ):
        song = BaseSongFactory()
        album = CollectionFactory(type="album", songs=[song])
        playlist = CollectionFactory(type="playlist", songs=[song])
        album_comment = PublicationFactory(created_for_object=album)
        song_comment = PublicationFactory(created_for_object=song)
        chat = ChatFactory()
        messages = [
            PublicationFactory(created_for_object=chat, attachment_object=entry)
            for entry in (album.collectionsongs.get(), playlist.collectionsongs.get())
        ]

        album.delete()

        self.assertFalse(
            Publication.objects.filter(
                pk__in=[album_comment.pk, song_comment.pk]
            ).exists()
        )
        for message in messages:
            with self.subTest(message=message.pk):
                self._assert_attachment_cleared(message)

    def test_removing_a_song_from_a_playlist_clears_its_attachments(self):
        playlist = CollectionFactory(type="playlist", songs__songs_count=1)
        entry = playlist.collectionsongs.get()
        message = PublicationFactory(
            created_for_object=ChatFactory(), attachment_object=entry
        )

        entry.delete()

        self._assert_attachment_cleared(message)
        self.assertTrue(Publication.objects.filter(pk=message.pk).exists())
