import csv
from datetime import date, datetime
from decimal import Decimal
from io import StringIO

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from afiliados.models import Afiliado, ObraSocial
from consultas.models import (
    CategoriaPractica,
    Consulta,
    Practica,
    PracticaConsulta,
    TarifaPractica,
)


User = get_user_model()


class ExportarConsultasCsvTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            username='estadisticas',
            password='password',
        )
        self.client.login(username='estadisticas', password='password')

        self.obra_social = ObraSocial.objects.create(
            os_id='OS-CSV',
            os_nombre='Obra Social CSV',
            activa=True,
            fecha_alta='2024-01-01',
        )
        self.afiliado = Afiliado.objects.create(
            obra_social=self.obra_social,
            ben_id='200',
            numero='200',
            nombre='Afiliado CSV',
            tipodoc_co='DNI',
            nrodoc='82000002',
            cuil='20820000223',
            sexo='F',
            edad='35',
            nomplan='Plan CSV',
            grupofliar='1',
            parentesco='Titular',
            loc_id='100',
            localidad='Ciudad',
            codpostal='1000',
            prov_nombr='Provincia',
            telefono='111222333',
            calle='Calle CSV 123',
            fecha_alta='2024-01-01',
            fecha_baja='',
            sucursal='Central',
            cobrador='Cob1',
            coberturae='Completo',
            patologias='',
            deuda_fact='0',
            subconveni='',
            condiva_af='',
            incapacida='No',
            plan_id='PCSV',
            ben_email='csv@example.com',
            grupo_etar='',
            tipoben_no='',
            depben_nom='',
            estado_afi='Activo',
            observa='',
            cuotas_deu='0',
            fechanac='1989-01-01',
            incluido='Si',
            baja=False,
        )

    def test_exportar_csv_incluye_valorizacion_de_practicas(self):
        categoria = CategoriaPractica.objects.create(nombre='Ecográfica')
        TarifaPractica.objects.create(
            categoria=categoria,
            tipo_tarifa=TarifaPractica.TIPO_TARIFA_HONORARIO,
            nombre='Galeno ecografía',
            valor=Decimal('80.00'),
            vigencia_desde=date(2024, 1, 1),
        )
        TarifaPractica.objects.create(
            categoria=categoria,
            tipo_tarifa=TarifaPractica.TIPO_TARIFA_GASTO,
            nombre='Gasto ecografía',
            valor=Decimal('20.00'),
            vigencia_desde=date(2024, 1, 1),
        )
        practica = Practica.objects.create(
            codPractica='ECOCSV',
            descripcion='Ecografía CSV',
            categoria=categoria,
            tipo_calculo=Practica.TIPO_CALCULO_NOMENCLADOR,
            cirujano=Decimal('2.00'),
            operatorio=Decimal('1.00'),
        )
        consulta = Consulta.objects.create(
            obra_social=self.obra_social,
            afiliado=self.afiliado,
            usuario=self.user,
            prestador='Prestador CSV',
            diagnostico='Diagnóstico CSV',
            tipo=Consulta.TIPO_PRACTICA,
        )
        fecha_emision = timezone.make_aware(datetime(2024, 1, 15, 10, 30))
        Consulta.objects.filter(pk=consulta.pk).update(fecha_emision=fecha_emision)
        consulta.refresh_from_db()
        PracticaConsulta.objects.create(
            consulta=consulta,
            practica=practica,
            cantidad=3,
        )

        response = self.client.get(
            reverse('estadisticas:exportar_csv'),
            {'inicio': '2024-01-01', 'fin': '2024-01-31'},
        )

        self.assertEqual(response.status_code, 200)
        contenido = response.content.decode('utf-8-sig')
        filas = list(csv.DictReader(StringIO(contenido), delimiter=';'))

        self.assertEqual(len(filas), 1)
        fila = filas[0]
        self.assertEqual(fila['Cód. Práctica'], 'ECOCSV')
        self.assertEqual(fila['Descripción Práctica'], 'Ecografía CSV')
        self.assertEqual(fila['Cantidad'], '3')
        self.assertEqual(fila['Honorarios'], '160.00')
        self.assertEqual(fila['Gastos'], '20.00')
        self.assertEqual(fila['Valor Unitario Práctica'], '180.00')
        self.assertEqual(fila['Valor Total Práctica'], '540.00')
