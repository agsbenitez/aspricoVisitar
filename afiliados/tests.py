from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from .models import Afiliado, ObraSocial, AfiliadoHistorialObraSocial
import pandas as pd
from io import BytesIO

User = get_user_model()

class ImportarAfiliadosViewTest(TestCase):
    REQUIRED_COLUMNS = [
        'os_id', 'os_nombre', 'ben_id', 'numero', 'nombre',
        'tipodoc_co', 'nrodoc', 'cuil', 'sexo', 'edad',
        'nomplan', 'grupofliar', 'parentesco', 'loc_id',
        'localidad', 'codpostal', 'prov_nombr', 'telefono',
        'calle', 'fecha_alta', 'fecha_baja', 'sucursal',
        'cobrador', 'coberturae', 'patologias', 'deuda_fact',
        'subconveni', 'condiva_af', 'incapacida', 'plan_id',
        'ben_email', 'grupo_etar', 'tipoben_no', 'depben_nom',
        'estado_afi', 'observa', 'cuotas_deu', 'fechanac',
        'incluido'
    ]

    def setUp(self):
        self.user = User.objects.create_user(username='tester', password='password')
        self.client.force_login(self.user)

    def _make_row(self, **overrides):
        row = {col: '' for col in self.REQUIRED_COLUMNS}
        row.update({
            'os_id': 'OS1',
            'os_nombre': 'Obra Social 1',
            'ben_id': '1',
            'numero': '1',
            'nombre': 'Nombre Apellido',
            'tipodoc_co': 'DNI',
            'nrodoc': '10000001',
            'cuil': '20100000123',
            'sexo': 'M',
            'edad': '30',
            'nomplan': 'Plan A',
            'grupofliar': '1',
            'parentesco': 'Titular',
            'loc_id': '100',
            'localidad': 'Ciudad',
            'codpostal': '1000',
            'prov_nombr': 'Provincia',
            'telefono': '123456789',
            'calle': 'Calle Falsa 123',
            'fecha_alta': '2024-01-01',
            'fecha_baja': '',
            'sucursal': 'Central',
            'cobrador': 'Cob1',
            'coberturae': 'Completo',
            'patologias': '',
            'deuda_fact': '0',
            'subconveni': '',
            'condiva_af': '',
            'incapacida': 'No',
            'plan_id': 'P1',
            'ben_email': 'test@example.com',
            'grupo_etar': '',
            'tipoben_no': '',
            'depben_nom': '',
            'estado_afi': 'Activo',
            'observa': '',
            'cuotas_deu': '0',
            'fechanac': '1994-01-01',
            'incluido': 'Si'
        })
        row.update(overrides)
        return row

    def _build_excel_file(self, rows):
        df = pd.DataFrame(rows, columns=self.REQUIRED_COLUMNS)
        buffer = BytesIO()
        df.to_excel(buffer, index=False, engine='openpyxl')
        buffer.seek(0)
        return SimpleUploadedFile(
            'afiliados.xlsx',
            buffer.read(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )

    def test_import_crea_un_nuevo_afiliado_y_obra_social(self):
        archivo = self._build_excel_file([
            self._make_row(os_id='OS1', os_nombre='Obra Social 1', nrodoc='10000001')
        ])
        response = self.client.post(reverse('afiliados:importar_afiliados'), {'archivo_excel': archivo}, follow=True)

        self.assertEqual(response.status_code, 200)
        afiliado = Afiliado.objects.get(nrodoc='10000001')
        self.assertFalse(afiliado.baja)
        self.assertEqual(afiliado.obra_social.os_id, 'OS1')
        self.assertTrue(ObraSocial.objects.filter(os_id='OS1', activa=True).exists())

    def test_import_cambia_cobertura_y_crea_historial(self):
        os_old = ObraSocial.objects.create(
            os_id='OLD',
            os_nombre='Obra Social Vieja',
            activa=True,
            fecha_alta=timezone.now().date()
        )
        afiliado = Afiliado.objects.create(
            obra_social=os_old,
            ben_id='2',
            numero='2',
            nombre='Cambio Cobertura',
            tipodoc_co='DNI',
            nrodoc='20000002',
            cuil='20200000234',
            sexo='F',
            edad='40',
            nomplan='Plan B',
            grupofliar='1',
            parentesco='Titular',
            loc_id='101',
            localidad='Villa',
            codpostal='2000',
            prov_nombr='Provincia',
            telefono='987654321',
            calle='Av. Siempre Viva 742',
            fecha_alta='2023-01-01',
            fecha_baja='',
            sucursal='Norte',
            cobrador='Cob2',
            coberturae='Básico',
            patologias='',
            deuda_fact='0',
            subconveni='',
            condiva_af='',
            incapacida='No',
            plan_id='P2',
            ben_email='cobertura@example.com',
            grupo_etar='',
            tipoben_no='',
            depben_nom='',
            estado_afi='Activo',
            observa='',
            cuotas_deu='0',
            fechanac='1984-01-01',
            incluido='Si',
            baja=False
        )
        AfiliadoHistorialObraSocial.objects.create(
            afiliado=afiliado,
            obra_social=os_old,
            fecha_inicio=timezone.now().date(),
            fecha_fin=None
        )

        row = self._make_row(os_id='NEW', os_nombre='Obra Social Nueva', nrodoc='20000002', nombre='Cambio Cobertura')
        archivo = self._build_excel_file([row])
        response = self.client.post(reverse('afiliados:importar_afiliados'), {'archivo_excel': archivo}, follow=True)

        self.assertEqual(response.status_code, 200)
        afiliado.refresh_from_db()
        self.assertEqual(afiliado.obra_social.os_id, 'NEW')
        self.assertEqual(AfiliadoHistorialObraSocial.objects.filter(afiliado=afiliado).count(), 2)
        self.assertTrue(AfiliadoHistorialObraSocial.objects.filter(afiliado=afiliado, obra_social__os_id='NEW', fecha_fin__isnull=True).exists())
        self.assertTrue(AfiliadoHistorialObraSocial.objects.filter(afiliado=afiliado, obra_social=os_old, fecha_fin__isnull=False).exists())

    def test_import_afiliado_ausente_se_marca_baja(self):
        os_old = ObraSocial.objects.create(
            os_id='OS2',
            os_nombre='Obra Social 2',
            activa=True,
            fecha_alta=timezone.now().date()
        )
        afiliado = Afiliado.objects.create(
            obra_social=os_old,
            ben_id='3',
            numero='3',
            nombre='Ausente Test',
            tipodoc_co='DNI',
            nrodoc='30000003',
            cuil='20300000345',
            sexo='M',
            edad='25',
            nomplan='Plan C',
            grupofliar='1',
            parentesco='Titular',
            loc_id='102',
            localidad='Capital',
            codpostal='3000',
            prov_nombr='Provincia',
            telefono='111222333',
            calle='Calle Uno',
            fecha_alta='2024-02-01',
            fecha_baja='',
            sucursal='Este',
            cobrador='Cob3',
            coberturae='Completo',
            patologias='',
            deuda_fact='0',
            subconveni='',
            condiva_af='',
            incapacida='No',
            plan_id='P3',
            ben_email='ausente@example.com',
            grupo_etar='',
            tipoben_no='',
            depben_nom='',
            estado_afi='Activo',
            observa='',
            cuotas_deu='0',
            fechanac='1999-01-01',
            incluido='Si',
            baja=False
        )

        archivo = self._build_excel_file([
            self._make_row(os_id='OS1', os_nombre='Obra Social 1', nrodoc='10000001')
        ])
        response = self.client.post(reverse('afiliados:importar_afiliados'), {'archivo_excel': archivo}, follow=True)

        self.assertEqual(response.status_code, 200)
        afiliado.refresh_from_db()
        self.assertTrue(afiliado.baja)
        self.assertEqual(str(afiliado.fecha_baja), str(timezone.now().date()))

    def test_import_afiliado_dado_de_baja_reaparece(self):
        os_old = ObraSocial.objects.create(
            os_id='OS3',
            os_nombre='Obra Social 3',
            activa=False,
            fecha_alta=timezone.now().date(),
            fecha_baja=timezone.now().date()
        )
        afiliado = Afiliado.objects.create(
            obra_social=os_old,
            ben_id='4',
            numero='4',
            nombre='Reaparece Test',
            tipodoc_co='DNI',
            nrodoc='40000004',
            cuil='20400000456',
            sexo='F',
            edad='35',
            nomplan='Plan D',
            grupofliar='1',
            parentesco='Titular',
            loc_id='103',
            localidad='Localidad',
            codpostal='4000',
            prov_nombr='Provincia',
            telefono='444555666',
            calle='Calle Dos',
            fecha_alta='2023-03-01',
            fecha_baja='2024-04-01',
            sucursal='Oeste',
            cobrador='Cob4',
            coberturae='Básico',
            patologias='',
            deuda_fact='0',
            subconveni='',
            condiva_af='',
            incapacida='No',
            plan_id='P4',
            ben_email='reaparece@example.com',
            grupo_etar='',
            tipoben_no='',
            depben_nom='',
            estado_afi='Baja',
            observa='',
            cuotas_deu='0',
            fechanac='1990-01-01',
            incluido='Si',
            baja=True
        )

        archivo = self._build_excel_file([
            self._make_row(os_id='OS3', os_nombre='Obra Social 3', nrodoc='40000004', nombre='Reaparece Test')
        ])
        response = self.client.post(reverse('afiliados:importar_afiliados'), {'archivo_excel': archivo}, follow=True)

        self.assertEqual(response.status_code, 200)
        afiliado.refresh_from_db()
        self.assertFalse(afiliado.baja)
        self.assertIsNone(afiliado.fecha_baja)
        self.assertTrue(Afiliado.objects.filter(nrodoc='40000004', baja=False).exists())
