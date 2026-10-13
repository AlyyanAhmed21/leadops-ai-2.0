
from app.db.base import Base
from app.models import Lead, QualificationResult, LeadActivity


def test_all_models_are_registered():
    expected_tables = {
        "leads",
        "qualification_results",
        "lead_activities",
    }

    assert expected_tables.issubset(Base.metadata.tables.keys())


def test_lead_has_expected_columns():
    columns = Lead.__table__.columns.keys()

    assert "id" in columns
    assert "email" in columns
    assert "status" in columns
    assert "score" in columns


def test_qualification_result_has_bant_scores():
    columns = QualificationResult.__table__.columns.keys()

    assert "budget_score" in columns
    assert "authority_score" in columns
    assert "need_score" in columns
    assert "timeline_score" in columns
    assert "total_score" in columns


def test_lead_activity_has_metadata_column():
    columns = LeadActivity.__table__.columns.keys()

    assert "lead_id" in columns
    assert "type" in columns
    assert "metadata" in columns
