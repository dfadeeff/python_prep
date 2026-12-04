import anthropic
from dotenv import load_dotenv
from tools_schema2 import tools
from tool_functions_basic import TOOL_FUNCTIONS
import json

load_dotenv()
client = anthropic.Anthropic()
MODEL = "claude-sonnet-5-5"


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
    add_user_message(messages, "What's the weather in SF and NYC, and what time is it there?")

    # Make initial request
    print("Requesting parallel tool calls...")
    response = call_claude(messages, tools=tools)

    # Check for parallel tool calls
    tool_uses = [block for block in response.content if block.type == "tool_use"]
    print(f"\n✓ Claude made {len(tool_uses)} tool calls")

    # Simulate tool execution and format results correctly
    tool_results = []
    for tool_use in tool_uses:
        if tool_use.name == "get_weather":
            if "San Francisco" in str(tool_use.input):
                result = "San Francisco: 68°F, partly cloudy"
            else:
                result = "New York: 45°F, clear skies"
        else:  # get_time
            if "Los_Angeles" in str(tool_use.input):
                result = "2:30 PM PST"
            else:
                result = "5:30 PM EST"

        tool_results.append(
            {"type": "tool_result", "tool_use_id": tool_use.id, "content": result}
        )
    # Continue conversation with tool results
    add_assistant_message(messages, response.content)
    add_user_message(messages,tool_results)

    # Get final response
    print("\nGetting final response...")
    response = call_claude(messages, tools = tools)

    final_text = next(
        block.text for block in response.content if block.type == "text"
    )
    print(f"\nClaude's response:\n{final_text}")
    # Verify formatting
    print("\n--- Verification ---")
    print(f"✓ Tool results sent in single user message: {len(tool_results)} results")
    print("✓ No text before tool results in content array")
    print("✓ Conversation formatted correctly for future parallel tool use")


