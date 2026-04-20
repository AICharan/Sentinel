"""Main Sentinel agent loop using OpenAI function-call (tool use) API."""
from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, Iterator, List, Optional

from config import MAX_AGENT_TURNS, MAX_TOKENS_PER_CALL, MODEL, OPENAI_API_KEY, DB_PATH
from agent import tools as tool_module
from agent.prompts import CHAT_SYSTEM_PROMPT, SYSTEM_PROMPT, format_signal
from simulator.schema import get_connection


def _client():
    from openai import OpenAI

    if not OPENAI_API_KEY:
        raise RuntimeError(
            "OPENAI_API_KEY is not set. Copy .env.example to .env and add your key."
        )
    return OpenAI(api_key=OPENAI_API_KEY)


# ---------------------------------------------------------------------------
# event model for streaming to UI
# ---------------------------------------------------------------------------


@dataclass
class AgentEvent:
    """One structured event emitted during an investigation."""

    kind: str  # "thinking" | "tool_call" | "tool_result" | "final_report" | "error" | "usage"
    payload: dict = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def as_dict(self) -> dict:
        return {"kind": self.kind, "payload": self.payload, "created_at": self.created_at}


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def _usage_cost(input_tokens: int, output_tokens: int) -> float:
    from config import PRICE_INPUT_PER_1K, PRICE_OUTPUT_PER_1K

    return (
        input_tokens / 1000.0 * PRICE_INPUT_PER_1K
        + output_tokens / 1000.0 * PRICE_OUTPUT_PER_1K
    )


def _tool_call_to_dict(tc) -> dict:
    """Convert an OpenAI ToolCall object to a plain dict for message history."""
    return {
        "id": tc.id,
        "type": "function",
        "function": {
            "name": tc.function.name,
            "arguments": tc.function.arguments,
        },
    }


