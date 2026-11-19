"""Safety and dataset-contract tests for the local synthetic demo helper."""
import unittest

from app.demo_data import (
    LOCAL_HOSTS,
    OPPORTUNITIES,
    SYNTHETIC_SOURCE,
    validate_local_database_url,
)


class LocalDemoDataSafetyTests(unittest.TestCase):
    def test_only_loopback_postgres_urls_are_accepted(self):
        for host in LOCAL_HOSTS:
            with self.subTest(host=host):
                self.assertEqual(
                    validate_local_database_url(
                        f"postgresql://demo:demo@{host}:5432/grants_demo"
                    ),
                    f"postgresql://demo:demo@{host}:5432/grants_demo",
                )

    def test_hosted_and_non_postgres_urls_are_rejected(self):
        for url in (
            "postgresql://user:pass@project.supabase.co:6543/postgres?sslmode=require",
            "postgresql://user:pass@db.example.com:5432/grants",
            "sqlite:///tmp/grants.db",
            "postgresql://user:pass@localhost/",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                validate_local_database_url(url)

    def test_fixture_is_explicitly_synthetic_and_covers_key_demo_states(self):
        self.assertEqual(len(OPPORTUNITIES), 5)
        self.assertTrue(all(item["title"].startswith("DEMO — ") for item in OPPORTUNITIES))
        self.assertEqual(SYNTHETIC_SOURCE, "LOCAL DEMO — SYNTHETIC")
        self.assertEqual({item["stage"] for item in OPPORTUNITIES}, {0, 2, 3, 4, 6})
        awarded = next(item for item in OPPORTUNITIES if item["key"] == "awarded")
        self.assertEqual((awarded["stage"], awarded["outcome"]), (6, "won"))
        lost = next(item for item in OPPORTUNITIES if item["key"] == "lost")
        self.assertEqual(lost["outcome"], "lost")


if __name__ == "__main__":
    unittest.main()
