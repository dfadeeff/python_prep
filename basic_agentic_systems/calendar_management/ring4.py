import anthropic
from dotenv import load_dotenv
from multiple_tools import tools
import json

load_dotenv()
client = anthropic.Anthropic()
MODEL = "claude-sonnet-5-5"


def call_claude(messages, system=None, tools=None, **extra):
    kwargs = {"model": MODEL, "max_tokens": 1024, "messages": messages}
    if system:
        kwargs["system"] = system
    if tools:
        kwargs["tools"] = tools
    kwargs.update(extra)
    return client.messages.create(**kwargs)


def run_tool(name, tool_input):
    if name == "create_calendar_event":
        if "attendees" in tool_input and len(tool_input["attendees"]) > 10:
            raise ValueError("Too many attendees (max 10)")
        return {
            "event_id": "evt_123",
            "status": "created",
            "title": tool_input["title"],
        }
    if name == "list_calendar_events":
        return {
            "events": [{"title": "Existing meeting",
                        "start": "14:00",
                        "end": "15:00"}]
        }
    raise ValueError(f"Unknown tool: {name}")


if __name__ == "__main__":
    messages = [{
        "role": "user",
        "content": "Schedule a one-hour all-hands on Dec 30, 2026 at 10am with everyone:" + ", ".join(
            f"user{i}@example.com" for i in range(15)),
    }]
    response = call_claude(messages, tools=tools)

    print("".join(b.text for b in response.content if b.type == "text"))

    while response.stop_reason == "tool_use":
        tool_results = []
        for block in response.content:
            if block.type == "tool_use":
                try:
                    result = run_tool(block.name, block.input)
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": json.dumps(result),

                    })
                except Exception as exc:
                    # Signal failure so Claude can retry or ask for clarification.
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": str(exc),
                        "is_error": True,
                    })

        messages.append({
            "role": "assistant",
            "content": response.content
        })
        messages.append({
            "role": "user",
            "content": tool_results
        })
        response = call_claude(messages, tools=tools)
    final_text = next(block for block in response.content if block.type == "text")
    print(final_text.text)

