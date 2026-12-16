"""Orchestrates Scout → Librarian → Editor → Reviewer (+ rewrite)."""

from __future__ import annotations

import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, TypeVar

from groq import RateLimitError
from rich.console import Console

from src.agents.agents import (
    build_editor_chain,
    build_librarian_agent,
    build_rewrite_chain,
    build_reviewer_chain,
    build_scout_agent,
)

console = Console()
OUTPUTS = Path(__file__).resolve().parents[2] / "outputs"
MAX_REWRITE_ROUNDS = 2
T = TypeVar("T")


def _last_text(result: dict) -> str:
    messages = result.get("messages") or []
    if not messages:
        return ""
    content = getattr(messages[-1], "content", None)
    return content if isinstance(content, str) else str(content)


def _needs_revision(feedback: str) -> bool:
    upper = feedback.upper()
    if "NEEDS_REVISION" in upper:
        return True
    if "\nOK" in upper or upper.strip().endswith("OK") or "VERDICT:\nOK" in upper:
        return False
    # If unclear, treat as needs revision only when score is low-ish is skipped;
    # default: OK if "OK" appears in verdict area.
    return "VERDICT:" in upper and "OK" not in upper.split("VERDICT:")[-1][:40]


def _with_rate_limit_retry(label: str, fn: Callable[[], T], *, attempts: int = 4) -> T:
    """Retry on Groq TPM/OTPM 429s with a short backoff."""
    last: Exception | None = None
    for i in range(attempts):
        try:
            return fn()
        except RateLimitError as exc:
            last = exc
            wait = 8 + i * 5
            console.print(
                f"[yellow]{label}: rate limit — waiting {wait}s "
                f"(try {i + 1}/{attempts})[/yellow]"
            )
            time.sleep(wait)
    assert last is not None
    raise last


def run_research_pipeline(topic: str) -> dict:
    """Run the full multi-agent jobs briefing pipeline for a topic."""
    state: dict[str, str] = {"topic": topic}

    console.rule("[bold]1 · Scout (search)")
    scout = build_scout_agent()
    scout_out = _with_rate_limit_retry(
        "Scout",
        lambda: scout.invoke(
            {
                "messages": [
                    (
                        "user",
                        "Research this topic with focus on Islamabad, Lahore, "
                        f"and Rawalpindi:\n{topic}",
                    )
                ]
            }
        ),
    )
    state["search_results"] = _last_text(scout_out)
    console.print(state["search_results"][:1200] + ("..." if len(state["search_results"]) > 1200 else ""))

    # Free-tier TPM window needs a beat between agents.
    time.sleep(6)

    console.rule("[bold]2 · Librarian (scrape)")
    # Keep context small — Scout output + tools can blow Groq TPM.
    search_for_librarian = state["search_results"][:1500]
    librarian = build_librarian_agent()
    librarian_out = _with_rate_limit_retry(
        "Librarian",
        lambda: librarian.invoke(
            {
                "messages": [
                    (
                        "user",
                        "From these search results, pick 2–3 strongest URLs and scrape them.\n\n"
                        f"Topic: {topic}\n\nSearch results:\n{search_for_librarian}",
                    )
                ]
            }
        ),
    )
    state["scraped_content"] = _last_text(librarian_out)
    console.print(state["scraped_content"][:1200] + ("..." if len(state["scraped_content"]) > 1200 else ""))

    research_combined = (
        f"SEARCH RESULTS:\n{state['search_results'][:2000]}\n\n"
        f"SCRAPED / DETAILED NOTES:\n{state['scraped_content'][:3000]}"
    )
    state["research"] = research_combined

    time.sleep(6)

    console.rule("[bold]3 · Editor (draft report)")
    editor = build_editor_chain()
    state["report"] = _with_rate_limit_retry(
        "Editor",
        lambda: editor.invoke({"topic": topic, "research": research_combined}),
    )
    console.print(state["report"][:1500] + ("..." if len(state["report"]) > 1500 else ""))

    time.sleep(6)

    console.rule("[bold]4 · Reviewer (+ rewrite if needed)")
    reviewer = build_reviewer_chain()
    rewriter = build_rewrite_chain()
    feedback = _with_rate_limit_retry(
        "Reviewer",
        lambda: reviewer.invoke(
            {"report": state["report"], "research": research_combined}
        ),
    )
    state["feedback"] = feedback
    console.print(feedback)

    rounds = 0
    while _needs_revision(feedback) and rounds < MAX_REWRITE_ROUNDS:
        rounds += 1
        console.print(f"[yellow]Rewrite round {rounds}...[/yellow]")
        state["report"] = _with_rate_limit_retry(
            f"Rewrite {rounds}",
            lambda: rewriter.invoke(
                {
                    "topic": topic,
                    "research": research_combined,
                    "report": state["report"],
                    "feedback": feedback,
                }
            ),
        )
        feedback = _with_rate_limit_retry(
            f"Reviewer {rounds}",
            lambda: reviewer.invoke(
                {"report": state["report"], "research": research_combined}
            ),
        )
        state["feedback"] = feedback
        console.print(feedback)

    OUTPUTS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    out_path = OUTPUTS / f"report-{stamp}.md"
    latest = OUTPUTS / "report.md"
    body = (
        f"# Jobs Briefing\n\n"
        f"**Topic:** {topic}\n\n"
        f"{state['report']}\n\n"
        f"---\n\n## Reviewer feedback\n\n{state['feedback']}\n"
    )
    out_path.write_text(body, encoding="utf-8")
    latest.write_text(body, encoding="utf-8")
    state["report_path"] = str(latest)
    console.print(f"[green]Saved[/green] {latest}")

    return state
