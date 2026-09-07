import json
from pathlib import Path

import ollama


BASE_DIR = Path(__file__).resolve().parent.parent
SETTINGS_PATH = BASE_DIR / "config" / "settings.json"


def load_settings():
    with open(
        SETTINGS_PATH,
        "r",
        encoding="utf-8"
    ) as file:
        return json.load(file)


def get_model_name():
    settings = load_settings()

    return settings["llm"]["model"]


def ask_llm(messages):
    """
    Gửi messages đến Ollama và lấy nội dung phản hồi.
    """

    settings = load_settings()

    provider = settings["llm"]["provider"]
    model = settings["llm"]["model"]

    if provider != "ollama":
        raise ValueError(
            f"Provider chưa được hỗ trợ: {provider}"
        )

    client = ollama.Client(host="http://127.0.0.1:11434", timeout=settings["llm"].get("timeout_seconds", 120))
    response = client.chat(
        model=model,
        messages=messages,
        format="json",
        options={"temperature": 0}
    )

    return response["message"]["content"]


if __name__ == "__main__":
    print("MODEL:", get_model_name())

    result = ask_llm([
        {
            "role": "user",
            "content": "Trả lời đúng một từ: OK"
        }
    ])

    print("RESPONSE:")
    print(result)