"""Local-only image and application context. No continuous inference or disk cache."""
import base64
import ctypes
import io
import os
from pathlib import Path
import threading
import time


def _jpeg(image, limit, quality):
    import PIL.Image as Image
    im=image.copy()
    im.thumbnail(limit, getattr(Image,'Resampling',Image).LANCZOS)
    out=io.BytesIO()
    im.convert('RGB').save(out,'JPEG',quality=quality,subsampling=0)
    return base64.b64encode(out.getvalue()).decode('ascii')


def encode(im,kind='图片',detail=True):
    from PIL import ImageOps, Image
    if im.width*im.height>36000000:raise ValueError('图片像素过多，请选择小于 3600 万像素的图片')
    im=ImageOps.exif_transpose(im)
    if im.mode in ('RGBA','LA') or 'transparency' in im.info:
        layer=im.convert('RGBA')
        im=Image.new('RGB',layer.size,'white')
        im.paste(layer,mask=layer.getchannel('A'))
    data=dict(kind=kind, size='%d × %d'%im.size,jpeg=_jpeg(im,(1280,1100),90))
    if detail and (im.width>1280 or im.height>1100):
        data['preview']=_jpeg(im,(2880,2560),91)
    return data


def picture(path):
    from PIL import Image
    p=Path(path)
    if p.suffix.lower() not in ('.png','.jpg','.jpeg','.bmp','.webp','.gif','.jfif','.tif','.tiff'):
        raise ValueError('请选择 PNG、JPEG、WebP、BMP、GIF 或 TIFF 图片')
    if not p.is_file() or p.stat().st_size>48*1024*1024:
        raise ValueError('找不到图片，或文件大于 48 MB')
    with Image.open(p) as im:return encode(im)


def image_of(data,full=False):
    from PIL import Image
    raw=(data.get('preview') if full else None) or data['jpeg']
    with Image.open(io.BytesIO(base64.b64decode(raw))) as im:return im.convert('RGB')


def windows():
    import win32gui as g,win32process as p
    rows=[]
    def add(h,_):
        title=g.GetWindowText(h).strip()
        if title and g.IsWindowVisible(h) and not g.IsIconic(h):
            pid=p.GetWindowThreadProcessId(h)[1]
            if pid!=os.getpid() and title!='Program Manager':rows.append((h,pid,title))
        return True
    g.EnumWindows(add,None)
    return rows

def capture(row):
    import win32gui as g,win32ui as ui,win32process as p
    from PIL import Image
    h,pid,title=row
    if (not g.IsWindow(h) or g.IsIconic(h) or not g.IsWindowVisible(h) or
        p.GetWindowThreadProcessId(h)[1]!=pid or g.GetWindowText(h).strip()!=title):
        raise ValueError('窗口已变化或最小化，请重新选择')
    x,y,r,b=g.GetWindowRect(h)
    w,height=r-x,b-y
    if min(w,height)<8 or w*height>24000000:raise ValueError('窗口尺寸不合适，请调整后再试')
    if ctypes.windll.user32.IsHungAppWindow(ctypes.c_void_p(h)):raise ValueError('该窗口暂时没有响应')
    from contextlib import ExitStack
    with ExitStack() as resources:
        raw=g.GetWindowDC(h)
        if not raw:raise ValueError('窗口已关闭，无法读取')
        resources.callback(g.ReleaseDC,h,raw)
        dc=ui.CreateDCFromHandle(raw)
        dst=dc.CreateCompatibleDC()
        bitmap=ui.CreateBitmap()
        # Delete the memory DC first to release its selected bitmap. All
        # acquired resources must also be released on partial setup failures.
        resources.callback(lambda: bitmap.GetHandle() and g.DeleteObject(bitmap.GetHandle()))
        resources.callback(dst.DeleteDC)
        bitmap.CreateCompatibleBitmap(dc,w,height)
        dst.SelectObject(bitmap)
        ok=ctypes.windll.user32.PrintWindow(ctypes.c_void_p(h),ctypes.c_void_p(dst.GetSafeHdc()),2)
        if not ok:raise ValueError('该窗口不支持后台截图')
        if (not g.IsWindow(h) or g.IsIconic(h) or not g.IsWindowVisible(h) or
                p.GetWindowThreadProcessId(h)[1]!=pid or g.GetWindowText(h).strip()!=title):
            raise ValueError('读取时窗口已变化，请重新指定窗口')
        im=Image.frombytes('RGB',(w,height),bitmap.GetBitmapBits(True),'raw','BGRX',0,1)
        if im.convert('L').getextrema()[1]<5:raise ValueError('窗口返回黑屏，请切到前台后分享桌面')
        # GetWindowRect includes invisible resize borders on recent Windows.
        try:
            ext=(ctypes.c_long*4)()
            hr=ctypes.windll.dwmapi.DwmGetWindowAttribute(ctypes.c_void_p(h),9,ctypes.byref(ext),ctypes.sizeof(ext))
            if not hr:
                left,top,right,bottom=ext
                if x<=left<right<=r and y<=top<bottom<=b and max(left-x,top-y,r-right,b-bottom)<48:
                    im=im.crop((left-x,top-y,right-x,bottom-y))
        except (AttributeError,OSError):pass
        return im


