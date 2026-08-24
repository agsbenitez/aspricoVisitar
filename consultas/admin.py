from django.contrib import admin
from .models import (
    Consulta,
    Practica,
    PracticaConsulta,
    CategoriaPractica,
    PrecioConsulta,
    PrecioPractica,
    MultiplicadorPrecio,
    TarifaPractica,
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
    list_display = [
        'codPractica',
        'descripcion',
        'tipo_calculo',
        'categoria',
        'mostrar_honorarios',
        'mostrar_gastos',
        'mostrar_monto_vigente',
    ]
    list_filter = ['tipo_calculo', 'categoria']
    search_fields = ['codPractica', 'descripcion']
    readonly_fields = ['mostrar_honorarios', 'mostrar_gastos', 'mostrar_monto_vigente']
    list_per_page = 20
    inlines = [PrecioPracticaInline]
    fieldsets = [
        ('Información Principal', {
            'fields': [
                'codPractica', 'descripcion', 'categoria',
                'tipo_calculo', 'letra',
            ]
        }),
        ('Unidades de Honorarios', {
            'fields': ['cirujano', 'ayudante', 'anestesista']
        }),
        ('Unidades de Gastos', {
            'fields': ['operatorio', 'anestesia', 'instrumento']
        }),
        ('Valores Calculados', {
            'fields': ['mostrar_honorarios', 'mostrar_gastos', 'mostrar_monto_vigente']
        }),
    ]

    def mostrar_honorarios(self, obj):
        if not obj:
            return "-"
        monto = obj.honorarios_calculados()
        return f"${monto:,.2f}"
    mostrar_honorarios.short_description = "Honorarios"

    def mostrar_gastos(self, obj):
        if not obj:
            return "-"
        monto = obj.gastos_calculados()
        return f"${monto:,.2f}"
    mostrar_gastos.short_description = "Gastos"

    def mostrar_monto_vigente(self, obj):
        if not obj:
            return "-"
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


@admin.register(TarifaPractica)
class TarifaPracticaAdmin(admin.ModelAdmin):
    list_display = [
        'nombre',
        'categoria',
        'tipo_tarifa',
        'valor',
        'vigencia_desde',
        'vigencia_hasta',
        'activo',
        'timestamp',
    ]
    list_filter = ['categoria', 'tipo_tarifa', 'activo', 'vigencia_desde', 'vigencia_hasta']
    search_fields = ['nombre', 'categoria__nombre']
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
