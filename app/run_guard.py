"""One launch per Windows desktop, held by the runner even after the UI exits."""
import contextlib
import ctypes
from ctypes import wintypes
import os
import subprocess
from datetime import datetime

BUSY='已有对局正在运行或结算，请回到原窗口，待结束后再启动。'
NAME=r'Local\Apotheosis.SlayTheSpire.Run.v1'
kernel=ctypes.WinDLL('kernel32',use_last_error=True)
create=kernel.CreateEventW
create.argtypes=[ctypes.c_void_p,wintypes.BOOL,wintypes.BOOL,wintypes.LPCWSTR]
create.restype=wintypes.HANDLE
close=kernel.CloseHandle
close.argtypes=[wintypes.HANDLE]


@contextlib.contextmanager
def reserve(name=NAME):
    ctypes.set_last_error(0)
    h=create(None,True,False,name)
    if not h:
        raise ctypes.WinError(ctypes.get_last_error())
    if ctypes.get_last_error()==183:
        close(h)
        raise BlockingIOError(BUSY)
    try:
        yield h
    finally:
        close(h)


def spawn(args,base,path,wait):
    # Reserve before truncating the shared log. The child inherits a reference
    # to the event, so there is no time gap between checking and starting.
    with reserve() as h:
        os.set_handle_inheritable(h,True)
        info=subprocess.STARTUPINFO(lpAttributeList={'handle_list':[h]})
        env=dict(os.environ,APO_END_WAIT=wait,APO_RUN_HANDLE=str(h))
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('wb') as log:
            log.write(f'[launcher] {datetime.now().isoformat(timespec="seconds")}  环境检查中\n'.encode())
            log.flush()
            return subprocess.Popen(args,cwd=base,env=env,startupinfo=info,
                stdout=log,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW)


@contextlib.contextmanager
def runner_lock():
    raw=os.environ.pop('APO_RUN_HANDLE',None)
    if not raw:
        with reserve():
            yield
        return
    h=int(raw)
    os.set_handle_inheritable(h,False)
    try:
        yield
    finally:
        close(h)
