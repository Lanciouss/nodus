"""Offline UI export/typecheck using already-installed read-only dependencies."""
import argparse
import os
from pathlib import Path
import subprocess
import tarfile
import shutil

p = argparse.ArgumentParser()
p.add_argument('output', type=Path)
p.add_argument('--hub', action='store_true')
p.add_argument('--node', type=Path)
p.add_argument('--dependencies', type=Path)
a = p.parse_args()
repo = Path(__file__).resolve().parents[1]
a.output.mkdir(parents=True, exist_ok=False)
node = (a.node or Path(shutil.which('node') or '/missing-node')).resolve()
deps = (a.dependencies or repo / 'node_modules').resolve()
if not node.is_file() or not (deps / 'expo').is_dir(): p.error('Provide an existing Node binary and installed dependencies; this tool never installs them.')
script = '''import os, pathlib, shutil, subprocess, sys, tarfile
project = pathlib.Path('/scratch/project')
shutil.copytree('/source', project, ignore=shutil.ignore_patterns('node_modules', '.git', '.expo'))
(project / 'node_modules').symlink_to('/dependencies/node_modules', target_is_directory=True)
(project / 'expo-env.d.ts').write_text('/// <reference types="expo/types" />\\n')
os.chdir(project)
env = {**os.environ, 'EXPO_OFFLINE':'1', 'EXPO_NO_TELEMETRY':'1', 'CI':'1', 'UV_THREADPOOL_SIZE':'2'}
subprocess.run(['/tools/node','--max-old-space-size=768','/dependencies/node_modules/expo/bin/cli','export','--platform','web','--output-dir','/scratch/export','--max-workers','1'], env=env, check=True, stdout=sys.stderr, stderr=sys.stderr)
subprocess.run(['/tools/node','/dependencies/node_modules/typescript/bin/tsc','--noEmit'],env=env,check=True,stdout=sys.stderr,stderr=sys.stderr)
with tarfile.open(fileobj=sys.stdout.buffer,mode='w|') as archive: archive.add('/scratch/export',arcname='export')
'''
cmd = ['bwrap', '--unshare-all', '--die-with-parent', '--new-session', '--clearenv',
       '--ro-bind', '/usr', '/usr', '--ro-bind', '/lib', '/lib', '--ro-bind', '/lib64', '/lib64',
       '--symlink', 'usr/bin', '/bin', '--proc', '/proc', '--dev', '/dev',
       '--ro-bind', str(repo), '/source', '--dir', '/dependencies', '--ro-bind', str(deps), '/dependencies/node_modules',
       '--dir', '/tools', '--ro-bind', str(node), '/tools/node',
       '--size', '402653184', '--tmpfs', '/scratch', '--dir', '/scratch/home', '--dir', '/scratch/tmp',
       '--setenv', 'HOME', '/scratch/home', '--setenv', 'TMPDIR', '/scratch/tmp',
       '--setenv', 'PATH', '/tools:/usr/bin:/bin', '--setenv', 'LANG', 'C.UTF-8',
       '--setenv', 'EXPO_PUBLIC_AGENT_HUB', '1' if a.hub else '0',
       '--chdir', '/scratch', '--remount-ro', '/', '/usr/bin/prlimit', '--nproc=64', '--cpu=120',
       '--as=4294967296', '--fsize=33554432', '--nofile=2048', '/usr/bin/python3', '-c', script]
with (a.output / 'export.tar').open('wb') as out, (a.output / 'build.log').open('wb') as log:
    result = subprocess.run(cmd, env={'PATH': '/usr/bin:/bin'}, stdout=out, stderr=log, timeout=180)
print((a.output / 'build.log').read_text()[-3500:])
if result.returncode == 0:
    with tarfile.open(a.output / 'export.tar') as archive: archive.extractall(a.output, filter='data')
raise SystemExit(result.returncode)
