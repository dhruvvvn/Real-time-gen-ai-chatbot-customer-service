"""Run a live Task 2 smoke test against the local API and Ollama models."""

import sys
from pathlib import Path

import httpx
from PIL import Image, ImageDraw


BASE_URL = "http://127.0.0.1:8000/api/v1"
IMAGE_PATH = Path("data/uploads/task2_demo.png")


def run() -> None:
    IMAGE_PATH.parent.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", (900, 500), "white")
    draw = ImageDraw.Draw(image)
    draw.text((100, 150), "SmartWidget Pro", fill="black")
    draw.text((100, 250), "POWER", fill="green")
    image.save(IMAGE_PATH, format="PNG")

    try:
        with httpx.Client(timeout=180.0) as client:
            conversation = client.post(f"{BASE_URL}/conversations")
            conversation.raise_for_status()
            conversation_id = conversation.json()["conversation_id"]

            clarification = client.post(
                f"{BASE_URL}/chat/multimodal",
                data={"conversation_id": conversation_id, "query": "What is this?"},
            )
            clarification.raise_for_status()
            assert clarification.json()["clarification_needed"] is True

            with IMAGE_PATH.open("rb") as image_file:
                response = client.post(
                    f"{BASE_URL}/chat/multimodal",
                    data={
                        "conversation_id": conversation_id,
                        "query": "What product is shown and what is its warranty period?",
                    },
                    files={"file": (IMAGE_PATH.name, image_file, "image/png")},
                )
            response.raise_for_status()
            result = response.json()
            assert not result["clarification_needed"], result
            assert result["image_description"], result
            assert result["sources"], result

            follow_up = client.post(
                f"{BASE_URL}/chat/multimodal",
                data={
                    "conversation_id": conversation_id,
                    "query": "How do I power it on?",
                },
            )
            follow_up.raise_for_status()
            assert follow_up.json()["sources"]

            history = client.get(f"{BASE_URL}/conversations/{conversation_id}")
            history.raise_for_status()
            assert len(history.json()["messages"]) == 4
            print("Task 2 multimodal checks: PASS")
            print("visual_context:", result["image_description"][:160])
            print("answer:", result["answer"])
    finally:
        IMAGE_PATH.unlink(missing_ok=True)


if __name__ == "__main__":
    try:
        run()
    except Exception as exc:
        print(f"Task 2 multimodal checks: FAIL: {exc}", file=sys.stderr)
        raise
