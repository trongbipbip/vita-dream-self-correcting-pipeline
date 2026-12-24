from pathlib import Path
from app.schemas import Defect,Status

def evaluate_ocr(image_path:str|Path,brief:str):
    try:
        from PIL import Image
        import pytesseract
    except ImportError: return {"status":Status.NOT_EVALUATED,"defects":[],"text":[],"notes":["OCR not evaluated: install Pillow and pytesseract plus the Tesseract executable, or configure another OCR provider."]}
    try: text=pytesseract.image_to_string(Image.open(image_path),lang="vie+eng")
    except Exception as e: return {"status":Status.NOT_EVALUATED,"defects":[],"text":[],"notes":[f"OCR unavailable: {type(e).__name__}"]}
    # Conservative check: verify exact quoted/labelled mandatory lines only. Do not infer from dataset labels.
    required=[]
    for line in brief.splitlines():
        s=line.strip().lstrip("-?* ").strip()
        if s.lower().startswith(("t?n th??ng hi?u:","cta:","gi?:","ng?y:","ng?y ?p d?ng:","n?i dung b?t bu?c:")):
            if ":" in s and not s.lower().startswith("n?i dung b?t bu?c:"): required.append(s.split(":",1)[1].strip())
    defects=[]; norm=" ".join(text.casefold().split())
    for value in required:
        if value and value.casefold() not in norm: defects.append(Defect(code="E02",description="OCR did not find required text",severity="major",evidence=f"OCR text: {text[:500]}",expected=value,actual="not confidently found",suggested_correction=f"Ensure the exact required text '{value}' is visible and legible.",source="ocr"))
    return {"status":Status.FAIL if defects else Status.PASS,"defects":defects,"text":[text],"notes":[]}
