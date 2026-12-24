from pathlib import Path
from uuid import uuid4
import shutil
from fastapi import UploadFile, HTTPException
from app.config import ROOT
ALLOWED={".png",".jpg",".jpeg",".webp",".bmp",".tif",".tiff"}

def save_bytes(data:bytes,test_id:str,kind:str,attempt:int=1,filename:str="upload.png")->Path:
    if not data: raise ValueError("Image upload is empty")
    suffix=Path(filename).suffix.lower()
    if suffix not in ALLOWED: raise ValueError("Unsupported image extension")
    try:
        from PIL import Image
        import io
        with Image.open(io.BytesIO(data)) as im:
            fmt=(im.format or "").upper(); im.verify()
        allowed_formats={".png":"PNG",".jpg":"JPEG",".jpeg":"JPEG",".webp":"WEBP",".bmp":"BMP",".tif":"TIFF",".tiff":"TIFF"}
        if fmt!=allowed_formats[suffix]: raise ValueError("File extension does not match image content")
    except ImportError as e: raise RuntimeError("Install Pillow to validate image uploads") from e
    except ValueError: raise
    except Exception as e: raise ValueError("Uploaded file is not a valid supported image") from e
    safe="".join(c for c in test_id if c.isalnum() or c in "_-.")
    folder=ROOT/"images"/kind; folder.mkdir(parents=True,exist_ok=True)
    name=f"{safe}_attempt_{attempt}{suffix}" if kind=="corrected" else f"{safe}{suffix}"
    target=folder/name
    if target.exists(): target=folder/f"{Path(name).stem}_{uuid4().hex[:8]}{suffix}"
    target.write_bytes(data); return target

def local_image_path(test_id:str,kind="original")->Path|None:
    folder=ROOT/"images"/kind
    if not folder.exists(): return None
    return next(iter(sorted(folder.glob(f"{test_id}.*"))),None)
