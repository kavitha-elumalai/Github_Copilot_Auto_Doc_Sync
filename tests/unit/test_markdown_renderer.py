from datetime import datetime

import pytest

from docs_sync.errors import ErrorCode, SyncError
from docs_sync.models import ProjectMetadata
from docs_sync.renderer.markdown_renderer import MarkdownRenderer


def test_fixed_clock_renders_ist_and_normalized_fields():
    clock = lambda: datetime(2025, 1, 15, 18, 30, 45)

    document = MarkdownRenderer(clock=clock).render(
        ProjectMetadata(
            dependencies=("B==2", "A==1"),
            environment_variables=("B_TOKEN", "A_PASSWORD"),
            api_routes=("GET /health",),
            functions=("health",),
            directory_structure=("src/", "src/app.py"),
            configuration_files=None,
            configuration_metadata=("pyproject.toml",),
        ),
        language="en",
    )

    assert "- Project name: Not Found" in document
    assert "- Version: Not Found" in document
    assert "A\\_PASSWORD" in document
    assert "B\\_TOKEN" in document
    assert "- Last synchronized: 2025-01-16 00:00:45 IST" in document
    assert "### Configuration Files\n- Not Found" in document


def test_collection_items_are_markdown_escaped():
    document = MarkdownRenderer(
        clock=lambda: datetime(2025, 1, 1, 0, 0, 0)
    ).render(
        ProjectMetadata(
            project_name="[demo]*",
            description="ignored",
        ),
        language="en",
    )

    assert "Project name: \\[demo\\]\\*" in document


def test_invalid_clock_value_is_typed_generation_error():
    with pytest.raises(SyncError) as error:
        MarkdownRenderer(clock=lambda: "not-a-datetime").render(
            ProjectMetadata(), language="en"
        )

    assert error.value.code is ErrorCode.GENERATION_FAILED


def test_unsupported_language_is_typed_language_error():
    with pytest.raises(SyncError) as error:
        MarkdownRenderer(
            clock=lambda: datetime(2025, 1, 1, 0, 0, 0)
        ).render(ProjectMetadata(), language="Japanese")

    assert error.value.code is ErrorCode.LANGUAGE_RESOLUTION_FAILED


@pytest.mark.parametrize(
    ("language", "expected_heading"),
    [
        ("en", "# Project Documentation"),
        ("es", "# Documentación del proyecto"),
        ("fr", "# Documentation du projet"),
        ("de", "# Projektdokumentation"),
    ],
)
def test_renderer_provides_one_selected_language(language, expected_heading):
    document = MarkdownRenderer(
        clock=lambda: datetime(2025, 1, 1, 0, 0, 0)
    ).render(ProjectMetadata(), language=language)

    assert expected_heading in document
    assert document.count("# Project Documentation") == (
        1 if language == "en" else 0
    )


@pytest.mark.parametrize(
    ("filename", "text", "expected_language"),
    [
        (
            "PROJECT_DOCS.md",
            "Este es el documento del proyecto. Contiene información y detalles "
            "sobre la aplicación y sus funciones principales. Descripción completa.",
            "es",
        ),
        (
            "README.md",
            "Ceci est la documentation du projet. Elle contient des informations "
            "sur l’application et ses principales fonctionnalités. Présentation.",
            "fr",
        ),
        (
            "notes.md",
            "Dies ist die Dokumentation des Projekts. Sie enthält Informationen "
            "über die Anwendung und ihre wichtigsten Funktionen. Beschreibung.",
            "de",
        ),
    ],
)
def test_existing_markdown_language_detection(
    tmp_path, filename, text, expected_language
):
    (tmp_path / filename).write_text(text, encoding="utf-8")

    assert MarkdownRenderer.resolve_existing_language(tmp_path) == expected_language


def test_existing_language_uses_documentation_precedence(tmp_path):
    (tmp_path / "PROJECT_DOCS.md").write_text(
        "This is the project documentation. It contains information about the "
        "application, its functions, configuration, and supported dependencies.",
        encoding="utf-8",
    )
    (tmp_path / "README.md").write_text(
        "Este es el documento del proyecto. Contiene información y detalles "
        "sobre la aplicación y sus funciones principales.",
        encoding="utf-8",
    )

    assert MarkdownRenderer.resolve_existing_language(tmp_path) == "en"


def test_existing_language_returns_none_for_short_or_ambiguous_documents(tmp_path):
    (tmp_path / "README.md").write_text("# App\n", encoding="utf-8")

    assert MarkdownRenderer.resolve_existing_language(tmp_path) is None
