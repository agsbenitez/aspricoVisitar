from django.db import migrations


def columna_existe(cursor, tabla, columna):
    cursor.execute(
        """
        SELECT 1
        FROM information_schema.columns
        WHERE table_name = %s
          AND column_name = %s
        """,
        [tabla, columna],
    )
    return cursor.fetchone() is not None


def reparar_tarifa_practica_categoria(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql':
        return

    with schema_editor.connection.cursor() as cursor:
        tiene_categoria_id = columna_existe(
            cursor,
            'consultas_tarifapractica',
            'categoria_id',
        )
        tiene_tipo_practica = columna_existe(
            cursor,
            'consultas_tarifapractica',
            'tipo_practica',
        )

        if not tiene_categoria_id:
            cursor.execute(
                'ALTER TABLE "consultas_tarifapractica" '
                'ADD COLUMN "categoria_id" bigint'
            )

        if tiene_tipo_practica:
            categorias_legacy = [
                ('comun', 'Práctica común'),
                ('quirurgica', 'Práctica quirúrgica'),
                ('ecografica', 'Práctica ecográfica'),
            ]
            for codigo, nombre in categorias_legacy:
                cursor.execute(
                    """
                    INSERT INTO "consultas_categoriapractica" ("nombre")
                    VALUES (%s)
                    ON CONFLICT ("nombre") DO NOTHING
                    """,
                    [nombre],
                )
                cursor.execute(
                    """
                    UPDATE "consultas_tarifapractica" tarifa
                    SET "categoria_id" = categoria."id"
                    FROM "consultas_categoriapractica" categoria
                    WHERE tarifa."tipo_practica" = %s
                      AND categoria."nombre" = %s
                      AND tarifa."categoria_id" IS NULL
                    """,
                    [codigo, nombre],
                )

        cursor.execute(
            'SELECT 1 FROM "consultas_tarifapractica" '
            'WHERE "categoria_id" IS NULL LIMIT 1'
        )
        if cursor.fetchone() is not None:
            cursor.execute(
                """
                INSERT INTO "consultas_categoriapractica" ("nombre")
                VALUES (%s)
                ON CONFLICT ("nombre") DO NOTHING
                """,
                ['Sin categoría'],
            )
            cursor.execute(
                """
                UPDATE "consultas_tarifapractica" tarifa
                SET "categoria_id" = categoria."id"
                FROM "consultas_categoriapractica" categoria
                WHERE categoria."nombre" = %s
                  AND tarifa."categoria_id" IS NULL
                """,
                ['Sin categoría'],
            )

        cursor.execute(
            'ALTER TABLE "consultas_tarifapractica" '
            'ALTER COLUMN "categoria_id" SET NOT NULL'
        )
        cursor.execute('DROP INDEX IF EXISTS "consultas_tarifa_pract_idx"')
        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS "consultas_tarifa_pract_idx"
            ON "consultas_tarifapractica"
            ("categoria_id", "tipo_tarifa", "activo", "vigencia_desde")
            """
        )
        cursor.execute(
            """
            DO $$
            BEGIN
                IF NOT EXISTS (
                    SELECT 1
                    FROM pg_constraint
                    WHERE conname = 'consultas_tarifapractica_categoria_id_fk'
                ) THEN
                    ALTER TABLE "consultas_tarifapractica"
                    ADD CONSTRAINT "consultas_tarifapractica_categoria_id_fk"
                    FOREIGN KEY ("categoria_id")
                    REFERENCES "consultas_categoriapractica" ("id")
                    DEFERRABLE INITIALLY DEFERRED;
                END IF;
            END
            $$;
            """
        )


class Migration(migrations.Migration):

    dependencies = [
        ('consultas', '0010_tarifapractica_practica_anestesia_and_more'),
    ]

    operations = [
        migrations.RunPython(
            reparar_tarifa_practica_categoria,
            migrations.RunPython.noop,
        ),
    ]
