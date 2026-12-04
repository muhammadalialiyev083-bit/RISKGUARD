"""Safe, low-token assistance routes for UzHi."""
from __future__ import annotations

import logging
import os
import re
from collections import Counter

import requests
from django.core.cache import cache
from django.utils import timezone

from apps.bia.models import BIAAssessment
from apps.plans.models import ContinuityPlan, Strategy
from apps.processes.models import BusinessProcess
from apps.risks.models import Risk
from apps.operations.models import Incident


logger = logging.getLogger(__name__)

MAX_MESSAGE_LENGTH = 1200
MAX_REQUESTS_PER_MINUTE = 12
MAX_MODEL_REQUESTS_PER_DAY = 50
MAX_MODEL_OUTPUT_TOKENS = 400
MAX_HISTORY_CHARS = 900

NAVIGATION = {
    "dashboard": {"label": "Boshqaruv paneli", "href": "/dashboard", "keywords": ("dashboard", "boshqaruv", "panel")},
    "bia": {"label": "Biznes ta’siri (BIA)", "href": "/bia", "keywords": ("bia", "mtpd", "rto", "rpo", "ta'sir", "ta’sir")},
    "risks": {"label": "Risklar reestri", "href": "/risks", "keywords": ("risk", "tahdid", "zaiflik", "nazorat")},
    "strategies": {"label": "Tiklash strategiyalari", "href": "/strategies", "keywords": ("strategiya", "tiklash", "recovery")},
    "plans": {"label": "BCP / DRP rejalari", "href": "/plans", "keywords": ("bcp", "drp", "reja", "plan")},
    "simulation": {"label": "Ssenariy sinovlari", "href": "/simulation", "keywords": ("simulyats", "ssenariy", "mashq")},
    "incidents": {"label": "Hodisalar markazi", "href": "/incidents", "keywords": ("hodisa", "incident", "uzilish")},
}


def _normalized(value: str) -> str:
    return re.sub(r"\s+", " ", value.lower()).strip()


def _counter_key(request, period: str) -> str:
    user_id = getattr(request.user, "pk", "anonymous")
    org_id = getattr(request.user, "organization_id", "none")
    return f"uzhi-assistant:{period}:{org_id}:{user_id}"


def enforce_minute_limit(request) -> str | None:
    minute_key = _counter_key(request, timezone.localtime().strftime("%Y%m%d%H%M"))
    minute_count = cache.get(minute_key, 0)
    if minute_count >= MAX_REQUESTS_PER_MINUTE:
        return "Bir daqiqadagi so‘rovlar soni oshdi. Birozdan keyin qayta urinib ko‘ring."
    cache.set(minute_key, minute_count + 1, timeout=90)
    return None


def enforce_model_daily_limit(request) -> str | None:
    day_key = _counter_key(request, f"model:{timezone.localdate().isoformat()}")
    day_count = cache.get(day_key, 0)
    if day_count >= MAX_MODEL_REQUESTS_PER_DAY:
        return "Bugungi Assistant limiti tugadi. FAQ va navigatsiyadan foydalanishingiz mumkin."
    cache.set(day_key, day_count + 1, timeout=24 * 60 * 60)
    return None


def navigation_answer(message: str) -> dict | None:
    text = _normalized(message)
    for item in NAVIGATION.values():
        if any(word in text for word in item["keywords"]):
            return {
                "answer": f"{item['label']} bo‘limini oching. Bu yerda kerakli yozuvlar va amallar ko‘rsatiladi.",
                "source_links": [{"label": item["label"], "href": item["href"]}],
                "suggested_actions": [{"label": item["label"] + "ni ochish", "href": item["href"]}],
                "route": "navigation",
            }
    return None


def faq_answer(message: str) -> dict | None:
    text = _normalized(message)
    faq = [
        (("rto",), "RTO — xizmat yoki jarayonni qayta tiklash uchun belgilangan maksimal maqsad vaqt. UzHi BIA baholashida RTO MTPD dan katta bo‘la olmaydi.", "/bia"),
        (("rpo",), "RPO — yo‘qotilishi mumkin bo‘lgan ma’lumotning maksimal davri. Zaxiralash oralig‘i RPO dan katta bo‘lsa, UzHi RPO tafovutini ko‘rsatadi.", "/bia"),
        (("mtpd",), "MTPD — jarayon to‘xtashi mumkin bo‘lgan eng yuqori vaqt. RTO shu chegaradan oshmasligi kerak.", "/bia"),
        (("risk ball", "risk score", "risk hisob"), "UzHi risk ballini ehtimollik × ta’sir formulasi bilan hisoblaydi. Har ikkisi 1 dan 5 gacha, natija 1 dan 25 gacha bo‘ladi.", "/risks"),
        (("bcp", "drp"), "BCP/DRP rejalari uzilish paytida xizmatni davom ettirish va tiklash qadamlari, mas’ullar hamda tekshiruv mezonlarini saqlaydi.", "/plans"),
    ]
    for keywords, answer, href in faq:
        if any(keyword in text for keyword in keywords):
            return {"answer": answer, "source_links": [{"label": "Tegishli bo‘lim", "href": href}], "suggested_actions": [{"label": "Bo‘limni ochish", "href": href}], "route": "faq"}
    return None


