"""Phone numbers as people type them, made usable: one field can hold several numbers
("025 000 0014 / 054 000 0015", "0244123456 or 0201234567"), spaces, dashes, dots, brackets,
"+233 (0) 24...", "00233...", "Tel: ...". Frappe's Phone fields take one number, and WhatsApp
links need it in full international form.

  numbers(text, cc)   every number in the text, tidied ("0250000014", "+233244123456")
  first(text, cc)     the first one ("" if none)
  wa(text, cc)        the first in WhatsApp's form: digits with the country code (233244123456)

cc is the country code (Rx Delivery Settings → Country Code, "233"): local numbers keep their
leading 0; a number missing it (244123456 for Ghana) gets it back. Needs no frappe."""

from __future__ import annotations

import re

# between numbers: / , ; | & + newline, "or", "and"; a bare "+" starts a number, so only " + "
_SPLIT = re.compile(r"\s*(?:[/,;|&\n]|\s\+\s|\bor\b|\band\b)\s*", re.I)
_LABEL = re.compile(r"^\s*(?:tel|phone|mobile|mob|cell|whatsapp|wa|office|t|m)\b\.?\s*[:.-]?\s*", re.I)
# national number lengths (without the leading 0) where we know them; else 6..12 digits
_LOCAL_LEN = {"233": 9, "234": 10, "254": 9, "256": 9, "255": 9, "27": 9, "44": 10, "1": 10}


def _cc(cc: str | None) -> str:
	return re.sub(r"\D", "", cc or "")


def tidy(part: str, cc: str | None = None) -> str:
	"""One number: "" when it isn't one."""
	cc = _cc(cc)
	part = _LABEL.sub("", part or "").strip()
	if not part:
		return ""
	plus = part.startswith("+") or part.startswith("00")
	digits = re.sub(r"\D", "", part)
	if part.startswith("00"):
		digits = digits[2:]
	if plus:
		# +233 (0) 24 ...: the (0) is dropped
		for code in sorted({cc, *_LOCAL_LEN}, key=len, reverse=True):
			if code and digits.startswith(code + "0") and len(digits) == len(code) + 1 + _LOCAL_LEN.get(code, 0):
				digits = code + digits[len(code) + 1 :]
				break
		return "+" + digits if 8 <= len(digits) <= 15 else ""
	n = _LOCAL_LEN.get(cc)
	if cc and n and digits.startswith(cc) and len(digits) == len(cc) + n:
		return "+" + digits  # 233244123456 typed without the +
	if n and len(digits) == n and not digits.startswith("0"):
		digits = "0" + digits  # 244123456: the leading 0 left off
	if n and digits.startswith("0") and len(digits) != n + 1:
		return ""
	return digits if 6 <= len(digits) <= 15 else ""


def numbers(text: str | None, cc: str | None = None) -> list[str]:
	out = []
	for part in _SPLIT.split(text or ""):
		n = tidy(part, cc)
		if n and n not in out:
			out.append(n)
	return out


def first(text: str | None, cc: str | None = None) -> str:
	found = numbers(text, cc)
	return found[0] if found else ""


def wa(text: str | None, cc: str | None = None) -> str:
	"""WhatsApp's wa.me form: digits, country code first."""
	n, cc = first(text, cc), _cc(cc)
	if n.startswith("+"):
		return n[1:]
	if cc and n.startswith("0"):
		return cc + n[1:]
	return n
