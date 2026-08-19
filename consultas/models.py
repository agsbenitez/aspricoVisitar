from django.db import models
from django.contrib.auth.models import User
from afiliados.models import Afiliado, ObraSocial
from django.utils import timezone
from datetime import timedelta
from django.core import signing
from django.conf import settings



class Consulta(models.Model):

    TIPO_CONSULTA  = 'consulta'
    TIPO_PRACTICA  = 'practica'
    TIPO_CHOICES = [
        (TIPO_CONSULTA, 'Consulta médica'),
        (TIPO_PRACTICA, 'Bono de prácticas'),
    ]

    # Relaciones
    obra_social = models.ForeignKey(
        ObraSocial, 
        on_delete=models.PROTECT,
        related_name='consultas'
    )
    afiliado = models.ForeignKey(
        Afiliado,
        on_delete=models.PROTECT,
        related_name='consultas_afiliado',
        to_field='nrodoc',
        help_text='Afiliado al que se le emite la orden de prestación'
    )
    usuario = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='consultas_registradas',
        help_text='Usuario que emite la orden'
    )

    # Campos básicos
    nro_de_orden = models.AutoField(primary_key=True)
    fecha_emision = models.DateTimeField(
        auto_now_add=True,
        help_text='Fecha y hora de emisión de la orden'
    )
    fecha_prestacion = models.DateTimeField(
        null=True, 
        blank=True,
        help_text='Fecha en que se realizará o realizó la prestación'
    )
    prestador = models.CharField(
        max_length=255,
        help_text='Nombre del prestador o institución que brindará el servicio'
    )
    diagnostico = models.CharField(
        max_length=255,
        blank=True,
        help_text='Diagnóstico o motivo de la consulta'
    )
    activo = models.BooleanField(
        default=True,
        help_text='Indica si la orden de prestación está activa o fue dada de baja'
    )

    tipo = models.CharField(max_length=10,
                            choices=TIPO_CHOICES,
                            default=TIPO_CONSULTA,
                            help_text='Tipo de orden: Consulta médica o Bono de prácticas'
                            )

    codigo_seguridad = models.CharField(
        max_length=255,
        blank=True,
        editable=False,
        help_text='Código de seguridad único para la orden de prestación'
    )

    class Meta:
        verbose_name = 'Consulta'
        verbose_name_plural = 'Consultas'
        ordering = ['-fecha_emision']

    def __str__(self):
        estado = "Activa" if self.activo else "Baja"
        return f"Consulta #{self.nro_de_orden} - {self.afiliado.nombre} [{estado}]"

    @property
    def obra_social_nombre(self):
        return self.obra_social.os_nombre

    @property
    def afiliado_nombre(self):
        return self.afiliado.nombre

    @property
    def fecha_vencimiento(self):
        """Calcula la fecha de vencimiento (30 días desde la emisión)"""
        return self.fecha_emision + timedelta(days=30)

    @property
    def esta_vigente(self):
        """Verifica si la orden está dentro del período de vigencia"""
        from django.utils import timezone
        return self.activo and self.fecha_emision <= timezone.now() <= self.fecha_vencimiento
    
    def save(self, *args, **kwargs):
        # Antes de guardar por primera vez:
        if not self.fecha_emision:
            self.fecha_emision = timezone.now()

        if not self.codigo_seguridad:
            payload = {
                "orden": self.nro_de_orden,
                "cuil": self.afiliado.nrodoc,
                "fecha": self.fecha_emision.strftime("%Y-%m-%d"),
            }
            signer = signing.Signer(
                key=settings.SECRET_KEY,
                salt="bono-consulta"
            )
            self.codigo_seguridad = signer.sign_object(payload)
        super().save(*args, **kwargs)

    @property
    def valor_total_practicas(self):
        """Calcula y devuelve el valor total de todas las prácticas asociadas al bono."""
        if self.tipo != self.TIPO_PRACTICA:
            return None

        total = 0
        fecha_referencia = (
            self.fecha_emision.date()
            if self.fecha_emision
            else timezone.localdate()
        )

        for item in self.practicas_consulta.select_related('practica'):
            precio = item.practica.precio_vigente(fecha_referencia)
            if precio:
                total += precio.monto * item.cantidad

        return total

    @property
    def valor_total_consulta(self):
        """Devuelve el precio vigente para un bono de consulta médica."""
        if self.tipo != self.TIPO_CONSULTA:
            return None

        fecha_referencia = (
            self.fecha_emision.date()
            if self.fecha_emision
            else timezone.localdate()
        )
        precio = PrecioConsulta.precio_vigente(fecha_referencia)
        return precio.monto if precio else 0

    @property
    def valor_total_bono(self):
        """Devuelve el valor total del bono según su tipo."""
        if self.tipo == self.TIPO_CONSULTA:
            return self.valor_total_consulta
        if self.tipo == self.TIPO_PRACTICA:
            return self.valor_total_practicas
        return None


