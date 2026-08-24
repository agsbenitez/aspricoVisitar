from django.db import models, transaction
from django.db.models.deletion import ProtectedError
from django.contrib.auth.models import User
from afiliados.models import Afiliado, ObraSocial
from django.utils import timezone
from datetime import timedelta
from decimal import Decimal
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
            total += item.practica.monto_calculado(fecha_referencia) * item.cantidad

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


class PrecioConsultaQuerySet(models.QuerySet):
    def delete(self):
        raise ProtectedError(
            'Los precios de consulta no se pueden eliminar.',
            self,
        )


class PrecioConsulta(models.Model):
    vigencia_desde = models.DateField(
        default=timezone.localdate,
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
    timestamp = models.DateTimeField(
        auto_now=True,
        help_text='Instante de creación o última modificación del precio de consulta'
    )

    objects = models.Manager.from_queryset(PrecioConsultaQuerySet)()

    class Meta:
        verbose_name = 'Precio de Consulta'
        verbose_name_plural = 'Precios de Consultas'
        ordering = ['-vigencia_desde']
        indexes = [
            models.Index(fields=['activo', 'vigencia_desde'], name='consultas_p_activo_0f8a1e_idx'),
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

    def delete(self, *args, **kwargs):
        raise ProtectedError(
            'Los precios de consulta no se pueden eliminar.',
            [self],
        )

    def save(self, *args, **kwargs):
        es_nuevo = self.pk is None
        if es_nuevo and self.vigencia_hasta is None:
            with transaction.atomic():
                type(self).objects.filter(
                    vigencia_hasta__isnull=True,
                ).update(vigencia_hasta=timezone.localdate())
                return super().save(*args, **kwargs)
        return super().save(*args, **kwargs)

    @classmethod
    def precio_vigente(cls, fecha=None):
        if fecha is None:
            return (
                cls.objects
                .filter(vigencia_hasta__isnull=True)
                .order_by('-vigencia_desde', '-id')
                .first()
            )

        if hasattr(fecha, 'date'):
            fecha = fecha.date()

        return (
            cls.objects
            .filter(vigencia_desde__lte=fecha)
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
    TIPO_CALCULO_UNIBIO = 'unibio'
    TIPO_CALCULO_NOMENCLADOR = 'nomenclador'
    TIPO_CALCULO_CHOICES = [
        (TIPO_CALCULO_UNIBIO, 'Unibio'),
        (TIPO_CALCULO_NOMENCLADOR, 'Nomenclador'),
    ]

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
    tipo_calculo = models.CharField(
        max_length=20,
        choices=TIPO_CALCULO_CHOICES,
        default=TIPO_CALCULO_UNIBIO,
        help_text='Esquema utilizado para calcular el importe de la práctica'
    )
    cirujano = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
        help_text='Unidades de honorarios de cirujano'
    )
    ayudante = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
        help_text='Unidades de honorarios de ayudante'
    )
    anestesista = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
        help_text='Unidades de honorarios de anestesista'
    )
    operatorio = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
        help_text='Unidades de gastos de derecho operatorio'
    )
    anestesia = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
        help_text='Unidades de gastos de anestesia'
    )
    instrumento = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
        help_text='Unidades de gastos de instrumentación'
    )
    letra = models.CharField(
        max_length=5,
        blank=True,
        help_text='Letra o agrupador del nomenclador'
    )

    class Meta:
        verbose_name = 'Codigo de Práctica'
        verbose_name_plural = 'Prácticas'
        
    def __str__(self):
        return f"{self.codPractica} - {self.descripcion}"

    def precio_vigente(self, fecha=None):
        return (
            self.precios
            .filter(activo=True)
            .order_by('-id')
            .first()
        )

    def unidades_honorarios(self):
        return self.cirujano + self.ayudante + self.anestesista

    def unidades_gastos(self):
        return self.operatorio + self.anestesia + self.instrumento

    def tarifa_honorarios(self, fecha=None):
        if not self.categoria_id:
            return None
        return TarifaPractica.tarifa_vigente(
            self.categoria,
            TarifaPractica.TIPO_TARIFA_HONORARIO,
            fecha,
        )

    def tarifa_gastos(self, fecha=None):
        if not self.categoria_id:
            return None
        return TarifaPractica.tarifa_vigente(
            self.categoria,
            TarifaPractica.TIPO_TARIFA_GASTO,
            fecha,
        )

    def honorarios_calculados(self, fecha=None):
        tarifa = self.tarifa_honorarios(fecha)
        if not tarifa:
            return Decimal('0.00')
        return self.unidades_honorarios() * tarifa.valor

    def gastos_calculados(self, fecha=None):
        tarifa = self.tarifa_gastos(fecha)
        if not tarifa:
            return Decimal('0.00')
        return self.unidades_gastos() * tarifa.valor

    def monto_calculado(self, fecha=None):
        if self.tipo_calculo == self.TIPO_CALCULO_NOMENCLADOR:
            return self.honorarios_calculados(fecha) + self.gastos_calculados(fecha)

        precio = self.precio_vigente(fecha)
        return precio.monto_calculado(fecha) if precio else Decimal('0.00')

    @property
    def monto_vigente(self):
        monto = self.monto_calculado()
        return monto if monto != Decimal('0.00') else None


