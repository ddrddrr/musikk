from base.models import BaseModel
from django.contrib.contenttypes.fields import GenericRelation
from django.db import models, transaction
from utils.paths import deafult_image_path

from streaming.models.songs import BaseSong, CollectionSong


class CollectionType(models.TextChoices):
    PLAYLIST = "playlist", "Playlist"
    ALBUM = "album", "Album"
    HISTORY = "history", "History"
    LIKED = "liked", "Liked songs"


class CollectionQuerySet(models.QuerySet):
    def playlists(self):
        return self.filter(type=CollectionType.PLAYLIST)

    def albums(self):
        return self.filter(type=CollectionType.ALBUM)

    def histories(self):
        return self.filter(type=CollectionType.HISTORY)

    def liked(self):
        return self.filter(type=CollectionType.LIKED)

    def public(self):
        return self.filter(private=False)

    def published(self):
        return self.filter(draft=False)

    def public_or_authored_by(self, user):
        """
        Public collections, plus the private ones the user is credited on.
        Anonymous users get only the public ones. The credit check is an
        `Exists` subquery, so a collection with several credits comes back
        once.
        """
        if not user.is_authenticated:
            return self.public()
        credits_of_user = CollectionCredit.objects.filter(
            collection=models.OuterRef("pk"), author=user
        )
        return self.filter(models.Q(private=False) | models.Exists(credits_of_user))


CollectionManager = models.Manager.from_queryset(CollectionQuerySet)


class Collection(BaseModel):
    type = models.CharField(
        max_length=16,
        choices=CollectionType.choices,
        default=CollectionType.PLAYLIST,
    )

    base_songs = models.ManyToManyField(
        "streaming.BaseSong",
        through="streaming.CollectionSong",
    )
    title = models.CharField(max_length=128)
    description = models.TextField(max_length=512, blank=True, default="")
    image = models.ImageField(upload_to=deafult_image_path, null=True, blank=True)
    private = models.BooleanField(default=False)
    draft = models.BooleanField(default=False, db_index=True)

    authors = models.ManyToManyField(
        "users.BaseUser",
        through="streaming.CollectionCredit",
        related_name="collections",
    )

    publications = GenericRelation(
        "social.Publication",
        content_type_field="created_for_type",
        object_id_field="created_for_id",
    )

    objects = CollectionManager()

    def delete(self, using=None, keep_parents=False):
        """
        An album owns its songs, so deleting an album also deletes its songs
        and their audio files. The songs then leave every playlist, liked
        songs list and queue they were in. Other collections only link to
        songs, so their songs stay.
        """
        with transaction.atomic(using=using):
            if self.type == CollectionType.ALBUM:
                for song in self.base_songs.all():
                    song.delete()
            return super().delete(using, keep_parents)

    def ordered_songs(self) -> list[BaseSong]:
        return [
            sc.song
            for sc in (
                CollectionSong.objects.filter(collection=self)
                .order_by("position")
                .select_related("song")
            )
        ]

    class Meta:
        ordering = ("-date_added",)

    def __str__(self):
        return self.title


class CollectionCredit(BaseModel):
    collection = models.ForeignKey(
        Collection,
        on_delete=models.CASCADE,
        related_name="collection_credits",
    )
    author = models.ForeignKey(
        "users.BaseUser",
        null=True,
        on_delete=models.SET_NULL,
        related_name="collection_credits",
    )
    author_priority = models.IntegerField(
        default=0,
        help_text="Priority in which the authors will be displayed.",
    )

    class Meta:
        ordering = ("author_priority",)

    def __str__(self):
        return f"{self.collection}: {self.author}"
