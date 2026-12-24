from pathlib import Path
from app.schemas import Defect,Status

def evaluate_rules(image_path:str|Path,expected_ratio:str|None=None):
    p=Path(image_path)
    if not p.is_file(): return {"status":Status.NOT_EVALUATED,"defects":[],"notes":["Image file is missing."]}
    try:
        from PIL import Image
        with Image.open(p) as im:
            im.verify()
        with Image.open(p) as im:
            w,h=im.size; fmt=(im.format or "").upper(); ratio=w/h
    except ImportError: return {"status":Status.NOT_EVALUATED,"defects":[],"notes":["Pillow is not installed; image validation was not run."]}
    except Exception as e: return {"status":Status.FAIL,"defects":[Defect(code="E06",description="Invalid or unreadable image file",severity="critical",evidence=str(e),expected="A valid supported image",actual="Pillow could not decode the file",suggested_correction="Re-export or re-upload a valid image.",source="rule")],"notes":[]}
    defects=[]
    if fmt not in {"PNG","JPEG","WEBP","BMP","TIFF"}: defects.append(Defect(code="E06",description="Unsupported image format",severity="major",evidence=f"Format: {fmt}",expected="PNG/JPEG/WebP/BMP/TIFF",actual=fmt,source="rule"))
    if expected_ratio:
        try:
            a,b=expected_ratio.split(":",1); expected=float(a)/float(b)
            if abs(ratio-expected)>max(0.015,expected*0.015): defects.append(Defect(code="E06",description="Aspect ratio differs from brief",severity="major",evidence=f"Actual {w}x{h} ({ratio:.4f})",expected=expected_ratio,actual=f"{w}:{h}",suggested_correction="Preserve the requested canvas aspect ratio.",source="rule"))
        except (ValueError,ZeroDivisionError): pass
    return {"status":Status.FAIL if defects else Status.PASS,"defects":defects,"width":w,"height":h,"aspect_ratio":ratio,"notes":[]}
