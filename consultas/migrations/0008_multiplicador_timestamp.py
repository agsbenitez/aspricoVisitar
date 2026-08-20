import django.utils.timezone
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('consultas', '0007_alter_preciopractica_unibio'),
    ]

    operations = [
        migrations.AddField(
            model_name='multiplicadorprecio',
            name='timestamp',
            field=models.DateTimeField(
                auto_now=True,
                default=django.utils.timezone.now,
                help_text='Instante de creación o última modificación del multiplicador',
            ),
            preserve_default=False,
        ),
        migrations.AlterField(
            model_name='multiplicadorprecio',
            name='vigencia_desde',
            field=models.DateField(
                default=django.utils.timezone.localdate,
                help_text='Fecha desde la cual entra en vigencia el multiplicador',
            ),
        ),
    ]
