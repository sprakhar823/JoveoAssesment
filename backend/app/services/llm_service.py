"""Modular LLM provider integration supporting Gemini, OpenAI, and Anthropic."""

from __future__ import annotations

import logging
from typing import Any, Sequence, TypeVar

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from pydantic import BaseModel

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class LLMServiceError(Exception):
    """Raised when an LLM call fails or returns unusable output."""


def create_chat_model(
    settings: Settings | None = None,
    temperature: float = 0.1,
) -> tuple[BaseChatModel | None, str | None]:
    """Instantiate the configured LangChain chat model, preferring Gemini when set."""
    cfg = settings or get_settings()
    provider = cfg.active_llm_provider
    if provider is None:
        return None, None

    if provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI

        model = ChatGoogleGenerativeAI(
            model=cfg.gemini_model,
            google_api_key=cfg.google_api_key,
            temperature=temperature,
        )
        return model, f"gemini:{cfg.gemini_model}"

    if provider == "openai":
        from langchain_openai import ChatOpenAI

        model = ChatOpenAI(
            model=cfg.openai_model,
            api_key=cfg.openai_api_key,
            temperature=temperature,
        )
        return model, f"openai:{cfg.openai_model}"

    if provider == "anthropic":
        from langchain_anthropic import ChatAnthropic

        model = ChatAnthropic(
            model=cfg.anthropic_model,
            api_key=cfg.anthropic_api_key,
            temperature=temperature,
        )
        return model, f"anthropic:{cfg.anthropic_model}"

    return None, None


class LLMService:
    """Wrapper around LangChain chat models for structured output and tool calling."""

    def __init__(
        self,
        settings: Settings | None = None,
        chat_model: BaseChatModel | None = None,
        provider_label: str | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        if chat_model is not None:
            self._model: BaseChatModel | None = chat_model
            self.provider_label = provider_label or "custom"
        else:
            self._model, self.provider_label = create_chat_model(self.settings)

    @property
    def is_available(self) -> bool:
        return self._model is not None

    def invoke_structured(
        self,
        schema: type[T],
        system_prompt: str,
        user_prompt: str,
    ) -> T:
        """Invoke the configured chat model using Pydantic structured output."""
        if self._model is None:
            raise LLMServiceError("No LLM provider credentials are configured.")
        try:
            structured_llm = self._model.with_structured_output(schema)
            result = structured_llm.invoke(
                [
                    SystemMessage(content=system_prompt),
                    HumanMessage(content=user_prompt),
                ]
            )
            if isinstance(result, schema):
                return result
            if isinstance(result, dict):
                return schema.model_validate(result)
            raise LLMServiceError(
                f"Structured output returned unexpected type: {type(result)}"
            )
        except Exception as exc:
            logger.warning("Structured LLM call failed (%s): %s", self.provider_label, exc)
            raise LLMServiceError(str(exc)) from exc

    def invoke_with_tools(
        self,
        tools: Sequence[Any],
        system_prompt: str,
        user_prompt: str,
    ) -> AIMessage:
        """Bind tools to the chat model and invoke it to obtain tool calls."""
        if self._model is None:
            raise LLMServiceError("No LLM provider credentials are configured.")
        try:
            bound_model = self._model.bind_tools(list(tools))
            response = bound_model.invoke(
                [
                    SystemMessage(content=system_prompt),
                    HumanMessage(content=user_prompt),
                ]
            )
            if not isinstance(response, AIMessage):
                raise LLMServiceError(
                    f"Tool-bound model returned unexpected message type: {type(response)}"
                )
            return response
        except Exception as exc:
            logger.warning("Tool-calling LLM invocation failed (%s): %s", self.provider_label, exc)
            raise LLMServiceError(str(exc)) from exc
