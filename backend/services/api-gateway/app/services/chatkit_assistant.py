from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import AsyncIterator

from agents import Agent, RunContextWrapper, Runner, function_tool, set_default_openai_key
from chatkit.agents import AgentContext, simple_to_agent_input, stream_agent_response
from chatkit.server import ChatKitServer
from chatkit.types import ErrorEvent, ThreadMetadata, ThreadStreamEvent, UserMessageItem
from openai import APIConnectionError, AuthenticationError, RateLimitError

from app.config import settings
from app.services.chatkit_store import ChatContext, SQLiteChatKitStore
from app.services.market_data_service import fetch_market_candles
from app.services.stock_intelligence import research_stock


_PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "stock_research_system_prompt.md"
logger = logging.getLogger(__name__)
_SYSTEM_PROMPT = _PROMPT_PATH.read_text(encoding="utf-8")
_TICKER_PATTERN = re.compile(r"^[A-Z0-9][A-Z0-9.&_-]{0,19}$")
_COMPANY_QUERY_PATTERN = re.compile(r"^[\w .&'()-]{1,100}$", re.UNICODE)


def _ticker(value: str) -> str:
    normalized = value.strip().upper().removeprefix("NSE:").removeprefix("BSE:")
    if not _TICKER_PATTERN.fullmatch(normalized):
        raise ValueError("Enter a valid company name or exchange ticker.")
    return normalized


def _company_query(value: str) -> str:
    query = value.strip()
    if not _COMPANY_QUERY_PATTERN.fullmatch(query):
        raise ValueError("Enter a valid company name or exchange ticker.")
    return query


@function_tool(description_override="Research a company using the application's connected news, exchange-feed, and market quote sources. Returns sourced data and explicit availability notes.")
async def get_stock_research(ticker: str) -> str:
    query = _company_query(ticker)
    report = await research_stock(query)
    return json.dumps(report, ensure_ascii=False, default=str)


@function_tool(description_override="Fetch daily historical OHLCV candles from the configured Groww market-data provider. Returns an empty points list when no history is available.")
async def get_historical_prices(ticker: str, days: int = 120) -> str:
    query = _ticker(ticker)
    if days < 1 or days > 1500:
        raise ValueError("days must be between 1 and 1500")
    try:
        candles = await fetch_market_candles(query, days=days)
    except Exception as exc:
        return json.dumps({"symbol": query, "points": [], "status": "unavailable", "reason": type(exc).__name__})
    return json.dumps(candles, ensure_ascii=False, default=str)


@function_tool(description_override="Calculate a five-year DCF from explicitly supplied assumptions. This does not fetch or invent company financial inputs.")
def calculate_dcf(
    current_free_cash_flow: float,
    annual_growth_rates: list[float],
    wacc: float,
    terminal_growth_rate: float,
    net_debt: float,
    shares_outstanding: float,
) -> str:
    if len(annual_growth_rates) != 5:
        raise ValueError("Provide exactly five annual free-cash-flow growth assumptions.")
    if current_free_cash_flow < 0 or shares_outstanding <= 0:
        raise ValueError("Free cash flow must be non-negative and shares outstanding must be positive.")
    if not 0 < wacc < 1 or not 0 <= terminal_growth_rate < wacc:
        raise ValueError("Require 0 < WACC < 1 and 0 <= terminal growth < WACC.")
    if any(rate <= -1 or rate > 2 for rate in annual_growth_rates):
        raise ValueError("Each annual growth assumption must be greater than -100% and no more than 200%.")

    cash_flows: list[float] = []
    cash_flow = current_free_cash_flow
    present_value = 0.0
    for year, growth_rate in enumerate(annual_growth_rates, start=1):
        cash_flow *= 1 + growth_rate
        cash_flows.append(cash_flow)
        present_value += cash_flow / ((1 + wacc) ** year)

    terminal_value = cash_flows[-1] * (1 + terminal_growth_rate) / (wacc - terminal_growth_rate)
    discounted_terminal_value = terminal_value / ((1 + wacc) ** 5)
    enterprise_value = present_value + discounted_terminal_value
    equity_value = enterprise_value - net_debt
    per_share_value = equity_value / shares_outstanding
    sensitivity = []
    for tested_wacc in (max(wacc - 0.01, terminal_growth_rate + 0.005), wacc, wacc + 0.01):
        row = {"wacc": tested_wacc, "intrinsic_value_per_share": []}
        for tested_growth in (max(0.0, terminal_growth_rate - 0.005), terminal_growth_rate, terminal_growth_rate + 0.005):
            if tested_growth >= tested_wacc:
                row["intrinsic_value_per_share"].append(None)
                continue
            pv = sum(cf / ((1 + tested_wacc) ** year) for year, cf in enumerate(cash_flows, start=1))
            terminal = cash_flows[-1] * (1 + tested_growth) / (tested_wacc - tested_growth)
            value = (pv + terminal / ((1 + tested_wacc) ** 5) - net_debt) / shares_outstanding
            row["intrinsic_value_per_share"].append(value)
        sensitivity.append(row)
    return json.dumps(
        {
            "classification": "calculation from user-supplied assumptions",
            "annual_free_cash_flows": cash_flows,
            "present_value_of_projected_cash_flows": present_value,
            "terminal_value": terminal_value,
            "present_value_of_terminal_value": discounted_terminal_value,
            "enterprise_value": enterprise_value,
            "equity_value": equity_value,
            "intrinsic_value_per_share": per_share_value,
            "assumptions": {
                "current_free_cash_flow": current_free_cash_flow,
                "annual_growth_rates": annual_growth_rates,
                "wacc": wacc,
                "terminal_growth_rate": terminal_growth_rate,
                "net_debt": net_debt,
                "shares_outstanding": shares_outstanding,
            },
            "sensitivity_wacc_rows_growth_columns": sensitivity,
            "calculated_at": datetime.now(timezone.utc).isoformat(),
        },
        ensure_ascii=False,
    )