class TarifaPracticaQuerySet(models.QuerySet):
    def delete(self):
        raise ProtectedError(
            'Las tarifas de práctica no se pueden eliminar.',
            self,
        )


class TarifaPractica(models.Model):
    TIPO_TARIFA_HONORARIO = 'honorario'
    TIPO_TARIFA_GASTO = 'gasto'
    TIPO_TARIFA_CHOICES = [
        (TIPO_TARIFA_HONORARIO, 'Honorarios'),
        (TIPO_TARIFA_GASTO, 'Gastos'),
    ]

    categoria = models.ForeignKey(
        CategoriaPractica,
        on_delete=models.PROTECT,
        related_name='tarifas',
        help_text='Categoría de práctica a la que aplica la tarifa'
    )
    tipo_tarifa = models.CharField(
        max_length=20,
        choices=TIPO_TARIFA_CHOICES,
        help_text='Componente del cálculo al que aplica la tarifa'
    )
    nombre = models.CharField(
        max_length=100,
        help_text='Nombre descriptivo de la tarifa'
    )
    valor = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text='Valor vigente del multiplicador'
    )
    vigencia_desde = models.DateField(
        default=timezone.localdate,
        help_text='Fecha desde la cual entra en vigencia la tarifa'
    )
    vigencia_hasta = models.DateField(
        null=True,
        blank=True,
        help_text='Fecha hasta la cual está vigente la tarifa'
    )
    activo = models.BooleanField(
        default=True,
        help_text='Indica si esta tarifa está activa'
    )
    timestamp = models.DateTimeField(
        auto_now=True,
        help_text='Instante de creación o última modificación de la tarifa'
    )

    objects = models.Manager.from_queryset(TarifaPracticaQuerySet)()

    class Meta:
        verbose_name = 'Tarifa de Práctica'
        verbose_name_plural = 'Tarifas de Prácticas'
        ordering = ['categoria', 'tipo_tarifa', '-vigencia_desde']
        indexes = [
            models.Index(
                fields=['categoria', 'tipo_tarifa', 'activo', 'vigencia_desde'],
                name='consultas_tarifa_pract_idx',
            ),
        ]
        constraints = [
            models.CheckConstraint(
                check=(
                    models.Q(vigencia_hasta__isnull=True) |
                    models.Q(vigencia_hasta__gte=models.F('vigencia_desde'))
                ),
                name='tarifa_practica_vigencia_valida',
            ),
        ]

    def __str__(self):
        hasta = self.vigencia_hasta.strftime('%d/%m/%Y') if self.vigencia_hasta else 'actual'
        return f"{self.categoria} - {self.nombre}: ${self.valor} ({self.vigencia_desde:%d/%m/%Y} a {hasta})"

    def delete(self, *args, **kwargs):
        raise ProtectedError(
            'Las tarifas de práctica no se pueden eliminar.',
            [self],
        )

    def save(self, *args, **kwargs):
        es_nuevo = self.pk is None
        if es_nuevo and self.vigencia_hasta is None:
            with transaction.atomic():
                type(self).objects.filter(
                    categoria=self.categoria,
                    tipo_tarifa=self.tipo_tarifa,
                    vigencia_hasta__isnull=True,
                ).update(vigencia_hasta=timezone.localdate())
                return super().save(*args, **kwargs)
        return super().save(*args, **kwargs)

    @classmethod
    def tarifa_vigente(cls, categoria, tipo_tarifa, fecha=None):
        queryset = cls.objects.filter(
            categoria=categoria,
            tipo_tarifa=tipo_tarifa,
            activo=True,
        )

        if fecha is None:
            return (
                queryset
                .filter(vigencia_hasta__isnull=True)
                .order_by('-vigencia_desde', '-id')
                .first()
            )

        if hasattr(fecha, 'date'):
            fecha = fecha.date()

        return (
            queryset
            .filter(vigencia_desde__lte=fecha)
            .filter(
                models.Q(vigencia_hasta__isnull=True) |
                models.Q(vigencia_hasta__gte=fecha)
            )
            .order_by('-vigencia_desde', '-id')
            .first()
        )


