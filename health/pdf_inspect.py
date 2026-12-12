"""Parser PDF con limiti prima dell’import: non eredita segreti nell’ambiente."""
import io
import json
import re
from urllib.parse import urlsplit
import resource
import sys


def inspect(raw):
    from pypdf import PdfReader
    from pypdf.generic import DictionaryObject,ArrayObject,IndirectObject
    reader=PdfReader(io.BytesIO(raw),strict=True)
    if reader.is_encrypted:raise ValueError('encrypted')
    pages=len(reader.pages)
    if not 1<=pages<=100:raise ValueError('pages')
    stack=[reader.trailer];seen_refs=set();seen_objects=set();count=0
    forbidden_keys={'/JS','/JavaScript','/AA','/XFA','/EmbeddedFiles','/EF','/RichMediaContent','/RichMediaSettings','/3D','/3DD','/3DA','/3DV','/3DP'}
    forbidden_actions={'/JavaScript','/Launch','/GoToR','/GoToE','/SubmitForm','/ImportData','/Rendition','/Movie','/Sound','/RichMediaExecute'}
    while stack:
        obj=stack.pop()
        if isinstance(obj,IndirectObject):
            key=(obj.idnum,obj.generation)
            if key in seen_refs:continue
            seen_refs.add(key);obj=obj.get_object()
        if not isinstance(obj,(DictionaryObject,ArrayObject)):continue
        if id(obj) in seen_objects:continue
        seen_objects.add(id(obj));count+=1
        if count>100_000:raise ValueError('complex')
        if isinstance(obj,DictionaryObject):
            if any(key in obj for key in forbidden_keys):raise ValueError('active')
            if any(str(obj.get(key,'')) in {'/3D','/Movie','/Sound','/Screen','/RichMedia','/FileAttachment'} for key in ('/Type','/Subtype')):
                raise ValueError('active')
            if '/URI' in obj:
                uri=str(obj['/URI'])
                if len(uri)>2048 or re.search(r'[\x00-\x20\x7f]',uri):raise ValueError('active')
                parts=urlsplit(uri)
                allowed=parts.scheme in ('https','http') and bool(parts.netloc) and not parts.username and not parts.password
                if parts.scheme=='mailto':allowed=bool(re.fullmatch(r'[A-Za-z0-9.!#$&\'*+/=?^_`{|}~-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,63}',parts.path)) and not parts.query and not parts.fragment
                if parts.scheme=='tel':allowed=bool(re.fullmatch(r'\+?[0-9][0-9().-]{2,30}',parts.path)) and not parts.query and not parts.fragment
                if not allowed:raise ValueError('active')
            if str(obj.get('/S','')) in forbidden_actions:raise ValueError('active')
            if '/OpenAction' in obj:
                action=obj['/OpenAction']
                if isinstance(action,DictionaryObject) and str(action.get('/S',''))!='/GoTo':raise ValueError('active')
            stack.extend(obj.values())
        else:stack.extend(obj)
    return {'pages':pages,'objects_checked':count,'active_content_detected':False,'encrypted':False}


def main():
    # Linux in produzione: processo con spazio indirizzi e CPU limitati.
    memory=256*1024*1024
    if sys.platform=='linux':resource.setrlimit(resource.RLIMIT_AS,(memory,memory))
    resource.setrlimit(resource.RLIMIT_CPU,(4,4))
    resource.setrlimit(resource.RLIMIT_FSIZE,(0,0))
    resource.setrlimit(resource.RLIMIT_NOFILE,(32,32))
    try:
        raw=sys.stdin.buffer.read(5*1024*1024+1)
        if not raw.startswith(b'%PDF-') or len(raw)>5*1024*1024:raise ValueError('invalid')
        result=inspect(raw)
        print(json.dumps({'ok':True,**result}))
    except BaseException as error:
        kind=str(error) if isinstance(error,ValueError) and str(error) in {'encrypted','pages','complex','active'} else 'invalid'
        print(json.dumps({'ok':False,'kind':kind}))
        return 2
    return 0


if __name__=='__main__':raise SystemExit(main())