class StockResearchChatKitServer(ChatKitServer[ChatContext]):
    async def respond(
        self,
        thread: ThreadMetadata,
        input_user_message: UserMessageItem | None,
        context: ChatContext,
    ) -> AsyncIterator[ThreadStreamEvent]:
        if not settings.openai_api_key:
            yield ErrorEvent(message="AI Research Assistant is not configured yet. Set OPENAI_API_KEY in the backend environment and restart the API.", allow_retry=False)
            return

        set_default_openai_key(settings.openai_api_key, use_for_tracing=False)
        if not thread.title:
            title_context = f" · {context.selected_symbol}" if context.selected_symbol else ""
            thread.title = f"Stock research{title_context}"
            await self.store.save_thread(thread, context)

        page = await self.store.load_thread_items(
            thread.id, after=None, limit=30, order="desc", context=context
        )
        items = list(reversed(page.data))
        model_input = await simple_to_agent_input(items)

        instructions = _SYSTEM_PROMPT
        if context.selected_symbol:
            instructions += (
                "\n\nCurrent page context (user-selectable, not independently verified): "
                f"{context.selected_symbol}. Use this only as the default company when the user's "
                "question refers to the current stock; confirm ambiguous company names."
            )
        agent = Agent(
            name="Advaitra AI Research Assistant",
            instructions=instructions,
            model=settings.openai_model,
            tools=[get_stock_research, get_historical_prices, calculate_dcf],
        )
        agent_context = AgentContext(thread=thread, store=self.store, request_context=context)
        result = Runner.run_streamed(agent, model_input, context=agent_context, max_turns=8)
        try:
            async for event in stream_agent_response(agent_context, result):
                yield event
        except AuthenticationError:
            logger.warning("OpenAI rejected the configured API credential")
            yield ErrorEvent(
                message="OpenAI rejected the configured API key. Replace OPENAI_API_KEY in the root .env file with a valid key, then restart the API.",
                allow_retry=False,
            )
        except RateLimitError:
            logger.warning("OpenAI rejected the request because of a rate or quota limit")
            yield ErrorEvent(
                message="OpenAI rate or usage limit reached. Check the API project's quota and billing, then retry.",
                allow_retry=True,
            )
        except APIConnectionError:
            logger.exception("ChatKit could not connect to OpenAI")
            yield ErrorEvent(
                message="The backend could not connect to OpenAI. Check network access from the API process and retry.",
                allow_retry=True,
            )
        except Exception:
            logger.exception("ChatKit research response failed")
            yield ErrorEvent(message="The research request failed. Please retry; the server log contains the diagnostic.", allow_retry=True)


chatkit_store = SQLiteChatKitStore()
chatkit_server = StockResearchChatKitServer(store=chatkit_store)