class PrecioConsulta(models.Model):
    vigencia_desde = models.DateField(
        help_text='Fecha desde la cual entra en vigencia el precio'
    )
    vigencia_hasta = models.DateField(
        null=True,
        blank=True,
        help_text='Fecha hasta la cual está vigente el precio'
    )
    monto = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text='Monto del bono de consulta para la vigencia indicada'
    )
    activo = models.BooleanField(
        default=True,
        help_text='Indica si esta escala de precio está activa'
    )

    class Meta:
        verbose_name = 'Precio de Consulta'
        verbose_name_plural = 'Precios de Consultas'
        ordering = ['-vigencia_desde']
        indexes = [
            models.Index(fields=['activo', 'vigencia_desde']),
        ]
        constraints = [
            models.CheckConstraint(
                check=(
                    models.Q(vigencia_hasta__isnull=True) |
                    models.Q(vigencia_hasta__gte=models.F('vigencia_desde'))
                ),
                name='precio_consulta_vigencia_valida',
            ),
        ]

    def __str__(self):
        hasta = self.vigencia_hasta.strftime('%d/%m/%Y') if self.vigencia_hasta else 'actual'
        return f"${self.monto} ({self.vigencia_desde:%d/%m/%Y} a {hasta})"

    @classmethod
    def precio_vigente(cls, fecha=None):
        fecha = fecha or timezone.localdate()
        return (
            cls.objects
            .filter(
                activo=True,
                vigencia_desde__lte=fecha,
            )
            .filter(
                models.Q(vigencia_hasta__isnull=True) |
                models.Q(vigencia_hasta__gte=fecha)
            )
            .order_by('-vigencia_desde', '-id')
            .first()
        )

class CategoriaPractica(models.Model):
    nombre = models.CharField(
        max_length=100,
        unique=True,
        help_text='Nombre de la categoría de práctica'
    )
    
    class Meta:
        verbose_name = 'Categoría de Práctica'
        verbose_name_plural = 'Categorías de Prácticas'
        
    def __str__(self):
        return self.nombre
    
class Practica(models.Model):
    codPractica = models.CharField(
        max_length=9,
        verbose_name='Código de Práctica',
        unique=True,
        help_text='Código de la práctica asociada'
    )
    descripcion = models.CharField(
        max_length=255,
        help_text='Descripción de la práctica asociada'
    )
    categoria = models.ForeignKey(
        CategoriaPractica,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='practicas',
        help_text='Categoría a la que pertenece la práctica'
    )
    class Meta:
        verbose_name = 'Codigo de Práctica'
        verbose_name_plural = 'Prácticas'
        
    def __str__(self):
        return f"{self.codPractica} - {self.descripcion}"

    def precio_vigente(self, fecha=None):
        fecha = fecha or timezone.localdate()
        return (
            self.precios
            .filter(
                activo=True,
                vigencia_desde__lte=fecha,
            )
            .filter(
                models.Q(vigencia_hasta__isnull=True) |
                models.Q(vigencia_hasta__gte=fecha)
            )
            .order_by('-vigencia_desde', '-id')
            .first()
        )

    @property
    def monto_vigente(self):
        precio = self.precio_vigente()
        return precio.monto if precio else None


class PrecioPractica(models.Model):
    practica = models.ForeignKey(
        Practica,
        on_delete=models.CASCADE,
        related_name='precios',
        db_column='id_practica',
        help_text='Práctica asociada a esta escala de precio'
    )
    vigencia_desde = models.DateField(
        help_text='Fecha desde la cual entra en vigencia el precio'
    )
    vigencia_hasta = models.DateField(
        null=True,
        blank=True,
        help_text='Fecha hasta la cual está vigente el precio'
    )
    monto = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text='Monto de la práctica para la vigencia indicada'
    )
    activo = models.BooleanField(
        default=True,
        help_text='Indica si esta escala de precio está activa'
    )

    class Meta:
        verbose_name = 'Precio de Práctica'
        verbose_name_plural = 'Precios de Prácticas'
        ordering = ['practica', '-vigencia_desde']
        indexes = [
            models.Index(fields=['practica', 'activo', 'vigencia_desde']),
        ]
        constraints = [
            models.CheckConstraint(
                check=(
                    models.Q(vigencia_hasta__isnull=True) |
                    models.Q(vigencia_hasta__gte=models.F('vigencia_desde'))
                ),
                name='precio_practica_vigencia_valida',
            ),
        ]

    def __str__(self):
        hasta = self.vigencia_hasta.strftime('%d/%m/%Y') if self.vigencia_hasta else 'actual'
        return f"{self.practica.codPractica} - ${self.monto} ({self.vigencia_desde:%d/%m/%Y} a {hasta})"


class PracticaConsulta(models.Model):
    consulta = models.ForeignKey(
        Consulta,
        on_delete=models.CASCADE,
        related_name='practicas_consulta',
        help_text='Pactica as asociadas a la consulta'
    )
    practica = models.ForeignKey(
        Practica,
        on_delete=models.CASCADE,
        related_name='practicas',
        help_text='Práctica asociada a la consulta'
    )
    cantidad = models.PositiveIntegerField(
        default=1,
        help_text='Cantidad de veces que se realiza la práctica'
    )
    timeStamp = models.DateTimeField(
        auto_now_add=True,
        help_text='Fecha y hora de creación del registro'
    )

    class Meta:
        verbose_name = 'Práctica en Bono'
        verbose_name_plural = 'Prácticas en Bono'
        # Evita duplicados exactos: una misma práctica no debería repetirse dos veces
        unique_together = ['consulta', 'practica']

    def __str__(self):
        return f"{self.practica.descripcion} + {self.cantidad}"
