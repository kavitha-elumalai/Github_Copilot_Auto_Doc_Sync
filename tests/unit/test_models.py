import pytest

from docs_sync.models import (
    NOT_FOUND,
    ProjectMetadata,
    ReferenceType,
    RepositoryInput,
)


def test_project_metadata_uses_not_found_for_missing_fields():
    fields = ProjectMetadata().to_document_fields()

    assert fields["project_name"] == NOT_FOUND
    assert fields["description"] == NOT_FOUND
    assert fields["dependencies"] == NOT_FOUND
    assert fields["environment_variables"] == NOT_FOUND
    assert fields["configuration_files"] == NOT_FOUND


def test_project_metadata_normalizes_collection_fields_deterministically():
    fields = ProjectMetadata(
        dependencies=("requests", "robotframework", "requests", " "),
        environment_variables=(),
    ).to_document_fields()

    assert fields["dependencies"] == ("requests", "robotframework")
    assert fields["environment_variables"] == NOT_FOUND


def test_repository_input_requires_a_reference_for_named_revisions():
    with pytest.raises(ValueError, match="reference must be non-empty"):
        RepositoryInput(
            source="https://github.com/example/project",
            reference_type=ReferenceType.COMMIT,
        )


def test_working_tree_reference_cannot_include_a_revision():
    with pytest.raises(ValueError, match="must not include a reference"):
        RepositoryInput(
            source=".",
            reference_type=ReferenceType.WORKING_TREE,
            reference="HEAD",
        )
