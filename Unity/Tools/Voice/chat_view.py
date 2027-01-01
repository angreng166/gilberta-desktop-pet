"""Desktop chat window. Widgets and PhotoImages belong to this one Tk thread."""
import ctypes
import os
import queue
import re
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path
from PIL import Image, ImageGrab, ImageTk
from chat_panel import Line, image_of, encode, picture, windows, capture, processes

PAPER='#f7f4f1'; WHITE='#ffffff'; ROSE='#874b41'; WINE='#dfbbab'; PINK='#f4e5de'
INK='#403736'; SUB='#71635e'; BORDER='#e4dbd4'; GREY='#ede7e2'; TEAL='#52796f'; MINT='#e2ece7'
NIGHT='#f1e2d9'; METAL='#ead0c4'; PALE='#fcfaf8'; DEEP='#e9d6ca'
ART=Path(__file__).resolve().parents[3]/'pet-demo'
FONT='Microsoft YaHei UI'
RESAMPLE=getattr(Image,'Resampling',Image).LANCZOS


def shape(c,x,y,x2,y2,r,color,edge=''):
    r=min(r,(x2-x)/2,(y2-y)/2)
    c.create_polygon(x+r,y,x2-r,y,x2,y,x2,y+r,x2,y2-r,x2,y2,x2-r,y2,
                     x+r,y2,x,y2,x,y2-r,x,y+r,x,y,smooth=True,splinesteps=24,
                     fill=color,outline=edge or color,width=1)


def portrait(app,filename,edge):
    try:
        with Image.open(ART/filename) as raw:
            return ImageTk.PhotoImage(raw.convert('RGBA').resize((edge,edge),RESAMPLE),master=app.root)
    except OSError:return None

def face_mark(c,pix,x,y,d):
    c.create_oval(x-d/2,y-d/2,x+d/2,y+d/2,fill='#f2e3da',outline='')
    if pix:
        c.create_image(x,y,image=pix)
        # Clip the four corners of the avatar to its circular frame.
        import math
        radius=d/2
        for a in (-1,1):
            for b in (-1,1):
                arc=[x+a*(radius+1),y+b*(radius+1)]
                for i in range(21):
                    angle=i*math.pi/40
                    arc.extend((x+a*radius*math.cos(angle),y+b*radius*math.sin(angle)))
                c.create_polygon(*arc,fill=c['bg'],outline='')
        c.create_oval(x-radius,y-radius,x+radius,y+radius,outline='#e2d3c9',width=1)
    else:c.create_text(x,y,text='洁',fill=ROSE,font=(FONT,12,'bold'))

def glyph(c,name,x,y,s,col):
    def line(*pts):
        c.create_line(*[n for a,b in pts for n in (x+s*a,y+s*b)],width=max(1.4,s*.18),fill=col,capstyle='round',joinstyle='round')
    def circle(a,b,size):
        c.create_oval(x+(a-size)*s,y+(b-size)*s,x+(a+size)*s,y+(b+size)*s,outline=col,width=max(1.4,s*.18))
    if name=='搜索':
        circle(-.2,-.2,.63);line((.27,.27),(.9,.9))
    elif name in ('置顶','已置顶'):
        line((-.1,-.94),(.94,.1));line((.04,-.74),(-.47,-.06),(-.95,.03),(-.03,.95),(.06,.47),(.74,-.04));line((-.49,.49),(-.95,.95))
    elif name=='更多':
        for i in (-.73,0,.73):circle(i,0,.08)
    elif name=='图片':
        line((-.92,-.76),(.92,-.76),(.92,.76),(-.92,.76),(-.92,-.76));circle(-.36,-.22,.14);line((-.83,.61),(.18,-.22),(.92,.39))
    elif name=='截屏':
        for a in [-1,1]:
            for b in [-1,1]:line((a*.36,b*.83),(a*.91,b*.83),(a*.91,b*.3))
        line((-.43,0),(.43,0));line((0,-.4),(0,.4))
    elif name=='相册':
        line((-.66,-.86),(.96,-.86),(.96,.49),(-.66,.49),(-.66,-.86));line((-1,-.44),(-1,.88),(.5,.88));line((-.48,.28),(.15,-.26),(.78,.28))
    elif name=='发送':
        line((-.94,-.08),(.93,-.86),(.33,.93),(-.04,.27),(-.94,-.08));line((-.04,.27),(.87,-.8))

class Pill(tk.Canvas):
    def __init__(self,app,parent,text,fn,width,style='soft',h=32):
        self.app=app;self.fn=fn;self.caption=text;self.style=style
        self.hover=False;self.down=False;self.on=False;self.enabled=True
        super().__init__(parent,bg=parent['bg'],width=app.p(width),height=app.p(h),bd=0,
                         highlightthickness=0,takefocus=True,cursor='hand2')
        for event,callback in [('<Configure>',self.paint),('<Enter>',self.enter),('<Leave>',self.leave),
                ('<ButtonPress-1>',self.press),('<ButtonRelease-1>',self.release),
                ('<FocusIn>',self.paint),('<FocusOut>',self.paint),('<Return>',self.invoke),('<space>',self.invoke)]:
            self.bind(event,callback)

    def change(self,text=None,on=None,enabled=None):
        state=self.caption,self.on,self.enabled
        if text is not None:self.caption=text
        if on is not None:self.on=on
        if enabled is not None:self.enabled=enabled
        if state!=(self.caption,self.on,self.enabled):
            self.configure(cursor='hand2' if self.enabled else 'arrow',takefocus=self.enabled)
            self.paint()

    def enter(self,e):
        self.hover=True;self.paint()

    def leave(self,e):
        self.hover=self.down=False;self.paint()

    def press(self,e):
        if self.enabled:self.down=True;self.paint()

    def release(self,e):
        invoke=self.down and 0<=e.x<self.winfo_width() and 0<=e.y<self.winfo_height()
        self.down=False;self.paint()
        if invoke:self.invoke()

    def invoke(self,e=None):
        if self.enabled:self.fn()
        return 'break'

    def paint(self,e=None):
        self.delete('all')
        w,h=self.winfo_width(),self.winfo_height()
        if min(w,h)<5:return
        p=self.app.p
        active=self.style=='main'
        fg=INK;bg=self['bg'] if self.style in ('quiet','night') else WHITE
        if active:bg=WINE if self.hover else METAL
        elif self.on:bg=PINK;fg=ROSE
        elif self.hover:bg=PINK;fg=ROSE
        if self.down:bg='#864d42' if active else ROSE;fg=WHITE
        if not self.enabled:bg=GREY;fg=SUB
        dy=p(1) if self.down else 0
        outline=ROSE if self.tk.call("focus")==str(self) else BORDER if self.style=='soft' else ''
        shape(self,1,1+dy,w-2,h-2,p(9),bg,outline)
        icon=self.caption in ('图片','相册','截屏','发送','搜索','置顶','已置顶','更多')
        if icon:
            x=w/2 if self.caption=='更多' else w/2-p(23 if self.caption=='已置顶' else 17)
            glyph(self,self.caption,x,h/2+dy,p(8),fg)
            if self.caption=='更多':return
        self.create_text(w/2+(p(11) if icon else 0),h/2+dy,text=self.caption,fill=fg,font=(FONT,10,'bold' if active else 'normal'))


