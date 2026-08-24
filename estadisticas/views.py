# 1. Standard Library Imports (Librerías nativas de Python)
import csv
import json
from decimal import Decimal

# 2. Related Third Party Imports (Librerías de Django / Externas)
from django.db.models import Count
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.auth.decorators import login_required, user_passes_test
from django.http import HttpResponse
from django.utils import timezone
from django.utils.timezone import make_aware, datetime
from django.shortcuts import render
from django.views.generic import View

# 3. Local Application Imports (Tus modelos y formularios)
from .forms import FiltroEstadisticasForm
from consultas.models import Consulta, PracticaConsulta

def es_administrador(user):
    return user.is_authenticated and (user.is_superuser or user.is_staff)


def obtener_rango_fechas_aware(fecha_inicio, fecha_fin):
    """
    Recibe objetos date y devuelve objetos datetime 'aware' 
    ajustados al inicio y fin del día en la zona horaria local.
    """
    # Combinamos la fecha con la hora mínima (00:00:00) y máxima (23:59:59)
    dt_inicio = make_aware(datetime.combine(fecha_inicio, datetime.min.time()))
    dt_fin = make_aware(datetime.combine(fecha_fin, datetime.max.time()))
    
    return dt_inicio, dt_fin


def obtener_precio_practica_en_fecha(practica):
    precios = sorted(
        practica.precios.all(),
        key=lambda precio: precio.id,
        reverse=True,
    )
    for precio in precios:
        if precio.activo:
            return precio
    return None


def obtener_monto_practica_en_fecha(practica, fecha):
    return practica.monto_calculado(fecha)


def formatear_decimal_csv(valor):
    return f"{valor:.2f}" if valor is not None else "0.00"

@login_required
def exportar_consultas_csv(request):
    # 1. Obtenemos las fechas de la URL (o usamos las del mes actual por defecto)
    inicio_str = request.GET.get('inicio')
    fin_str = request.GET.get('fin')
    
    # Lógica de fechas (reutilizando tu configuración de Buenos Aires)
    if inicio_str and fin_str:
        fecha_inicio = datetime.strptime(inicio_str, '%Y-%m-%d').date()
        fecha_fin = datetime.strptime(fin_str, '%Y-%m-%d').date()
    else:
        hoy = datetime.now().date()
        fecha_inicio = hoy.replace(day=1)
        fecha_fin = hoy

    dt_inicio, dt_fin = obtener_rango_fechas_aware(fecha_inicio, fecha_fin)

    # 2. Preparamos el Response
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="reporte_detallado_{inicio_str}.csv"'
    response.write(u'\ufeff'.encode('utf8'))
    
    writer = csv.writer(response, delimiter=';')

    # Agregamos columnas de Cód. Práctica, Descripción, Cantidad y valorización
    writer.writerow([
        'Nro Orden', 'Fecha Emisión', 'Tipo', 'Afiliado', 
        'Obra Social', 'Usuario', 'Cód. Práctica', 
        'Descripción Práctica', 'Cantidad', 'Honorarios',
        'Gastos', 'Valor Unitario Práctica', 'Valor Total Práctica',
        'Diagnóstico'
    ])

    # Optimizamos la consulta con prefetch_related para las prácticas
    consultas = Consulta.objects.filter(
        fecha_emision__range=(dt_inicio, dt_fin)
    ).select_related(
        'afiliado',
        'obra_social',
        'usuario',
    ).prefetch_related(
        'practicas_consulta__practica__categoria',
        'practicas_consulta__practica__precios',
    )

    for c in consultas:
        detalles = c.practicas_consulta.all()
        
        if detalles.exists():
            # Si tiene prácticas, creamos una fila por cada una
            for detalle in detalles:
                fecha_bono = c.fecha_emision.date()
                honorarios = detalle.practica.honorarios_calculados(fecha_bono)
                gastos = detalle.practica.gastos_calculados(fecha_bono)
                valor_unitario = detalle.practica.monto_calculado(fecha_bono)
                valor_total = valor_unitario * detalle.cantidad

                writer.writerow([
                    c.nro_de_orden,
                    c.fecha_emision.strftime('%d/%m/%Y %H:%M'),
                    c.get_tipo_display(),
                    c.afiliado.nombre,
                    c.obra_social.os_nombre,
                    c.usuario.username,
                    detalle.practica.codPractica, # Código de la práctica
                    detalle.practica.descripcion,  # Nombre de la práctica
                    detalle.cantidad,              # Cantidad solicitada
                    formatear_decimal_csv(honorarios),
                    formatear_decimal_csv(gastos),
                    formatear_decimal_csv(valor_unitario),
                    formatear_decimal_csv(valor_total),
                    c.diagnostico
                ])
        else:
            # Si es una consulta médica simple (sin prácticas detalladas)
            writer.writerow([
                c.nro_de_orden,
                c.fecha_emision.strftime('%d/%m/%Y %H:%M'),
                c.get_tipo_display(),
                c.afiliado.nombre,
                c.obra_social.os_nombre,
                c.usuario.username,
                'N/A', 'CONSULTA MÉDICA', 1,
                '0.00', '0.00',
                formatear_decimal_csv(c.valor_total_consulta or Decimal('0.00')),
                formatear_decimal_csv(c.valor_total_consulta or Decimal('0.00')),
                c.diagnostico
            ])

    return response

