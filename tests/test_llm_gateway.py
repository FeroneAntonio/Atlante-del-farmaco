"""Policy and actual Unix HTTP tests, without models or outbound network."""
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import threading
from unittest.mock import Mock

import pytest
from health import assistant
from health.unix_http import request, UnixHTTPStatus

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('health_llm_gateway_test',ROOT/'scripts/llm_gateway.py')
gateway=importlib.util.module_from_spec(spec);spec.loader.exec_module(gateway)


def payload():
    return {'model':'qwen3:4b','stream':False,'think':False,'messages':[{'role':'system','content':'Synthetic schema'},{'role':'user','content':'Spesa per area'}],
            'format':{'type':'object','properties':{'intent':{'type':'string'}}},
            'options':{'temperature':0,'num_predict':220,'num_ctx':4096,'num_thread':4}}


@pytest.mark.parametrize('mutation',[
    lambda p:p.update(model='another-model'),lambda p:p.update(stream=True),lambda p:p.update(think=True),
    lambda p:p.update(tools=[{'type':'function'}]),lambda p:p['messages'][0].update(images=['synthetic']),
    lambda p:p['messages'][0].update(role='tool'),lambda p:p['options'].update(num_predict=601),
    lambda p:p['options'].update(num_predict=True),lambda p:p['options'].update(num_ctx=65536),
    lambda p:p['options'].update(num_thread=32),lambda p:p['options'].update(temperature=True),
    lambda p:p.update(format={'$ref':'https://example.invalid/schema'}),lambda p:p.update(format='json'),
])
def test_gateway_rejects_management_tools_models_and_unbounded_options(mutation):
    value=payload();mutation(value)
    with pytest.raises(gateway.InvalidRequest):gateway.validate_chat(value)


def test_gateway_accepts_real_assistant_and_analyst_schemas():
    from health.analyst import GeneratedSQL
    for schema,tokens in [(assistant.Action.model_json_schema(),220),(GeneratedSQL.model_json_schema(),550)]:
        value=payload();value['format']=schema;value['options']['num_predict']=tokens
        assert gateway.validate_chat(value)==value


def test_gateway_bounds_schema_depth_and_message_size():
    value=payload();deep={};cursor=deep
    for _ in range(25):cursor['properties']={};cursor=cursor['properties']
    value['format']=deep
    with pytest.raises(gateway.InvalidRequest):gateway.validate_chat(value)
    value=payload();value['messages'][0]['content']='x'*16001
    with pytest.raises(gateway.InvalidRequest):gateway.validate_chat(value)


def test_real_unix_routes_pin_digest_lock_and_hide_extra_models(monkeypatch):
    monkeypatch.setattr(gateway,'DIGEST','a'*64)
    calls=[]
    def upstream(method,path,body=None,**kwargs):
        calls.append((method,path))
        if path=='/api/tags':return {'models':[{'name':'qwen3:4b','model':'qwen3:4b','digest':'a'*64,'size':100},{'name':'other','digest':'b'*64}]}
        return {'model':'qwen3:4b','done':True,'message':{'content':'{"intent":"overview"}','tool_calls':['not forwarded']}}
    monkeypatch.setattr(gateway,'upstream',upstream)
    with tempfile.TemporaryDirectory(prefix='hllm-',dir='/tmp') as directory:
        path=str(Path(directory)/'api.sock')
        with gateway.Server(path,gateway.Handler) as server:
            runner=threading.Thread(target=server.serve_forever,daemon=True);runner.start()
            try:
                tags=json.loads(request(path,'/api/tags'));assert len(tags['models'])==1
                result=json.loads(request(path,'/api/chat',method='POST',body=json.dumps(payload()).encode()))
                assert result['message']=={'role':'assistant','content':'{"intent":"overview"}'}
                before=len(calls)
                for route in ('/api/pull','/api/delete','/api/create','/api/chat?extra=1'):
                    with pytest.raises(UnixHTTPStatus) as error:request(path,route,method='POST',body=b'{}')
                    assert error.value.status==404
                assert len(calls)==before
                gateway.inference.acquire()
                try:
                    with pytest.raises(UnixHTTPStatus) as error:request(path,'/api/chat',method='POST',body=json.dumps(payload()).encode())
                    assert error.value.status==429
                finally:gateway.inference.release()
                monkeypatch.setattr(gateway,'DIGEST','c'*64)
                with pytest.raises(UnixHTTPStatus) as error:request(path,'/api/chat',method='POST',body=json.dumps(payload()).encode())
                assert error.value.status==503
            finally:server.shutdown();runner.join(timeout=2)


def test_production_local_request_requires_gateway_without_tcp(monkeypatch):
    monkeypatch.setenv('APP_ENV','production');monkeypatch.delenv('HEALTH_OLLAMA_SOCKET',raising=False)
    transport=Mock();monkeypatch.setattr(assistant.urllib.request,'urlopen',transport)
    with pytest.raises(assistant.urllib.error.URLError):assistant.http_json('http://127.0.0.1:11436/api/chat',payload())
    transport.assert_not_called()


def test_gateway_request_never_receives_provider_authorization(monkeypatch):
    monkeypatch.setenv('APP_ENV','production');monkeypatch.setenv('HEALTH_OLLAMA_SOCKET','/tmp/synthetic.sock')
    calls=[]
    def private(path,route,**kwargs):calls.append(kwargs);return b'{"message":{"content":"synthetic"}}'
    monkeypatch.setattr(assistant,'unix_request',private)
    result=assistant.http_json('http://127.0.0.1:11436/api/chat',payload(),headers={'Authorization':'Bearer provider-test-only'})
    assert result['message']['content']=='synthetic'
    assert calls[0]['headers']=={'Content-Type':'application/json'}