class Viewer:
    def __init__(self,app,items,index):
        self.app=app;self.items=items;self.i=index
        self.win=w=tk.Toplevel(app.root);w.withdraw()
        w.title('查看图片  ·  洁尔佩塔');w.configure(bg='#1d2028')
        w.geometry('%dx%d'%(min(app.p(990),int(w.winfo_screenwidth()*.85)),min(app.p(740),int(w.winfo_screenheight()*.82))))
        w.minsize(app.p(398),app.p(260))
        self.board=c=tk.Canvas(w,bg='#1d2028',highlightthickness=0,cursor='fleur')
        c.pack(fill='both',expand=True)
        bar=tk.Frame(w,bg=WHITE);bar.pack(fill='x')
        self.info=tk.Label(bar,bg=WHITE,fg=INK,font=(FONT,10));self.info.pack(side='left',padx=app.p(10))
        for t,fn,sz in [('关闭',self.close,58),('＋',lambda:self.zoom(1.25),35),('适应',self.fit,52),
                        ('－',lambda:self.zoom(.8),35),('›',lambda:self.step(1),36),('‹',lambda:self.step(-1),36)]:
            if t in ('‹','›') and len(items)<2:continue
            Pill(app,bar,t,fn,sz,'quiet').pack(side='right',padx=1,pady=6)
        self.base=None;self.scale=1.;self.pan=(0,0)
        c.bind('<Configure>',lambda e:self.fit())
        c.bind('<Double-Button-1>',lambda e:self.fit() if self.scale>=1 else self.zoom(1/self.scale))
        c.bind('<ButtonPress-1>',self.grab);c.bind('<B1-Motion>',self.drag)
        w.bind('<MouseWheel>',lambda e:self.zoom(1.20 if e.delta>0 else 1/1.20,e))
        w.bind('<Escape>',self.close);w.bind('<Left>',lambda e:self.step(-1));w.bind('<Right>',lambda e:self.step(1))
        w.protocol('WM_DELETE_WINDOW',self.close)
        self.step(0);w.deiconify();w.focus_set()

    def close(self,e=None):
        self.win.destroy();self.app.viewer=None

    def step(self,n):
        self.i=(self.i+n)%len(self.items);self.base=image_of(self.items[self.i],True);self.fit()

    def fit(self):
        if self.base is None:return
        self.pan=(0,0)
        self.scale=max(.01,min(1,(self.board.winfo_width()-32)/self.base.width,(self.board.winfo_height()-32)/self.base.height))
        self.draw()

    def zoom(self,factor,e=None):
        c=self.board
        scale=max(.03,min(6,self.scale*factor))
        dx=(e.x_root-c.winfo_rootx()-c.winfo_width()/2 if e else 0)
        dy=(e.y_root-c.winfo_rooty()-c.winfo_height()/2 if e else 0)
        self.pan=dx+(self.pan[0]-dx)*scale/self.scale,dy+(self.pan[1]-dy)*scale/self.scale
        self.scale=scale;self.draw()

    def grab(self,e):self.start=e.x-self.pan[0],e.y-self.pan[1]
    def drag(self,e):
        self.pan=e.x-self.start[0],e.y-self.start[1];self.draw()

    def draw(self):
        # Crop first. At high zoom only the visible area is resampled.
        c=self.board;w,h=c.winfo_width(),c.winfo_height()
        if min(w,h)<6:return
        s=self.scale;im=self.base
        mx,my=max(0,(im.width*s-w)/2),max(0,(im.height*s-h)/2)
        dx,dy=self.pan=max(-mx,min(mx,self.pan[0])),max(-my,min(my,self.pan[1]))
        x,y=(w-im.width*s)/2+dx,(h-im.height*s)/2+dy
        b=(max(0,int(-x/s)),max(0,int(-y/s)),min(im.width,int((w-x)/s)+1),min(im.height,int((h-y)/s)+1))
        tile=im.crop(b);tile=tile.resize((max(1,round(tile.width*s)),max(1,round(tile.height*s))),RESAMPLE)
        self.photo=ImageTk.PhotoImage(tile,master=c)
        c.delete('all');c.create_image(x+b[0]*s,y+b[1]*s,image=self.photo,anchor='nw')
        self.info.configure(text=f'{self.i+1} / {len(self.items)}    {round(s*100)}%')


