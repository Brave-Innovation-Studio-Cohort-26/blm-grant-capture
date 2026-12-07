"""Screen saved opportunities against the match profile and print the results.

    python -m app.screen_opportunities            # every opportunity
    python -m app.screen_opportunities 2 5        # only these opportunity IDs

Results are printed, not stored: the current 3-table schema has no place for
gate results yet (fit_scores was dropped with the old schema).
"""

import logging
import sys

from sqlalchemy import select

from app.core.logging import setup_logging
from app.db.database import get_api_session_factory
from app.db.models import Opportunity
from app.screening import profile
from app.screening.gate import screen

log = logging.getLogger("screening")

ICON = {"pass": "PASS   ", "fail": "FAIL   ", "unclear": "UNCLEAR"}


def main() -> None:
    setup_logging()
    ids = [int(a) for a in sys.argv[1:]]

    with get_api_session_factory()() as db:
        stmt = select(Opportunity).order_by(Opportunity.opportunity_id)
        if ids:
            stmt = stmt.where(Opportunity.opportunity_id.in_(ids))
        opportunities = list(db.scalars(stmt))

        print(f"\nScreening {len(opportunities)} opportunities against profile v{profile.PROFILE_VERSION}\n")
        summary = []
        for opp in opportunities:
            source = "\n\n".join(d.extracted_text or "" for d in opp.documents)
            try:
                gate = screen(opp.title, opp.funder, opp.deadline, opp.award_amount, source)
            except Exception:
                log.exception("could not screen opportunity %d", opp.opportunity_id)
                continue

            print(f"#{opp.opportunity_id} {opp.title} ({opp.funder or 'funder unknown'})")
            print(f"  OVERALL: {gate.overall.upper()}")
            for r in gate.rules:
                print(f"  {ICON[r.result]} {r.rule:<22} [{r.by}] {r.reason}")
            print()
            summary.append((opp.opportunity_id, opp.title, gate.overall))

        print("Summary:")
        for opportunity_id, title, overall in summary:
            print(f"  #{opportunity_id:<4} {overall.upper():<8} {title}")


if __name__ == "__main__":
    main()
