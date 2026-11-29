"""One bounded background request worker; Windows DPAPI protects local keys."""
import base64
import ctypes
from ctypes import wintypes
import json
import ssl
import http.client
import urllib.parse
from pathlib import Path

from PySide6.QtCore import QObject, Signal, Slot

ORIGIN=''  # Configured by the operator; no deployment address is bundled.


class Blob(ctypes.Structure):
    _fields_=[('size',wintypes.DWORD),('data',ctypes.POINTER(ctypes.c_ubyte))]


def protect(data, decrypt=False):
    buffer=ctypes.create_string_buffer(data)
    source=Blob(len(data),ctypes.cast(buffer,ctypes.POINTER(ctypes.c_ubyte)));target=Blob()
    fn=ctypes.windll.crypt32.CryptUnprotectData if decrypt else ctypes.windll.crypt32.CryptProtectData
    if not fn(ctypes.byref(source),None,None,None,None,1,ctypes.byref(target)):
        raise ctypes.WinError()
    try:return ctypes.string_at(target.data,target.size)
    finally:ctypes.windll.kernel32.LocalFree(target.data)


def save_key(path,key):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(base64.b64encode(protect(key.encode())))


def load_key(path):
    try:return protect(base64.b64decode(Path(path).read_bytes()),True).decode()
    except (OSError,ValueError):return ''


class Worker(QObject):
    completed=Signal(str,int,object,str)

    def __init__(self):
        super().__init__();self.connection=None;self.context=None;self.origin=None

    @Slot(str,int,str,str,object)
    def fetch(self,kind,generation,origin,key,params):
        try:
            parsed=urllib.parse.urlsplit(origin)
            if parsed.scheme!='https' or not parsed.hostname or parsed.username or parsed.password or parsed.path not in ('','/') or parsed.query or parsed.fragment:
                raise ValueError('请输入不含路径和登录信息的 HTTPS 服务器地址')
            if self.origin!=origin and self.connection is not None:
                self.connection.close();self.connection=None
            self.origin=origin
            path='/api/desktop/'+kind+'?'+urllib.parse.urlencode(params)
            # HTTPSConnection has no system/PAC/environment proxy handling.
            # Keep the single TLS connection alive between foreground requests.
            if self.connection is None:
                if self.context is None:self.context=ssl.create_default_context()
                self.connection=http.client.HTTPSConnection(parsed.hostname,port=parsed.port or 443,timeout=8,context=self.context)
            self.connection.request('GET',path,headers={'Authorization':'Bearer '+key,'User-Agent':'AUREL-Desktop/0.1'})
            response=self.connection.getresponse();raw=response.read(8*1024*1024+1)
            if len(raw)>8*1024*1024:raise ValueError('服务器响应超过大小限制')
            if response.status>=400:raise ValueError(f'HTTP {response.status} · 服务器拒绝或暂时无法提供数据')
            data=json.loads(raw)
            self.completed.emit(kind,generation,data,'')
        except Exception as exc:
            if self.connection is not None:self.connection.close();self.connection=None
            # Never include request headers or credentials in errors.
            self.completed.emit(kind,generation,None,str(exc)[:180])