class ChatWindow:
    def __init__(self,panel):
        self.panel=panel;self.live=panel.live;self.chat=panel.chat;self.log=panel.chat.journal
        self.root=r=tk.Tk();r.withdraw()
        self.factor=max(.95,min(2.5,r.winfo_fpixels('1i')/96.))
        p=self.p
        r.title('洁尔佩塔   ·   对话');r.configure(bg=PAPER)
        w=min(p(604),r.winfo_screenwidth()-45);h=min(p(790),r.winfo_screenheight()-88)
        r.geometry('%dx%d'%(w,h));r.minsize(min(w,p(464)),min(h,p(520)))
        self.rev=-1;self.limit=28;self.images=[];self.viewer=None;self.draft=None
        self.pinned=False;self.dragging=False;self.toast_until=0;self.queued=0
        self.timer=None;self.width=0;self.jobs=queue.SimpleQueue();self.ticket=0
        self.last_preview=None;self.capture_mask=False;self.last_busy=False
        self.status=panel.status
        self.search_origin=None;self.seek_row=None;self.row_offsets={}
        self.grow_job=None;self.at_latest=True;self.history_end=None
        self.findjob=None;self.finding=False;self.query='';self.find_index=0
        self.masked=False;self.restore_state=None;self.gallery=[]
        self.text_size=11;self.msg_icon=portrait(self,'chat_avatar43.png',p(34))
        self.hero=None;self.hero_size=0;self.typing_quote=''
        self.header()
        self.badge=portrait(self,'chat_avatar43.png',48)
        if self.badge:r.iconphoto(True,self.badge)
        self.composer()
        self.timeline()
        self.register_drop()
        r.protocol('WM_DELETE_WINDOW',self.hide)
        r.bind('<Unmap>',self.unmapped);r.bind('<Escape>',self.escape)
        r.bind('<Control-o>',lambda e:self.pick())
        r.bind('<Control-v>',self.paste);self.field.bind('<Control-v>',self.paste)
        r.bind('<MouseWheel>',self.wheel)
        r.bind('<Control-End>',lambda e:self.latest())
        r.bind('<Control-f>',self.find)
        r.bind('<Control-l>',lambda e:self.field.focus_set())
        r.bind('<Control-g>',lambda e:self.open_album())
        self.poll()

    def p(self,x):return round(x*self.factor)
    def text(self,parent,t='',fg=INK,size=10,bold=False):
        return tk.Label(parent,text=t,bg=parent['bg'],fg=fg,anchor='w',bd=0,padx=0,pady=0,
                        font=(FONT,size,'bold' if bold else 'normal'))
    def row(self,parent,side='top',pad=0,y=0,color=None):
        f=tk.Frame(parent,bg=color or parent['bg']);f.pack(side=side,fill='x',padx=self.p(pad),pady=self.p(y))
        return f
    def header(self):
        p=self.p
        top=self.row(self.root,color=WHITE)
        bar=self.row(top,pad=16,y=9)
        icon=tk.Canvas(bar,bg=WHITE,width=p(54),height=p(50),bd=0,highlightthickness=0)
        icon.pack(side='left',padx=(0,p(10)))
        self.profile_pic=portrait(self,'chat_avatar43.png',p(47))
        face_mark(icon,self.profile_pic,p(25),p(25),p(48))
        self.status_icon=icon
        self.dot=icon.create_oval(p(39),p(37),p(51),p(49),fill=SUB,width=p(2),outline=WHITE)
        name=tk.Frame(bar,bg=WHITE);name.pack(side='left')
        title=self.row(name)
        self.text(title,'洁尔佩塔',INK,14,True).pack(side='left')
        self.identity=self.text(name,fg=SUB,size=9);self.identity.pack(anchor='w',pady=(p(2),0))
        Pill(self,bar,'更多',self.options,36,'quiet').pack(side='right')
        self.pin=Pill(self,bar,'置顶',self.pin_top,78,'quiet');self.pin.pack(side='right',padx=p(1))
        self.findbtn=Pill(self,bar,'搜索',self.find,70,'quiet');self.findbtn.pack(side='right')
        tk.Frame(top,height=1,bg=BORDER).pack(fill='x')
        self.searchbar=b=tk.Frame(self.root,bg=WHITE)
        Pill(self,b,'关闭',self.end_find,55,'quiet').pack(side='right',padx=p(6))
        for label,d in (('↓',1),('↑',-1)):
            Pill(self,b,label,lambda step=d:self.jump(step),31,'quiet').pack(side='right')
        self.counter=self.text(b,'',SUB,9);self.counter.pack(side='right',padx=p(5))
        self.search=tk.Entry(b,width=6,font=(FONT,11),fg=INK,bg=WHITE,bd=0,insertbackground=ROSE)
        self.search.pack(side='left',fill='x',expand=True,padx=p(16),pady=p(10))
        self.search.bind('<KeyRelease>',self.search_change)
        self.search.bind('<Return>',lambda e:self.jump(1))
        self.search.bind('<Shift-Return>',lambda e:self.jump(-1))
        self.search.bind('<Escape>',self.end_find)
    def open_album(self):
        if self.gallery:self.view(self.gallery[-1])
        else:self.info('本次会话还没有图片')
    def options(self):
        menu=self.menu_style()
        for label,size in [('小号文字',10),('标准文字',11),('大号文字',13)]:
            menu.add_command(label=('✓  ' if self.text_size==size else '    ')+label,command=lambda n=size:self.resize_text(n))
        menu.add_separator()
        for t,fn in [('粘贴图片',self.from_clipboard),('截取指定窗口',self.window_pick),('清空对话…',self.clear)]:
            menu.add_command(label=t,command=fn)
        menu.tk_popup(self.root.winfo_rootx()+self.root.winfo_width()-self.p(174),self.root.winfo_rooty()+self.p(60))
    def resize_text(self,size):
        self.text_size=max(10,min(size,14))
        if hasattr(self,'font'):self.font.configure(size=self.text_size)
        self.render()

    def menu_style(self):
        return tk.Menu(self.root,tearoff=0,bg=WHITE,fg=INK,font=(FONT,10),bd=1,activebackground=PINK,activeforeground=ROSE)
    def context(self,e,t,box):
        menu=self.menu_style()
        selected=box.get('sel.first','sel.last') if box.tag_ranges('sel') else t
        menu.add_command(label='复制选中内容' if selected!=t else '复制整条',command=lambda:self.copy(selected))
        menu.add_command(label='引用回复',command=lambda:self.reply_to(selected))
        menu.add_command(label='放入输入框',command=lambda:self.insert_text(t))
        menu.tk_popup(e.x_root,e.y_root)
        return 'break'
    def reply_to(self,text):
        self.typing_quote=' '.join(text.split())[:128]
        if self.typing_quote:
            self.ref_label.configure(text='引用    '+(self.typing_quote if len(self.typing_quote)<=23 else self.typing_quote[:22]+'…'))
            self.reference.pack(side='top',fill='x',before=self.field,padx=self.p(8),pady=(self.p(6),0))
            self.field.focus_set()
        else:self.reference.pack_forget()
        self.count_input()
    def insert_text(self,t):
        self.field.insert('insert',t);self.field.see('insert');self.field.focus_set()
    def find(self,event=None):
        if self.finding and event is None:return self.end_find()
        if not self.finding:
            self.search_origin=(self.limit,self.feed.canvasy(0),self.at_latest,self.history_end)
        self.searchbar.pack(before=self.wrap,fill='x')
        self.finding=True;self.findbtn.change(on=True)
        self.search.focus_set();self.search.selection_range(0,'end')
        self.counter.configure(text='搜索聊天记录')
        return 'break'
    def show_context(self,key):
        # Rows are immutable tuples. Use identity so identical exchanges stay distinct.
        with self.log.lock:
            index=next((i for i,row in enumerate(self.log.rows) if row is key),None)
            total=len(self.log.rows)
        if index is None:
            self.info('记录已更新，请重新搜索');self.render();return
        self.seek_row=index
        # Bound the amount of UI created when jumping far back in the journal.
        boundary=index+15 if total-index>28 else None
        self.search_origin=(28,0,False,boundary)
        self.end_find()

    def end_find(self,e=None):
        if self.findjob:self.root.after_cancel(self.findjob);self.findjob=None
        self.finding=False;self.findbtn.change(on=False);self.searchbar.pack_forget()
        self.search.delete(0,'end');self.query=''
        self.limit,offset,self.follow,self.history_end=self.search_origin or (28,0,True,None)
        self.search_origin=None
        stay=not self.follow
        self.render()
        if stay:
            offset=self.row_offsets.get(self.seek_row,offset)
            self.feed.yview_moveto(max(0,offset-self.p(12) if self.seek_row is not None else offset)/max(1,self.height))
            self.check_bottom()
        self.seek_row=None
        self.field.focus_set()
        return 'break'
    def search_change(self,e):
        if e.keysym in ('Return','Escape','Shift_L','Shift_R'):return
        if self.findjob:self.root.after_cancel(self.findjob)
        self.findjob=self.root.after(170,self.filter_log)
    def filter_log(self):
        self.findjob=None
        self.query=self.search.get().strip()
        self.limit=28;self.history_end=None;self.follow=True;self.render()
    def jump(self,d):
        if not self.search.get().strip():return 'break'
        if self.query!=self.search.get().strip():
            if self.findjob:self.root.after_cancel(self.findjob)
            self.filter_log()
        if self.matches:
            self.find_index=(self.find_index+d)%len(self.matches)
            self.feed.yview_moveto(max(0,self.matches[self.find_index]-self.p(54))/max(1,self.height))
            self.check_bottom()
            self.counter.configure(text='%s / %s'%(self.find_index+1,len(self.matches)))
        return 'break'
    def timeline(self):
        self.wrap=tk.Frame(self.root,bg=PAPER);self.wrap.pack(expand=True,fill='both')
        sty=ttk.Style(self.root);sty.theme_use('clam')
        sty.configure('Chat.Vertical.TScrollbar',gripcount=0,background='#cfc1b8',troughcolor=PAPER,
                      bordercolor=PAPER,arrowcolor=SUB,lightcolor=PAPER,darkcolor=PAPER,arrowsize=self.p(7))
        scroll=ttk.Scrollbar(self.wrap,orient='vertical',style='Chat.Vertical.TScrollbar')
        sty.layout('Chat.Vertical.TScrollbar',[('Vertical.Scrollbar.trough',{'sticky':'ns','children':[('Vertical.Scrollbar.thumb',{'expand':1,'sticky':'nswe'})]})])
        scroll.pack(side='right',fill='y')
        self.feed=c=tk.Canvas(self.wrap,bg=PAPER,bd=0,highlightthickness=0,yscrollcommand=scroll.set)
        c.pack(side='left',expand=True,fill='both');scroll.configure(command=self.drag_scroll)
        c.bind('<Configure>',self.resize)
        self.new=Pill(self,self.wrap,'回到最新 ↓',self.latest,108,'main')
        self.drop_note=tk.Label(self.wrap,text='松开预览图片    ·    拖到「发送」直接发出',fg=WHITE,bg=ROSE,pady=self.p(14),font=(FONT,11,'bold'))

    def composer(self):
        p=self.p
        base=self.row(self.root,'bottom',color=PAPER)
        self.edge=tk.Frame(base,bg=PAPER,height=p(3));self.edge.pack(fill='x')
        self.input_border=tk.Frame(base,bg=BORDER)
        self.input_border.pack(side='bottom',fill='x',padx=p(15),pady=(0,p(14)))
        deck=tk.Frame(self.input_border,bg=WHITE)
        deck.pack(fill='x',padx=1,pady=1)
        self.reference=tk.Frame(deck,bg=PINK)
        Pill(self,self.reference,'×',lambda:self.reply_to(''),32,'quiet',28).pack(side='right')
        self.ref_label=self.text(self.reference,'',ROSE,9)
        self.ref_label.pack(side='left',padx=p(10),fill='x',expand=True)
        self.field=f=tk.Text(deck,wrap='char',font=(FONT,11),borderwidth=0,
                  bg=WHITE,height=1,width=1,fg=INK,highlightthickness=0,selectbackground='#ead0c4',selectforeground=INK,
                  padx=p(5),pady=p(3),insertbackground=ROSE,spacing2=p(2),undo=True,maxundo=40)
        f.pack(fill='x',padx=p(10),pady=(p(10),p(2)))
        f.bind('<Return>',self.enter);f.bind('<KP_Enter>',self.enter)
        f.bind('<FocusIn>',lambda e:self.input_border.configure(bg='#cca897'))
        f.bind('<FocusOut>',lambda e:self.input_border.configure(bg=BORDER))
        f.bind('<<Modified>>',self.changed)
        f.bind('<Configure>',self.queue_fit)
        self.placeholder=self.text(f,'写消息…','#83746e',11)
        self.placeholder.configure(cursor='xterm');self.placeholder.bind('<Button-1>',lambda e:f.focus_set())
        self.placeholder.place(x=p(3),y=0)
        self.footer=bar=self.row(deck,pad=8,y=6)
        self.sendbtn=Pill(self,bar,'发送',self.send,88,'main',36);self.sendbtn.pack(side='right')
        for title,fn in [('图片',self.pick),('截屏',self.snap),('相册',self.open_album)]:
            Pill(self,bar,title,fn,65,'quiet').pack(side='left')
        self.length=self.text(bar,'',SUB,8);self.length.pack(side='right',padx=p(1))
        self.notice=self.text(base,'',SUB,9)
        self.preview=tk.Frame(base,bg=WHITE)
        self.thumb=tk.Label(self.preview,bg=self.preview['bg'],bd=0)
        self.thumb.pack(side='left',padx=p(7),pady=p(5))
        self.remove=Pill(self,self.preview,'移除',self.dismiss,68,'quiet')
        self.remove.pack(side='right',padx=p(6))
        self.details=Pill(self,self.preview,'列表',self.list_apps,55,'quiet')
        self.preview_words=tk.Frame(self.preview,bg=self.preview['bg'])
        self.preview_words.pack(side='left',expand=True,fill='x',padx=p(2))
        self.source=self.text(self.preview_words,'',INK,10,True);self.source.pack(anchor='w',fill='x')
        self.sub=self.text(self.preview_words,'',SUB,9);self.sub.pack(anchor='w',fill='x')
        for item in (self.thumb,self.source,self.sub):item.bind('<Button-1>',lambda e:self.inspect())

    def update_send(self,busy):
        state=self.status
        working=state.get('busy') and self.panel.stop
        self.sendbtn.fn=self.cancel_reply if working else self.send
        ready=bool(self.draft or getattr(self,'typed',False) or self.live.active())
        self.sendbtn.change('停止回复' if working else '请稍候' if busy else '发送',
                            enabled=bool(working) or (ready and not busy and getattr(self,'input_length',0)<=480))

    def count_input(self):
        text=self.field.get('1.0','end-1c').strip()
        length=len(text)+(len(self.typing_quote)+3 if self.typing_quote else 0)
        self.input_length=length;self.typed=bool(text)
        self.update_send(self.busy())
        hint='Shift + Enter 换行' if self.root.winfo_width()>=self.p(550) and not text else ''
        self.length.configure(text=f'{length}/480' if length>200 else hint,
                              fg='#a14943' if length>480 else SUB)

    def queue_fit(self,event=None):
        if self.grow_job:self.root.after_cancel(self.grow_job)
        self.grow_job=self.root.after_idle(self.fit_input)

    def fit_input(self):
        self.grow_job=None
        f=self.field
        if f.winfo_width()<20:return
        # Measure wrapped lines using Tk's current font, DPI and actual editor width.
        n=int(f.tk.call(f._w,'count','-update','-displaylines','1.0','end'))
        cap=3 if self.root.winfo_height()<self.p(620) else 5
        h=min(cap,max(1,n))
        if int(f['height'])!=h:
            f.configure(height=h)
            f.after_idle(lambda:f.see('insert'))
        self.count_input()

    def changed(self,e=None):
        if not self.field.edit_modified():return
        content=self.field.get('1.0','end-1c')
        self.queue_fit()
        if content:self.placeholder.place_forget()
        else:self.placeholder.place(x=self.p(3),y=0)
        self.field.edit_modified(False)

    def enter(self,e):
        if e.state & 1:return None
        # Let Windows finish composition instead of submitting unfinished pinyin.
        try:
            h=ctypes.c_void_p(self.field.winfo_id())
            ime=ctypes.windll.imm32;ime.ImmGetContext.restype=ctypes.c_void_p
            ctx=ctypes.c_void_p(ime.ImmGetContext(h))
            if ctx.value:
                try:
                    if ime.ImmGetCompositionStringW(ctx,8,None,0)>0:return 'break'
                finally:ime.ImmReleaseContext(h,ctx)
        except (AttributeError,OSError):pass
        return self.send()

    def wheel(self,e):
        if e.widget==self.field or e.widget.winfo_toplevel()!=self.root:return
        if e.state & 4:
            self.resize_text(self.text_size+(1 if e.delta>0 else -1))
            return 'break'
        self.feed.yview_scroll(-int(e.delta/120)*3,'units')
        self.check_bottom();return 'break'
    def drag_scroll(self,*args):
        self.feed.yview(*args);self.check_bottom()

    def latest(self):
        if self.history_end is not None:
            self.history_end=None;self.limit=28;self.follow=True;self.render()
        else:self.bottom()

    def newer(self):
        with self.log.lock:total=len(self.log.rows)
        if self.history_end is None:return
        step=min(28,total-self.history_end)
        self.history_end+=step;self.limit+=step
        if self.history_end>=total:self.history_end=None
        self.at_latest=False;self.render()

    def bottom(self):
        self.feed.yview_moveto(1);self.at_latest=True;self.new.place_forget()
    def check_bottom(self):
        self.at_latest=self.history_end is None and (1-self.feed.yview()[1])*getattr(self,'height',0)<=self.p(22)
        if self.at_latest:self.new.place_forget()
        else:self.new.place(relx=.5,rely=1,y=-self.p(10),anchor='s')
    def resize(self,event):
        old_h=getattr(self,'last_feed_h',0)
        self.last_feed_h=event.height
        if old_h!=event.height:
            self.queue_fit()
            if self.at_latest and not self.finding:self.feed.yview_moveto(1)
        if abs(event.width-self.width)>1 or (abs(event.height-old_h)>1 and not self.log.rows and not self.log.pending):
            self.width=event.width
            if self.timer:self.root.after_cancel(self.timer)
            self.timer=self.root.after(65,self.render)
        else:self.check_bottom()

    def render(self,older=False):
        import tkinter.font as tf
        self.timer=None
        self.matches=[];self.find_index=-1
        c=self.feed;p=self.p
        if c.winfo_width()<90:return
        with self.log.lock:
            all_rows=list(self.log.rows)
            # A follow-up reuses pixels internally, it is not a second upload.
            media=[None if im and im.get('kind')=='追问图片' else im for im in self.log.media]
            rows=list(zip(all_rows,media))[-self.limit:]
            pending=self.log.pending;pending_image=self.log.pending_media
            self.rev=self.log.revision
        if self.history_end is not None and not self.query:
            if self.history_end<len(all_rows):
                all_rows=all_rows[:self.history_end]
                rows=list(zip(all_rows,media))[-self.limit:]
                pending=None
            else:self.history_end=None
        if self.query:
            needle=self.query.casefold()
            pairs=[(row,im) for row,im in zip(all_rows,media) if any(needle in item.casefold() for item in row)]
            all_rows=pairs;rows=pairs[-self.limit:];pending=None
            self.counter.configure(text=str(len(pairs))+' 条对话')
        elif self.finding:self.counter.configure(text='搜索聊天记录')
        self.gallery=[x for x in media+[pending_image] if x and x.get('jpeg')]
        y0=c.canvasy(0);prev=getattr(self,'height',0)
        follow=self.at_latest or getattr(self,'follow',False)
        self.follow=False
        for obj in c.winfo_children():obj.destroy()
        c.delete('all');self.images=[]
        width=c.winfo_width();y=p(13);left=p(21);right=width-p(16)
        if not hasattr(self,'font'):self.font=tf.Font(root=self.root,family=FONT,size=self.text_size)
        if len(all_rows)>len(rows):
            more=Pill(self,c,'加载更早的消息',self.older,148,'quiet')
            c.create_window(width/2,y,window=more,anchor='n');y+=p(44)
        if not rows and not pending:
            height=c.winfo_height()
            mid=width/2
            if self.query:
                y=max(p(36),height*.38)
                glyph(c,'搜索',mid,y,p(19),SUB)
                c.create_text(mid,y+p(45),text='没有找到这段对话',fill=SUB,font=(FONT,11))
                y+=p(74)
            else:
                d=int(min(p(142),width*.32,max(p(70),height-p(130))))
                y=int(max(p(14),(height-d-p(92))*.45))
                if self.hero_size!=d:
                    self.hero=portrait(self,'chat_avatar43.png',d)
                    self.hero_size=d
                cy=y+d*.5
                face_mark(c,self.hero,mid,cy,d)
                rr=d*.5+p(5)
                c.create_oval(mid-rr,cy-rr,mid+rr,cy+rr,outline=BORDER,width=p(1))
                y+=d+p(36)
                c.create_text(mid,y,text='今天想和我聊些什么？',fill=INK,font=(FONT,15,'bold'))
                y+=p(32)
                c.create_text(mid,y,text='写句话，或把图片拖到这里',fill=SUB,font=(FONT,10))
                y+=p(26)

        def bubble(raw,me,photo):
            nonlocal y
            txt=re.sub('^【(?:图片|主屏幕截图|窗口截图|剪贴板图片|运行程序列表|屏幕|窗口|运行程序)】','',raw) if photo else raw
            if self.query and self.query.casefold() in txt.casefold():self.matches.append(y)
            size=right-left-p(48)
            x=right if me else left+p(46)
            if not me:
                face_mark(c,self.msg_icon,left+p(17),y+p(19),p(35))

            elif photo and photo.get('scope'):
                c.create_text(x,y,text=photo['scope'][:24],anchor='ne',fill=ROSE,font=(FONT,9,'bold'))
                y+=p(24)
            if photo and photo.get('jpeg'):
                im=image_of(photo);im.thumbnail((p(260),p(174)),RESAMPLE)
                pix=ImageTk.PhotoImage(im,master=c);self.images.append(pix)
                shape(c,x-pix.width()-p(8),y,x,y+pix.height()+p(8),p(8),WHITE,BORDER)
                obj=c.create_image(x-p(4),y+p(4),anchor='ne',image=pix)
                c.tag_bind(obj,'<Enter>',lambda e:c.configure(cursor='hand2'))
                c.tag_bind(obj,'<Leave>',lambda e:c.configure(cursor=''))
                c.tag_bind(obj,'<Button-1>',lambda e,item=photo:self.view(item))
                y+=pix.height()+p(14)
            if photo and photo.get('apps_count'):
                c.create_text(x,y,text='运行程序   '+str(photo['apps_count'])+' 项',anchor='ne',fill=TEAL,font=(FONT,9));y+=p(23)
            if txt:
                bg=NIGHT if me else WHITE
                cap=min(p(432),round(size*.81))-p(26)
                textw=min(cap,max(p(24),max(self.font.measure(s) for s in txt.split('\n'))+p(4)))
                w=textw+p(26);start=right-w if me else x
                box=tk.Text(c,bg=bg,fg=INK,font=self.font,relief='flat',cursor='xterm',bd=0,padx=0,pady=0,
                            highlightthickness=0,selectbackground='#e9c0af',selectforeground=INK,height=1,width=1,wrap='char',
                            spacing2=p(3),takefocus=False)
                box.insert('1.0',txt)
                if self.query:
                    box.tag_configure('hit',background='#f6d5b9',foreground=INK)
                    for hit in re.finditer(re.escape(self.query),txt,re.I):
                        box.tag_add('hit','1.0+%dc'%hit.start(),'1.0+%dc'%hit.end())
                box.configure(state='disabled')
                # Canvas does not size off-screen children. Measure at the final pixel width first.
                box.place(x=-textw-30,y=0,width=textw,height=1)
                box.update_idletasks()
                hh=int(box.tk.call(box._w,'count','-update','-ypixels','1.0','end'))
                hh=max(self.font.metrics('linespace'),hh)+p(2)
                box.place_forget()
                obj=c.create_window(start+p(13),y+p(10),anchor='nw',window=box,width=textw,height=hh)
                shape(c,start,y,start+w,y+hh+p(20),p(12),bg,DEEP if me else BORDER)
                box.bind('<Button-3>',lambda e,t=txt,b=box:self.context(e,t,b))
                y+=hh+p(20)
            y+=p(14 if me else 21)
        self.row_offsets={}
        for index,(pair,im) in enumerate(rows,len(all_rows)-len(rows)):
            q,a=pair
            self.row_offsets[index]=y
            if self.query:
                c.create_text(left,y+p(14),text=f'结果 {index+1}',anchor='w',fill=SUB,font=(FONT,9))
                c.create_line(left+p(63),y+p(14),right-p(106),y+p(14),fill=BORDER)
                btn=Pill(self,c,'查看上下文',lambda key=pair:self.show_context(key),96,'soft',29)
                c.create_window(right,y,window=btn,anchor='ne')
                y+=p(41)
            bubble(q,True,im);bubble(a,False,None)
        if self.history_end is not None:
            more=Pill(self,c,'加载后续消息',self.newer,144,'soft')
            c.create_window(width/2,y,window=more,anchor='n');y+=p(88)
        if pending:
            bubble(pending,True,pending_image)
            c.create_text(left,y,text='洁尔佩塔正在回复…',anchor='nw',font=(FONT,10),fill=ROSE);y+=p(40)
        self.find_index=len(self.matches)-1
        self.height=int(y+p(14))
        c.configure(scrollregion=(0,0,width,self.height),yscrollincrement=p(16))
        if older:c.yview_moveto(max(0,y0+self.height-prev)/self.height)
        elif follow:self.bottom()
        else:c.yview_moveto(max(0,y0)/self.height)
        self.check_bottom()

    def older(self):self.limit+=28;self.render(True)
    def copy(self,text):
        self.root.clipboard_clear();self.root.clipboard_append(text);self.info('已复制')
    def pin_top(self):
        self.pinned=not self.pinned;self.root.attributes('-topmost',self.pinned)
        self.pin.change('已置顶' if self.pinned else '置顶',on=self.pinned)
    def busy(self):return any(self.status.get(k) for k in ('busy','warming','switching')) or time.monotonic()<self.queued
    def info(self,msg,seconds=3):
        self.toast_until=time.monotonic()+seconds
        self.notice.configure(text=msg,fg=TEAL if msg.startswith(('已','仅本机')) else ROSE)
        if not self.notice.winfo_manager():self.notice.pack(side='bottom',fill='x',padx=self.p(18),pady=(0,self.p(6)))

    def clear(self):
        if self.busy():return self.info('请等这轮回复结束再清空')
        if not messagebox.askyesno('清空对话','清空本机聊天记录、会话图片和近期上下文？单独记住的偏好会保留。',parent=self.root):return
        if not self.busy():
            if self.viewer:self.viewer.close()
            if self.chat.journal.clear(self.chat) is False:
                self.info('清空失败，请检查文件权限和剩余空间')
                return
            self.ticket+=1
            self.draft=None
            self.gallery=[]
            self.reply_to('');self.panel.look.clear();self.preview_sync()
            self.history_end=None;self.limit=28;self.bottom();self.info('已清空对话')

    def view(self,data):
        if self.viewer:self.viewer.close()
        items=getattr(self,'gallery',[])
        i=next((i for i,x in enumerate(items) if x is data),-1)
        self.viewer=Viewer(self,items if i>=0 else [data],max(0,i))

    def inspect(self):
        try:item=self.live.latest(self.draft)
        except ValueError as e:return self.info(str(e))
        if item and item.get('jpeg'):self.view(item)
        elif item and item.get('names'):self.list_apps()

    def list_apps(self):
        item=self.live.running or self.draft
        if not item:return
        win=tk.Toplevel(self.root);win.title('运行中的程序 · 本机快照')
        text=tk.Text(win,bd=0,padx=16,pady=12,bg=WHITE,fg=INK,width=48,height=16,wrap='char',font=(FONT,10),spacing2=6)
        text.pack(expand=True,fill='both')
        text.insert('end',item.get('changes','')+'\n'+item.get('full_names',item.get('names','')))
        text.config(state='disabled');win.bind('<Escape>',lambda e:win.destroy())

    def register_drop(self):
        self.has_dnd=False
        try:
            from tkinterdnd2 import TkinterDnD,DND_FILES
            TkinterDnD._require(self.root)
            # Register the top-level window once. TkDND walks up from the target.
            self.root.tk.call('tkdnd::drop_target','register','.',DND_FILES)
            for event,handler in [('<<DropEnter>>',self.mark_drop),('<<DropPosition>>',self.mark_drop),
                                  ('<<DropLeave>>',self.leave_drop),('<<Drop>>',self.drop)]:
                self.root.tk.call('bind','.',event,self.root.register(handler)+('' if event=='<<DropLeave>>' else ' %D %X %Y'))
            self.has_dnd=True
        except (ImportError,RuntimeError,tk.TclError,OSError):
            self.placeholder.configure(text='写消息，或点击「图片」添加附件…')
            self.info('当前环境不支持拖放，可选择或粘贴图片',8)

    def over_send(self,x,y):
        b=self.sendbtn
        return (str(x).lstrip('-').isdigit() and str(y).lstrip('-').isdigit()
                and 0<=int(x)-b.winfo_rootx()<b.winfo_width() and 0<=int(y)-b.winfo_rooty()<b.winfo_height())

    def mark_drop(self,raw,x,y):
        self.dragging=True
        self.drop_note.place(relx=.5,rely=.5,anchor='center',relwidth=.9)
        self.drop_note.configure(text='松开发送图片' if self.over_send(x,y) else '松开预览图片    ·    拖到「发送」直接发出')
        self.input_border.configure(bg=ROSE)
        return 'copy'

    def leave_drop(self,*args):
        self.dragging=False;self.drop_note.place_forget()
        self.input_border.configure(bg=ROSE if self.root.tk.call('focus')==str(self.field) else BORDER)
        return 'copy'

    def drop(self,raw,x,y):
        self.leave_drop()
        try:paths=self.root.tk.splitlist(raw)
        except tk.TclError:paths=()
        if len(paths)!=1:
            self.info('每次请拖入一张图片');return 'refuse_drop'
        self.load(lambda:picture(paths[0]),self.over_send(x,y))
        return 'copy'

    def load(self,fn,send=False):
        self.ticket+=1;ticket=self.ticket
        self.info('正在读取图片…')
        def work():
            try:item=fn();error=''
            except Exception as exc:item=None;error=str(exc) if isinstance(exc,ValueError) else '图片读取失败，请换一张图片'
            self.jobs.put((ticket,item,error,send))
        threading.Thread(target=work,name='LocalImage',daemon=True).start()

    def pick(self):
        path=filedialog.askopenfilename(parent=self.root,title='选择要分享的图片',
             filetypes=[('图片','*.png *.jpg *.jpeg *.webp *.bmp *.gif *.jfif *.tif *.tiff')])
        if path:self.load(lambda:picture(path))

    def paste(self,e):
        # A normal Ctrl+V still inserts text at the caret.
        try:
            if ctypes.windll.user32.IsClipboardFormatAvailable(8) or ctypes.windll.user32.IsClipboardFormatAvailable(15):
                self.from_clipboard();return 'break'
        except AttributeError:pass

    def from_clipboard(self):
        def read():
            im=ImageGrab.grabclipboard()
            if isinstance(im,list) and len(im)==1:return picture(im[0])
            if not isinstance(im,Image.Image):raise ValueError('剪贴板中没有单张图片')
            return encode(im,'剪贴板图片')
        self.load(read)

    def snap(self):
        self.snapping=True;self.root.withdraw()
        def grab():
            try:
                im=ImageGrab.grab()
                self.load(lambda:encode(im,'主屏幕截图'))
            except Exception:self.info('截屏失败，请重试')
            finally:self.snapping=False;self.root.deiconify();self.root.lift()
        self.root.after(280,grab)

    def window_pick(self):
        try:choices=windows()
        except Exception:return self.info('无法枚举窗口，请使用截屏')
        win=tk.Toplevel(self.root);win.title('截取一个窗口');win.configure(bg=PAPER);win.transient(self.root)
        self.text(win,'选择可见窗口，最小化或受保护的窗口无法读取',SUB).pack(padx=16,pady=15)
        li=tk.Listbox(win,font=(FONT,10),width=56,height=12,bd=0,highlightthickness=0,
                      selectbackground=PINK,selectforeground=INK,activestyle='none',fg=INK)
        li.pack(padx=16,fill='both',expand=True)
        for h,pid,title in choices:li.insert('end',title)
        def pick():
            if not li.curselection():return
            target=choices[li.curselection()[0]];win.destroy()
            self.load(lambda:encode(capture(target),'窗口截图'))
        bar=self.row(win,pad=16,y=12)
        Pill(self,bar,'截取一次',pick,96,'main').pack(side='right')
        li.bind('<Double-Button-1>',lambda e:pick())
        win.bind('<Return>',lambda e:pick())
        win.bind('<Escape>',lambda e:win.destroy());li.focus_set()

    def preview_sync(self):
        live=self.live
        key=id(self.draft),live.updated,live.app_time,live.source,live.apps
        if key==self.last_preview:return
        self.last_preview=key
        if not self.draft and not live.active():
            self.preview.pack_forget();self.thumb.configure(image='',text='');self.thumb.photo=None
            return
        self.preview.pack(fill='x',padx=self.p(16),pady=(0,self.p(8)))
        visual=self.draft or live.visual or {}
        names=live.running or {}
        desc=[]
        if self.draft:desc.append(self.draft['kind'])
        elif live.source:desc.append('实时屏幕' if live.source=='screen' else '实时窗口')
        if live.apps:desc.append('后台程序 '+str(names.get('apps_count','…')))
        self.source.configure(text='  ·  '.join(desc),fg=INK if self.draft else TEAL)
        if live.apps and visual.get('jpeg'):
            if not self.details.winfo_manager():self.details.pack(side='right',before=self.preview_words)
        else:self.details.pack_forget()
        self.remove.change('移除' if self.draft else '停止')
        if visual.get('jpeg'):
            im=image_of(visual);im.thumbnail((self.p(95),self.p(54)),RESAMPLE)
            self.thumb.photo=ImageTk.PhotoImage(im,master=self.root)
            self.thumb.configure(image=self.thumb.photo,cursor='hand2',text='')
        else:
            self.thumb.configure(image='',text='列表' if live.apps else '…',fg=TEAL,cursor='hand2');self.thumb.photo=None
        msg=live.error or live.app_error
        if not msg:
            if self.draft:msg=visual.get('size','')+'    点击看大图'
            elif live.source:msg='最新画面  '+time.strftime('%H:%M:%S')+'    点击查看'
            else:msg='只读程序名    点击查看列表'
        self.sub.configure(text=msg);self.thumb.configure(cursor='hand2')

    def dismiss(self):
        if self.draft:
            self.ticket+=1;self.draft=None;self.preview_sync()


    def send(self):
        if self.busy():
            self.info('上一条尚未完成，草稿已保留');return 'break'
        text=self.field.get('1.0','end-1c').strip()
        if self.typing_quote:
            if not text and not self.draft:self.info('写下想回复的话');return 'break'
            text='「'+self.typing_quote+'」\n'+text
        if len(text)>480:self.info('请缩短到 480 字以内');return 'break'
        try:share=self.live.latest(self.draft,text)
        except ValueError as exc:self.info(str(exc));return 'break'
        if share:
            if share.get('jpeg') and not getattr(self.chat,'vision',False):
                self.info('看图模型还未就绪，已保留图片');return 'break'
            if self.draft or (not text and share.get('jpeg')):
                text='【'+share['kind']+'】'+text
            elif not text:text='有哪些程序正在运行？'
        if not text:self.field.focus_set();self.info('先输入消息，或添加图片');return 'break'
        if self.panel.submit(Line(text,share)):
            if self.finding:self.search_origin=None;self.end_find()
            self.reply_to('');self.queued=time.monotonic()+.6
            self.field.delete('1.0','end');self.field.edit_reset();self.field.focus_set()
            self.draft=None;self.preview_sync();self.history_end=None;self.follow=True;self.toast_until=0
            self.sendbtn.change('已发送',enabled=False)
        else:self.info('服务正忙，输入和图片已保留')
        return 'break'

    def cancel_reply(self):
        self.panel.look.clear()
        if self.panel.stop:self.panel.stop();self.info('已请求停止回复')
    def escape(self,event=None):
        if self.finding:return self.end_find()
        if self.typing_quote:self.reply_to('')
        elif self.draft:self.dismiss()
        else:self.hide()
        return 'break'
    def hide(self):
        self.ticket+=1
        if self.finding:self.end_find()
        if self.viewer:self.viewer.close()
        self.draft=None;self.panel.look.clear();self.preview_sync();self.root.withdraw()
        for child in self.root.winfo_children():
            if isinstance(child,tk.Toplevel):child.destroy()
    def unmapped(self,e):
        if e.widget is self.root and not (self.masked or getattr(self,'snapping',False)):self.panel.look.clear()
    def poll(self):
        r=self.root
        if self.panel.mask_request.is_set():
            if not self.masked:
                self.masked=True
                self.restore_state=r.state()
                if self.restore_state in ('normal','zoomed'):
                    if self.viewer:self.viewer.close()
                    r.withdraw()
                # Give the compositor one frame after removing our own UI.
                r.after(110,self.panel.mask_ready.set)
            r.after(45,self.poll);return
        if self.masked:
            self.masked=False
            if self.restore_state in ('normal','zoomed'):
                r.deiconify();r.state(self.restore_state);self.field.focus_set()
        if self.panel.request.is_set():
            self.panel.request.clear();r.deiconify();r.lift();self.field.focus_set()
        while not self.jobs.empty():
            ticket,item,error,send=self.jobs.get()
            if ticket!=self.ticket:continue
            if error:self.info(error);continue
            self.draft=item;self.preview_sync();self.field.focus_set()
            self.info('已添加图片，点击缩略图可放大')
            if send:self.send()
        if r.state() in ('normal','zoomed'):
            if self.rev!=self.log.revision:self.render()
            self.preview_sync()
            busy=self.busy()
            state=self.status
            self.update_send(busy)
            stat='读取指定范围' if self.panel.looking.is_set() else '切换模型中' if state.get('switching') else '正在预热' if state.get('warming') else '正在回复' if busy else '本地在线'
            profile=getattr(self.chat,'profile','')
            detail=stat+('  ·  千问 '+profile if profile else '')
            if getattr(self.chat,'vision',False) and r.winfo_width()>=self.p(560):detail+='  ·  支持看图'
            if self.identity.cget('text')!=detail:
                self.identity.configure(text=detail)
                self.status_icon.itemconfigure(self.dot,fill=ROSE if busy or self.panel.looking.is_set() else '#699386')
            if time.monotonic()>self.toast_until:
                msg=self.log.warning or state.get('error','')
                if msg:
                    self.notice.configure(text=msg,fg=ROSE)
                    if not self.notice.winfo_manager():self.notice.pack(side='bottom',fill='x',padx=self.p(18),pady=(0,self.p(6)))
                elif self.notice.winfo_manager():self.notice.pack_forget()
        r.after(110,self.poll)