def tenant_summary(user, message: str) -> dict | None:
    if not user.organization_id:
        return None
    text = _normalized(message)
    org = user.organization
    if "risk" in text:
        risks = Risk.objects.filter(organization=org, is_deleted=False)
        high = sum(1 for risk in risks if risk.risk_score >= org.risk_medium_threshold + 1)
        return {"answer": f"Sizning tashkilotingizda {risks.count()} ta risk qaydi bor, shundan {high} tasi yuqori darajada.", "source_links": [{"label": "Risklar reestri", "href": "/risks"}], "suggested_actions": [{"label": "Risklarni ko‘rish", "href": "/risks"}], "route": "tenant_summary"}
    if "jarayon" in text or "process" in text:
        processes = BusinessProcess.objects.filter(organization=org, is_deleted=False)
        critical = processes.filter(criticality="CRITICAL").count()
        return {"answer": f"Sizning tashkilotingizda {processes.count()} ta jarayon bor, shundan {critical} tasi kritik deb belgilangan.", "source_links": [{"label": "Jarayonlar", "href": "/processes"}], "suggested_actions": [{"label": "Jarayonlarni ko‘rish", "href": "/processes"}], "route": "tenant_summary"}
    if "reja" in text or "plan" in text or "bcp" in text or "drp" in text:
        plans = ContinuityPlan.objects.filter(organization=org, is_deleted=False)
        published = plans.filter(status="PUBLISHED").count()
        return {"answer": f"Sizning tashkilotingizda {plans.count()} ta BCP/DRP reja bor, shundan {published} tasi e’lon qilingan.", "source_links": [{"label": "BCP / DRP rejalari", "href": "/plans"}], "suggested_actions": [{"label": "Rejalarni ko‘rish", "href": "/plans"}], "route": "tenant_summary"}
    return None


def _model_config() -> tuple[str, str, str, dict[str, str]] | None:
    openrouter_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if openrouter_key:
        return (
            openrouter_key,
            "https://openrouter.ai/api/v1/chat/completions",
            os.environ.get("UZHI_ASSISTANT_MODEL", "openrouter/free").strip() or "openrouter/free",
            {
                "HTTP-Referer": os.environ.get("UZHI_PUBLIC_URL", "https://uzhi-nine.vercel.app"),
                "X-Title": "UzHi Assistant",
            },
        )

    openai_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if openai_key:
        return (
            openai_key,
            "https://api.openai.com/v1/responses",
            os.environ.get("UZHI_ASSISTANT_MODEL", "gpt-4.1-mini").strip() or "gpt-4.1-mini",
            {},
        )
    return None


def _response_text(data: object) -> str:
    if not isinstance(data, dict) or data.get("error"):
        return ""
    direct = data.get("output_text")
    if isinstance(direct, str) and direct.strip():
        return direct.strip()
    choices = data.get("choices")
    if isinstance(choices, list) and choices:
        choice = choices[0]
        if isinstance(choice, dict):
            message = choice.get("message")
            if isinstance(message, dict):
                content = message.get("content")
                if isinstance(content, str) and content.strip():
                    return content.strip()
                if isinstance(content, list):
                    chat_parts = []
                    for part in content:
                        if isinstance(part, str) and part.strip():
                            chat_parts.append(part.strip())
                        elif isinstance(part, dict) and isinstance(part.get("text"), str) and part["text"].strip():
                            chat_parts.append(part["text"].strip())
                    if chat_parts:
                        return "\n".join(chat_parts)
    parts: list[str] = []
    for item in data.get("output", []):
        if not isinstance(item, dict) or item.get("type") != "message":
            continue
        for content in item.get("content", []):
            if not isinstance(content, dict) or content.get("type") != "output_text":
                continue
            text = content.get("text")
            if isinstance(text, str) and text.strip():
                parts.append(text.strip())
    return "\n".join(parts)


