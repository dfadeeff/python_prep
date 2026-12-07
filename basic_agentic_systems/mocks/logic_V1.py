import anthropic
from dotenv import load_dotenv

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
    user_messages = {"role": "user", "content": content}
    messages.append(user_messages)


def get_text_of(response):
    return "".join([b.text for b in response.content if b.type == "text"])


if __name__ == "__main__":
    messages = []
    add_user_message(messages, "How do transformers work?")
    response = call_claude(messages)
    print(get_text_of(response))
