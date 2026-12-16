"""Agents for the Pakistan Jobs Briefing Desk.

Scout / Librarian  → tool-using agents (create_agent)
Editor / Reviewer  → prompt chains (no tools)
"""

from __future__ import annotations

from pathlib import Path

from langchain.agents import create_agent
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

from llm import get_llm
from src.tools.tools import scrape_url, web_search

PROMPTS = Path(__file__).resolve().parents[2] / "prompts"


def _prompt(name: str) -> str:
    return (PROMPTS / name).read_text(encoding="utf-8")


def build_scout_agent():
    """Search the web for Islamabad / Lahore / Rawalpindi job-market sources."""
    return create_agent(
        model=get_llm(),
        tools=[web_search],
        system_prompt=_prompt("scout.md"),
        name="scout",
    )


def build_librarian_agent():
    """Scrape 2–3 best URLs and summarize with citations."""
    return create_agent(
        model=get_llm(),
        tools=[scrape_url],
        system_prompt=_prompt("librarian.md"),
        name="librarian",
    )


def build_editor_chain():
    """Turn research notes into a structured tri-city jobs briefing."""
    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", _prompt("editor.md")),
            (
                "human",
                "Topic: {topic}\n\nResearch notes:\n{research}\n\n"
                "Write the full briefing now.",
            ),
        ]
    )
    return prompt | get_llm() | StrOutputParser()


def build_reviewer_chain():
    """Score the briefing and say OK or NEEDS_REVISION."""
    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", _prompt("reviewer.md")),
            (
                "human",
                "Research notes (for fact-check context):\n{research}\n\n"
                "Report to review:\n{report}",
            ),
        ]
    )
    return prompt | get_llm() | StrOutputParser()


def build_rewrite_chain():
    """Editor rewrite using reviewer feedback."""
    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", _prompt("editor.md")),
            (
                "human",
                "Revise the briefing using the reviewer feedback. "
                "Keep the required structure and only use the research notes.\n\n"
                "Topic: {topic}\n\n"
                "Research notes:\n{research}\n\n"
                "Current report:\n{report}\n\n"
                "Reviewer feedback:\n{feedback}",
            ),
        ]
    )
    return prompt | get_llm() | StrOutputParser()
