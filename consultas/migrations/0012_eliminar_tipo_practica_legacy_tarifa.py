from django.db import migrations


def eliminar_tipo_practica_legacy(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql':
        return

    with schema_editor.connection.cursor() as cursor:
        cursor.execute(
            """
            ALTER TABLE "consultas_tarifapractica"
            DROP COLUMN IF EXISTS "tipo_practica"
            """
        )


class Migration(migrations.Migration):

    dependencies = [
        ('consultas', '0011_reparar_tarifa_practica_categoria'),
    ]

    operations = [
        migrations.RunPython(
            eliminar_tipo_practica_legacy,
            migrations.RunPython.noop,
        ),
    ]