def _persist_investigation(
    signal_id: Optional[int],
    started_at: str,
    finished_at: str,
    events: List[dict],
    final_report: Optional[dict],
    input_tokens: int,
    output_tokens: int,
    db_path: Path = DB_PATH,
) -> None:
    conn = get_connection(db_path)
    try:
        conn.execute(
            """
            INSERT INTO investigation_log
            (started_at, finished_at, signal_id, trace_json, final_report_json,
             input_tokens, output_tokens)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                started_at,
                finished_at,
                signal_id,
                json.dumps(events),
                json.dumps(final_report) if final_report else None,
                input_tokens,
                output_tokens,
            ),
        )
        if signal_id is not None:
            conn.execute(
                "UPDATE signals SET investigated = 1 WHERE signal_id = ?",
                (signal_id,),
            )
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# investigation runner
# ---------------------------------------------------------------------------


def investigate(
    signal: dict,
    on_event: Optional[Callable[[AgentEvent], None]] = None,
) -> Iterator[AgentEvent]:
    """Run an investigation using OpenAI function calling, yielding AgentEvent instances."""
    client = _client()
    started_at = datetime.now(timezone.utc).isoformat()
    trace: List[dict] = []
    total_in = total_out = 0
    final_report: Optional[dict] = None

    def _emit(event: AgentEvent):
        trace.append(event.as_dict())
        if on_event:
            try:
                on_event(event)
            except Exception:  # noqa: BLE001
                pass
        return event

    # OpenAI uses system message inside the messages list.
    messages: List[dict] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": format_signal(signal)},
    ]

    try:
        for turn in range(MAX_AGENT_TURNS):
            response = client.chat.completions.create(
                model=MODEL,
                messages=messages,
                tools=tool_module.TOOL_SCHEMAS,
                tool_choice="auto",
                max_tokens=MAX_TOKENS_PER_CALL,
            )

            usage = getattr(response, "usage", None)
            if usage:
                total_in += int(usage.prompt_tokens or 0)
                total_out += int(usage.completion_tokens or 0)
                yield _emit(
                    AgentEvent(
                        "usage",
                        {
                            "input_tokens": total_in,
                            "output_tokens": total_out,
                            "cost_usd": round(_usage_cost(total_in, total_out), 4),
                        },
                    )
                )

            choice = response.choices[0]
            msg = choice.message
            finish_reason = choice.finish_reason

            # Text content
            if msg.content and msg.content.strip():
                yield _emit(AgentEvent("thinking", {"text": msg.content}))

            # Tool calls
            tool_calls = msg.tool_calls or []
            for tc in tool_calls:
                try:
                    parsed_input = json.loads(tc.function.arguments or "{}")
                except json.JSONDecodeError:
                    parsed_input = {"raw": tc.function.arguments}
                yield _emit(
                    AgentEvent(
                        "tool_call",
                        {
                            "id": tc.id,
                            "name": tc.function.name,
                            "input": parsed_input,
                        },
                    )
                )

            if finish_reason == "stop":
                text = msg.content or ""
                if "Root cause" in text or "**Root cause" in text:
                    final_report = {"markdown": text}
                    yield _emit(AgentEvent("final_report", {"markdown": text}))
                elif text.strip():
                    final_report = {"markdown": text}
                    yield _emit(AgentEvent("final_report", {"markdown": text}))
                break

            if not tool_calls:
                yield _emit(
                    AgentEvent(
                        "error",
                        {"message": "Model produced no tool calls and did not finish."},
                    )
                )
                break

            # Append assistant message with tool_calls for history.
            assistant_msg: dict = {
                "role": "assistant",
                "tool_calls": [_tool_call_to_dict(tc) for tc in tool_calls],
            }
            if msg.content:
                assistant_msg["content"] = msg.content
            messages.append(assistant_msg)

            # Execute each tool and add results.
            for tc in tool_calls:
                try:
                    parsed_input = json.loads(tc.function.arguments or "{}")
                except json.JSONDecodeError:
                    parsed_input = {}
                result = tool_module.dispatch(tc.function.name, parsed_input)
                yield _emit(
                    AgentEvent(
                        "tool_result",
                        {"id": tc.id, "name": tc.function.name, "result": result},
                    )
                )
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": json.dumps(result, default=str),
                    }
                )
        else:
            yield _emit(
                AgentEvent(
                    "error",
                    {"message": f"Max agent turns reached ({MAX_AGENT_TURNS})."},
                )
            )
    except Exception as exc:  # noqa: BLE001
        yield _emit(AgentEvent("error", {"message": str(exc), "type": type(exc).__name__}))
    finally:
        finished_at = datetime.now(timezone.utc).isoformat()
        _persist_investigation(
            signal.get("signal_id"),
            started_at,
            finished_at,
            trace,
            final_report,
            total_in,
            total_out,
        )


def run_investigation_to_list(signal: dict) -> list[dict]:
    """Convenience: drain the generator into a list of event dicts."""
    return [ev.as_dict() for ev in investigate(signal)]


# ---------------------------------------------------------------------------
# chat mode (Tab 4)
# ---------------------------------------------------------------------------


def chat_once(messages: List[dict]) -> Dict:
    """One round of chat with tool use.

    ``messages`` is the full history including the new user message.
    Returns updated history plus ``final_text``, ``events``, and token/cost info.
    """
    client = _client()
    events: list[dict] = []
    total_in = total_out = 0
    final_text = ""

    # Prepend system message if not already present.
    if not messages or messages[0].get("role") != "system":
        full_messages = [{"role": "system", "content": CHAT_SYSTEM_PROMPT}] + messages
    else:
        full_messages = list(messages)

    for _ in range(MAX_AGENT_TURNS):
        response = client.chat.completions.create(
            model=MODEL,
            messages=full_messages,
            tools=tool_module.TOOL_SCHEMAS,
            tool_choice="auto",
            max_tokens=MAX_TOKENS_PER_CALL,
        )
        usage = getattr(response, "usage", None)
        if usage:
            total_in += int(usage.prompt_tokens or 0)
            total_out += int(usage.completion_tokens or 0)

        choice = response.choices[0]
        msg = choice.message
        finish_reason = choice.finish_reason

        if msg.content and msg.content.strip():
            events.append({"kind": "thinking", "payload": {"text": msg.content}})

        tool_calls = msg.tool_calls or []
        for tc in tool_calls:
            try:
                parsed = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                parsed = {}
            events.append(
                {
                    "kind": "tool_call",
                    "payload": {"id": tc.id, "name": tc.function.name, "input": parsed},
                }
            )

        if finish_reason == "stop":
            final_text = msg.content or ""
            full_messages.append({"role": "assistant", "content": final_text})
            break

        if not tool_calls:
            break

        assistant_msg: dict = {
            "role": "assistant",
            "tool_calls": [_tool_call_to_dict(tc) for tc in tool_calls],
        }
        if msg.content:
            assistant_msg["content"] = msg.content
        full_messages.append(assistant_msg)

        for tc in tool_calls:
            try:
                parsed = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                parsed = {}
            result = tool_module.dispatch(tc.function.name, parsed)
            events.append(
                {
                    "kind": "tool_result",
                    "payload": {"id": tc.id, "name": tc.function.name, "result": result},
                }
            )
            full_messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps(result, default=str),
                }
            )

    # Return history without system message so it can be appended cleanly next call.
    user_messages = [m for m in full_messages if m.get("role") != "system"]
    return {
        "final_text": final_text,
        "events": events,
        "messages": user_messages,
        "input_tokens": total_in,
        "output_tokens": total_out,
        "cost_usd": round(_usage_cost(total_in, total_out), 4),
    }
