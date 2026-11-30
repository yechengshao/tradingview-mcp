"""Lambda-only config/security wrapper contracts without shared MCP mutation."""
import json
import os
import subprocess
import sys
import pytest
from starlette.testclient import TestClient

PUBLIC = 'abc123.execute-api.ca-central-1.amazonaws.com'


def module():
    from tradingview_mcp import lambda_server
    return lambda_server


def test_import_does_not_import_server():
    result = subprocess.run([sys.executable,'-c',
        "import sys; import tradingview_mcp.lambda_server; assert 'tradingview_mcp.server' not in sys.modules"], capture_output=True)
    assert result.returncode == 0, result.stderr.decode()


def test_defaults_empty_optional_and_literal_credentials():
    m=module()
    env=m.validate_environment({})
    assert len(set(m.APPLICATION_DEFAULTS) & env.keys()) == 9
    assert env['MARKETAUX_API_TOKEN'] == env['PROXY_PASSWORD'] == ''
    assert env['PROXY_PORT']=='80' and env['PROXY_ENABLED']=='true'
    literal=' x"\\$`$(nope) '
    env=m.validate_environment({'PROXY_PASSWORD':literal})
    assert env['PROXY_PASSWORD']==literal


@pytest.mark.parametrize('key,value', [('PROXY_PORT','0'),('PROXY_PORT','65536'),
    ('PROXY_SESSION_MIN','251'),('PROXY_ENABLED','yes'),('MARKETAUX_DAILY_BUDGET','-1'),
    ('PROXY_HOST',''),('PROXY_HOST','https://invalid'),('PROXY_PASSWORD','a\x00b'),
    ('PROXY_PASSWORD','SENSITIVE'*600)])
def test_invalid_config_redacts_values(key,value):
    with pytest.raises(ValueError) as exc:
        module().validate_environment({key:value})
    assert 'SENSITIVE' not in str(exc.value)
    assert 'a\x00b' not in str(exc.value)


def test_environment_size_includes_extra_configured_keys():
    with pytest.raises(ValueError):
        module().validate_environment({'EXTRA':'x'*4096})


async def dummy(scope, receive, send):
    if scope['type']=='lifespan':
        while True:
            msg=await receive()
            await send({'type':msg['type']+'.complete'})
            if msg['type']=='lifespan.shutdown': return
    else:
        body=json.dumps({'path':scope['path']}).encode()
        await send({'type':'http.response.start','status':200,'headers':[(b'content-type',b'application/json')]})
        await send({'type':'http.response.body','body':body})


@pytest.mark.parametrize('host', ['127.0.0.1:8000','localhost:8000',PUBLIC,PUBLIC+':443'])
def test_any_host_is_accepted_and_slash_normalized_without_auth(host):
    # Host is not checked: API Gateway is the only route to the function.
    app=module().LambdaBoundary(dummy)
    with TestClient(app, base_url='http://'+host) as client:
        r=client.post('/mcp/',json={})
        assert r.status_code==200 and r.json()['path']=='/mcp'
        assert client.get('/health').status_code==200
        for method in ['GET','DELETE','OPTIONS','PUT','PATCH']:
            r=client.request(method,'/mcp')
            assert r.status_code==405 and r.headers['allow']=='POST'


@pytest.mark.parametrize('headers', [{'origin':'null'}, {'origin':'https://'+PUBLIC}, {'origin':''}])
def test_origin_header_is_still_rejected(headers):
    with TestClient(module().LambdaBoundary(dummy),base_url='http://localhost:8000') as client:
        assert client.get('/health',headers=headers).status_code==403


@pytest.mark.parametrize('headers', [{'host':'evil.example'}, {'host':PUBLIC+'.evil'}, {'x-forwarded-host':PUBLIC}])
def test_unexpected_host_is_not_a_rejection_reason(headers):
    with TestClient(module().LambdaBoundary(dummy),base_url='http://localhost:8000') as client:
        assert client.get('/health',headers=headers).status_code==200


@pytest.mark.parametrize('key,value', [('TRADINGVIEW_MCP_ENVIRONMENT','secret-value')])
def test_observability_configuration_is_validated_without_echo(key,value):
    with pytest.raises(ValueError) as caught:
        module().validate_environment({key:value})
    assert value not in str(caught.value)


def test_startup_emits_bounded_phase_timings_without_configuration_values():
    # Startup phases are timed so cold-start cost can be attributed on Lambda.
    import json as _json
    import subprocess as _sp
    env = dict(os.environ, PROXY_PASSWORD='sentinel-secret-value')
    result = _sp.run([sys.executable, '-c', 'from tradingview_mcp.lambda_server import create_app; create_app()'],
                     capture_output=True, env=env, timeout=120)
    assert result.returncode == 0, result.stderr.decode()[-2000:]
    records = [_json.loads(line) for line in result.stdout.decode().splitlines() if line.startswith('{')]
    phases = {r['outcome']: r['duration_ms'] for r in records if r.get('operation') == 'startup.phase'}
    assert {'validate_environment', 'import_server', 'configure_mcp', 'build_http_app'} <= phases.keys()
    assert all(isinstance(v, (int, float)) and v >= 0 for v in phases.values())
    assert 'sentinel-secret-value' not in result.stdout.decode() + result.stderr.decode()


def test_successful_and_failed_tool_calls_log_name_and_outcome_only(capsys):
    import asyncio
    from types import SimpleNamespace
    from tradingview_mcp.observability import Telemetry
    telemetry = Telemetry()
    class Manager:
        def __init__(self, fn):
            self.tool = SimpleNamespace(name='top_gainers', fn=fn)
        def list_tools(self):
            return [self.tool]
    async def ok(**kwargs):
        return {'rows': [{'symbol': 'SECRETSYMBOL'}]}
    async def failing(**kwargs):
        return {'error': 'bad input'}
    for fn in (ok, failing):
        manager = Manager(fn)
        telemetry.wrap_tools(manager)
        asyncio.run(manager.tool.fn(api_key='SECRETARG'))
    out = capsys.readouterr()
    text = out.out + out.err
    assert '"operation":"mcp.tool"' in text and '"outcome":"completed"' in text and '"outcome":"tool_error"' in text
    assert 'SECRETSYMBOL' not in text and 'SECRETARG' not in text
