import os
import json
from typing import Any, Callable, Dict, List, Optional

import backoff
import openai
from litellm import Router, acompletion

from src.core.provider import LLMProvider
from src.providers.llm import (
    ChatMessage,
    StreamingChunk,
    build_chunk,
    build_message,
    check_finish_reason,
    connect_chunks,
    convert_message_to_openai_format,
)
from src.providers.loader import provider
from src.utils import extract_braces_content, remove_trailing_slash
from src.utils_prompt_logging import (
    log_prompt,
    log_response as log_response_file,
    log_chat_preview,
)


@provider("litellm_llm")
class LitellmLLMProvider(LLMProvider):
    def __init__(
        self,
        model: str,
        api_key_name: Optional[
            str
        ] = None,  # e.g. OPENAI_API_KEY, LLM_ANTHROPIC_API_KEY, etc.
        api_base: Optional[str] = None,
        api_version: Optional[str] = None,
        kwargs: Optional[Dict[str, Any]] = None,
        timeout: float = 120.0,
        context_window_size: int = 100000,
        fallback_model_list: Optional[List[Dict[str, Any]]] = None,
        fallback_testing: bool = False,
        **_,
    ):
        self._model = model
        # TODO: remove _api_key, _api_base, _api_version in the future, as it is not used in litellm
        self._api_key = os.getenv(api_key_name) if api_key_name else None
        self._api_base = remove_trailing_slash(api_base) if api_base else None
        self._api_version = api_version
        self._model_kwargs = kwargs or {}
        self._timeout = timeout
        self._context_window_size = context_window_size
        # build a dynamic list of all fallback model names (beyond the first)
        self._has_fallbacks = (
            fallback_model_list is not None and len(fallback_model_list) > 1
        )
        fallbacks = (
            [{self._model: [m["model_name"] for m in fallback_model_list[1:]]}]
            if self._has_fallbacks
            else []
        )
        self._router = Router(
            model_list=fallback_model_list or [],
            fallbacks=fallbacks,
        )
        self._enable_fallback_testing = fallback_testing and self._has_fallbacks

    def get_generator(
        self,
        system_prompt: Optional[str] = None,
        generation_kwargs: Optional[Dict[str, Any]] = None,
        streaming_callback: Optional[Callable[[StreamingChunk], None]] = None,
    ):
        combined_generation_kwargs = {
            **(generation_kwargs or {}),
            **(self._model_kwargs or {}),
        }

        @backoff.on_exception(backoff.expo, openai.APIError, max_time=60.0, max_tries=3)
        async def _run(
            prompt: str,
            image_url: Optional[str] = None,
            history_messages: Optional[List[ChatMessage]] = None,
            generation_kwargs: Optional[Dict[str, Any]] = None,
            query_id: Optional[str] = None,
        ):
            message = ChatMessage.from_user(prompt, image_url)
            if system_prompt:
                messages = [ChatMessage.from_system(system_prompt)]
                if history_messages:
                    messages.extend(history_messages)
                messages.append(message)
            else:
                if history_messages:
                    messages = history_messages + [message]
                else:
                    messages = [message]

            provider_messages = [
                convert_message_to_openai_format(message) for message in messages
            ]

            generation_kwargs = {
                **combined_generation_kwargs,
                **(generation_kwargs or {}),
            }

            allowed_openai_params = generation_kwargs.get(
                "allowed_openai_params", []
            ) + (["reasoning_effort"] if self._model.startswith("gpt-5") else [])

            # Provider-level prompt logging: single preview + single JSON record of messages + sanitized params
            try:
                # Human-readable preview (system + user + optional history collapsed into user block)
                system_text = system_prompt or None
                if history_messages:
                    history_block = "\n\n".join(
                        f"{m.role.upper()}:\n{m.content}" for m in history_messages
                    )
                    user_with_history = f"{history_block}\n\nUSER:\n{prompt}"
                    log_chat_preview("llm_call", system_text, user_with_history)
                else:
                    log_chat_preview("llm_call", system_text, prompt)

                safe_params = dict(generation_kwargs)
                for k in ["api_key", "api_base", "api_version"]:
                    safe_params.pop(k, None)
                payload = {
                    "model": self._model,
                    "messages": provider_messages,
                    "router_enabled": self._has_fallbacks,
                }
                log_prompt(
                    pipeline="llm_call",
                    prompt_text=json.dumps({"payload": payload, "params": safe_params}, ensure_ascii=False, indent=2),
                )
            except Exception:
                pass

            try:
                if self._has_fallbacks:
                    completion = await self._router.acompletion(
                        model=self._model,
                        messages=provider_messages,
                        stream=streaming_callback is not None,
                        allowed_openai_params=allowed_openai_params,
                        mock_testing_fallbacks=self._enable_fallback_testing,
                        **generation_kwargs,
                    )
                else:
                    completion = await acompletion(
                        model=self._model,
                        api_key=self._api_key,
                        api_base=self._api_base,
                        api_version=self._api_version,
                        timeout=self._timeout,
                        messages=provider_messages,
                        stream=streaming_callback is not None,
                        allowed_openai_params=allowed_openai_params,
                        **generation_kwargs,
                    )
            except Exception as e:
                try:
                    log_response_file(
                        pipeline="llm_call",
                        response={"error": str(e)},
                        meta={"model": self._model, "stage": "completion"},
                    )
                except Exception:
                    pass
                raise

            completions: List[ChatMessage] = []
            if streaming_callback is not None:
                num_responses = generation_kwargs.pop("n", 1)
                if num_responses > 1:
                    raise ValueError(
                        "Cannot stream multiple responses, please set n=1."
                    )
                chunks: List[StreamingChunk] = []

                async for chunk in completion:
                    if chunk.choices and streaming_callback:
                        chunk_delta: StreamingChunk = build_chunk(chunk)
                        chunks.append(chunk_delta)
                        streaming_callback(
                            chunk_delta, query_id
                        )  # invoke callback with the chunk_delta
                completions = [connect_chunks(chunk, chunks)]
            else:
                completions = [
                    build_message(completion, choice) for choice in completion.choices
                ]

            try:
                # before returning, do post-processing of the completions
                for response in completions:
                    check_finish_reason(response)

                result = {
                    "replies": [
                        extract_braces_content(message.content) for message in completions
                    ],
                    "meta": [message.meta for message in completions],
                }

                # Provider-level response logging
                try:
                    log_response_file(pipeline="llm_call", response=result, meta={"model": self._model})
                except Exception:
                    pass

                return result
            except Exception as e:
                try:
                    log_response_file(
                        pipeline="llm_call",
                        response={"error": str(e)},
                        meta={"model": self._model, "stage": "postprocess"},
                    )
                except Exception:
                    pass
                raise

        return _run
