"""CLI entry — Pakistan Jobs Briefing Desk (Islamabad · Lahore · Rawalpindi)."""

import sys

from src.pipelines.pipeline import run_research_pipeline

DEFAULT_TOPIC = (
    "Software and AI job market in Pakistan 2026, "
    "with focus on Islamabad, Lahore, and Rawalpindi"
)


def main() -> None:
    topic = " ".join(sys.argv[1:]).strip() or DEFAULT_TOPIC
    print(f"Topic: {topic}\n")
    state = run_research_pipeline(topic)
    print("\n======== FINAL REPORT ========\n")
    print(state["report"])
    print("\n======== REVIEWER ========\n")
    print(state["feedback"])
    print(f"\nSaved to: {state.get('report_path')}")


if __name__ == "__main__":
    main()
