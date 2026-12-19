#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Launch a candidate by the SAME user-facing command as README/launcher, probe URL(s) in the
default environment (no UTF-8 rescue for the candidate), capture its console, then kill its tree.
This catches failures that unit tests in an already-prepared shell miss: .bat LF/BOM parsing,
cp936 console Unicode errors, server unable to start, wrong port or open-before-ready.
Python 3.7+, stdlib only. Use exit code 0 only if every --url answered HTTP 200.
Example:
  python launch_smoke.py --root . --cmd "start.bat" --url http://127.0.0.1:8765/api/health --url http://127.0.0.1:8765/ --wait 20
"""
from __future__ import print_function
import argparse, os, subprocess, sys, time, urllib.request, urllib.error
from pathlib import Path


def kill_tree(proc):
    try:
        if os.name == 'nt':
            # The launcher was started in its own process group. CTRL_BREAK_EVENT reaches
            # cmd.exe and its console children (python/node) without relying on taskkill ACLs.
            import signal
            try:
                proc.send_signal(signal.CTRL_BREAK_EVENT)
            except Exception:
                pass
            try:
                proc.wait(timeout=4)
            except Exception:
                pass
            if proc.poll() is None:
                subprocess.run(['taskkill', '/PID', str(proc.pid), '/T', '/F'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=12)
        else:
            import signal
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
    except Exception:
        try: proc.kill()
        except Exception: pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default='.')
    ap.add_argument('--cmd', required=True, help='按README/用户实际启动方式（如 "start.bat" 或 "python app.py --port 8123 --data-dir ./data"）')
    ap.add_argument('--url', action='append', required=True, help='要验证的页面/健康URL；给多次；每次HTTP 200才算过')
    ap.add_argument('--wait', type=float, default=20.0)
    ap.add_argument('--log', default='.spiral/user_path_launch.log')
    args = ap.parse_args()
    root = Path(args.root).resolve(); logp = root / args.log; logp.parent.mkdir(parents=True, exist_ok=True)
    # Deliberately inherit environment unchanged. Do NOT add PYTHONUTF8 here:
    # the user's actual launcher/README must be robust in a default Chinese Windows console.
    env = os.environ.copy(); env.pop('PYTHONUTF8', None)
    f = logp.open('wb')
    started = time.time()
    creation = 0
    if os.name == 'nt': creation = subprocess.CREATE_NEW_PROCESS_GROUP  # type: ignore[attr-defined]
    proc = subprocess.Popen(args.cmd, cwd=str(root), shell=True, stdout=f, stderr=subprocess.STDOUT, env=env, creationflags=creation)
    ok = False; failures = []
    try:
        deadline = time.time() + args.wait
        pending = list(dict.fromkeys(args.url))
        while time.time() < deadline:
            if proc.poll() is not None:
                failures.append('launcher exited early with code %s before probes' % proc.returncode); break
            for u in list(pending):
                try:
                    req = urllib.request.Request(u, headers={'User-Agent': 'spiral-launch-smoke'})
                    with urllib.request.urlopen(req, timeout=2) as r:
                        status = r.getcode(); body = r.read(240)
                        if status != 200: failures.append('%s -> HTTP %s %r' % (u, status, body[:100]))
                        else: pending.remove(u)
                except Exception as e:
                    failures.append('%s -> %s' % (u, type(e).__name__))
            if not pending: ok = True; break
            # retry all probes together until deadline; clear transient failures from previous attempts
            failures = []; time.sleep(0.4)
        if not ok: failures.append('timed out after %.1fs; all URLs must HTTP 200' % args.wait)
        f.flush()
        log = logp.read_text(encoding='utf-8', errors='replace')
        tail = log[-2500:]
        print('COMMAND: %s\nURLS: %s\nEXIT=%s ELAPSED=%.2fs LOG=%s' % (args.cmd, args.url, proc.poll(), time.time()-started, logp))
        if tail.strip(): print('--- launch log tail ---\n'+tail)
        if ok:
            print('PASS: clean user-facing launcher started and all URLs returned HTTP 200')
        else:
            print('FAIL: '+'; '.join(sorted(set(failures))))
        return 0 if ok else 1
    finally:
        try:
            if proc.poll() is None:
                kill_tree(proc)
                try: proc.wait(timeout=5)
                except Exception: pass
        finally:
            f.close()


if __name__ == '__main__':
    sys.exit(main())
