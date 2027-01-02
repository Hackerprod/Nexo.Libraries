"""Worker para procesos medidos; consume una respuesta completa por petición."""
import base64, os, select, signal, subprocess, time

class Worker:
    def __init__(self, argv, cwd, timeout_s=90):
        self.argv=list(map(str,argv)); self.timeout_ns=timeout_s*1_000_000_000
        self.proc=subprocess.Popen(self.argv,cwd=cwd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE,start_new_session=True)
        os.set_blocking(self.proc.stdout.fileno(),False)
        os.set_blocking(self.proc.stderr.fileno(),False)
        self.partial=bytearray(); self.transcript=[]; self.stderr_data=bytearray(); self.trailing=bytearray()

    def drain_stderr(self):
        fd=self.proc.stderr.fileno()
        while True:
            try: chunk=os.read(fd,65536)
            except BlockingIOError: return
            if not chunk: return
            self.stderr_data.extend(chunk)

    def receive(self):
        fd=self.proc.stdout.fileno(); errfd=self.proc.stderr.fileno()
        deadline=time.monotonic_ns()+self.timeout_ns
        while True:
            left=deadline-time.monotonic_ns()
            if left<=0: raise TimeoutError("response deadline")
            ready,_,_=select.select([fd,errfd],[],[],left/1e9)
            if not ready: raise TimeoutError("response deadline")
            if errfd in ready: self.drain_stderr()
            if fd not in ready: continue
            chunk=os.read(fd,4096)
            if not chunk: raise EOFError(self.partial.decode(errors="replace"))
            self.partial.extend(chunk)
            if time.monotonic_ns()>deadline: raise TimeoutError("late response")
            if b"\n" in chunk:
                if self.partial.count(b"\n")!=1 or not self.partial.endswith(b"\n"):
                    raise ValueError("multiple/partial response")
                line=bytes(self.partial[:-1]); self.partial.clear(); self.transcript.append(line); return line

    def ready(self):
        line=self.receive()
        if line!=b"READY": raise ValueError("worker did not send READY")
        return line

    def request(self, count):
        self.proc.stdin.write(str(count).encode()+b"\n"); self.proc.stdin.flush()
        fields=self.receive().split()
        if len(fields)!=4: raise ValueError("invalid operation response")
        return tuple(map(int,fields))

    def close(self):
        self.proc.stdin.write(b"0\n"); self.proc.stdin.flush(); self.proc.stdin.close()
        self.proc.wait(timeout=5)
        deadline=time.monotonic()+1.0
        open_fds={self.proc.stdout.fileno(),self.proc.stderr.fileno()}
        while open_fds and time.monotonic()<deadline:
            ready,_,_=select.select(list(open_fds),[],[],max(0,deadline-time.monotonic()))
            if not ready: break
            for fd in ready:
                try: chunk=os.read(fd,65536)
                except BlockingIOError: continue
                if not chunk: open_fds.discard(fd); continue
                if fd==self.proc.stdout.fileno(): self.trailing.extend(chunk)
                else: self.stderr_data.extend(chunk)
        if open_fds: raise TimeoutError("pipes did not close")
        if self.proc.returncode: raise RuntimeError("worker failed")
        if self.trailing: raise ValueError("output after close")
        lines=bytes(self.stderr_data).splitlines()
        rss=[x for x in lines if x.startswith(b"RSS_KiB ")]
        if len(rss)!=1: raise ValueError("missing wait4 RSS record")
        value=rss[0].split()
        if len(value)!=2 or int(value[1])<=0: raise ValueError("invalid wait4 RSS record")
        return {"rss_kib":int(value[1]),"stdout_raw_b64":base64.b64encode(b"\n".join(self.transcript)+b"\n"+bytes(self.trailing)).decode(),"stderr_raw_b64":base64.b64encode(bytes(self.stderr_data)).decode(),"stderr":b"\n".join(x for x in lines if x!=rss[0])}

    def abort(self):
        try: os.killpg(self.proc.pid,signal.SIGKILL)
        except ProcessLookupError: pass
        self.proc.wait()
        self.drain_stderr()
        while True:
            try: chunk=os.read(self.proc.stdout.fileno(),65536)
            except BlockingIOError: break
            if not chunk: break
            self.trailing.extend(chunk)
        stdout= b"\n".join(self.transcript)+(b"\n" if self.transcript else b"")+bytes(self.partial)+bytes(self.trailing)
        return dict(exit=self.proc.returncode,stdout_raw_b64=base64.b64encode(stdout).decode(),stderr_raw_b64=base64.b64encode(bytes(self.stderr_data)).decode(),stderr=bytes(self.stderr_data).decode(errors="replace"),
                    partial=bytes(self.partial).decode(errors="replace"),trailing=bytes(self.trailing).decode(errors="replace"))
