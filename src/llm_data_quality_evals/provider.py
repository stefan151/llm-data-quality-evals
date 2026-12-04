import json


def assess_alert(client, *, model: str, prompt: str, alert: dict) -> str:
    """Send the alert itself and return the unparsed model output."""
    response = client.responses.create(
        model=model,
        instructions=prompt,
        input=json.dumps(alert, ensure_ascii=False),
        store=False,
    )
    if response.status != "completed":
        raise RuntimeError(f"Responses API returned status {response.status!r}")
    return response.output_text


def assess_chat_alert(client, *, model: str, prompt: str, alert: dict) -> str:
    """Send the same inputs to an OpenAI-compatible Chat Completions server."""
    completion = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": prompt},
            {"role": "user", "content": json.dumps(alert, ensure_ascii=False)},
        ],
        temperature=0,
        max_tokens=256,
    )
    if not completion.choices:
        raise RuntimeError("Chat Completions API returned no choices")
    choice = completion.choices[0]
    if choice.finish_reason != "stop":
        raise RuntimeError(f"Chat Completions API ended with {choice.finish_reason!r}")
    return choice.message.content or ""
