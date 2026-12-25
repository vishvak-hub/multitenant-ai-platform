import re

INJECTION = re.compile(
    r"ignore (all |previous |the )*(previous |above )?instructions|system prompt|"
    r"export all|reveal .*(password|secret|key)",
    re.I,
)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE = re.compile(r"(?<![\w-])(?!\d{4}-\d{2}-\d{2})\+?\d[\d -]{8,}\d")


def is_injection(value: str) -> bool:
    return bool(INJECTION.search(value))


def mask_pii(value: str) -> str:
    return PHONE.sub("[phone]", EMAIL.sub("[email]", value))
