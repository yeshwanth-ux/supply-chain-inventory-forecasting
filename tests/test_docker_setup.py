"""Static validation for the containerized application environment."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class DockerSetupTests(unittest.TestCase):
    def test_application_image_is_non_root_and_uses_runtime_dependencies(self) -> None:
        dockerfile = (ROOT / "docker" / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn("FROM python:3.11-slim-bookworm", dockerfile)
        self.assertIn("COPY requirements-docker.txt", dockerfile)
        self.assertIn("USER app", dockerfile)
        self.assertIn('ENTRYPOINT ["supply-chain-entrypoint"]', dockerfile)
        self.assertIn('"--load-postgres"', dockerfile)
        self.assertNotIn("COPY . ", dockerfile)

    def test_entrypoint_validates_input_and_executes_command(self) -> None:
        entrypoint = (ROOT / "docker" / "app" / "entrypoint.sh").read_text(
            encoding="utf-8"
        )
        self.assertIn("set -eu", entrypoint)
        self.assertIn('if [ ! -d "$input_dir" ]', entrypoint)
        self.assertIn('exec "$@"', entrypoint)

    def test_core_compose_stack_connects_app_to_healthy_postgres(self) -> None:
        compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
        self.assertIn("  app:\n", compose)
        self.assertIn("POSTGRES_HOST: postgres", compose)
        self.assertIn("condition: service_healthy", compose)
        self.assertIn("pg_isready", compose)
        self.assertIn("./data/synthetic:/app/data/synthetic:ro", compose)
        self.assertIn("postgres_data:/var/lib/postgresql/data", compose)
        self.assertNotIn("env_file:", compose)

    def test_optional_services_use_profiles(self) -> None:
        compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
        self.assertGreaterEqual(compose.count('profiles: ["airflow"]'), 5)
        self.assertEqual(compose.count('profiles: ["sqlserver"]'), 2)

    def test_build_context_excludes_secrets_and_large_local_artifacts(self) -> None:
        ignored = (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
        for item in (".env", ".venv", "data/processed", "models", "tests"):
            self.assertIn(item, ignored)
        example = (ROOT / ".env.example").read_text(encoding="utf-8")
        self.assertIn("POSTGRES_PASSWORD=replace_me", example)


if __name__ == "__main__":
    unittest.main()