def _recent_context(history: list[dict] | None) -> list[dict[str, str]]:
    """Keep follow-up context useful without letting long chats spend the token budget."""
    remaining = MAX_HISTORY_CHARS
    result: list[dict[str, str]] = []
    for row in reversed((history or [])[-4:]):
        role, text = row.get('role'), row.get('text')
        if role not in {'user', 'assistant'} or not isinstance(text, str) or remaining <= 0:
            continue
        content = text[:min(300, remaining)]
        result.append({'role': role, 'content': content})
        remaining -= len(content)
    return list(reversed(result))


def model_answer(message: str, page: str, history: list[dict] | None = None) -> dict | None:
    config = _model_config()
    if not config:
        return None
    key, endpoint, model, provider_headers = config
    if not key:
        return None
    instructions = ("Siz UzHi yordamchisisiz. Faqat UzHi biznes uzluksizligi funksiyalari haqida qisqa, "
                    "aniq javob bering. Fakt bo‘lmasa ayting. Hech qachon amallarni tasdiqlamang, "
                    "SQL yoki maxfiy ma’lumot so‘ramang. Javob tili foydalanuvchi tiliga mos bo‘lsin. "
                    "Javob 150 so‘zdan va uchta punktdan oshmasin; oxirgi gapni to‘liq tugating.")
    user_input = f"Sahifa: {page or 'noma’lum'}\nSavol: {message}"
    recent = _recent_context(history)
    if endpoint.endswith("/chat/completions"):
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": instructions},
                *recent,
                {"role": "user", "content": user_input},
            ],
            "max_tokens": MAX_MODEL_OUTPUT_TOKENS,
            "reasoning_effort": "none",
        }
    else:
        payload = {
            "model": model,
            "instructions": instructions,
            "input": recent + [{"role": "user", "content": user_input}],
            "max_output_tokens": MAX_MODEL_OUTPUT_TOKENS,
        }
    try:
        response = requests.post(
            endpoint,
            headers={
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
                **provider_headers,
            },
            json=payload,
            timeout=15,
        )
        response.raise_for_status()
        data = response.json()
        answer = _response_text(data)
        if not answer:
            error = data.get("error") if isinstance(data, dict) else None
            error_code = error.get("code") if isinstance(error, dict) else None
            choices = data.get("choices") if isinstance(data, dict) else None
            finish_reason = choices[0].get("finish_reason") if isinstance(choices, list) and choices and isinstance(choices[0], dict) else None
            logger.warning(
                "UzHi Assistant provider returned no text (status=%s, error_code=%s, finish_reason=%s, model=%s).",
                response.status_code,
                error_code,
                finish_reason,
                model,
            )
            return None
        return {"answer": answer, "source_links": [], "suggested_actions": [], "route": "model"}
    except requests.RequestException as exc:
        status_code = getattr(getattr(exc, "response", None), "status_code", None)
        logger.warning("UzHi Assistant provider request failed (status=%s, model=%s).", status_code, model)
        return None
    except ValueError:
        logger.warning("UzHi Assistant provider returned invalid JSON (model=%s).", model)
        return None


def respond(request, message: str, current_page: str = "", history: list[dict] | None = None) -> dict:
    message = (message or "").strip()
    if not message:
        return {"answer": "Savolingizni yozing.", "source_links": [], "suggested_actions": [], "route": "validation"}
    if len(message) > MAX_MESSAGE_LENGTH:
        return {"answer": f"Savol {MAX_MESSAGE_LENGTH} belgidan oshmasligi kerak.", "source_links": [], "suggested_actions": [], "route": "validation"}
    limit_error = enforce_minute_limit(request)
    if limit_error:
        return {"answer": limit_error, "source_links": [], "suggested_actions": [], "route": "limit"}
    normalized = _normalized(message)
    navigate = any(word in normalized for word in ('qayerda', 'bo‘lim', "bo'lim", 'ochish', 'ochib', 'topaman'))
    if navigate:
        result = navigation_answer(message)
        if result:
            return result
    result = faq_answer(message)
    if result:
        return result
    summarize = any(word in normalized for word in (
        'tashkilotim', 'bizning', 'bizda', 'menda', 'nechta', 'qancha', 'soni',
        'risklarim', 'jarayonlarim', 'rejalarim',
    ))
    if summarize:
        result = tenant_summary(request.user, message)
        if result:
            return result
    result = navigation_answer(message)
    if result:
        return result
    limit_error = enforce_model_daily_limit(request)
    if limit_error:
        return {"answer": limit_error, "source_links": [], "suggested_actions": [], "route": "limit"}
    result = model_answer(message, current_page, history)
    if result:
        return result
    return {"answer": "Bu savol uchun ishonchli tayyor javob topilmadi. BIA, risklar, rejalashtirish yoki kerakli bo‘lim nomi haqida aniqroq yozing.", "source_links": [], "suggested_actions": [{"label": "Boshqaruv paneli", "href": "/dashboard"}], "route": "fallback"}
