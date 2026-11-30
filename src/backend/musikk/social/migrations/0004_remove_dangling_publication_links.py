from django.db import migrations


def remove_dangling_publication_links(apps, schema_editor):
    """
    Before the cleanup on delete existed, deleting an object left the
    publications that point to it. Comments on a deleted object have no page
    to show on, so they are deleted. A message whose attachment is gone keeps
    its text and loses only the attachment.
    """
    Publication = apps.get_model("social", "Publication")
    ContentType = apps.get_model("contenttypes", "ContentType")

    created_for_types = ContentType.objects.filter(
        pk__in=Publication.objects.values("created_for_type")
    )
    for content_type in created_for_types:
        Publication.objects.filter(created_for_type=content_type).exclude(
            created_for_id__in=_existing_ids(apps, content_type)
        ).delete()

    attachment_types = ContentType.objects.filter(
        pk__in=Publication.objects.values("attachment_type")
    )
    for content_type in attachment_types:
        Publication.objects.filter(attachment_type=content_type).exclude(
            attachment_id__in=_existing_ids(apps, content_type)
        ).update(attachment_type=None, attachment_id=None)


def _existing_ids(apps, content_type):
    model = apps.get_model(content_type.app_label, content_type.model)
    return model.objects.values("pk")


class Migration(migrations.Migration):
    """
    Depends on the apps whose models publications point to, and on
    notifications, whose rows are deleted together with a publication.
    """

    dependencies = [
        ("contenttypes", "0002_remove_content_type_name"),
        ("notifications", "0003_initial"),
        ("social", "0003_publication_created_for_index"),
        ("streaming", "0007_collectionsong_operation_id"),
        ("users", "0002_baseuser_loudness_normalization"),
    ]

    operations = [
        migrations.RunPython(
            remove_dangling_publication_links, migrations.RunPython.noop
        ),
    ]
