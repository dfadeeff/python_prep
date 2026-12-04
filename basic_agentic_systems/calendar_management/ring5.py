# Ring 5: The tool runner SDK abstraction.

import json
import anthropic
from anthropic import beta_tool
from dotenv import load_dotenv

load_dotenv()
client = anthropic.Anthropic()
MODEL = "claude-sonnet-5-5"


@beta_tool
def create_calendar_event(
        title: str,
        start: str,
        end: str,
        attendees: list[str] | None = None,
        recurrence: dict | None = None,
) -> str:
    """Create a calendar event with attendees and optional recurrence.
    Args:
        title: Event title.
        start: Start time in ISO 8601 format.
        end: End time in ISO 8601 format.
        attendees: Email addresses to invite.
        recurrence: Dict with 'frequency' (daily, weekly, monthly) and 'count'.
    """
    if attendees and len(attendees) > 10:
        raise ValueError("Too many attendees (max 10)")
    return json.dumps({"event_id": "evt_123", "status": "created", "title": title})


@beta_tool
def list_calendar_events(date: str) -> str:
    """List all calendar events on a given date.

    Args:
        date: Date in YYYY-MM-DD format.
    """
    return json.dumps(
        {"events": [{"title": "Existing meeting", "start": "14:00", "end": "15:00"}]}
    )


tools = [create_calendar_event, list_calendar_events]


def run_agent(messages, system=None, tools=None, **extra):
    kwargs = {"messages": messages, "max_tokens": 1024, "model": MODEL}
    if system:
        kwargs["system"] = system
    if tools:
        kwargs["tools"] = tools
    kwargs.update(extra)
    return client.beta.messages.tool_runner(**kwargs).until_done()


if __name__ == "__main__":
    messages = [
        {
            "role": "user",
            "content": "Check what I have on December 30, 2026, then schedule a one-hour planning session that day that avoids any conflicts.",
        }
    ]
    final_message = run_agent(messages, tools=tools)
    for block in final_message.content:
        if block.type == "text":
            print(block.text)