class DashboardView(LoginRequiredMixin, UserPassesTestMixin, View):
    template_name = 'estadisticas/dashboard.html'

    # Esta función determina si el usuario tiene permiso
    def test_func(self):
        # Retorna True si es superusuario o staff
        return self.request.user.is_superuser or self.request.user.is_staff

    def get_context_data(self, fecha_inicio, fecha_fin):
        """Método auxiliar para centralizar las consultas"""
        # Ajustamos fecha_fin para que incluya todo el día (hasta las 23:59:59)
        dt_inicio, dt_fin = obtener_rango_fechas_aware(fecha_inicio, fecha_fin)
        #fin_del_dia = timezone.datetime.combine(fecha_fin, timezone.datetime.max.time())
        
        context = {}
        # 1. Totales
        consultas_qs = Consulta.objects.filter(
            fecha_emision__range=(dt_inicio, dt_fin)
        ).select_related('afiliado', 'obra_social', 'usuario').prefetch_related('practicas_consulta__practica')

        bonos_consulta_qs = consultas_qs.filter(tipo='consulta')
        bonos_practica_qs = consultas_qs.filter(tipo='practica')

        context['cant_consultas'] = bonos_consulta_qs.count()
        context['cant_practicas'] = bonos_practica_qs.count()
        context['cant_total'] = context['cant_consultas'] + context['cant_practicas']
        context['valor_consultas'] = sum(
            (bono.valor_total_consulta or Decimal('0.00'))
            for bono in bonos_consulta_qs
        )
        context['valor_practicas'] = sum(
            (bono.valor_total_practicas or Decimal('0.00'))
            for bono in bonos_practica_qs
        )
        context['valor_total_bonos'] = context['valor_consultas'] + context['valor_practicas']
        context['detalle_consultas_medicas'] = [
            {
                'nro_de_orden': bono.nro_de_orden,
                'fecha_emision': bono.fecha_emision,
                'afiliado': bono.afiliado.nombre,
                'obra_social': bono.obra_social.os_nombre,
                'usuario': bono.usuario.username,
                'valor': bono.valor_total_consulta or Decimal('0.00'),
            }
            for bono in bonos_consulta_qs
        ]
        context['detalle_bonos_practicas'] = [
            {
                'nro_de_orden': bono.nro_de_orden,
                'fecha_emision': bono.fecha_emision,
                'afiliado': bono.afiliado.nombre,
                'obra_social': bono.obra_social.os_nombre,
                'usuario': bono.usuario.username,
                'cantidad_practicas': sum(
                    item.cantidad for item in bono.practicas_consulta.all()
                ),
                'valor': bono.valor_total_practicas or Decimal('0.00'),
            }
            for bono in bonos_practica_qs
        ]
        
        # 2. Ranking Prácticas
        ranking_p_qs = PracticaConsulta.objects.filter(
            consulta__fecha_emision__range=(dt_inicio, dt_fin)
        ).values('practica__descripcion').annotate(total=Count('pk')).order_by('-total')[:10]

        # 3. Ranking Usuarios
        # Intenta esto en views.py para probar:
        ranking_u_qs = (
        consultas_qs.values('usuario__username')
        .annotate(total=Count('pk')) 
        .order_by('-total')
        )

        #4. Ranking de Prácticas para la tabla
        items_practica = (
            PracticaConsulta.objects
            .filter(consulta__in=consultas_qs)
            .select_related('consulta', 'practica')
            .prefetch_related('practica__precios')
        )

        ranking_practicas = {}
        for item in items_practica:
            practica = item.practica
            fecha_bono = item.consulta.fecha_emision.date()
            monto_item = obtener_monto_practica_en_fecha(practica, fecha_bono) * item.cantidad

            datos = ranking_practicas.setdefault(
                practica.id,
                {
                    'practica__descripcion': practica.descripcion,
                    'practica__codPractica': practica.codPractica,
                    'total': 0,
                    'monto_total': Decimal('0.00'),
                }
            )
            datos['total'] += 1
            datos['monto_total'] += monto_item

        context['ranking_practicas_tabla'] = sorted(
            ranking_practicas.values(),
            key=lambda item: item['total'],
            reverse=True,
        )[:10]

        # --- CONVERSIÓN A JSON PARA JS ---
        context['labels_practicas'] = json.dumps([item['practica__descripcion'] for item in ranking_p_qs])
        context['data_practicas'] = json.dumps([item['total'] for item in ranking_p_qs])

        context['labels_usuarios'] = json.dumps([item['usuario__username'] for item in ranking_u_qs])
        context['data_usuarios'] = json.dumps([item['total'] for item in ranking_u_qs])
        
        context['fecha_inicio'] = dt_inicio
        context['fecha_fin'] = dt_fin

        print(f"DEBUG: Total de consultas en este rango: {consultas_qs.count()}")
        print(f"DEBUG: Consultas con usuario asignado: {consultas_qs.exclude(usuario=None).count()}")
        return context

    def get(self, request):
        # Rango inicial: desde el primer día del mes actual
        hoy = timezone.now().date()
        inicio = hoy.replace(day=1)
        
        form = FiltroEstadisticasForm(initial={'fecha_inicio': inicio, 'fecha_fin': hoy})
        context = self.get_context_data(inicio, hoy)
        context['form'] = form
        return render(request, self.template_name, context)

    def post(self, request):
        form = FiltroEstadisticasForm(request.POST)
        if form.is_valid():
            inicio = form.cleaned_data['fecha_inicio']
            fin = form.cleaned_data['fecha_fin']
            context = self.get_context_data(inicio, fin)
        else:
            # Si hay error, volvemos a valores por defecto
            hoy = timezone.now().date()
            inicio = hoy.replace(day=1)
            context = self.get_context_data(inicio, hoy)
        
        context['form'] = form
        return render(request, self.template_name, context)
