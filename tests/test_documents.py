"""PDF realmente parsati in processo separato; AV senza dati clinici o scanner nei test locali."""
import io
import subprocess
import struct
import time
from datetime import datetime,timezone,timedelta
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from pypdf import PdfWriter
from pypdf.actions import JavaScript
from health import documents
from pdf_fixtures import annotation_pdf,ACTIVE_MEDIA_KINDS,UNSAFE_URIS,SAFE_URIS


def pdf(pages=1,js=False,encrypted=False,attachment=False):
 writer=PdfWriter()
 for _ in range(pages):writer.add_blank_page(width=100,height=100)
 if js:writer.add_open_action(JavaScript("app.alert('synthetic QA')"))
 if encrypted:writer.encrypt('synthetic-test-password')
 if attachment:writer.add_attachment('synthetic.txt',b'Synthetic test only')
 stream=io.BytesIO();writer.write(stream);return stream.getvalue()


def test_valid_pdf_is_parsed_without_modifying_bytes():
 raw=pdf();check=documents.inspect_pdf(raw)
 assert check['pages']==1 and check['objects_checked']>0 and not check['encrypted']
 assert raw.startswith(b'%PDF-')


@pytest.mark.parametrize('raw',[b'%PDF-1.7\ntruncated',pdf(pages=0),pdf(pages=101),pdf(js=True),pdf(encrypted=True),pdf(attachment=True)])
def test_invalid_active_encrypted_or_large_page_count_is_rejected(raw):
 with pytest.raises(HTTPException) as error:documents.inspect_pdf(raw)
 assert error.value.status_code==422


def fresh_version():
 return 'ClamAV 1.5.4/28180/'+datetime.now(timezone.utc).strftime('%a %b %d %H:%M:%S %Y')


@pytest.mark.parametrize('reply,expected',[("stream: OK",None),("stream: Synthetic-Sentinel FOUND",422),("stream: ERROR",503)])
def test_antivirus_fails_closed_in_production(monkeypatch,reply,expected):
 monkeypatch.setenv('APP_ENV','production');monkeypatch.setenv('HEALTH_REQUIRE_AV','0')
 calls=[]
 def scanner(command,raw=None,**kw):calls.append(command);return fresh_version() if command=='VERSION' else reply
 monkeypatch.setattr(documents,'clamd_record',scanner)
 if expected:
  with pytest.raises(HTTPException) as error:documents.scan_antivirus(b'PDF')
  assert error.value.status_code==expected
 else:assert documents.scan_antivirus(b'PDF')['antivirus']=='health_clamd_no_detection'
 assert calls==['VERSION','INSTREAM']


def test_antivirus_timeout_is_controlled(monkeypatch):
 monkeypatch.setenv('APP_ENV','production')
 def fail(*args,**kw):raise TimeoutError()
 monkeypatch.setattr(documents,'clamd_record',fail)
 with pytest.raises(HTTPException) as error:documents.scan_antivirus(b'PDF')
 assert error.value.status_code==503


@pytest.mark.parametrize('age',[timedelta(days=5),timedelta(hours=-2)])
def test_stale_or_future_definitions_are_rejected_before_streaming(monkeypatch,age):
 monkeypatch.setenv('APP_ENV','production');calls=[]
 stamp=(datetime.now(timezone.utc)-age).strftime('%a %b %d %H:%M:%S %Y')
 def scanner(command,*a,**kw):calls.append(command);return 'ClamAV 1.5.4/28180/'+stamp
 monkeypatch.setattr(documents,'clamd_record',scanner)
 with pytest.raises(HTTPException) as error:documents.scan_antivirus(b'PDF')
 assert error.value.status_code==503 and calls==['VERSION']


def test_private_socket_stream_protocol_is_exact_and_response_bounded(monkeypatch):
 monkeypatch.setenv('HEALTH_AV_SOCKET','/tmp/health-test.sock')
 class Connection:
  sent=bytearray();response=b'stream: OK\0'
  def __enter__(self):return self
  def __exit__(self,*args):pass
  def settimeout(self,value):assert value>0
  def connect(self,path):assert path=='/tmp/health-test.sock'
  def sendall(self,value):self.sent.extend(value)
  def recv(self,count):value=self.response[:count];self.response=self.response[count:];return value
 monkeypatch.setattr(documents.socket,'socket',lambda *a:Connection())
 assert documents.clamd_record('INSTREAM',b'PDF',deadline=time.monotonic()+5)=='stream: OK'
 assert bytes(Connection.sent)==b'zINSTREAM\0'+struct.pack('!I',3)+b'PDF'+struct.pack('!I',0)
 Connection.response=b'x'*4097
 with pytest.raises(ValueError):documents.clamd_record('VERSION',deadline=time.monotonic()+5)


@pytest.mark.parametrize('kind',ACTIVE_MEDIA_KINDS)
def test_multimedia_annotations_are_not_static_documents(kind):
 with pytest.raises(HTTPException) as error:documents.inspect_pdf(annotation_pdf(kind))
 assert error.value.status_code==422


@pytest.mark.parametrize('uri',UNSAFE_URIS+('mailto:qa%0d%0aBcc%3aother@example.invalid',))
def test_unsafe_uri_annotations_are_rejected(uri):
 with pytest.raises(HTTPException) as error:documents.inspect_pdf(annotation_pdf('uri',uri=uri))
 assert error.value.status_code==422


@pytest.mark.parametrize('uri',SAFE_URIS+('mailto:qa@example.invalid','tel:+390812345678'))
def test_ordinary_manual_contact_links_are_permitted(uri):
 assert documents.inspect_pdf(annotation_pdf('uri',uri=uri))['pages']==1


def test_document_capacity_is_released_after_error(monkeypatch):
 def invalid(raw):raise HTTPException(422,'Synthetic error')
 monkeypatch.setattr(documents,'inspect_pdf',invalid)
 with pytest.raises(HTTPException):documents.validate_document(b'PDF')
 assert documents.capacity.acquire(blocking=False)
 try:
  with pytest.raises(HTTPException) as error:documents.validate_document(b'PDF')
  assert error.value.status_code==429
 finally:documents.capacity.release()