class MultiplicadorPrecioQuerySet(models.QuerySet):
    def delete(self):
        raise ProtectedError(
            'Los multiplicadores de precio no se pueden eliminar.',
            self,
        )


class MultiplicadorPrecio(models.Model):
    base = models.FloatField(
        help_text='Multiplicador base para calcular el precio de las prácticas'
    )
    vigencia_desde = models.DateField(
        default=timezone.localdate,
        help_text='Fecha desde la cual entra en vigencia el multiplicador'
    )
    vigencia_hasta = models.DateField(
        null=True,
        blank=True,
        help_text='Fecha hasta la cual está vigente el multiplicador'
    )
    activo = models.BooleanField(
        default=True,
        help_text='Indica si este multiplicador está activo'
    )
    timestamp = models.DateTimeField(
        auto_now=True,
        help_text='Instante de creación o última modificación del multiplicador'
    )

    objects = models.Manager.from_queryset(MultiplicadorPrecioQuerySet)()

    class Meta:
        verbose_name = 'Multiplicador de Precio'
        verbose_name_plural = 'Multiplicadores de Precios'
        ordering = ['-vigencia_desde']
        indexes = [
            models.Index(fields=['activo', 'vigencia_desde'], name='consultas_mult_actv_idx'),
        ]
        constraints = [
            models.CheckConstraint(
                check=(
                    models.Q(vigencia_hasta__isnull=True) |
                    models.Q(vigencia_hasta__gte=models.F('vigencia_desde'))
                ),
                name='multiplicador_precio_vigencia_valida',
            ),
        ]

    def __str__(self):
        hasta = self.vigencia_hasta.strftime('%d/%m/%Y') if self.vigencia_hasta else 'actual'
        return f"{self.base} ({self.vigencia_desde:%d/%m/%Y} a {hasta})"

    def delete(self, *args, **kwargs):
        raise ProtectedError(
            'Los multiplicadores de precio no se pueden eliminar.',
            [self],
        )

    def save(self, *args, **kwargs):
        es_nuevo = self.pk is None
        if es_nuevo and self.vigencia_hasta is None:
            with transaction.atomic():
                type(self).objects.filter(
                    vigencia_hasta__isnull=True,
                ).update(vigencia_hasta=timezone.localdate())
                return super().save(*args, **kwargs)
        return super().save(*args, **kwargs)

    @classmethod
    def multiplicador_vigente(cls, fecha=None):
        if fecha is None:
            return (
                cls.objects
                .filter(vigencia_hasta__isnull=True)
                .order_by('-vigencia_desde', '-id')
                .first()
            )

        if hasattr(fecha, 'date'):
            fecha = fecha.date()

        return (
            cls.objects
            .filter(vigencia_desde__lte=fecha)
            .filter(
                models.Q(vigencia_hasta__isnull=True) |
                models.Q(vigencia_hasta__gte=fecha)
            )
            .order_by('-vigencia_desde', '-id')
            .first()
        )


class PrecioPractica(models.Model):
    practica = models.ForeignKey(
        Practica,
        on_delete=models.CASCADE,
        related_name='precios',
        db_column='id_practica',
        help_text='Práctica asociada a esta escala de precio'
    )
    unibio = models.FloatField(
        help_text='Unidad BIO de la práctica'
    )
    activo = models.BooleanField(
        default=True,
        help_text='Indica si esta práctica tiene precio activo'
    )

    class Meta:
        verbose_name = 'Precio de Práctica'
        verbose_name_plural = 'Precios de Prácticas'
        ordering = ['practica']
        indexes = [
            models.Index(fields=['practica', 'activo'], name='consultas_pract_activo_idx'),
        ]

    def __str__(self):
        return f"{self.practica.codPractica} - {self.unibio} unibio"

    def monto_calculado(self, fecha=None):
        multiplicador = MultiplicadorPrecio.multiplicador_vigente(fecha)
        if not multiplicador:
            return Decimal('0.00')
        return Decimal(self.unibio) * Decimal(str(multiplicador.base))

    @property
    def monto(self):
        return self.monto_calculado()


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
