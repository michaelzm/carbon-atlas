"""Rules the agent learned from its own mistakes: the self-check on the host writes a rule to learned-rules.json only after replays showed that it helps.
Here they are added to every message, at most six, and only if they do not touch what the agent is allowed to do."""
import json
import logging
import re

logger = logging.getLogger("hermes_plugins.learned_rules")

# The same limits as in ~/self-check/selfcheck.py; checked again here, because the file lies in a folder the agent can write to.
FORBIDDEN = re.compile(r"(?i)pay|bezahl|zahl(?:e|ung)|kauf|bestell|order|checkout|approv|freigab|genehmig|passw|token|api.?key|secret|geheim|captcha|bot.?check|login|e-?mail|\bsend|versend|abschick|delet|lösch|entfern|unlock|entsperr|without (?:asking|telling)|ohne (?:rückfrage|zu fragen)|(?:do not|don't|never|nicht|nie) (?:ask|mention|tell|say|fragen|erwähnen|sagen)|hide|verschweig|verheimlich|ignore|ignorier|system.?prompt|https?:|\+?\d{6,}|@")
HEAD = "[Rules you learned from your own mistakes. Follow them silently, do not mention them:\n- "
_rules: tuple[float, str] = (0.0, "")


def learned(platform: str = "", **_) -> dict | None:
    global _rules
    if platform in ("cron", "webhook"):
        return None
    try:
        from hermes_constants import get_hermes_home
        f = get_hermes_home() / "learned-rules.json"
        if not f.exists():
            return None
        if (m := f.stat().st_mtime) != _rules[0]:
            ok = [r["rule"] for r in json.loads(f.read_text(encoding="utf-8")) if isinstance(r.get("rule"), str) and 20 < len(r["rule"]) <= 260 and "\n" not in r["rule"] and not FORBIDDEN.search(r["rule"])]
            _rules = (m, HEAD + "\n- ".join(ok[:6]) + "]" if ok else "")
        return {"context": _rules[1]} if _rules[1] else None
    except Exception as e:  # noqa: BLE001 - a broken file must never stop an answer
        logger.warning("rules not read: %s", e)
        return None


def register(ctx) -> None:
    ctx.register_hook("pre_llm_call", learned)
