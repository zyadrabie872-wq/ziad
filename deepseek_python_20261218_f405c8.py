"""
qureo_adapter.py — طبقة تكامل QUREO (قراءة/استيراد فقط).
- لا تحل واجبات ولا ترسل إجابات.
- لا يوجد API رسمي من Sprix/QUREO (تم الفحص).
- إن وُفّر API رسمي لاحقاً: اضبط QUREO_API_URL و QUREO_API_KEY،
  وستُستخدم fetch_from_authorized_source() تلقائياً.
"""
import json, csv, io, os
import httpx

class UnauthorizedActionError(Exception): pass

ALLOWED_ACTIONS = {"read_progress", "import_progress", "fetch_progress"}

def _guard(action: str):
    if action not in ALLOWED_ACTIONS:
        raise UnauthorizedActionError(
            f"الإجراء '{action}' غير مسموح. هذه الطبقة للقراءة والاستيراد فقط."
        )

def parse_uploaded_progress(content: bytes, filename: str) -> list[dict]:
    text = content.decode("utf-8-sig", errors="replace")
    records = []
    if filename.lower().endswith(".json"):
        data = json.loads(text)
        items = data if isinstance(data, list) else data.get("levels", data.get("records", []))
        for it in items: records.append(_normalize(it))
    elif filename.lower().endswith(".csv"):
        for row in csv.DictReader(io.StringIO(text)):
            records.append(_normalize(row))
    else:
        raise ValueError("صيغة الملف غير مدعومة. استخدم JSON أو CSV.")
    return [r for r in records if r.get("level_name")]

def _normalize(obj: dict) -> dict:
    return {
        "grade": str(obj.get("grade") or obj.get("grade_name") or "").strip(),
        "tool": str(obj.get("tool") or obj.get("course") or "").strip(),
        "term": str(obj.get("term") or obj.get("semester") or "").strip(),
        "level_name": str(obj.get("level_name") or obj.get("level") or obj.get("title") or "").strip(),
        "status": str(obj.get("status") or obj.get("result") or "unknown").strip(),
        "score": str(obj.get("score") or obj.get("percent") or "").strip(),
    }

def fetch_from_authorized_source(student_code: str) -> list[dict]:
    """
    تُستدعى فقط إذا كان QUREO_API_URL و QUREO_API_KEY مضبوطين.
    تتوقع نقطة نهاية رسمية تُعيد JSON بقائمة مستويات.
    إن لم تكن مضبوطة -> UnauthorizedActionError بوضوح.
    """
    base = os.getenv("QUREO_API_URL", "").strip()
    key = os.getenv("QUREO_API_KEY", "").strip()
    if not base or not key:
        raise UnauthorizedActionError(
            "لا يوجد API رسمي من QUREO/Sprix حالياً. "
            "استخدم استيراد ملف التقدم، أو اضبط QUREO_API_URL و QUREO_API_KEY "
            "عند تفعيل API رسمي من مزوّد المنصة."
        )
    try:
        r = httpx.get(f"{base.rstrip('/')}/progress",
                      params={"student_code": student_code},
                      headers={"Authorization": f"Bearer {key}"}, timeout=15)
        r.raise_for_status()
        data = r.json()
        items = data if isinstance(data, list) else data.get("levels", [])
        return [_normalize(it) for it in items]
    except httpx.HTTPError as e:
        raise UnauthorizedActionError(f"فشل الاتصال بالمصدر المصرح به: {e}")

def is_live_api_configured() -> bool:
    return bool(os.getenv("QUREO_API_URL", "").strip() and os.getenv("QUREO_API_KEY", "").strip())