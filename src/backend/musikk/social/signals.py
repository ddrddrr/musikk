from django.contrib.contenttypes.models import ContentType
from django.db.models.signals import pre_delete

from social.api.v1.type_model_maps import ATTACHMENT_RESOLVER
from social.models import Publication


def clear_attachments_of_deleted_object(sender, instance, using, **kwargs):
    """
    A generic link has no `on_delete`, and a `GenericRelation` would delete
    the messages that attached the object. So the attachment is cleared and
    the message stays. Django also sends this signal for rows that a cascade
    deletes, such as the playlist entries of a deleted song.
    """
    Publication.objects.using(using).filter(
        attachment_type=ContentType.objects.db_manager(using).get_for_model(sender),
        attachment_id=instance.pk,
    ).update(attachment_type=None, attachment_id=None)


for attachable_model in ATTACHMENT_RESOLVER.type_model_map.values():
    pre_delete.connect(clear_attachments_of_deleted_object, sender=attachable_model)
