import anthropic
from dotenv import load_dotenv
from tool_functions import TOOL_FUNCTIONS

load_dotenv()
client = anthropic.Anthropic()
MODEL = "claude-sonnet-5-5"
from tools import TOOLS

def call_claude(messages, system=None, tools=None, **extra):
    kwargs = {"messages": messages, "max_tokens": 1024, "model": MODEL}
    if system:
        kwargs["system"] = system
    if tools:
        kwargs["tools"] = tools
    kwargs.update(extra)
    return client.messages.create(**kwargs)


if __name__ == "__main__":
    messages = []
    messages.append({
        "role": "user",
        "content": "Which PDFs do I have in my Downloads?"
    })
    response = call_claude(messages, tools=TOOLS)
    #print(response.stop_reason)
    #print("".join(b.text for b in response.content if b.type == "text"))
    for b in response.content:
        if b.type == "text":
            print(b.text)
        if b.type == "tool_use":
            print("b type: ", b.input)
            print(b.name, b.input)
            func = TOOL_FUNCTIONS[b.name]  # name (string) → function
            result = func(**b.input)  # Claude's input → your parameters
            print(result)


