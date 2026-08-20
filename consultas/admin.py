from django.contrib import admin
from .models import (
    Consulta,
    Practica,
    PracticaConsulta,
    CategoriaPractica,
    PrecioConsulta,
    PrecioPractica,
    MultiplicadorPrecio,
)

@admin.register(Consulta)
class ConsultaAdmin(admin.ModelAdmin):
    list_display = ['nro_de_orden', 'afiliado_nombre', 'obra_social_nombre', 'codigo_seguridad', 
                   'prestador','diagnostico', 'fecha_emision',
                    'fecha_prestacion', 'activo', 'tipo', 'mostrar_valor_total']
    list_filter = ['activo', 'tipo', 'fecha_emision', 'fecha_prestacion', 'usuario']
    search_fields = ['nro_de_orden', 'afiliado__nombre', 'afiliado__cuil', 
                    'obra_social__os_nombre', 'prestador']
    date_hierarchy = 'fecha_emision'
    readonly_fields = ['nro_de_orden', 'fecha_emision', 'mostrar_valor_total']
    list_per_page = 20
    list_editable = ['activo']  # Permite cambiar el estado directamente desde la lista

    fieldsets = [
        ('Información Principal', {
            'fields': [
                'obra_social', 'afiliado', 'prestador',
                'diagnostico', 'activo', 'tipo'
            ]
        }),
        ('Fechas', {
            'fields': [
                'fecha_prestacion'
            ]
        }),
        ('Información del Sistema', {
            'fields': [
                'nro_de_orden', 'fecha_emision', 'usuario'
            ]
        })
    ]

    def afiliado_nombre(self, obj):
        return obj.afiliado_nombre
    afiliado_nombre.short_description = 'Afiliado'

    def obra_social_nombre(self, obj):
        return obj.obra_social_nombre
    obra_social_nombre.short_description = 'Obra Social'

    def mostrar_valor_total(self, obj):
        """
        Llama a la propiedad valor_total_bono y aplica formato de moneda.
        """
        total = obj.valor_total_bono
        
        if total is None or total == 0.00:
             # Retorna un guion o 'N/A' si no aplica (ej. si es Bono de Consulta)
             return "-" 
        
        # Formato básico de moneda con dos decimales y separador de miles (,)
        return f"${total:,.2f}"

    # Asigna un nombre legible a la columna en el Admin
    mostrar_valor_total.short_description = "Valor Total Bono"


@admin.register(PrecioConsulta)
class PrecioConsultaAdmin(admin.ModelAdmin):
    list_display = ['vigencia_desde', 'vigencia_hasta', 'monto', 'activo', 'timestamp']
    list_filter = ['activo', 'vigencia_desde', 'vigencia_hasta']
    readonly_fields = ['timestamp']
    list_per_page = 20

    def has_delete_permission(self, request, obj=None):
        return False


class PrecioPracticaInline(admin.TabularInline):
    model = PrecioPractica
    extra = 0
    fields = ['unibio', 'activo']


@admin.register(Practica)
class PracticaAdmin(admin.ModelAdmin):
    list_display = ['codPractica', 'descripcion', 'mostrar_monto_vigente']
    search_fields = ['codPractica', 'descripcion']
    list_per_page = 20
    inlines = [PrecioPracticaInline]

    def mostrar_monto_vigente(self, obj):
        monto = obj.monto_vigente
        return f"${monto:,.2f}" if monto is not None else "-"
    mostrar_monto_vigente.short_description = "Precio vigente"


@admin.register(PrecioPractica)
class PrecioPracticaAdmin(admin.ModelAdmin):
    list_display = ['practica', 'unibio', 'mostrar_monto_vigente', 'activo']
    list_filter = ['activo']
    search_fields = ['practica__codPractica', 'practica__descripcion']
    list_per_page = 20

    def mostrar_monto_vigente(self, obj):
        monto = obj.monto_calculado()
        return f"${monto:,.2f}" if monto is not None else "-"
    mostrar_monto_vigente.short_description = "Precio vigente"


@admin.register(MultiplicadorPrecio)
class MultiplicadorPrecioAdmin(admin.ModelAdmin):
    list_display = ['vigencia_desde', 'vigencia_hasta', 'base', 'activo', 'timestamp']
    list_filter = ['activo', 'vigencia_desde', 'vigencia_hasta']
    readonly_fields = ['timestamp']
    list_per_page = 20

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(PracticaConsulta)
class PracticaConsultaAdmin(admin.ModelAdmin):
    list_display = ['consulta', 'practica']
    list_filter = ['consulta']
    search_fields = ['consulta__nro_de_orden', 'practica__codPractica', 'practica__descripcion']
    list_per_page = 20


@admin.register(CategoriaPractica)
class CategoriaPracticaAdmin(admin.ModelAdmin):
    list_display = ['nombre']
    search_fields = ['nombre']
    list_per_page = 20
