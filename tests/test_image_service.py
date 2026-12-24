import pytest
from app.services.image_service import save_bytes

def test_rejects_unsupported_extension(tmp_path,monkeypatch):
 import app.services.image_service as m
 monkeypatch.setattr(m,'ROOT',tmp_path)
 with pytest.raises(ValueError):save_bytes(b'anything','T01','original',filename='payload.exe')

def test_valid_upload_round_trip_when_pillow_available(tmp_path,monkeypatch):
 Image=pytest.importorskip('PIL.Image')
 import io,app.services.image_service as m
 monkeypatch.setattr(m,'ROOT',tmp_path);buf=io.BytesIO();Image.new('RGB',(12,12),'red').save(buf,format='PNG')
 p=save_bytes(buf.getvalue(),'T01_V1','original',filename='in.png')
 assert p.exists() and p.read_bytes().startswith(b'\x89PNG')
