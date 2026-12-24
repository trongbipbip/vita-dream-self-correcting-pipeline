from app.correction.correction_engine import build_correction_prompt
from app.integrations.correction_provider import CorrectionProvider
class ChatGPTHandoffProvider(CorrectionProvider):
    def create_handoff(self,run_id,test_id,asset_id,request_id,artifact_url,brief,defects,attempt=1):
        correction=build_correction_prompt(test_id,brief,defects,attempt)
        source=f"Original Asset ID: {asset_id or 'not supplied'}\nOriginal Request ID: {request_id or 'not supplied'}\nOriginal Artifact URL: {artifact_url or 'not supplied'}"
        return f"Use the Vita Dream MCP connected in this ChatGPT conversation to edit the referenced image.\n\nRun ID: {run_id}\nTest ID: {test_id}\n{source}\n\n{correction}\n\nRequirements for this handoff:\n- Use the image editing tool if available. If direct editing is unsupported, explain that and ask before regenerating.\n- Submit only one edit job. Do not resubmit after a timeout.\n- Check job status by its returned ID if available.\n- Do not overwrite the source asset.\n- Return the resulting image, actual artifact URL, Asset ID and Request ID. Do not invent identifiers or claim success without a returned result."
