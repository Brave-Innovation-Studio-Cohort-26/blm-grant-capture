"""The deploy-time migration runner, against a disposable PostgreSQL database."""

import importlib.util
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import psycopg

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("migrate_script", ROOT / "scripts" / "migrate.py")
migrate_script = importlib.util.module_from_spec(spec)
spec.loader.exec_module(migrate_script)

DATABASE_URL = os.environ.get("TEST_DATABASE_URL")


class MainTests(unittest.TestCase):
    def run_main(self, env):
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(
            migrate_script.sys, "argv", ["migrate.py"]
        ), mock.patch.object(migrate_script, "migrate", return_value=[]) as migrate:
            return migrate_script.main(), migrate

    def test_preview_builds_never_touch_the_database(self):
        code, migrate = self.run_main({"VERCEL_ENV": "preview", "MIGRATION_DATABASE_URL": "postgresql://x"})
        self.assertEqual(code, 0)
        migrate.assert_not_called()

    def test_missing_url_skips_without_failing_the_build(self):
        code, migrate = self.run_main({"VERCEL_ENV": "production"})
        self.assertEqual(code, 0)
        migrate.assert_not_called()

    def test_migration_failure_fails_the_build(self):
        with mock.patch.dict(
            os.environ, {"VERCEL_ENV": "production", "MIGRATION_DATABASE_URL": "postgresql://x"}, clear=True
        ), mock.patch.object(migrate_script.sys, "argv", ["migrate.py"]), mock.patch.object(
            migrate_script, "migrate", side_effect=migrate_script.MigrationError("bad")
        ):
            self.assertEqual(migrate_script.main(), 1)


@unittest.skipUnless(DATABASE_URL, "TEST_DATABASE_URL is not set")
class MigrateTests(unittest.TestCase):
    """Expects tests/validate_postgres_migrations.py to have run first, as in CI."""

    def setUp(self):
        self.directory = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.directory)
        for path in migrate_script.MIGRATIONS_DIR.glob("*.sql"):
            if path.name in migrate_script.BASELINE:
                shutil.copy(path, self.directory)
        self.reset()
        self.addCleanup(self.reset)

    def reset(self):
        self.query("DROP TABLE IF EXISTS grants.schema_migrations, grants.migrate_test")

    def query(self, sql):
        with psycopg.connect(DATABASE_URL, autocommit=True) as connection:
            cursor = connection.execute(sql)
            return cursor.fetchall() if cursor.description else None

    def add(self, name, sql):
        (self.directory / name).write_text(sql, encoding="utf-8")

    def migrate(self, **kwargs):
        return migrate_script.migrate(DATABASE_URL, self.directory, **kwargs)

    def test_first_run_records_baseline_without_running_it(self):
        self.assertEqual(self.migrate(), [])
        rows = self.query("SELECT filename FROM grants.schema_migrations ORDER BY filename")
        self.assertEqual([row[0] for row in rows], sorted(migrate_script.BASELINE))

    def test_new_migration_is_applied_once(self):
        self.add("20990101_new.sql", "BEGIN;\nCREATE TABLE grants.migrate_test (id int);\nCOMMIT;\n")
        self.assertEqual(self.migrate(), ["20990101_new.sql"])
        self.assertEqual(self.migrate(), [])

    def test_failure_rolls_back_every_pending_migration(self):
        self.migrate()
        self.add("20990101_good.sql", "BEGIN;\nCREATE TABLE grants.migrate_test (id int);\nCOMMIT;\n")
        self.add("20990102_bad.sql", "SELECT * FROM grants.no_such_table;")
        with self.assertRaisesRegex(migrate_script.MigrationError, "20990102_bad.sql"):
            self.migrate()
        self.assertEqual(self.query("SELECT to_regclass('grants.migrate_test')"), [(None,)])
        self.assertEqual(self.query("SELECT count(*) FROM grants.schema_migrations"), [(len(migrate_script.BASELINE),)])

    def test_edited_migration_is_refused(self):
        self.add("20990101_new.sql", "CREATE TABLE grants.migrate_test (id int);")
        self.migrate()
        self.add("20990101_new.sql", "CREATE TABLE grants.migrate_test (id bigint);")
        with self.assertRaisesRegex(migrate_script.MigrationError, "edited after it was applied"):
            self.migrate()

    def test_status_changes_nothing(self):
        self.add("20990101_new.sql", "CREATE TABLE grants.migrate_test (id int);")
        self.assertEqual(self.migrate(status_only=True), ["20990101_new.sql"])
        self.assertEqual(self.query("SELECT to_regclass('grants.schema_migrations')"), [(None,)])

    def test_database_without_the_baseline_is_refused(self):
        with mock.patch.object(migrate_script, "BASELINE_CHECK", "SELECT false"):
            with self.assertRaisesRegex(migrate_script.MigrationError, "missing schema.sql"):
                self.migrate()

    def test_plpgsql_begin_is_preserved(self):
        self.add(
            "20990101_block.sql",
            "BEGIN;\nDO $$\nBEGIN\n  CREATE TABLE grants.migrate_test (id int);\nEND\n$$;\nCOMMIT;\n",
        )
        self.assertEqual(self.migrate(), ["20990101_block.sql"])


if __name__ == "__main__":
    unittest.main()
