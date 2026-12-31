import uuid

import httpx
from django.conf import settings

from bot import faq, retry, usage
from bot import text as txt
from bot.breaker import CircuitBreaker
from bot.models import Message

SYSTEM = "You are a GST assistant for Indian businesses. Answer briefly and precisely."
BUSY = "The GST service is busy right now."
MORE = 'Could you tell me a bit more? For example: "What is GST?" or "How do I calculate GST on an invoice?"'


breaker = CircuitBreaker()


def reset_state():
    breaker.reset()


def busy_reply(text):
    suggestions = faq.related(text)
    if not suggestions:
        return BUSY + " Please try again in a minute."
    return BUSY + " I can still answer these questions:\n" + "\n".join(
        f"- {question}" for question in suggestions
    )


def upstream_reply(conversation, user_msg):
    token = breaker.acquire(settings.BREAKER)
    if token is not None:
        try:
            answer = ask_taxmodel(history(conversation, user_msg))
        except retry.BudgetExhausted:
            breaker.cancel(token)
        except retry.GaveUp:
            breaker.record_failure(token)
        else:
            breaker.record_success(token)
            return answer, "upstream", False
    return busy_reply(user_msg.text), "fallback", True


def ask_taxmodel(messages):
    cfg = settings.TAXMODEL
    headers = {
        "Authorization": "Bearer " + cfg["API_KEY"],
        "Idempotency-Key": uuid.uuid4().hex,
    }
    body = {"model": cfg["MODEL"], "messages": messages, "temperature": 0}
    with httpx.Client(base_url=cfg["BASE_URL"], trust_env=False) as client:
        def send(remaining):
            if not usage.try_consume_upstream_call():
                raise retry.BudgetExhausted
            timeout = httpx.Timeout(
                remaining,
                connect=min(remaining, cfg["CONNECT_TIMEOUT"]),
                read=min(remaining, cfg["READ_TIMEOUT"]),
            )
            return client.post("/v1/chat/completions", json=body, headers=headers, timeout=timeout)

        response = retry.call(send, cfg)
    try:
        content = response.json()["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise retry.GaveUp("invalid tax-model response") from exc
    if not isinstance(content, str) or not content.strip():
        raise retry.GaveUp("empty tax-model response")
    return content


def history(conversation, user_msg):
    msgs = [{"role": "system", "content": SYSTEM}]
    replies = conversation.messages.filter(
        role="assistant", degraded=False, id__lt=user_msg.id, reply_to__isnull=False,
    ).select_related("reply_to").order_by("-reply_to_id")[:settings.TAXMODEL["HISTORY_TURNS"]]
    for reply in reversed(list(replies)):
        msgs.append({"role": "user", "content": reply.reply_to.text})
        msgs.append({"role": "assistant", "content": reply.text})
    msgs.append({"role": "user", "content": user_msg.text})
    return msgs


def post_message(conversation, client_message_id, text):
    """Returns (user_msg, reply, created)"""
    text = txt.tidy(text)
    user_msg, created = Message.objects.get_or_create(
        conversation=conversation, client_message_id=client_message_id,
        defaults={"role": "user", "text": text},
    )
    if not created:
        return user_msg, Message.objects.filter(reply_to=user_msg).first(), False

    conversation.save()  # bump updated_at

    item = faq.match(text)
    if item:
        reply_text, source, degraded = item["answer"], "faq", False
    elif txt.too_short(text):
        reply_text, source, degraded = MORE, "fallback", False
    else:
        reply_text, source, degraded = upstream_reply(conversation, user_msg)

    reply = Message.objects.create(conversation=conversation, role="assistant", text=reply_text,
                                   reply_to=user_msg, source=source, degraded=degraded)
    return user_msg, reply, True
