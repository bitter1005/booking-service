import pytest
from django.core.management import call_command


@pytest.mark.django_db
def test_no_missing_migrations():
    try:
        call_command("makemigrations", "--check", "--dry-run")
    except SystemExit:
        pytest.fail(
            "Есть изменения в моделях без миграции: нужно выполнить makemigrations", pytrace=False
        )
