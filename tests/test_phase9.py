"""Phase 9: Delivery tests."""
from __future__ import annotations

import os
import re


# ---------------------------------------------------------------------------
# Dockerfile
# ---------------------------------------------------------------------------

def test_dockerfile_exists():
    assert os.path.isfile("Dockerfile")


def test_dockerfile_has_multistage():
    content = open("Dockerfile").read()
    assert content.count("FROM ") >= 2, "Expected multi-stage build"


def test_dockerfile_has_healthcheck():
    assert "HEALTHCHECK" in open("Dockerfile").read()


def test_dockerfile_non_root_user():
    assert "USER appuser" in open("Dockerfile").read()


def test_dockerfile_exposes_8000():
    assert "EXPOSE 8000" in open("Dockerfile").read()


# ---------------------------------------------------------------------------
# docker-compose.yml
# ---------------------------------------------------------------------------

def test_compose_exists():
    assert os.path.isfile("docker-compose.yml")


def test_compose_has_migrate_service():
    assert "migrate:" in open("docker-compose.yml").read()


def test_compose_has_healthcheck_dependency():
    content = open("docker-compose.yml").read()
    assert "service_healthy" in content


def test_compose_has_named_volume():
    assert "pgdata:" in open("docker-compose.yml").read()


def test_compose_migrate_runs_alembic():
    assert "alembic upgrade head" in open("docker-compose.yml").read()


# ---------------------------------------------------------------------------
# .env.example
# ---------------------------------------------------------------------------

def test_env_example_exists():
    assert os.path.isfile(".env.example")


def test_env_example_has_required_keys():
    content = open(".env.example").read()
    required = [
        "SECRET_KEY", "DATABASE_URL", "BLUR_THRESHOLD",
        "DEFAULT_SEARCH_THRESHOLD", "SEARCH_RATE_LIMIT", "AUTH_RATE_LIMIT",
        "FACE_ENGINE_CONCURRENCY", "DB_POOL_SIZE",
    ]
    for key in required:
        assert key in content, f"Missing {key} in .env.example"


# ---------------------------------------------------------------------------
# Migration 0002
# ---------------------------------------------------------------------------

def test_migration_0002_exists():
    assert os.path.isfile("app/db/migrations/versions/0002_add_performance_indexes.py")


def test_migration_0002_has_correct_revision():
    content = open("app/db/migrations/versions/0002_add_performance_indexes.py").read()
    assert 'revision = "0002"' in content
    assert 'down_revision = "0001"' in content


def test_migration_0002_creates_indexes():
    content = open("app/db/migrations/versions/0002_add_performance_indexes.py").read()
    assert "ix_searches_user_id" in content
    assert "ix_search_results_search_id" in content
    assert "ix_case_notes_case_id" in content


# ---------------------------------------------------------------------------
# create_admin script
# ---------------------------------------------------------------------------

def test_create_admin_script_exists():
    assert os.path.isfile("scripts/create_admin.py")


def test_create_admin_uses_argon2():
    content = open("scripts/create_admin.py").read()
    assert "hash_password" in content


def test_create_admin_sets_admin_role():
    assert '"admin"' in open("scripts/create_admin.py").read()


# ---------------------------------------------------------------------------
# README
# ---------------------------------------------------------------------------

def test_readme_exists():
    assert os.path.isfile("README.md")


def test_readme_has_quickstart():
    content = open("README.md", encoding="utf-8").read()
    assert "Quick Start" in content
    assert "docker compose" in content.lower()


def test_readme_has_api_reference():
    assert "API Reference" in open("README.md", encoding="utf-8").read()


def test_readme_has_env_table():
    assert "SECRET_KEY" in open("README.md", encoding="utf-8").read()


# ---------------------------------------------------------------------------
# Config completeness
# ---------------------------------------------------------------------------

def test_all_phase8_settings_in_config():
    from app.core.config import get_settings
    s = get_settings()
    assert hasattr(s, "db_pool_size")
    assert hasattr(s, "db_max_overflow")
    assert hasattr(s, "db_pool_timeout")
    assert hasattr(s, "face_engine_concurrency")
    assert hasattr(s, "gallery_cache_ttl")
    assert hasattr(s, "identity_cache_ttl")
    assert hasattr(s, "search_rate_limit")
    assert hasattr(s, "auth_rate_limit")


def test_secret_key_validator_exists():
    import inspect
    from app.core.config import Settings
    src = inspect.getsource(Settings)
    assert "secret_key_not_default" in src


# ---------------------------------------------------------------------------
# Full app import smoke test
# ---------------------------------------------------------------------------

def test_app_creates_without_error():
    from app.main import create_app
    app = create_app()
    assert app is not None


def test_all_routers_registered():
    from app.main import app
    # _IncludedRouter objects don't expose .path; check count of included routers
    # (health + auth + detect + gallery + search + cases = 6 routers beyond the 4 default routes)
    non_default = [r for r in app.routes if not hasattr(r, "path") or r.path not in
                   {"/openapi.json", "/docs", "/docs/oauth2-redirect", "/redoc"}]
    assert len(non_default) >= 5, f"Expected ≥5 routers, got {len(non_default)}: {non_default}"
