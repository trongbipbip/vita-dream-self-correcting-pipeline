import base64, json, time, io, os
from dotenv import dotenv_values
from app.config import ROOT
import httpx
from app.config import VISION_PROVIDER, VISION_API_KEY, VISION_MODEL
from app.schemas import Defect, Status
CODES="E01 brand/logo; E02 spelling/text; E03 brand colors; E04 missing CTA/required info; E05 wrong product/content/count; E06 aspect ratio/dimensions; E07 visual deformation; E08 layout/occlusion/cropping; E09 object consistency/placement; E10 inappropriate or unsupported claims outside brief."
class VisionEvaluator:
    def __init__(self, provider=None, api_key=None, model=None):
        values=dotenv_values(ROOT / ".env")
        self.provider=provider if provider is not None else (values.get("VISION_PROVIDER") or os.getenv("VISION_PROVIDER", "")).strip().lower()
        self.api_key=api_key if api_key is not None else (values.get("VISION_API_KEY") or os.getenv("VISION_API_KEY", ""))
        self.model=model if model is not None else (values.get("VISION_MODEL") or os.getenv("VISION_MODEL", ""))
    def evaluate(self, image_path, brief):
        if not (self.provider and self.api_key and self.model): return {"status":Status.NOT_EVALUATED,"defects":[],"notes":["Vision LLM not configured; no vision result was fabricated."],"latency_ms":None,"cost":None}
        if self.provider!="openai": return {"status":Status.NOT_EVALUATED,"defects":[],"notes":[f"Unsupported configured vision provider: {self.provider}"],"latency_ms":None,"cost":None}
        try:
            from PIL import Image
            im=Image.open(image_path); buf=io.BytesIO(); im.convert("RGB").save(buf,format="JPEG"); encoded=base64.b64encode(buf.getvalue()).decode()
        except Exception as e: return {"status":Status.NOT_EVALUATED,"defects":[],"notes":[f"Image preparation failed: {type(e).__name__}"],"latency_ms":None,"cost":None}
        schema={"defects":[{"code":"E01","description":"...","severity":"minor|major|critical","evidence":"visible evidence","expected":"...","actual":"...","suggested_correction":"..."}]}
        prompt=f"Evaluate all ten error codes: {CODES}. Compare the image only with this brief: {brief}. Do not classify creative additions as errors unless the brief prohibits them or they make an unsupported claim. Return JSON matching this structure: {json.dumps(schema)}"
        started=time.perf_counter()
        try:
            response=httpx.post("https://api.openai.com/v1/responses",headers={"Authorization":f"Bearer {self.api_key}"},json={"model":self.model,"input":[{"role":"user","content":[{"type":"input_text","text":prompt},{"type":"input_image","image_url":f"data:image/jpeg;base64,{encoded}"}]}],"text":{"format":{"type":"json_object"}}},timeout=90)
            response.raise_for_status(); body=response.json(); raw="".join(x.get("text","") for item in body.get("output",[]) for x in item.get("content",[]) if x.get("type")=="output_text"); data=json.loads(raw)
            defects=[Defect(**d,source="vision") for d in data.get("defects",[]) if d.get("code") in {f"E{i:02d}" for i in range(1,11)}]
            return {"status":Status.FAIL if defects else Status.PASS,"defects":defects,"notes":[],"latency_ms":round((time.perf_counter()-started)*1000),"cost":None}
        except httpx.HTTPStatusError as exc:
            status=exc.response.status_code
            try:
                payload=exc.response.json()
                error=payload.get("error",{}) if isinstance(payload,dict) else {}
            except ValueError:
                error={}
            code=error.get("code") if isinstance(error,dict) else None
            request_id=exc.response.headers.get("x-request-id")
            note=f"Vision API HTTP {status}; error.code={code or 'unknown'}"
            if code=="model_not_found":
                try:
                    probe=httpx.get(f"https://api.openai.com/v1/models/{self.model}",headers={"Authorization":f"Bearer {self.api_key}"},timeout=15)
                    note+=f"; same-process model lookup HTTP {probe.status_code}"
                    if probe.status_code==200: note+="; model is visible but this Responses request was rejected"
                except httpx.HTTPError:
                    note+="; same-process model lookup unavailable"
            elif status==404: note+="; check model availability and API project access"
            if request_id: note+=f"; request_id={request_id}"
            return {"status":Status.NOT_EVALUATED,"defects":[],"notes":[note],"latency_ms":round((time.perf_counter()-started)*1000),"cost":None}
        except Exception as e: return {"status":Status.NOT_EVALUATED,"defects":[],"notes":[f"Vision API evaluation failed: {type(e).__name__}: {str(e)[:200]}"],"latency_ms":round((time.perf_counter()-started)*1000),"cost":None}
