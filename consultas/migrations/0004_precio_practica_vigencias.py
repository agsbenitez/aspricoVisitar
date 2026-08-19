# Generated manually for moving Practica.precio to vigente price rows.

import datetime
from django.db import migrations, models
import django.db.models.deletion


def migrar_precios_actuales(apps, schema_editor):
    Practica = apps.get_model('consultas', 'Practica')
    PrecioPractica = apps.get_model('consultas', 'PrecioPractica')

    precios = []
    for practica in Practica.objects.exclude(precio__isnull=True):
        precios.append(
            PrecioPractica(
                practica_id=practica.id,
                vigencia_desde=datetime.date(1900, 1, 1),
                vigencia_hasta=None,
                monto=practica.precio,
                activo=True,
            )
        )

    if precios:
        PrecioPractica.objects.bulk_create(precios)


def restaurar_precios_en_practica(apps, schema_editor):
    Practica = apps.get_model('consultas', 'Practica')
    PrecioPractica = apps.get_model('consultas', 'PrecioPractica')

    for practica in Practica.objects.all():
        precio = (
            PrecioPractica.objects
            .filter(practica_id=practica.id, activo=True)
            .order_by('-vigencia_desde', '-id')
            .first()
        )
        if precio:
            practica.precio = precio.monto
            practica.save(update_fields=['precio'])


class Migration(migrations.Migration):

    dependencies = [
        ('consultas', '0003_alter_practicaconsulta_cantidad'),
    ]

    operations = [
        migrations.CreateModel(
            name='PrecioPractica',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('vigencia_desde', models.DateField(help_text='Fecha desde la cual entra en vigencia el precio')),
                ('vigencia_hasta', models.DateField(blank=True, help_text='Fecha hasta la cual está vigente el precio', null=True)),
                ('monto', models.DecimalField(decimal_places=2, help_text='Monto de la práctica para la vigencia indicada', max_digits=10)),
                ('activo', models.BooleanField(default=True, help_text='Indica si esta escala de precio está activa')),
                ('practica', models.ForeignKey(db_column='id_practica', help_text='Práctica asociada a esta escala de precio', on_delete=django.db.models.deletion.CASCADE, related_name='precios', to='consultas.practica')),
            ],
            options={
                'verbose_name': 'Precio de Práctica',
                'verbose_name_plural': 'Precios de Prácticas',
                'ordering': ['practica', '-vigencia_desde'],
            },
        ),
        migrations.AddIndex(
            model_name='preciopractica',
            index=models.Index(fields=['practica', 'activo', 'vigencia_desde'], name='consultas_p_id_prac_16ccc9_idx'),
        ),
        migrations.AddConstraint(
            model_name='preciopractica',
            constraint=models.CheckConstraint(check=models.Q(('vigencia_hasta__isnull', True), ('vigencia_hasta__gte', models.F('vigencia_desde')), _connector='OR'), name='precio_practica_vigencia_valida'),
        ),
        migrations.RunPython(migrar_precios_actuales, restaurar_precios_en_practica),
        migrations.RemoveField(
            model_name='practica',
            name='precio',
        ),
    ]
