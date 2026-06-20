"""PII masking. Raw phone numbers never reach traces, logs, or the model."""
import re


def mask_phone(phone: str | None) -> str:
    """+49 172 555 7807 -> +49 172 *** 7807. Masks the second-to-last number group."""
    if not phone:
        return ""
    s = str(phone).strip()
    parts = s.split()
    if len(parts) >= 4:
        parts[-2] = "***"
        return " ".join(parts)
    # No clean grouping: keep last 4 digits only.
    digits = re.sub(r"\D", "", s)
    if len(digits) < 4:
        return "***"
    return "*** " + digits[-4:]


if __name__ == "__main__":
    assert mask_phone("+49 172 555 7807") == "+49 172 *** 7807", mask_phone("+49 172 555 7807")
    assert mask_phone("") == ""
    assert mask_phone(None) == ""
    assert "555" not in mask_phone("+49 172 555 7807")
    assert mask_phone("00491725557807") == "*** 7807"
    print("pii ok")
