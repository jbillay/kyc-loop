import config
import time
from tracing import trace

def call_llm(client, messages, tools, session, turn):
    for attempt in range(config.LLM_MAX_RETRIES + 1):
        try:
            start = time.perf_counter()
            response = client.chat.completions.create(
                model=config.model,
                messages=messages,
                tools=tools
            )
            latency_ms = round((time.perf_counter() - start) * 1000)
            usage = response.usage
            prompt_tokens = usage.prompt_tokens if usage else None
            completion_tokens = usage.completion_tokens if usage else None
            message = response.choices[0].message
            if not message.tool_calls:
                decision = "answer"
            else:
                decision = [c.function.name for c in message.tool_calls]
            trace(session.trace_path, session.run_id, "llm_call", session.agent,
                turn=turn, model=config.model, decision=decision, 
                attempt=attempt + 1, error=None, latency_ms=latency_ms,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens)
            return response
        except Exception as e:
            is_rate_limit = getattr(e, "status_code", None) == 429
            is_last_attempt = attempt == config.LLM_MAX_RETRIES
            latency_ms = round((time.perf_counter() - start) * 1000)
            trace(session.trace_path, session.run_id, "llm_call", session.agent,
                    turn=turn, model=config.model, attempt=attempt + 1, error=str(e), latency_ms=latency_ms)
            if not is_rate_limit or is_last_attempt:
                raise
            time.sleep(config.LLM_RETRY_WAIT)