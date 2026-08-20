import datetime
from decimal import Decimal, ROUND_HALF_UP

from django.db import migrations, models


def convertir_monto_a_unibio(apps, schema_editor):
    PrecioPractica = apps.get_model('consultas', 'PrecioPractica')
    for precio in PrecioPractica.objects.all():
        valor = Decimal(precio.unibio or 0).quantize(Decimal('1'), rounding=ROUND_HALF_UP)
        precio.unibio = int(valor)
        precio.save(update_fields=['unibio'])


def crear_multiplicador_inicial(apps, schema_editor):
    MultiplicadorPrecio = apps.get_model('consultas', 'MultiplicadorPrecio')
    MultiplicadorPrecio.objects.get_or_create(
        vigencia_desde=datetime.date(1900, 1, 1),
        vigencia_hasta=None,
        defaults={
            'base': 1.0,
            'activo': True,
        },
    )


def eliminar_multiplicador_inicial(apps, schema_editor):
    MultiplicadorPrecio = apps.get_model('consultas', 'MultiplicadorPrecio')
    MultiplicadorPrecio.objects.filter(
        base=1.0,
        vigencia_desde=datetime.date(1900, 1, 1),
        vigencia_hasta=None,
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('consultas', '0005_precioconsulta_and_more'),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name='preciopractica',
            name='precio_practica_vigencia_valida',
        ),
        migrations.RemoveIndex(
            model_name='preciopractica',
            name='consultas_p_id_prac_16ccc9_idx',
        ),
        migrations.RenameField(
            model_name='preciopractica',
            old_name='monto',
            new_name='unibio',
        ),
        migrations.RunPython(convertir_monto_a_unibio, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='preciopractica',
            name='unibio',
            field=models.IntegerField(help_text='Unidad BIO de la práctica'),
        ),
        migrations.RemoveField(
            model_name='preciopractica',
            name='vigencia_desde',
        ),
        migrations.RemoveField(
            model_name='preciopractica',
            name='vigencia_hasta',
        ),
        migrations.AlterField(
            model_name='preciopractica',
            name='activo',
            field=models.BooleanField(default=True, help_text='Indica si esta práctica tiene precio activo'),
        ),
        migrations.AlterModelOptions(
            name='preciopractica',
            options={
                'ordering': ['practica'],
                'verbose_name': 'Precio de Práctica',
                'verbose_name_plural': 'Precios de Prácticas',
            },
        ),
        migrations.CreateModel(
            name='MultiplicadorPrecio',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('base', models.FloatField(help_text='Multiplicador base para calcular el precio de las prácticas')),
                ('vigencia_desde', models.DateField(help_text='Fecha desde la cual entra en vigencia el multiplicador')),
                ('vigencia_hasta', models.DateField(blank=True, help_text='Fecha hasta la cual está vigente el multiplicador', null=True)),
                ('activo', models.BooleanField(default=True, help_text='Indica si este multiplicador está activo')),
            ],
            options={
                'verbose_name': 'Multiplicador de Precio',
                'verbose_name_plural': 'Multiplicadores de Precios',
                'ordering': ['-vigencia_desde'],
            },
        ),
        migrations.AddIndex(
            model_name='preciopractica',
            index=models.Index(fields=['practica', 'activo'], name='consultas_pract_activo_idx'),
        ),
        migrations.AddIndex(
            model_name='multiplicadorprecio',
            index=models.Index(fields=['activo', 'vigencia_desde'], name='consultas_mult_actv_idx'),
        ),
        migrations.AddConstraint(
            model_name='multiplicadorprecio',
            constraint=models.CheckConstraint(
                check=(
                    models.Q(vigencia_hasta__isnull=True) |
                    models.Q(vigencia_hasta__gte=models.F('vigencia_desde'))
                ),
                name='multiplicador_precio_vigencia_valida',
            ),
        ),
        migrations.RunPython(crear_multiplicador_inicial, eliminar_multiplicador_inicial),
    ]
