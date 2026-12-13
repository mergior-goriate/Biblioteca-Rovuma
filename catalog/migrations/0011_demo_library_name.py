from django.db import migrations
from django.db.models import Value
from django.db.models.functions import Replace


DEMO_PDFS = (
    ("525a132d-e9e1-581b-bfe3-b61c6488dcf0",
     "740c54ff36d0d2af24a0749d3dfa622020d96c44c178d8ec8c0da557496fdf00",
     "0dda9cf66e344119058cd38ff3432d670f42adc6ec7d1551fd392d5085276c23"),
    ("f06dbd51-8630-5365-aedc-4cabde361e00",
     "c3d9c7eafc7db924b48b821912b67da9dc1acf780908ca18fffd8c25b93dfc75",
     "dc09f89d8491d0aeb32fc8d8304ca524437eaaaa58d58818a7855596d8c832cf"),
    ("3a78e025-dc55-59fb-a13c-2ec87f029502",
     "8792e7d27f3a39d9db63b8ca3b5df34de938081caf5a9b246dd8851caf89de49",
     "9e8704143af6517d7f7aefc50ba1d28297142950551ba1c57509d3c1606640de"),
)


def update_demo(apps, schema_editor, reverse=False):
    database = schema_editor.connection.alias
    works = apps.get_model("catalog", "Work").objects.using(database).filter(is_demo=True)
    versions = apps.get_model("documents", "Version").objects.using(database)
    indexes = apps.get_model("documents", "SearchText").objects.using(database)
    previous, current = "Biblioteca Rovuma", "Biblioteca Rovuma FC"
    if reverse:
        previous, current = current, previous
    works.filter(terms=f"Obra fictícia para testar a {previous}.").update(
        terms=f"Obra fictícia para testar a {current}."
    )
    for version_id, before, after in DEMO_PDFS:
        if reverse:
            before, after = after, before
        changed = versions.filter(pk=version_id, sha256=before, document__edition__work__is_demo=True).update(sha256=after)
        if changed:
            indexes.filter(version_id=version_id).update(
                text=Replace("text", Value(previous.upper() + " /"), Value(current.upper() + " /"))
            )


def revert_demo(apps, schema_editor):
    update_demo(apps, schema_editor, reverse=True)


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0010_scientificharvest_scientificrecord"),
        ("documents", "0004_usagecount"),
    ]

    operations = [migrations.RunPython(update_demo, revert_demo)]
