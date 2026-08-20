import django.utils.timezone
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('consultas', '0008_multiplicador_timestamp'),
    ]

    operations = [
        migrations.AddField(
            model_name='precioconsulta',
            name='timestamp',
            field=models.DateTimeField(
                auto_now=True,
                default=django.utils.timezone.now,
                help_text='Instante de creación o última modificación del precio de consulta',
            ),
            preserve_default=False,
        ),
        migrations.AlterField(
            model_name='precioconsulta',
            name='vigencia_desde',
            field=models.DateField(
                default=django.utils.timezone.localdate,
                help_text='Fecha desde la cual entra en vigencia el precio',
            ),
        ),
    ]
