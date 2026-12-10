import json
import os

from dotenv import load_dotenv
from openai import AsyncOpenAI
from pydantic import ValidationError

from desk.models import Triage

SYSTEM = (
    "You triage customer complaints for Setu Bank.\n"
    "Reply with JSON only, with exactly these keys:\n"
    ' "category": one of "Card", "Loan", "Account", "Digital"\n'
    ' "urgency" : one of "low", "medium", "high"\n'
    ' "reason": one short sentence explaining your choice\n'
    "Card: debit or credit cards, ATMs, PINs, card transactions.\n"
    "Loan: loans, EMIs, loan interest, loan applications.\n"
    "Account: savings, current, salary or deposit accounts, balances, charges, KYC.\n"
    "Digital: the mobile app, net banking, UPI, OTPs, the website.\n"
    "high: money lost or at risk, fraud, or the customer access issues.\n"
    "medium: something is wrong but nothing is at immediate risk.\n"
    "low: a question or a request for information."
)


def make_client():
    load_dotenv(override=True)
    client = AsyncOpenAI(
        base_url=os.getenv("BASE_URL"), api_key=os.getenv("API_KEY"), max_retries=5
    )
    return client, os.getenv("MODEL")

def parse_triage(raw):
    try:
        return Triage(**json.loads(raw or "")), None
    except json.JSONDecodeError as err:
        return None, f"not valid JSON: {err}"
    except (ValidationError, TypeError) as err:
        return None, f"Wrong fields: {err}"

async def classify(client, model, text):
    messages = [{"role": "system", "content": SYSTEM}, {"role":"user", "content": text}]
    usage = {"prompt_tokens": 0, "completion_tokens": 0}
    for attempt in range(2):
        reply = await client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=0,
            response_format={"type": "json_object"},
        )
        usage["prompt_tokens"] += reply.usage.prompt_tokens
        usage["completion_tokens"] += reply.usage.completion_tokens
        raw = reply.choices[0].message.content
        triage, problem = parse_triage(raw)
        if triage is not None:
            return triage, usage
        message += [
            {"role": "assistant", "content": raw or ""},
            {"role": "user", "content": f"Not valid: ({problem}). Reply again with JSON only."},
        ]
    return None, usage