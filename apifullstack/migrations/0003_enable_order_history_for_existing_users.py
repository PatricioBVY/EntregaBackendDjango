from django.db import migrations


def enable_order_history(apps, schema_editor):
    FarmaciaUser = apps.get_model('apifullstack', 'FarmaciaUser')
    database = schema_editor.connection.alias
    batch = []

    for user in FarmaciaUser.objects.using(database).all().iterator():
        permissions = user.permissions if isinstance(user.permissions, dict) else {}
        if permissions.get('ver-historial') is True:
            continue
        user.permissions = {**permissions, 'ver-historial': True}
        batch.append(user)
        if len(batch) == 500:
            FarmaciaUser.objects.using(database).bulk_update(batch, ['permissions'])
            batch.clear()

    if batch:
        FarmaciaUser.objects.using(database).bulk_update(batch, ['permissions'])


class Migration(migrations.Migration):

    dependencies = [
        ('apifullstack', '0002_order_cartitem_orderitem'),
    ]

    operations = [
        migrations.RunPython(enable_order_history, migrations.RunPython.noop),
    ]
