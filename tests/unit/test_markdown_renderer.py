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
        )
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
        )
    )

    assert "Project name: \\[demo\\]\\*" in document


def test_invalid_clock_value_is_typed_generation_error():
    with pytest.raises(SyncError) as error:
        MarkdownRenderer(clock=lambda: "not-a-datetime").render(ProjectMetadata())

    assert error.value.code is ErrorCode.GENERATION_FAILED


def test_unsupported_language_is_typed_language_error():
    with pytest.raises(SyncError) as error:
        MarkdownRenderer(
            clock=lambda: datetime(2025, 1, 1, 0, 0, 0)
        ).render(ProjectMetadata(), language="French")

    assert error.value.code is ErrorCode.LANGUAGE_RESOLUTION_FAILED
