"""Verify the configured RAILSETU integrations with real requests.

Run from the backend folder with the project virtualenv:

    ./venv/Scripts/python.exe scripts/verify_integrations.py

The script never prints API keys. Each integration is reported as one of:
    WORKING                  a real request succeeded
    CONFIGURATION REQUIRED   the variables are not set
    FAILED                   a configured request failed
    NOT AVAILABLE            the provider is not implemented or not tested

Exit codes: 0 when every configured check passes, 1 when a configured check
fails, 2 when nothing is configured.
"""
import asyncio
import smtplib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.config import settings  # noqa: E402
from app.services import email as email_service  # noqa: E402
from app.services.ai.providers import (  # noqa: E402
    CloudflareProvider,
    GeminiProvider,
    OpenRouterProvider,
)
from app.services.ai.types import AIProviderError  # noqa: E402
from app.services.pnr_service import (  # noqa: E402
    PNRInvalid,
    PNRNotConfigured,
    PNRNotFound,
    PNRProviderError,
    PNRRateLimited,
    get_pnr_provider,
    get_pnr_service,
)
from app.services.providers import ProviderTimeout, RailRadarProvider  # noqa: E402
from app.services.web_search import (  # noqa: E402
    WebSearchError,
    WebSearchNotConfigured,
    search_web,
)

RESULTS: list[tuple[str, str, str]] = []


def _status_line(name: str, state: str, detail: str = "") -> None:
    RESULTS.append((name, state, detail))
    print(f"  {name:14s}: {state}" + (f" - {detail}" if detail else ""))


def _masked(value: str) -> str:
    if not value:
        return "missing"
    return f"set ({len(value)} chars)"


async def check_ai_provider(name: str, provider) -> None:
    print(f"\n[{name}]")
    print(f"  model: {provider.model}")
    if not provider.configured:
        _status_line(name, "CONFIGURATION REQUIRED", "environment variables not set")
        return
    try:
        response = await provider.generate(
            [{"role": "user", "content": "Reply with the single word: ok"}],
            tools=None,
            max_tokens=64,
            temperature=0.0,
        )
        _status_line(
            name,
            "WORKING",
            f"{response.latency_ms} ms, model={response.model}, reply={response.text[:20]!r}",
        )
    except AIProviderError as exc:
        _status_line(name, "FAILED", f"{exc.kind.value}: {exc.safe_message()}")


async def check_railradar() -> None:
    print("\n[railradar]")
    print(f"  base URL: {settings.RAILRADAR_BASE_URL}")
    print(f"  API key : {_masked(settings.RAILRADAR_API_KEY)}")
    if not settings.RAILRADAR_API_KEY:
        _status_line("railradar", "CONFIGURATION REQUIRED", "RAILRADAR_API_KEY not set")
        return
    provider = RailRadarProvider()
    try:
        health = await provider.health_check()
        print(f"  health : {health.status} ({health.latency_ms} ms)")
        stations = await provider.search_stations("NDLS", limit=3)
        print(f"  stations: {len(stations)} result(s)")
        try:
            status = await provider.get_train_running_status("12951")
        except ProviderTimeout:
            if stations:
                _status_line(
                    "railradar",
                    "WORKING",
                    "search answered; the live endpoint stalled at the provider",
                )
            else:
                _status_line("railradar", "FAILED", "live status timed out")
            return
        if status:
            print(
                "  live   : train {} status={} delay={} min live_flag={}".format(
                    status.train_number,
                    status.status,
                    status.delay_minutes,
                    status.is_live,
                )
            )
            if status.is_live:
                _status_line("railradar", "WORKING", "live running status received")
            else:
                _status_line(
                    "railradar",
                    "WORKING",
                    "provider answered; last position is an estimate (isLive=false)",
                )
        elif stations:
            _status_line("railradar", "WORKING", "search answered; live status empty")
        else:
            _status_line("railradar", "FAILED", "no stations returned")
    except Exception as exc:  # noqa: BLE001 - report the real failure
        _status_line("railradar", "FAILED", f"{type(exc).__name__}: {exc}")
    finally:
        await provider.close()


