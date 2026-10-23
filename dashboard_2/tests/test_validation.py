from app.extraction.schemas import (
    ExtractedOpportunity,
    ExtractedRequirement,
    ExtractionResult,
)
from app.extraction.validation import validate


def test_validation_preserves_verified_data_and_drops_unverified_fields() -> None:
    result = ExtractionResult(
        opportunities=[
            ExtractedOpportunity(
                title="  Community Grant ",
                funder="  Example Foundation ",
                deadline="2027-04-15",
                award_amount=25000,
                evidence_text="Applications open for Community Grant",
                requirements=[
                    ExtractedRequirement(
                        description="  Serve children in the region  ",
                        application_type="application",
                        evidence_text="Applicants must serve children",
                    ),
                    ExtractedRequirement(
                        description="Annual audit required",
                        application_type="web_form",
                        evidence_text="Invented audit requirement",
                    ),
                ],
            ),
            ExtractedOpportunity(
                title="community grant",
                funder="Duplicate",
                deadline=None,
                award_amount=None,
                evidence_text="duplicate",
                requirements=[],
            ),
        ]
    )

    opportunities = validate(
        result,
        "Applications open for Community Grant. Applicants must serve children.",
    )

    assert len(opportunities) == 1
    opportunity = opportunities[0]
    assert opportunity.title == "Community Grant"
    assert opportunity.funder == "Example Foundation"
    assert str(opportunity.deadline) == "2027-04-15"
    assert str(opportunity.award_amount) == "25000.00"
    assert opportunity.evidence_found is True
    assert opportunity.requirements[0].description == "Serve children in the region"
    assert opportunity.requirements[0].evidence_text == "Applicants must serve children"
    assert opportunity.requirements[1].evidence_text is None
