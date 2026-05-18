from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import  ListView
from django.views.generic.edit import FormView
from django.urls import reverse_lazy
from django.db import transaction
from django.db.models import Q
import pandas as pd
import os, traceback, logging
from .forms import ImportarAfiliadosForm
from .models import Afiliado, ObraSocial, AfiliadoHistorialObraSocial
from django.utils import timezone

"""
ListaAfiliadosView: Muestra una lista paginada de afiliados con funcionalidad de búsqueda y 
filtrado por estado.
"""
class ListaAfiliadosView(LoginRequiredMixin, ListView):
    model = Afiliado
    template_name = 'afiliados/lista_afiliados.html'
    context_object_name = 'afiliados'
    paginate_by = 10

    def get_queryset(self):
        queryset = Afiliado.objects.select_related('obra_social').all().order_by('nombre')
        q = self.request.GET.get('q')
        if q:
            queryset = queryset.filter(
                Q(nombre__icontains=q) |
                Q(nrodoc__icontains=q) |
                Q(cuil__icontains=q)
            )
        
       
        # Filtrar por estado de afiliado
        return queryset
"""
ImportarAfiliadosView: Vista para importar afiliados desde un archivo Excel.
"""
class ImportarAfiliadosView(LoginRequiredMixin, FormView):
    template_name = 'afiliados/importar.html'
    form_class = ImportarAfiliadosForm
    success_url = reverse_lazy('afiliados:importar_afiliados')

    

    def form_valid(self, form):
        logger = logging.getLogger(__name__)
        log_path = os.path.join('logs', 'import_afiliados.log')
        os.makedirs(os.path.dirname(log_path), exist_ok=True)
        file_handler = logging.FileHandler(log_path)
        file_handler.setLevel(logging.WARNING)
        file_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
        # Evitar añadir handlers repetidos en llamadas sucesivas
        add_handler = True
        for h in logger.handlers:
            if hasattr(h, 'baseFilename') and os.path.abspath(h.baseFilename) == os.path.abspath(log_path):
                add_handler = False
                break
        if add_handler:
            logger.addHandler(file_handler)

        fecha_actual = timezone.now().date()
        afiliados_vistos = set()

        def _normalize_value(v):
            if pd.isna(v):
                return ''
            # Manejar números leídos como float (p.ej. 123.0)
            if isinstance(v, float):
                if v.is_integer():
                    return str(int(v))
                return str(v)
            return str(v).strip()

        try:
            archivo = self.request.FILES['archivo_excel']
            extension = os.path.splitext(archivo.name)[1].lower()
            engine = 'xlrd' if extension == '.xls' else 'openpyxl' if extension == '.xlsx' else None
            if not engine:
                raise ValueError(f"Formato de archivo no soportado: {extension}")

            df = pd.read_excel(archivo, engine=engine)
            if df.empty:
                raise ValueError('El archivo Excel está vacío')

            columnas_requeridas = [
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

            columnas_faltantes = [col for col in columnas_requeridas if col not in df.columns]
            if columnas_faltantes:
                raise ValueError(f'Faltan columnas: {", ".join(columnas_faltantes)}')

            total, creados, actualizados, cambios_os = 0, 0, 0, 0
            errores = []
            obras_sociales_creadas = 0
            obras_sociales_dict = {}
            

            # Crear o actualizar obras sociales antes de procesar afiliados para evitar consultas repetidas
            obras_sociales_df = df[['os_id', 'os_nombre']].drop_duplicates()
            # Procesar cada obra social y almacenarla en un diccionario para acceso rápido
            
            obras_sociales_df = df[['os_id', 'os_nombre']].drop_duplicates()
            for _, row in obras_sociales_df.iterrows():
                os_id = _normalize_value(row['os_id'])
                os_nombre = _normalize_value(row['os_nombre'])
                if os_id == '':
                    continue

                obra_social = ObraSocial.objects.filter(os_id=os_id).first()
                created = False
                if obra_social:
                    # Si estaba inactiva y ahora vuelve, actualizamos fecha_alta como "re-activación"
                    if not obra_social.activa:
                        obra_social.fecha_alta = fecha_actual
                    obra_social.os_nombre = os_nombre
                    obra_social.activa = True
                    obra_social.fecha_baja = None
                    obra_social.save()
                else:
                    obra_social = ObraSocial.objects.create(
                        os_id=os_id,
                        os_nombre=os_nombre,
                        activa=True,
                        fecha_alta=fecha_actual
                    )
                    created = True

                obras_sociales_dict[os_id] = obra_social
                if created:
                    obras_sociales_creadas += 1



            # Procesar cada fila del DataFrame para crear o actualizar afiliados
            for index, row in df.iterrows():
                total += 1
               
                try:
                    with transaction.atomic():
                        nrodoc = _normalize_value(row['nrodoc'])
                        os_id = _normalize_value(row['os_id'])

                        if nrodoc == '':
                            raise ValueError('nrodoc vacío')

                        # Asegurar que la obra social exista en el diccionario (si no, intentar cargar/crear)
                        obra_social = obras_sociales_dict.get(os_id)
                        if not obra_social:
                            os_nombre_guess = _normalize_value(row.get('os_nombre', ''))
                            obra_social = ObraSocial.objects.filter(os_id=os_id).first()
                            if not obra_social and os_id != '':
                                obra_social = ObraSocial.objects.create(
                                    os_id=os_id,
                                    os_nombre=os_nombre_guess or 'Sin nombre',
                                    activa=True,
                                    fecha_alta=fecha_actual
                                )
                                obras_sociales_creadas += 1
                            if obra_social:
                                obras_sociales_dict[os_id] = obra_social

                        afiliado = Afiliado.objects.filter(nrodoc=nrodoc).first()

                        datos_afiliado = {}
                        for campo in columnas_requeridas:
                            if campo in ['os_id', 'os_nombre']:
                                continue
                            datos_afiliado[campo] = _normalize_value(row[campo])

                        # Procesar cuil: dejar como None si no es válido
                        cuil_valido = datos_afiliado.get('cuil', '').strip()
                        if cuil_valido in ('', '0', '0.0'):
                            datos_afiliado['cuil'] = None

                        if afiliado:
                            # Reactivar si reaparece en el Excel
                            if getattr(afiliado, 'baja', False):
                                afiliado.baja = False
                                afiliado.fecha_baja = None
                                afiliado.fecha_importacion = fecha_actual

                            afiliados_vistos.add(afiliado.nrodoc)
                            # Solo actuamos si hay un cambio real de Obra Social
                            if obra_social and afiliado.obra_social != obra_social:
                                hoy = timezone.now().date()
                                # Cerrar historial abierto solo si es diferente la OS
                                AfiliadoHistorialObraSocial.objects.filter(
                                    afiliado=afiliado,
                                    fecha_fin__isnull=True
                                ).exclude(obra_social=obra_social).update(fecha_fin=hoy)

                                # Crear nuevo historial solo si no existe uno abierto con la misma OS
                                existe_abierto = AfiliadoHistorialObraSocial.objects.filter(
                                    afiliado=afiliado, obra_social=obra_social, fecha_fin__isnull=True
                                ).exists()
                                if not existe_abierto:
                                    AfiliadoHistorialObraSocial.objects.create(
                                        afiliado=afiliado,
                                        obra_social=obra_social,
                                        fecha_inicio=hoy,
                                        fecha_fin=None
                                    )

                                afiliado.obra_social = obra_social
                                afiliado.save()
                                cambios_os += 1
                            else:
                                afiliado.save()
                            actualizados += 1
                        else:
                            nuevo = Afiliado.objects.create(
                                obra_social=obra_social,
                                baja=False,
                                fecha_importacion=fecha_actual,
                                **datos_afiliado
                            )
                            afiliados_vistos.add(nuevo.nrodoc)
                            creados += 1

            
                except Exception as e:
                    error_msg = f'Fila {index + 2}: {str(e)}'
                    errores.append(error_msg)
                    logger.warning(error_msg)

            # Una vez procesadas todas las filas, hacer las actualizaciones masivas en una sola transacción
            try:
                with transaction.atomic():
                    os_ids_presentes = list(obras_sociales_dict.keys())
                    os_a_inactivar = ObraSocial.objects.exclude(os_id__in=os_ids_presentes).filter(activa=True)
                    cantidad_os_inactivadas = os_a_inactivar.count()
                    if cantidad_os_inactivadas > 0:
                        os_a_inactivar.update(activa=False, fecha_baja=fecha_actual)
                        logger.warning(f"Se marcaron como inactivas {cantidad_os_inactivadas} Obras Sociales.")

                    Afiliado.objects.exclude(nrodoc__in=afiliados_vistos).update(baja=True, fecha_baja=fecha_actual)

                    # Si una OS quedó inactiva, asegurar que sus afiliados estén de baja
                    Afiliado.objects.filter(obra_social__activa=False).update(baja=True, fecha_baja=fecha_actual)
            except Exception as e:
                error_msg = f"Error al actualizar bajas u obras sociales: {str(e)}"
                print(traceback.format_exc())
                errores.append(error_msg)
                logger.warning(error_msg)

            print(f"Importación finalizada: Total filas: {total}, Obras Sociales nuevas: {obras_sociales_creadas}, Afiliados creados: {creados}, actualizados: {actualizados}, cambios de obra social: {cambios_os}, errores: {len(errores)}")
            messages.success(
                self.request,
                f"Importación completa: Obras Sociales nuevas: {obras_sociales_creadas}, "
                f"Afiliados creados: {creados}, actualizados: {actualizados}, cambios de obra social: {cambios_os}"
            )
            if errores:
                messages.warning(self.request, f"Errores detectados: {len(errores)}")
                for error in errores[:10]:
                    messages.warning(self.request, error)

        except Exception as e:
            error_msg = f"Error al procesar el archivo: {str(e)}"
            print(traceback.format_exc())
            messages.error(self.request, error_msg)
            logger.error(error_msg)

        
        #return super().form_valid(form)
        return redirect('afiliados:lista_afiliados')