def process_names():
    import psutil
    names={x.info['name'] for x in psutil.process_iter(['name']) if x.info['name']}
    return {n.replace('\n',' ').replace('\r',' ')[:120] for n in names}


def programs(names):
    priority=('chrome','msedge','firefox','notepad','calculator','wechat','weixin','qq','steam','unity','code','winword','powerpnt','excel')
    ordered=sorted(names,key=lambda n:(not n.lower().startswith(priority),n.lower()))
    joined='、'.join(ordered)
    return dict(names=joined[:1100].rsplit('、',1)[0] if len(joined)>1100 else joined,
                full_names=joined,apps_count=len(ordered),kind='运行程序')


def processes():
    return programs(process_names())


def dpi():
    try:ctypes.windll.user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
    except (OSError,AttributeError):pass


class Observer:
    """A replaceable one-frame buffer. Invalidate before changing or hiding a source."""
    def __init__(self):
        self.lock=threading.RLock()
        self.source=None
        self.apps=False
        self.token=None
        self.visual=self.running=None
        self.updated=self.app_time=0
        self.error=self.app_error=''

    def set(self,source=None,apps=False):
        with self.lock:
            if self.token:self.token.set()
            self.source,self.apps=source,apps
            self.visual=self.running=None
            self.updated=self.app_time=0
            self.error=self.app_error=''
            self.token=threading.Event() if source or apps else None
            if source:
                threading.Thread(target=self._images,args=(self.token,source),name='LocalPreview',daemon=True).start()
            if apps:
                threading.Thread(target=self._apps,args=(self.token,),name='LocalAppNames',daemon=True).start()

    def active(self):
        with self.lock:return self.token is not None

    def latest(self,manual=None,query=''):
        with self.lock:
            now=time.monotonic()
            if not manual and self.source and (not self.visual or now-self.updated>5):
                raise ValueError(self.error or '正在刷新画面，请稍候')
            if self.apps and (not self.running or now-self.app_time>7):
                raise ValueError(self.app_error or '正在刷新运行程序，请稍候')
            value=dict(manual or self.visual or {})
            if self.running:
                value.update({k:v for k,v in self.running.items() if k not in ('kind','full_names')})
                if query:
                    mentioned=[name for name in self.running['full_names'].split('、')
                               if len(name)>3 and name.lower().removesuffix('.exe') in query.lower()]
                    if mentioned:
                        value['names']='、'.join(dict.fromkeys(mentioned[:8]+value['names'].split('、')))
                value.setdefault('kind','运行程序')
            return value or None

    def _images(self,token,source):
        from PIL import ImageGrab
        dpi()
        while not token.is_set():
            item=None;error=''
            try:
                desktop=source=='screen'
                im=ImageGrab.grab() if desktop else capture(source)
                item=encode(im,'屏幕' if desktop else '窗口',False)
                del im
            except Exception as exc:
                error=str(exc) if isinstance(exc,ValueError) else '无法读取画面，请重新选择来源'
            with self.lock:
                if token is not self.token:return
                self.visual=item;self.error=error;self.updated=time.monotonic()
            del item
            if token.wait(1.45):break

    def _apps(self,token):
        prior=None;changes='';when=0
        while not token.is_set():
            item=None;error=''
            try:
                names=process_names()
                if prior is not None and names!=prior:
                    added=sorted(names-prior)[:6];gone=sorted(prior-names)[:6]
                    changes='。'.join(x for x in (('新增 '+ '、'.join(added)) if added else '',
                                              ('已退出 '+ '、'.join(gone)) if gone else '') if x)
                    when=time.monotonic()
                prior=names
                item=programs(names)
                if time.monotonic()-when<30:item['changes']=changes[:240]
            except Exception:error='无法刷新运行程序'
            with self.lock:
                if token is not self.token:return
                self.running=item;self.app_error=error;self.app_time=time.monotonic()
            if token.wait(2.2):break


