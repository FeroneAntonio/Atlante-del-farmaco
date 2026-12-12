"""Verifica dei documenti prima della cifratura: parser separato e scanner locale."""
import json
import http.client
import os
import subprocess
import sys
import re
import socket
import struct
import time
from datetime import datetime,timezone
import threading
from pathlib import Path
from fastapi import HTTPException

capacity=threading.BoundedSemaphore(1)


def isolated_inspection(raw):
    path=os.getenv('HEALTH_PDF_SOCKET','')
    if not path:raise OSError('Parser isolato non configurato')
    class Connection(http.client.HTTPConnection):
        def connect(self):
            self.sock=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
            self.sock.settimeout(self.timeout)
            self.sock.connect(path)
    connection=Connection('localhost',timeout=10)
    try:
        connection.request('POST','/validate',body=raw,headers={'Content-Type':'application/pdf','Connection':'close'})
        response=connection.getresponse()
        payload=response.read(4097)
        if len(payload)>4096:raise ValueError('Risposta parser troppo lunga')
        if response.status==429:raise HTTPException(429,'Un documento è già in verifica. Riprova tra poco.')
        if response.status not in (200,422):raise OSError('Parser non disponibile')
        return json.loads(payload)
    finally:connection.close()


def inspect_pdf(raw):
    if len(raw)>5*1024*1024:raise HTTPException(422,'Caricare un PDF fino a 5 MB')
    isolated=os.getenv('APP_ENV')=='production' or bool(os.getenv('HEALTH_PDF_SOCKET'))
    try:
        if isolated:
            result=isolated_inspection(raw)
        else:
            process=subprocess.run([sys.executable,'-I','-B',str(Path(__file__).with_name('pdf_inspect.py'))],
                input=raw,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=7,
                env={'PATH':os.defpath,'LANG':'C.UTF-8'})
            if len(process.stdout)>4096:raise ValueError()
            result=json.loads(process.stdout)
            if process.returncode not in (0,2):raise ValueError()
    except (OSError,subprocess.TimeoutExpired,ValueError,TypeError,http.client.HTTPException):
        if isolated:
            raise HTTPException(503,'Verifica PDF isolata momentaneamente non disponibile. Riprova più tardi.') from None
        raise HTTPException(422,'PDF non leggibile o troppo complesso. Carica un documento statico fino a 100 pagine.') from None
    if not isinstance(result,dict) or type(result.get('ok')) is not bool:
        raise HTTPException(503 if isolated else 422,'Risposta del controllo PDF non valida.')
    if not result['ok']:
        message={'encrypted':'Carica un PDF senza password; il documento viene cifrato nel portale.',
            'active':'Il PDF contiene azioni automatiche o allegati incorporati non ammessi. Esporta una copia statica.',
            'pages':'Sono ammessi documenti da una a cento pagine.'}.get(result.get('kind'),'PDF non valido o troppo complesso.')
        raise HTTPException(422,message)
    try:return {k:result[k] for k in ('pages','objects_checked','active_content_detected','encrypted')}
    except KeyError:raise HTTPException(503,'Risposta del controllo PDF incompleta.') from None


def clamd_record(command,raw=None,*,deadline):
    path=os.getenv('HEALTH_AV_SOCKET','')
    if not path:raise OSError('Scanner non configurato')
    def remaining():
        left=deadline-time.monotonic()
        if left<=0:raise TimeoutError()
        return left
    with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as connection:
        connection.settimeout(remaining());connection.connect(path)
        def send(data):
            connection.settimeout(remaining());connection.sendall(data)
        send(b'z'+command.encode('ascii')+b'\0')
        if raw is not None:
            for offset in range(0,len(raw),65_536):
                chunk=raw[offset:offset+65_536]
                send(struct.pack('!I',len(chunk))+chunk)
            send(struct.pack('!I',0))
        response=bytearray()
        while True:
            connection.settimeout(remaining())
            part=connection.recv(4096-len(response)+1)
            if not part:raise ValueError('Risposta incompleta')
            response.extend(part)
            if len(response)>4096:raise ValueError('Risposta troppo lunga')
            if b'\0' in response:
                line,tail=bytes(response).split(b'\0',1)
                if tail:raise ValueError('Risposta multipla non prevista')
                return line.decode('utf-8')


def current_definitions(version,now=None):
    parts=version.split('/',2)
    if len(parts)!=3 or not re.fullmatch(r'ClamAV [0-9.]+',parts[0]) or not parts[1].isdigit():
        raise ValueError('Versione scanner non verificabile')
    loaded=datetime.strptime(parts[2].strip(),'%a %b %d %H:%M:%S %Y').replace(tzinfo=timezone.utc)
    age=((now or datetime.now(timezone.utc))-loaded).total_seconds()/3600
    if age < -1 or age>72:raise ValueError('Firme non aggiornate o orologio incoerente')
    return {'engine':parts[0],'database':int(parts[1]),'database_timestamp':loaded.isoformat()}


def scan_antivirus(raw):
    required=os.getenv('APP_ENV')=='production' or os.getenv('HEALTH_REQUIRE_AV')=='1'
    if not required:return {'antivirus':'not_required_development'}
    if len(raw)>5*1024*1024:raise HTTPException(422,'Caricare un PDF fino a 5 MB')
    try:
        deadline=time.monotonic()+15
        definitions=current_definitions(clamd_record('VERSION',deadline=deadline))
        result=clamd_record('INSTREAM',raw,deadline=deadline)
    except (OSError,ValueError,TimeoutError,UnicodeError):
        raise HTTPException(503,'Controllo sicurezza documenti momentaneamente non disponibile. Riprova più tardi.') from None
    if result.endswith(' FOUND'):
        if 'Heuristics.Limits.Exceeded' in result:
            raise HTTPException(422,'Il documento supera i limiti del controllo di sicurezza. Dividilo in PDF più piccoli.')
        raise HTTPException(422,'Il controllo antivirus ha bloccato il file. Il documento non è stato archiviato.')
    if result!='stream: OK':
        raise HTTPException(503,'Controllo sicurezza documenti momentaneamente non disponibile. Riprova più tardi.')
    return {'antivirus':'health_clamd_no_detection','definitions':definitions}


def validate_document(raw):
    if not capacity.acquire(blocking=False):
        raise HTTPException(429,'Un documento è già in verifica. Riprova tra poco.')
    try:
        antivirus=scan_antivirus(raw)
        structure=inspect_pdf(raw)
        return {**structure,**antivirus}
    finally:capacity.release()
