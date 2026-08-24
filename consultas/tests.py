from django.test import TestCase, Client
from django.urls import reverse
from .forms import ConsultaForm
from .models import (
    CategoriaPractica,
    Consulta,
    MultiplicadorPrecio,
    Practica,
    PracticaConsulta,
    PrecioConsulta,
    PrecioPractica,
    TarifaPractica,
)
from afiliados.models import Afiliado, ObraSocial
from django.contrib.auth import get_user_model
from django.db.models.deletion import ProtectedError
from django.utils import timezone
from datetime import date, datetime
from decimal import Decimal

User = get_user_model()


class ConsultaFormBajaAfiliadoTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='tester', password='password')
        self.obra_social = ObraSocial.objects.create(
            os_id='OSX',
            os_nombre='Obra Social X',
            activa=True,
            fecha_alta='2024-01-01'
        )
        self.afiliado_baja = Afiliado.objects.create(
            obra_social=self.obra_social,
            ben_id='1',
            numero='1',
            nombre='Afiliado Baja',
            tipodoc_co='DNI',
            nrodoc='50000005',
            cuil='20500000567',
            sexo='M',
            edad='30',
            nomplan='Plan X',
            grupofliar='1',
            parentesco='Titular',
            loc_id='100',
            localidad='Ciudad',
            codpostal='1000',
            prov_nombr='Provincia',
            telefono='111222333',
            calle='Calle Baja 123',
            fecha_alta='2024-01-01',
            fecha_baja='2024-01-10',
            sucursal='Central',
            cobrador='Cob1',
            coberturae='Completo',
            patologias='',
            deuda_fact='0',
            subconveni='',
            condiva_af='',
            incapacida='No',
            plan_id='PX',
            ben_email='baja@example.com',
            grupo_etar='',
            tipoben_no='',
            depben_nom='',
            estado_afi='Baja',
            observa='',
            cuotas_deu='0',
            fechanac='1994-01-01',
            incluido='Si',
            baja=True
        )

    def test_form_validation_rechaza_afiliado_baja(self):
        form = ConsultaForm(data={
            'prestador': 'Dr. Test',
            'diagnostico': 'Consulta',
            'buscar_afiliado': 'Afiliado Baja',
            'afiliado_id': self.afiliado_baja.nrodoc,
        })
        self.assertFalse(form.is_valid())
        self.assertIn('El afiliado seleccionado está dado de baja', str(form.errors))


class SearchAfiliadosBajaTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.obra_social = ObraSocial.objects.create(
            os_id='OSY',
            os_nombre='Obra Social Y',
            activa=True,
            fecha_alta='2024-01-01'
        )
        Afiliado.objects.create(
            obra_social=self.obra_social,
            ben_id='2',
            numero='2',
            nombre='Afiliado Activo',
            tipodoc_co='DNI',
            nrodoc='60000006',
            cuil='20600000678',
            sexo='F',
            edad='25',
            nomplan='Plan Y',
            grupofliar='1',
            parentesco='Titular',
            loc_id='101',
            localidad='Localidad',
            codpostal='2000',
            prov_nombr='Provincia',
            telefono='222333444',
            calle='Calle Activo 123',
            fecha_alta='2024-01-01',
            fecha_baja='',
            sucursal='Este',
            cobrador='Cob2',
            coberturae='Completo',
            patologias='',
            deuda_fact='0',
            subconveni='',
            condiva_af='',
            incapacida='No',
            plan_id='PY',
            ben_email='activo@example.com',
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
        Afiliado.objects.create(
            obra_social=self.obra_social,
            ben_id='3',
            numero='3',
            nombre='Afiliado Baja',
            tipodoc_co='DNI',
            nrodoc='70000007',
            cuil='20700000789',
            sexo='M',
            edad='35',
            nomplan='Plan Z',
            grupofliar='1',
            parentesco='Titular',
            loc_id='102',
            localidad='Ciudad',
            codpostal='3000',
            prov_nombr='Provincia',
            telefono='333444555',
            calle='Calle Baja 456',
            fecha_alta='2024-01-01',
            fecha_baja='2024-02-01',
            sucursal='Oeste',
            cobrador='Cob3',
            coberturae='Básico',
            patologias='',
            deuda_fact='0',
            subconveni='',
            condiva_af='',
            incapacida='No',
            plan_id='PZ',
            ben_email='baja2@example.com',
            grupo_etar='',
            tipoben_no='',
            depben_nom='',
            estado_afi='Baja',
            observa='',
            cuotas_deu='0',
            fechanac='1989-01-01',
            incluido='Si',
            baja=True
        )

    def test_search_afiliados_excluye_afiliados_baja(self):
        response = self.client.get(reverse('consultas:ajax_buscar_afiliados'), {'q': 'Afiliado'})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('results', data)
        self.assertTrue(any(item['nrodoc'] == '60000006' for item in data['results']))
        self.assertFalse(any(item['nrodoc'] == '70000007' for item in data['results']))


class PrecioHistoricoTestMixin:
    def crear_obra_social(self):
        return ObraSocial.objects.create(
            os_id='OS-PRECIOS',
            os_nombre='Obra Social Precios',
            activa=True,
            fecha_alta='2024-01-01',
        )

    def crear_afiliado(self, obra_social):
        return Afiliado.objects.create(
            obra_social=obra_social,
            ben_id='100',
            numero='100',
            nombre='Afiliado Precios',
            tipodoc_co='DNI',
            nrodoc='81000001',
            cuil='20810000112',
            sexo='F',
            edad='40',
            nomplan='Plan Precios',
            grupofliar='1',
            parentesco='Titular',
            loc_id='100',
            localidad='Ciudad',
            codpostal='1000',
            prov_nombr='Provincia',
            telefono='111222333',
            calle='Calle 123',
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
            plan_id='PP',
            ben_email='precios@example.com',
            grupo_etar='',
            tipoben_no='',
            depben_nom='',
            estado_afi='Activo',
            observa='',
            cuotas_deu='0',
            fechanac='1984-01-01',
            incluido='Si',
            baja=False,
        )

    def crear_consulta(self, tipo, fecha_emision):
        obra_social = self.crear_obra_social()
        afiliado = self.crear_afiliado(obra_social)
        usuario = User.objects.create_user(username=f'user-{tipo}', password='password')
        consulta = Consulta.objects.create(
            obra_social=obra_social,
            afiliado=afiliado,
            usuario=usuario,
            prestador='Prestador Test',
            diagnostico='Diagnostico Test',
            tipo=tipo,
        )
        fecha_aware = timezone.make_aware(
            datetime.combine(fecha_emision, datetime.min.time())
        )
        Consulta.objects.filter(pk=consulta.pk).update(fecha_emision=fecha_aware)
        consulta.refresh_from_db()
        return consulta


class MultiplicadorPrecioTest(TestCase):
    def setUp(self):
        MultiplicadorPrecio.objects.update(vigencia_hasta=date(2023, 1, 1))

    def test_crear_nuevo_multiplicador_cierra_el_anterior_vigente(self):
        anterior = MultiplicadorPrecio.objects.create(
            base=2.0,
            vigencia_desde=date(2024, 1, 1),
        )

        nuevo = MultiplicadorPrecio.objects.create(
            base=3.0,
            vigencia_desde=date(2024, 2, 1),
        )

        anterior.refresh_from_db()
        self.assertEqual(anterior.vigencia_hasta, timezone.localdate())
        self.assertIsNone(nuevo.vigencia_hasta)

    def test_multiplicador_vigente_respeta_la_fecha_consultada(self):
        historico = MultiplicadorPrecio.objects.create(
            base=2.0,
            vigencia_desde=date(2024, 1, 1),
            vigencia_hasta=date(2024, 1, 31),
        )
        actual = MultiplicadorPrecio.objects.create(
            base=3.0,
            vigencia_desde=date(2024, 2, 1),
        )

        self.assertIsNone(MultiplicadorPrecio.multiplicador_vigente(date(2023, 12, 31)))
        self.assertEqual(
            MultiplicadorPrecio.multiplicador_vigente(date(2024, 1, 15)),
            historico,
        )
        self.assertEqual(
            MultiplicadorPrecio.multiplicador_vigente(date(2024, 2, 15)),
            actual,
        )

    def test_multiplicador_no_se_puede_eliminar(self):
        multiplicador = MultiplicadorPrecio.objects.create(
            base=2.0,
            vigencia_desde=date(2024, 1, 1),
        )

        with self.assertRaises(ProtectedError):
            multiplicador.delete()

        with self.assertRaises(ProtectedError):
            MultiplicadorPrecio.objects.filter(pk=multiplicador.pk).delete()


class PrecioConsultaTest(TestCase, PrecioHistoricoTestMixin):
    def test_crear_nuevo_precio_consulta_cierra_el_anterior_vigente(self):
        anterior = PrecioConsulta.objects.create(
            monto=Decimal('1000.00'),
            vigencia_desde=date(2024, 1, 1),
        )

        nuevo = PrecioConsulta.objects.create(
            monto=Decimal('1500.00'),
            vigencia_desde=date(2024, 2, 1),
        )

        anterior.refresh_from_db()
        self.assertEqual(anterior.vigencia_hasta, timezone.localdate())
        self.assertIsNone(nuevo.vigencia_hasta)

    def test_precio_consulta_vigente_respeta_la_fecha_consultada(self):
        historico = PrecioConsulta.objects.create(
            monto=Decimal('1000.00'),
            vigencia_desde=date(2024, 1, 1),
            vigencia_hasta=date(2024, 1, 31),
        )
        actual = PrecioConsulta.objects.create(
            monto=Decimal('1500.00'),
            vigencia_desde=date(2024, 2, 1),
        )

        self.assertIsNone(PrecioConsulta.precio_vigente(date(2023, 12, 31)))
        self.assertEqual(PrecioConsulta.precio_vigente(date(2024, 1, 15)), historico)
        self.assertEqual(PrecioConsulta.precio_vigente(date(2024, 2, 15)), actual)

    def test_precio_consulta_no_se_puede_eliminar(self):
        precio = PrecioConsulta.objects.create(
            monto=Decimal('1000.00'),
            vigencia_desde=date(2024, 1, 1),
        )

        with self.assertRaises(ProtectedError):
            precio.delete()

        with self.assertRaises(ProtectedError):
            PrecioConsulta.objects.filter(pk=precio.pk).delete()

    def test_valor_total_consulta_es_cero_si_no_hay_precio_para_la_fecha(self):
        PrecioConsulta.objects.create(
            monto=Decimal('1500.00'),
            vigencia_desde=date(2024, 2, 1),
        )
        consulta = self.crear_consulta(Consulta.TIPO_CONSULTA, date(2024, 1, 15))

        self.assertEqual(consulta.valor_total_consulta, 0)


class PrecioPracticaCalculoTest(TestCase, PrecioHistoricoTestMixin):
    def setUp(self):
        MultiplicadorPrecio.objects.update(vigencia_hasta=date(2023, 1, 1))

    def test_valor_total_practicas_usa_multiplicador_del_rango(self):
        MultiplicadorPrecio.objects.create(
            base=2.0,
            vigencia_desde=date(2024, 1, 1),
            vigencia_hasta=date(2024, 1, 31),
        )
        MultiplicadorPrecio.objects.create(
            base=3.0,
            vigencia_desde=date(2024, 2, 1),
        )
        categoria = CategoriaPractica.objects.create(nombre='Laboratorio')
        practica = Practica.objects.create(
            codPractica='LAB001',
            descripcion='Hemograma',
            categoria=categoria,
        )
        PrecioPractica.objects.create(practica=practica, unibio=10)
        consulta = self.crear_consulta(Consulta.TIPO_PRACTICA, date(2024, 1, 15))
        PracticaConsulta.objects.create(
            consulta=consulta,
            practica=practica,
            cantidad=2,
        )

        self.assertEqual(consulta.valor_total_practicas, Decimal('40.0'))

    def test_valor_total_practicas_es_cero_si_no_hay_multiplicador_para_la_fecha(self):
        MultiplicadorPrecio.objects.create(
            base=3.0,
            vigencia_desde=date(2024, 2, 1),
        )
        categoria = CategoriaPractica.objects.create(nombre='Imagenes')
        practica = Practica.objects.create(
            codPractica='IMG001',
            descripcion='Radiografia',
            categoria=categoria,
        )
        PrecioPractica.objects.create(practica=practica, unibio=10)
        consulta = self.crear_consulta(Consulta.TIPO_PRACTICA, date(2024, 1, 15))
        PracticaConsulta.objects.create(
            consulta=consulta,
            practica=practica,
            cantidad=2,
        )

        self.assertEqual(consulta.valor_total_practicas, Decimal('0.00'))


class TarifaPracticaTest(TestCase):
    def test_crear_nueva_tarifa_cierra_la_anterior_del_mismo_tipo(self):
        categoria = CategoriaPractica.objects.create(nombre='Quirúrgica')
        anterior = TarifaPractica.objects.create(
            categoria=categoria,
            tipo_tarifa=TarifaPractica.TIPO_TARIFA_HONORARIO,
            nombre='Galeno quirúrgico anterior',
            valor=Decimal('100.00'),
            vigencia_desde=date(2024, 1, 1),
        )

        nueva = TarifaPractica.objects.create(
            categoria=categoria,
            tipo_tarifa=TarifaPractica.TIPO_TARIFA_HONORARIO,
            nombre='Galeno quirúrgico nuevo',
            valor=Decimal('150.00'),
            vigencia_desde=date(2024, 2, 1),
        )

        anterior.refresh_from_db()
        self.assertEqual(anterior.vigencia_hasta, timezone.localdate())
        self.assertIsNone(nueva.vigencia_hasta)

    def test_tarifa_vigente_respeta_tipo_y_fecha(self):
        categoria = CategoriaPractica.objects.create(nombre='Ecográfica')
        historica = TarifaPractica.objects.create(
            categoria=categoria,
            tipo_tarifa=TarifaPractica.TIPO_TARIFA_GASTO,
            nombre='Gasto ecografía histórico',
            valor=Decimal('20.00'),
            vigencia_desde=date(2024, 1, 1),
            vigencia_hasta=date(2024, 1, 31),
        )
        actual = TarifaPractica.objects.create(
            categoria=categoria,
            tipo_tarifa=TarifaPractica.TIPO_TARIFA_GASTO,
            nombre='Gasto ecografía actual',
            valor=Decimal('30.00'),
            vigencia_desde=date(2024, 2, 1),
        )

        self.assertIsNone(
            TarifaPractica.tarifa_vigente(
                categoria,
                TarifaPractica.TIPO_TARIFA_GASTO,
                date(2023, 12, 31),
            )
        )
        self.assertEqual(
            TarifaPractica.tarifa_vigente(
                categoria,
                TarifaPractica.TIPO_TARIFA_GASTO,
                date(2024, 1, 15),
            ),
            historica,
        )
        self.assertEqual(
            TarifaPractica.tarifa_vigente(
                categoria,
                TarifaPractica.TIPO_TARIFA_GASTO,
                date(2024, 2, 15),
            ),
            actual,
        )

    def test_tarifa_no_se_puede_eliminar(self):
        categoria = CategoriaPractica.objects.create(nombre='Común')
        tarifa = TarifaPractica.objects.create(
            categoria=categoria,
            tipo_tarifa=TarifaPractica.TIPO_TARIFA_HONORARIO,
            nombre='Galeno práctica',
            valor=Decimal('10.00'),
            vigencia_desde=date(2024, 1, 1),
        )

        with self.assertRaises(ProtectedError):
            tarifa.delete()

        with self.assertRaises(ProtectedError):
            TarifaPractica.objects.filter(pk=tarifa.pk).delete()


class PracticaNomencladorCalculoTest(TestCase, PrecioHistoricoTestMixin):
    def test_practica_quirurgica_calcula_honorarios_gastos_y_total(self):
        categoria = CategoriaPractica.objects.create(nombre='Quirúrgica')
        TarifaPractica.objects.create(
            categoria=categoria,
            tipo_tarifa=TarifaPractica.TIPO_TARIFA_HONORARIO,
            nombre='Galeno quirúrgico',
            valor=Decimal('100.00'),
            vigencia_desde=date(2024, 1, 1),
        )
        TarifaPractica.objects.create(
            categoria=categoria,
            tipo_tarifa=TarifaPractica.TIPO_TARIFA_GASTO,
            nombre='Gasto quirúrgico',
            valor=Decimal('50.00'),
            vigencia_desde=date(2024, 1, 1),
        )
        practica = Practica.objects.create(
            codPractica='QUI001',
            descripcion='Cirugía test',
            categoria=categoria,
            tipo_calculo=Practica.TIPO_CALCULO_NOMENCLADOR,
            cirujano=Decimal('2.00'),
            ayudante=Decimal('1.00'),
            anestesista=Decimal('1.50'),
            operatorio=Decimal('3.00'),
            anestesia=Decimal('1.00'),
            instrumento=Decimal('2.00'),
        )

        self.assertEqual(practica.honorarios_calculados(date(2024, 1, 15)), Decimal('450.0000'))
        self.assertEqual(practica.gastos_calculados(date(2024, 1, 15)), Decimal('300.0000'))
        self.assertEqual(practica.monto_calculado(date(2024, 1, 15)), Decimal('750.0000'))

    def test_valor_total_bono_usa_calculo_nomenclador_por_cantidad(self):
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
            codPractica='ECO001',
            descripcion='Ecografía test',
            categoria=categoria,
            tipo_calculo=Practica.TIPO_CALCULO_NOMENCLADOR,
            cirujano=Decimal('2.00'),
            operatorio=Decimal('1.00'),
        )
        consulta = self.crear_consulta(Consulta.TIPO_PRACTICA, date(2024, 1, 15))
        PracticaConsulta.objects.create(
            consulta=consulta,
            practica=practica,
            cantidad=3,
        )

        self.assertEqual(consulta.valor_total_practicas, Decimal('540.0000'))
