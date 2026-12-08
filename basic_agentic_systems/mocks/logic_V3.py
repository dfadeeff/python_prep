import anthropic
from dotenv import load_dotenv
from tools_V3 import tools
from tool_function_V3 import TOOL_FUNCTIONS
import json

load_dotenv()
client = anthropic.Anthropic()
MODEL = "claude-sonnet-5-5"
MAX_TURNS = 5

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


def get_text_of(response):
    return "".join([b.text for b in response.content if b.type == "text"])


if __name__ == "__main__":
    messages = []
    add_user_message(messages, "What's the status of Ben's order?")
    response = call_claude(messages, tools=tools)

    turns = 0
    while response.stop_reason == "tool_use" and turns < MAX_TURNS:
        turns += 1


        tool_results = []
        for b in response.content:
            if b.type == "tool_use" :
                print(f"Round {turns}: {b.name} {b.input}")
                try:
                    result = TOOL_FUNCTIONS[b.name](**b.input)
                    tool_results.append({"type": "tool_result", "tool_use_id": b.id,
                                     "content": json.dumps(result)})
                except Exception as e:
                    tool_results.append({"type": "tool_result", "tool_use_id": b.id,
                                         "content": str(e), "is_error": True})

        add_assistant_message(messages, response.content)
        add_user_message(messages,tool_results)
        response = call_claude(messages, tools=tools)

    if response.stop_reason == "tool_use":  # ← exit 1: cap reached
        print(f"Stopped after {turns} rounds; the task may be incomplete.")
    else:  # ← exit 2: Claude finished
        print(get_text_of(response))

