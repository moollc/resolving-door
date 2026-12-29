#!/usr/bin/env python3
"""Build and check the portable script inventory. Use deps to inspect this interpreter and optional tools.
Run: python3 catalog.py build   (rewrites the generated half; the "I need to" table above the line is hand written and kept)
     python3 catalog.py check   (read only; exit 1 for stale catalog, missing links or invalid Python)"""
import ast,os,re,shutil,subprocess as sp,sys,sysconfig
from pathlib import Path
R=Path(__file__).resolve().parents[2]; C=R/'resolve-core/references/catalog.md'; MARK='<!-- GENERATED BELOW by catalog.py build. Do not edit by hand. -->'; H=Path.home()
ENVS={'current':Path(sys.executable)}
PK=['numpy','scipy','PIL','matplotlib','soundfile','librosa','pystoi','faster_whisper','parselmouth','yaml']
TOOLS={'ffmpeg':'audio and video reading','ffprobe':'file checks','uvx':'runs F5 and one-off Python tools','cliclick':'mouse steps, only with permission','zstd':'saved grade (DRX) editing','REDline':'RED metadata','osascript':'menus and keys, only with permission','resolve-tool':'dialogue search, selects, audit'}
MODELS={'F5 voice':'lucasnewman--f5-tts-mlx','F5 vocoder':'lucasnewman--vocos-mel-24khz','Whisper small.en':'Systran--faster-whisper-small.en','Whisper medium':'Systran--faster-whisper-medium','HTDemucs (stems)':'adefossez--HTDemucs'}
# Python 3.9 has no list of its own modules, so read the folders they live in.
LIB=Path(sysconfig.get_paths()['stdlib'])
std=set(getattr(sys,'stdlib_module_names',())) or {p.name.split('.')[0] for d in (LIB,LIB/'lib-dynload') if d.is_dir() for p in d.iterdir()}|set(sys.builtin_module_names)
files=sorted(p for p in R.glob('*/scripts/**/*') if p.suffix in('.py','.sh','.js') and '__pycache__' not in p.parts); local={p.stem for p in files}
def info(p):
    s=p.read_text(encoding='utf-8',errors='ignore'); doc=''; imp=set()
    if p.suffix=='.py':
        try:
            t=ast.parse(s); doc=(ast.get_docstring(t) or '').strip()
            for n in ast.walk(t):
                if isinstance(n,ast.Import): imp|={a.name.split('.')[0] for a in n.names}
                elif isinstance(n,ast.ImportFrom) and n.module and not n.level: imp.add(n.module.split('.')[0])
        except SyntaxError as e: doc=f'DOES NOT PARSE: {e}'
    else: doc=next((l.strip('#/* ').strip() for l in s.splitlines()[1:6] if l.strip('#/* ').strip()),'')
    line=re.split(r'(?<=[.!])\s',' '.join(doc.split('\n\n')[0].split()))[0][:170]
    return line or '(no description in the file)',sorted(imp-std-local),sorted(k for k in TOOLS if re.search(rf'\b{re.escape(k)}\b',s))
def have():
    e={}
    for k,v in ENVS.items():
        if v.exists(): e[k]=set(sp.run([str(v),'-c','import importlib.util as u;print(*[m for m in %r if u.find_spec(m)])'%PK],capture_output=True,text=True, encoding='utf-8').stdout.split())
        else: e[k]=None
    tl={k:shutil.which(k,path=os.pathsep.join([os.environ.get('PATH',''),'/opt/homebrew/bin','/usr/local/bin'])) for k in TOOLS}
    hub=H/'.cache/huggingface/hub'; return e,tl,{k:(hub/f'models--{v}').exists() for k,v in MODELS.items()}
def body():
    o=[MARK,'','## Scripts','']; bad=[]; sk=None
    for p in files:
        a=p.relative_to(R).parts
        if a[0]!=sk: sk=a[0]; o+=['',f'### {sk}','','| Script | Does | Python packages | Environment | Tools |','|---|---|---|---|---|']
        d,im,t=info(p); envs=['bundle Python'] if p.suffix=='.py' else ['macOS']
        if 'f5_tts_mlx' in im: envs=['uvx --from f5-tts-mlx']
        if d.startswith('DOES NOT'): bad.append(f'{p.name}: {d}')
        o.append(f"| `{'/'.join(a[2:])}` | {d.replace('|','/')} | {', '.join(im) or 'none'} | {', '.join(envs) or 'NONE'} | {', '.join(t) or 'none'} |")
    o+=['','## Dependencies','','Use the installed bundle Python. Run catalog.py deps to check local tools and optional models.','The waveform sheets need matplotlib. Local speech recognition needs faster-whisper and a cached model.','F5 needs its own MLX environment. Proxymity reels require that application and its Python environment.','GUI tools require permission and a calibrated layout. The Resolve SDK is required for project access.']
    return '\n'.join(o)+'\n',bad
if __name__=='__main__':
    if sys.argv[1:]==['deps']:
        env,tools,models=have()
        print('Interpreter:',sys.executable,'\nPackages:',', '.join(sorted(env['current'] or [])))
        for name,found in {**tools,**models}.items(): print(name, 'found' if found else 'missing')
        sys.exit(0)
    if len(sys.argv)!=2 or sys.argv[1] not in('build','check'): sys.exit(__doc__)
    s=C.read_text(encoding='utf-8') if C.exists() else MARK; top=s.split(MARK)[0]; b,bad=body()
    if sys.argv[1]=='build': C.write_text(top+b,encoding='utf-8')
    elif s!=top+b: bad.append('catalog is out of date: run catalog.py build')
    links=[x for x in re.findall(r'`(resolve-[a-z-]+/[A-Za-z0-9_./-]+)`',top) if not (R/x).exists()]; bad+=[f'link does not exist: {x}' for x in links]
    print(len(files),'scripts;', 'OK' if not bad else 'PROBLEMS:\n- '+'\n- '.join(bad)); sys.exit(bool(bad))
