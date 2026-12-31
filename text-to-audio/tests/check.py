"""Usage: python3 tests/check.py <script.py>  (needs ffmpeg and ffprobe)."""
import os, shutil, signal, subprocess, sys, tempfile, time, glob
script = os.path.abspath(sys.argv[1]); stub = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'stub')
SHORT = ['A' * 10, 'B' * 10, 'C' * 10]; LONG = ['D' * 50, 'E' * 50, 'F' * 50]
def dur(p): return float(subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',p],capture_output=True,text=True).stdout or 0)
def work(lines):
    d = tempfile.mkdtemp(); open(f'{d}/data1.txt','w').write('\n'.join(lines) + '\n'); return d
def run(d, **env):
    return subprocess.run([sys.executable, script], cwd=d, capture_output=True, text=True, env={**os.environ, 'PYTHONPATH': stub, **env})
def outputs(d): return sorted(glob.glob(f'{d}/output_audio/b*.mp3'))
# 1 same folder, new text
d = work(SHORT); run(d); open(f'{d}/data1.txt','w').write('\n'.join(LONG) + '\n'); run(d)
print('new text in same folder:', [f'{os.path.basename(p)}={dur(p):.1f}s' for p in outputs(d)], '(expected about 3 s, then 15 s)')
# 2 Ctrl+C while line 2 is being written, then run again
d = work(LONG)
p = subprocess.Popen([sys.executable, script], cwd=d, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env={**os.environ,'PYTHONPATH':stub,'HANG_ON':'EEE'})
time.sleep(4); p.send_signal(signal.SIGINT); p.wait(30)
print('after Ctrl+C: output files', len(outputs(d)))
r = run(d); print('rerun after Ctrl+C:', [f'{dur(p):.1f}s' for p in outputs(d)], '(expected about 15 s)')
# 3 one line fails
d = work(LONG); r = run(d, FAIL_ON='EEE')
print('one failing line: exit', r.returncode, '| outputs', [f'{dur(p):.1f}s' for p in outputs(d)], '(all lines would be about 15 s)')
