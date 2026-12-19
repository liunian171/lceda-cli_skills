import json, subprocess, sys, os
SID = "a8b87d72-60e9-4fb7-9476-c738e2a0cdbc"
def run(code_file, args=None, timeout=240000, sid=SID):
    cmd = ["lceda-pro", "invoke", "--session", sid, "--code-file", code_file, "--timeout", str(timeout)]
    if args is not None:
        cmd += ["--args", json.dumps(args, ensure_ascii=False)]
    p = subprocess.run(cmd, capture_output=True, timeout=timeout/1000+60)
    out = p.stdout.decode("utf-8", errors="replace").strip()
    err = p.stderr.decode("utf-8", errors="replace").strip()
    return out, err, p.returncode
if __name__ == "__main__":
    cf = sys.argv[1]
    args = json.loads(sys.argv[2]) if len(sys.argv) > 2 else None
    out, err, rc = run(cf, args)
    print(out)
    if err:
        sys.stderr.write(err[-2000:])
