"""Safe model-access diagnostics. --test-responses makes one small API request."""
import argparse
import httpx
from app.config import VISION_API_KEY, VISION_MODEL


def show_result(label: str, response: httpx.Response) -> None:
    try:
        body = response.json()
        error = body.get("error", {}) if isinstance(body, dict) else {}
    except ValueError:
        error = {}
    print(f"{label} HTTP status: {response.status_code}")
    print(f"{label} error.code: {error.get('code') if isinstance(error, dict) else None}")
    print(f"{label} error.type: {error.get('type') if isinstance(error, dict) else None}")
    print(f"{label} Request ID: {response.headers.get('x-request-id') or 'not provided'}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Check OpenAI model metadata and optionally send one minimal Responses request")
    parser.add_argument("--test-responses", action="store_true", help="Submit one small text-only request; may incur API usage")
    parser.add_argument("--model", default=VISION_MODEL, help="Model ID to test without changing .env")
    args = parser.parse_args()
    if not VISION_API_KEY or not args.model:
        print("VISION_API_KEY or VISION_MODEL is missing in .env")
        return 1
    headers = {"Authorization": f"Bearer {VISION_API_KEY}"}
    print(f"Model: {args.model}")
    try:
        model_response = httpx.get(f"https://api.openai.com/v1/models/{args.model}", headers=headers, timeout=20)
        show_result("Model lookup", model_response)
        if model_response.status_code != 200:
            return 1
        if not args.test_responses:
            return 0
        response = httpx.post("https://api.openai.com/v1/responses", headers=headers,
                              json={"model": args.model, "input": "Reply with OK.", "max_output_tokens": 32}, timeout=45)
        show_result("Minimal Responses request", response)
        return 0 if response.status_code == 200 else 1
    except httpx.HTTPError as exc:
        print(f"Network error: {type(exc).__name__}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
