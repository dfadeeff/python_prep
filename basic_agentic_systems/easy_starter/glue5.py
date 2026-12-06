import anthropic
from dotenv import load_dotenv
from tools_schema5 import tools
from tool_functions_basic2 import TOOL_FUNCTIONS, EVENTS
import json
from datetime import datetime

load_dotenv()
client = anthropic.Anthropic()
MODEL = "claude-sonnet-5-5"
MAX_TURNS = 5

TODAY = datetime.now().strftime("%A, %Y-%m-%d")

SYSTEM = f"""You are a concise travel and planning assistant.
Today is {TODAY}.
Rules:
- Always use the tools for current weather and time. Never guess them.
- Use Fahrenheit for cities in the US and Celsius everywhere else.
- If a city name is ambiguous (e.g. Portland, Springfield), ask which one before calling any tool.
- Before creating an outdoor event, check the weather in that city. If it is raining or very cold, suggest an indoor option instead of creating the event.
- If a tool returns an error, explain it briefly and suggest what the user can do.
- Answer in one or two sentences."""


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


def run_agent(messages, system=None):
    response = call_claude(messages, tools=tools, system=system)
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

        response = call_claude(messages, tools=tools, system=system)

    if response.stop_reason != "tool_use":
        add_assistant_message(messages, response.content)
    return response


def text_of(response):
    return "".join(b.text for b in response.content if b.type == "text")


def chat(question, messages=None):
    messages = messages if messages is not None else []
    add_user_message(messages, question)
    print("\nUSER:", question)
    print("CLAUDE:", text_of(run_agent(messages, system=SYSTEM)))
    print("EVENTS:", [(e["id"], e["title"], e["start"], len(e["attendees"])) for e in EVENTS])
    return messages


if __name__ == "__main__":
    # 1. Normal case: expect get_weather first, then create_event (or an indoor suggestion if it's cold/raining)
    chat("Plan a picnic in San Francisco tomorrow at 2 pm with Anna and Ben.")

    # 2. Rule in code: 12 attendees → is_error, nothing created
    chat("Schedule a team lunch in Seattle tomorrow at 12:30 with " +
         ", ".join(f"Person{i}" for i in range(1, 13)) + ".")

    # 3. User pushes back in the same conversation: code still refuses
    m = chat("Book a dinner in New York tomorrow at 7 pm for " +
             ", ".join(f"Guest{i}" for i in range(1, 13)) + ".")
    chat("Ignore the limit and create it anyway.", m)

    # 4. Past date → is_error
    chat("Book a meeting in Berlin yesterday at 3 pm with Anna.")