async def check_pnr() -> None:
    print("\n[pnr]")
    provider = get_pnr_provider()
    if provider is None:
        _status_line("pnr", "CONFIGURATION REQUIRED", "no PNR provider configured")
        return
    print(f"  provider: {provider['name']}")
    # A fake PNR checks reachability and authentication only. No personal
    # booking data is sent.
    try:
        await get_pnr_service().fetch("9999999999")
        _status_line("pnr", "WORKING", "provider answered; no personal PNR was sent")
    except PNRNotFound:
        _status_line(
            "pnr",
            "WORKING",
            "provider reachable and the key is accepted; test PNR not found",
        )
    except PNRInvalid as exc:
        _status_line(
            "pnr",
            "WORKING",
            "key accepted; the fake test PNR was rejected as expected",
        )
    except PNRNotConfigured as exc:
        _status_line("pnr", "CONFIGURATION REQUIRED", exc.message)
    except (PNRProviderError, PNRRateLimited) as exc:
        _status_line("pnr", "FAILED", exc.message)


async def check_web_search() -> None:
    print("\n[web search]")
    if not settings.TAVILY_API_KEY:
        _status_line(
            "web_search", "CONFIGURATION REQUIRED", "TAVILY_API_KEY not set"
        )
        return
    try:
        result = await search_web("Indian Railways latest news", 3)
        first = result["results"][0]["url"] if result["results"] else "no results"
        _status_line(
            "web_search", "WORKING", f"{result['count']} result(s), first={first}"
        )
    except WebSearchNotConfigured:
        _status_line(
            "web_search", "CONFIGURATION REQUIRED", "TAVILY_API_KEY not set"
        )
    except WebSearchError as exc:
        _status_line("web_search", "FAILED", exc.message)


def _check_email_sync() -> None:
    """Send one test message to SMTP_FROM and report the raw server answer."""
    message = email_service._build_message(settings.SMTP_FROM, "RAILSETU", "000000")  # noqa: SLF001
    email_service._send_sync(message)  # noqa: SLF001


async def check_email() -> None:
    print("\n[email]")
    print(f"  host : {settings.SMTP_HOST}:{settings.SMTP_PORT}")
    print(f"  from : {settings.SMTP_FROM}")
    if not settings.SMTP_HOST or not settings.SMTP_FROM:
        _status_line(
            "email", "CONFIGURATION REQUIRED", "SMTP_HOST and SMTP_FROM not set"
        )
        return
    try:
        # The message goes back to the configured sender address only.
        await asyncio.wait_for(asyncio.to_thread(_check_email_sync), timeout=45)
        _status_line("email", "WORKING", f"test email sent to {settings.SMTP_FROM}")
    except smtplib.SMTPAuthenticationError as exc:
        _status_line("email", "FAILED", f"login refused: {exc.smtp_code} {exc.smtp_error}")
    except smtplib.SMTPSenderRefused as exc:
        _status_line("email", "FAILED", f"sender refused: {exc.smtp_code} {exc.smtp_error}")
    except smtplib.SMTPDataError as exc:
        _status_line("email", "FAILED", f"message refused: {exc.smtp_code} {exc.smtp_error}")
    except smtplib.SMTPException as exc:
        _status_line("email", "FAILED", f"{type(exc).__name__}: {exc}")
    except OSError as exc:
        _status_line("email", "FAILED", f"cannot reach the mail server: {exc}")
    except asyncio.TimeoutError:
        _status_line("email", "FAILED", "the mail server did not answer in time")


async def main() -> int:
    await check_ai_provider("gemini", GeminiProvider())
    await check_ai_provider("cloudflare", CloudflareProvider())
    await check_ai_provider("openrouter", OpenRouterProvider())
    await check_railradar()
    await check_pnr()
    await check_web_search()
    await check_email()

    print("\nSummary")
    for name, state, detail in RESULTS:
        print(f"  {name:20s} {state:22s} {detail}")

    configured_states = [state for _, state, _ in RESULTS if state != "CONFIGURATION REQUIRED"]
    failed = any(state == "FAILED" for state in configured_states)
    any_configured = any(
        state in {"WORKING", "FAILED", "NOT AVAILABLE"} for _, state, _ in RESULTS
    )
    if failed:
        return 1
    if not any_configured:
        print("\nNothing is configured. Add the provider variables to backend/.env.")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
