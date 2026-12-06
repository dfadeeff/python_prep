import anthropic
from dotenv import load_dotenv
from tools_schema3 import tools
from tool_functions_basic import TOOL_FUNCTIONS
import json

load_dotenv()
client = anthropic.Anthropic()
MODEL = "claude-sonnet-5-5"
MAX_TURNS = 5

SYSTEM = """You are a concise travel assistant.
Rules:
- Always use the tools for current weather and time. Never guess them.
- Use Fahrenheit for cities in the US and Celsius everywhere else.
- If a city name is ambiguous (e.g. Portland, Springfield), ask which one before calling any tool.
- Answer in at most two sentences."""


def call_claude(messages, system=None, tools=None, **extra):
    kwargs = {"messages": messages, "max_tokens": 1024, "model": MODEL}
    if system:
        kwargs['system'] = system
    if tools:
        kwargs['tools'] = tools
    kwargs.update(extra)
    return client.messages.create(**kwargs)


def add_user_message(messages, content):
    user_message = {"role": "user", "content": content}
    messages.append(user_message)


def add_assistant_message(messages, content):
    assistant_message = {"role": "assistant", "content": content}
    messages.append(assistant_message)


if __name__ == "__main__":
    messages = []
    add_user_message(messages,
                     "Which is warmer right now, SF or NYC or Seattle? Tell me the local time in the warmer one.")

    response = call_claude(messages, tools=tools, system=SYSTEM)
    turns = 0

    while response.stop_reason == "tool_use" and turns < MAX_TURNS:
        turns += 1
        tool_uses = [b for b in response.content if b.type == "tool_use"]
        print("turns :", turns)
        print(f"\n--- Round {turns}: {[(t.name, t.input) for t in tool_uses]}")

        tool_results = []
        for tool_use in tool_uses:
            try:
                result = TOOL_FUNCTIONS[tool_use.name](**tool_use.input)
                tool_results.append({"type": "tool_result", "tool_use_id": tool_use.id,
                                     "content": json.dumps(result)})

            except Exception as e:
                tool_results.append({"type": "tool_result", "tool_use_id": tool_use.id,
                                     "content": str(e), "is_error": True})

        add_assistant_message(messages, response.content)
        add_user_message(messages, tool_results)

        response = call_claude(messages, tools=tools, system=SYSTEM)

    if response.stop_reason == "tool_use":
        print(f"Stopped after {turns} rounds; the task may be incomplete.")
    else:
        print("".join(b.text for b in response.content if b.type == "text"))
