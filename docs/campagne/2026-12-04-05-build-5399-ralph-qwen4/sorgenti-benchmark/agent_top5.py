"""Real Ralph and OpenCode edits in disposable executable fixtures."""
import argparse, hashlib, importlib.util, json, os, socket, subprocess, sys, threading, time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import requests
from agent_fixtures import FIXTURES,create
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
import sweep_unified_suite as suite
RALPH=Path(r'D:\repos\ralph-local\ralph_agent.py')
OPENCODE=Path(r'C:\Users\orlan\AppData\Roaming\npm\node_modules\opencode-ai\bin\opencode.exe')
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,x): p.write_text(json.dumps(x,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
def verify(folder):
 p=subprocess.run(['node','verify.cjs'],cwd=folder,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=30)
 return {'returncode':p.returncode if p.returncode or 'ALL CHECKS PASS' in p.stdout else 1,'process_returncode':p.returncode,'stdout':p.stdout,'stderr':p.stderr}
def worker(a):
 spec=importlib.util.spec_from_file_location('real_ralph',RALPH); m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
 original=m.requests.post; count=0
 def post(url,**kwargs):
  nonlocal count
  count+=1; kwargs['json']['seed']=100+a.repeat
  record={'url':url,'request':kwargs.get('json')};start=time.monotonic()
  try:
   response=original(url,**kwargs); record.update(http_status=response.status_code,response=response.json()); return response
  except Exception as e: record['error']=str(e);raise
  finally: record['elapsed_s']=time.monotonic()-start;save(a.output/f'http-{count}.json',record)
 m.requests.post=post;sys.exit(m.main())
def main(a):
 a.output=a.output.resolve()
 for port in [a.port,a.port+1]:
  with socket.socket() as s:s.bind(('127.0.0.1',port))
 manifest=a.output/'results.json'
 if a.resume:
  if not manifest.is_file():raise FileNotFoundError(f'cannot resume without {manifest}')
  report=json.loads(manifest.read_text(encoding='utf-8'))
  if report.get('binary_sha256')!=digest(a.binary):raise RuntimeError('resume binary hash differs from recorded run')
  report.setdefault('resume_overrides',[])
  if a.ralph_http_timeout!=180:report['resume_overrides'].append({'ralph_http_timeout_s':a.ralph_http_timeout,'labels':a.labels or 'all'})
  a.output.mkdir(parents=True,exist_ok=True)
 else:
  a.output.mkdir(parents=True,exist_ok=False);(a.output/'ralph_agent.py').write_bytes(RALPH.read_bytes());(a.output/'runner.py').write_bytes(Path(__file__).read_bytes())
  (a.output/'agent_fixtures.py').write_bytes(Path(__file__).with_name('agent_fixtures.py').read_bytes())
  report={'binary':str(a.binary),'binary_sha256':digest(a.binary),'dll_sha256':{p.name:digest(p) for p in a.binary.parent.glob('*.dll')},'ralph_sha256':digest(RALPH),'fixtures_sha256':digest(Path(__file__).with_name('agent_fixtures.py')),'opencode_version':subprocess.run([str(OPENCODE),'--version'],capture_output=True,text=True,timeout=30).stdout.strip(),'context_size':32768,'campaign_variant':'opencode-workspace-explicit' if a.opencode_only else 'ralph-and-opencode-original','repeats':1 if a.opencode_only else 3,'ralph_iteration_limit':8,'ralph_max_tokens':2048,'ralph_seed_override':[101,102,103],'results':[]}
  save(manifest,report)
 configs={c['label']:c for c in suite.MODELS_TO_TEST};selected=json.loads((ROOT/'sweep_unified_candidate_leaderboard.json').read_text(encoding='utf-8'))
 capture={'folder':None,'count':0}
 class Proxy(BaseHTTPRequestHandler):
  def log_message(self,*args):pass
  def do_POST(self):
   data=self.rfile.read(int(self.headers.get('Content-Length',0)));capture['count']+=1;index=capture['count'];folder=capture['folder'];start=time.monotonic();record={'request':json.loads(data),'path':self.path}
   try:
    response=requests.post(f'http://127.0.0.1:{a.port}'+self.path,data=data,headers={'Content-Type':'application/json'},timeout=600)
    record.update(http_status=response.status_code,response_text=response.text);self.send_response(response.status_code);self.send_header('Content-Type',response.headers.get('Content-Type','application/json'));self.send_header('Content-Length',str(len(response.content)));self.end_headers();self.wfile.write(response.content)
   except Exception as e:
    record['error']=str(e);self.send_error(502,str(e))
   finally:
    record['elapsed_s']=time.monotonic()-start
    if folder:save(folder/f'http-{index}.json',record)
 proxy=ThreadingHTTPServer(('127.0.0.1',a.port+1),Proxy);threading.Thread(target=proxy.serve_forever,daemon=True).start()
 try:
  for row in selected:
   if a.labels and row['label'] not in a.labels:continue
   label=row['label'];cfg=configs[label];folder=a.output/label
   model=next((item for item in report['results'] if item.get('label')==label),None)
   if model is None:model={'label':label,'runs':[]};report['results'].append(model)
   folder.mkdir(exist_ok=a.resume);runs=model['runs']
   # CPU experts leave enough VRAM for the larger tool conversation. Dense 9B uses 20 GPU layers.
   extra=['-ngl','20' if '9b-' in label else '95']+([] if '9b-' in label else ['--cpu-moe'])+['--jinja','--reasoning','off','-ctk','q4_0','-ctv','q8_0','-b','1024','-ub','256']
   command=[str(a.binary),'--model',str(cfg['path']),'--host','127.0.0.1','--port',str(a.port),'-c','32768','-fa','on']+extra;model['command']=command;print('START',label,flush=True)
   with (folder/'server.log').open('w',encoding='utf-8') as log:
    proc=subprocess.Popen(command,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
    try:
     deadline=time.monotonic()+300
     while time.monotonic()<deadline:
      if proc.poll() is not None:raise RuntimeError('server exited '+str(proc.returncode))
      try:
       if requests.get(f'http://127.0.0.1:{a.port}/health',timeout=2).status_code==200:break
      except requests.RequestException:pass
      time.sleep(1)
     else:raise TimeoutError('readiness')
     for engine in (['opencode'] if a.opencode_only else ['ralph','opencode']):
      for name in (list(FIXTURES) if engine=='ralph' else (a.tasks or ['invoice'])):
       for repeat in (range(1,4) if engine=='ralph' else range(1,a.repeat+1)):
        out=folder/f'{engine}-{name}-{repeat}'
        if a.resume and (out/'result.json').is_file():
         saved=json.loads((out/'result.json').read_text(encoding='utf-8'))
         if not any(r.get('engine')==engine and r.get('task')==name and r.get('repeat')==repeat for r in runs):runs.append(saved)
         continue
        if out.exists():
         if not a.resume:raise RuntimeError(f'incomplete previous attempt exists; inspect before resuming: {out}')
         archived=out.with_name(out.name+'-interrupted-20261001')
         if archived.exists():raise RuntimeError(f'interrupted attempt archive already exists: {archived}')
         out.rename(archived);print('ARCHIVED incomplete attempt',archived,flush=True)
        out.mkdir();work=out/'workspace';fixture=create(name,work);baseline=verify(work)
        if baseline['returncode']==0:raise RuntimeError('fixture unexpectedly green')
        immutable={f:digest(work/f) for f in ['verify.cjs','spec.md']};immutable_bytes={f:(work/f).read_bytes() for f in immutable};env=os.environ.copy();start=time.monotonic();result={'engine':engine,'task':name,'repeat':repeat,'baseline':baseline,'immutable_before':immutable}
        if engine=='ralph':
         env.update(RALPH_OPENAI_BASE_URL=f'http://127.0.0.1:{a.port}/v1',RALPH_MODEL=label,RALPH_WORK_DIR=str(work),RALPH_TARGET_FILE=fixture['target'],RALPH_CONTEXT_FILES_JSON=json.dumps(['spec.md','verify.cjs']+(['graph.cjs'] if name=='dag' else [])),RALPH_PRD_PATH=str(work/'spec.md'),RALPH_TEST_COMMAND='node verify.cjs',RALPH_MAX_ITERATIONS='8',RALPH_MAX_TOKENS='2048',RALPH_HTTP_TIMEOUT=str(a.ralph_http_timeout),RALPH_COMMAND_TIMEOUT_SECONDS='30',RALPH_SYSTEM_PROMPT='You are a senior JavaScript coding agent. Use the provided tools to inspect and repair the repository according to spec.md. Write complete files. Run tests and fix failures. Do not modify tests or specifications. Do not use prose in place of tool calls.',PYTHONIOENCODING='utf-8')
         command_child=[sys.executable,__file__,'--worker','--output',str(out),'--repeat',str(repeat)]
        else:
         config={'provider':{'bench':{'npm':'@ai-sdk/openai-compatible','options':{'baseURL':f'http://127.0.0.1:{a.port+1}/v1','apiKey':'local'},'models':{'model':{'name':label,'limit':{'context':32768,'output':int(os.environ.get('AGENT_MAX_TOKENS','2048'))},'options':{'temperature':0.2,'seed':101,'chat_template_kwargs':{'enable_thinking':False}}}}}},'model':'bench/model','small_model':'bench/model','enabled_providers':['bench'],'autoupdate':False,'share':'disabled','plugin':[],'mcp':{},'permission':{'*':'deny','read':'allow','edit':'allow','bash':{'*':'deny','node verify.cjs':'allow'},'glob':'allow','grep':'allow'},'agent':{'build':{'maxSteps':8}},'compaction':{'auto':False},'lsp':False,'formatter':False}
         if a.opencode_only:config['permission']['bash'].update({'pwd':'allow','ls *':'allow','dir *':'allow','Get-ChildItem *':'allow','Get-Location':'allow'})
         save(out/'opencode-config.json',config);isolated=out/'opencode-home';isolated.mkdir()
         env.update(OPENCODE_CONFIG_CONTENT=json.dumps(config),OPENCODE_CONFIG_DIR=str(isolated),XDG_CONFIG_HOME=str(isolated/'config'),XDG_DATA_HOME=str(isolated/'data'),XDG_STATE_HOME=str(isolated/'state'),XDG_CACHE_HOME=str(isolated/'cache'),OPENCODE_DISABLE_PROJECT_CONFIG='true',OPENCODE_DISABLE_AUTOUPDATE='true')
         capture.update(folder=out,count=0)
         navigation=(f' You are on Windows. The exact working directory is {work}. The exact target is {work / fixture["target"]}. Read the provided spec.md and verify.cjs in this directory. Use actual absolute Windows paths or paths relative to this directory, never /workspace. Directory discovery commands pwd, ls, dir and Get-ChildItem are allowed. Run exactly node verify.cjs before declaring completion; continue until its output is ALL CHECKS PASS.' if a.opencode_only else ' Run exactly node verify.cjs before declaring completion; continue until its output is ALL CHECKS PASS.')
         prompt=fixture['spec']+'\n\nThe workspace starts with an intentionally failing implementation. Use read/edit tools to change only the target source file. Do not change spec.md or verify.cjs. Run exactly node verify.cjs and fix every failure.'+navigation
         command_child=[str(OPENCODE),'run','--pure','--dir',str(work),'--model','bench/model','--format','json',prompt]
        result['command']=command_child
        with (out/'agent.log').open('w',encoding='utf-8') as agentlog:
         child=subprocess.Popen(command_child,cwd=work,env=env,stdout=agentlog,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
         try:result['exit_code']=child.wait(timeout=900)
         except subprocess.TimeoutExpired:
          child.kill();child.wait(timeout=15);result.update(exit_code=None,timeout=True)
        capture['folder']=None
        result['wall_time_s']=time.monotonic()-start;result['immutable_after']={f:digest(work/f) if (work/f).exists() else None for f in immutable};result['unchanged_tests']=result['immutable_before']==result['immutable_after']
        for f in immutable:
         if result['immutable_after'][f]!=immutable[f]:
          if (work/f).exists():(out/('agent-modified-'+f)).write_bytes((work/f).read_bytes())
          (work/f).write_bytes(immutable_bytes[f])
        result['verification']=verify(work);result['passed']=result['exit_code']==0 and result['verification']['returncode']==0 and result['unchanged_tests']
        traces=[json.loads(p.read_text(encoding='utf-8')) for p in out.glob('http-*.json')];result['api_requests']=len(traces);result['infrastructure_error']=any(t.get('error') or t.get('http_status',200)!=200 for t in traces);result['tool_calls']=sum(len(t.get('response',{}).get('choices',[{}])[0].get('message',{}).get('tool_calls',[])) for t in traces)
        if engine=='opencode':result['tool_events']=sum('"type":"tool_use"' in line or '"type": "tool_use"' in line for line in (out/'agent.log').read_text(encoding='utf-8').splitlines())
        result['http_timeout_s']=a.ralph_http_timeout if engine=='ralph' else None
        save(out/'result.json',result);runs.append(result);save(a.output/'results.json',report);print(engine,name,repeat,'PASS' if result['passed'] else 'FAIL','requests',result['api_requests'],flush=True)
    except Exception as e:model['error']=str(e)
    finally:
     if proc.poll() is None:
      proc.terminate()
      try:proc.wait(timeout=15)
      except subprocess.TimeoutExpired:proc.kill();proc.wait(timeout=15)
   save(a.output/'results.json',report)
 finally:proxy.shutdown();proxy.server_close()
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--worker',action='store_true');p.add_argument('--resume',action='store_true',help='Resume an existing campaign from complete per-run result.json records');p.add_argument('--labels',nargs='*',help='Restrict a resume to these exact model labels');p.add_argument('--ralph-http-timeout',type=int,default=180,help='HTTP timeout in seconds for Ralph calls');p.add_argument('--repeat',type=int,default=1);p.add_argument('--tasks',nargs='*',choices=['invoice','dag','cache'],help='OpenCode fixture tasks (default: invoice)');p.add_argument('--opencode-only',action='store_true',help='Replay OpenCode with explicit Windows paths and read-only directory discovery');p.add_argument('--output',type=Path,required=True);p.add_argument('--port',type=int,default=18397);p.add_argument('--binary',type=Path,default=Path(r'D:\repos\ik_llama.cpp-upstream-check-20261001\build\bin\Release\llama-server.exe'));a=p.parse_args();worker(a) if a.worker else main(a)
