"""Optional PostGIS geography column and GIST index for donor search.

SQLite development uses a Haversine fallback in ``modules.matching.services``.
On PostgreSQL with PostGIS this migration adds a synchronised geography column
so the matching engine can use ``ST_DWithin`` with a spatial index.
"""
from django.db import migrations

SQL_UP = [
    "CREATE EXTENSION IF NOT EXISTS postgis",
    "ALTER TABLE donors_donorprofile ADD COLUMN IF NOT EXISTS location geography(Point, 4326)",
    (
        "UPDATE donors_donorprofile SET location = "
        "ST_SetSRID(ST_MakePoint(longitude::double precision, latitude::double precision), 4326)::geography "
        "WHERE latitude IS NOT NULL AND longitude IS NOT NULL AND location IS NULL"
    ),
    "CREATE INDEX IF NOT EXISTS donors_donorprofile_location_gix ON donors_donorprofile USING GIST (location)",
    """
    CREATE OR REPLACE FUNCTION donors_sync_location() RETURNS trigger AS $$
    BEGIN
      IF NEW.latitude IS NOT NULL AND NEW.longitude IS NOT NULL THEN
        NEW.location := ST_SetSRID(
          ST_MakePoint(NEW.longitude::double precision, NEW.latitude::double precision), 4326
        )::geography;
      ELSE
        NEW.location := NULL;
      END IF;
      RETURN NEW;
    END;
    $$ LANGUAGE plpgsql
    """,
    "DROP TRIGGER IF EXISTS donors_donorprofile_location_sync ON donors_donorprofile",
    """
    CREATE TRIGGER donors_donorprofile_location_sync
    BEFORE INSERT OR UPDATE OF latitude, longitude ON donors_donorprofile
    FOR EACH ROW EXECUTE FUNCTION donors_sync_location()
    """,
]


def forwards(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    with schema_editor.connection.cursor() as cursor:
        for statement in SQL_UP:
            cursor.execute(statement)


def backwards(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    with schema_editor.connection.cursor() as cursor:
        cursor.execute("DROP TRIGGER IF EXISTS donors_donorprofile_location_sync ON donors_donorprofile")
        cursor.execute("DROP FUNCTION IF EXISTS donors_sync_location")
        cursor.execute("DROP INDEX IF EXISTS donors_donorprofile_location_gix")
        cursor.execute("ALTER TABLE donors_donorprofile DROP COLUMN IF EXISTS location")


class Migration(migrations.Migration):
    dependencies = [("donors", "0001_initial")]
    operations = [migrations.RunPython(forwards, backwards)]