class Line(str):
    def __new__(cls,text,share):
        obj=super().__new__(cls,text)
        obj.shared=share
        return obj


class Panel:
    def __init__(self,chat,status,submit,stop=None):
        self.chat=chat;self.status=status;self.submit=submit;self.stop=stop
        self.request=threading.Event()
        self.thread=None
        self.lock=threading.Lock()
        self.live=Observer()
        from look_request import LookRequests
        self.look=LookRequests()
        self.looking=threading.Event()
        self.mask_request=threading.Event()
        self.mask_ready=threading.Event()
        self.look.before_desktop=self._hide_for_capture
        self.look.after_desktop=self.mask_request.clear

    def _hide_for_capture(self):
        if not self.thread or not self.thread.is_alive():return
        self.mask_ready.clear()
        self.mask_request.set()
        if not self.mask_ready.wait(1.5):
            self.mask_request.clear()
            raise ValueError("聊天框尚未收起，请稍后再试。")

    def once(self,text,attached=None):
        # Only direct user turns reach this method. Never evaluate OCR, replies or history.
        if attached:
            self.look.clear()
            return attached
        self.looking.set()
        try:
            result=self.look.resolve(text)
            if not result:return None
            if result.get('error'):
                return dict(on_request=True,scope_error=result['error'])
            data=result.get('share')
            if not data:return dict(on_request=True,scope_error='没有读到指定的内容，请再说一下范围。')
            return dict(data,on_request=True,scope=result.get('label') or data.get('scope',''))
        except Exception:
            return dict(on_request=True,scope_error='这次没有读到指定范围，请确认窗口可见后再试。')
        finally:
            self.mask_request.clear()
            self.looking.clear()

    def observing(self):
        return self.looking.is_set() or self.live.active()

    def with_live(self,text):
        try:
            data=self.live.latest(query=text)
            return Line(text,data) if data else text
        except ValueError as exc:
            return Line(text,{'unavailable':True})

    def open(self):
        with self.lock:
            self.request.set()
            if not self.thread or not self.thread.is_alive():
                self.thread=threading.Thread(target=self.run,name='LocalChatWindow',daemon=True)
                self.thread.start()

    def run(self):
        try:
            dpi()
            from chat_view import ChatWindow
            window=ChatWindow(self)
            window.root.mainloop()
        except Exception as e:
            self.status['error']='聊天窗口打开失败 '+type(e).__name__
            import traceback
            traceback.print_exc()
        finally:
            self.look.clear()
            self.live.set()
