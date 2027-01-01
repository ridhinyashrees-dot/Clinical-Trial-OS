"""Gemini client configuration and safe retry/error handling."""
import logging
import os
import time
from collections.abc import Callable
from pathlib import Path
from dotenv import load_dotenv
from langchain_core.exceptions import (ModelAuthenticationError, ModelError,
    ModelNotFoundError, ModelPermissionDeniedError, ModelRateLimitError,
    OutputParserException)
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import ValidationError

PROJECT_ROOT = Path(__file__).resolve().parents[3]
logger = logging.getLogger(__name__)
DEFAULT_MODEL = "gemini-3.5-flash-lite"

class LLMError(Exception):
    """Base error safe to report to the terminal user."""
class LLMUnavailable(LLMError):
    """Gemini could not be reached or refused the request."""
class LLMBadResponse(LLMError):
    """Gemini returned an invalid structured response."""


def create_model(env_file: str | Path | None = None):
    load_dotenv(
        env_file or PROJECT_ROOT / ".env"
    )

    key = os.getenv(
        "GEMINI_API_KEY", ""
    ).strip()

    if not key:
        raise LLMUnavailable(
            "GEMINI_API_KEY is missing. "
            "Copy .env.example to .env and add your key."
        )

    try:
        timeout = float(
            os.getenv("GEMINI_TIMEOUT_SECONDS", "12")
        )

        if not 3 <= timeout <= 60:
            timeout = 12

    except (ValueError, TypeError):
        timeout = 12

    return ChatGoogleGenerativeAI(
        model=(
            os.getenv("GEMINI_MODEL", "").strip()
            or DEFAULT_MODEL
        ),
        api_key=key,
        timeout=timeout,
        max_retries=0,
    )

def _explain(error: Exception) -> str:
    if isinstance(error, (ModelAuthenticationError, ModelPermissionDeniedError)):
        return "Gemini rejected the API key. Check GEMINI_API_KEY in .env."
    if isinstance(error, ModelNotFoundError):
        return "The configured Gemini model was not found. Check GEMINI_MODEL in .env."
    if isinstance(error, ModelRateLimitError):
        return "The Gemini rate limit or quota was reached. Please try again later."
    return "The language service is unavailable. Please try again."


def call_model(action: Callable, attempts: int = 3, sleep: Callable = time.sleep):
    bad_answers = 0
    for attempt in range(1, attempts + 1):
        try:
            result = action()
            if result is None:
                raise OutputParserException("empty response")
            return result
        except (OutputParserException, ValidationError) as exc:
            bad_answers += 1
            logger.warning("Invalid model response: %s", type(exc).__name__)
            if bad_answers >= 2 or attempt == attempts:
                raise LLMBadResponse("I could not understand the model's answer. Please rephrase your message.") from exc
        except ModelError as exc:
            logger.warning("Model call failed: %s", type(exc).__name__)
            if not exc.is_retryable or attempt == attempts:
                raise LLMUnavailable(_explain(exc)) from exc
            sleep(2 ** (attempt - 1))
        except Exception as exc:
            logger.warning("Unexpected model error: %s", type(exc).__name__)
            raise LLMUnavailable(_explain(exc)) from exc
