"""On-demand desktop and application queries. No pixels or app lists retained."""
import re
import threading
import time
import unicodedata
from typing import NamedTuple
import chat_panel as panel

# Select known windows by executable, never by a page mentioning the app.
_APPS = (
    ('Chrome','chrome','谷歌浏览器|谷歌|chrome浏览器|chrome'),
    ('Edge','msedge','微软浏览器|微软edge|edge浏览器|edge|msedge'),
    ('Firefox','firefox','火狐浏览器|火狐|firefox'),
    ('浏览器','msedge chrome firefox brave opera vivaldi 360se 360chrome','浏览器'),
    ('微信','wechat weixin','微信|wechat|weixin'),
    ('QQ','qq','腾讯qq|qq'),
    ('记事本','notepad','记事本|notepad'),
    ('计算器','calculatorapp calculator calc','计算器|calculator|calc'),
    ('资源管理器','explorer','文件资源管理器|资源管理器|explorer'),
    ('任务管理器','taskmgr','任务管理器|taskmgr'),
    ('Steam','steam','steam'),
    ('Unity','unity','unity'),
    ('VS Code','code','visualstudiocode|vscode'),
    ('Word','winword','word|winword'),
    ('Excel','excel','excel'),
    ('PowerPoint','powerpnt','powerpoint|ppt'),
    ('WPS','wps et wpp','wps'),
    ('网易云音乐','cloudmusic','网易云音乐|网易云|cloudmusic'),
    ('钉钉','dingtalk','钉钉|dingtalk'),
    ('飞书','feishu lark','飞书|feishu|lark'),
    ('企业微信','wxwork','企业微信|wxwork'),
    ('QQ 音乐','qqmusic','qq音乐|qqmusic'),
    ('哔哩哔哩','bilibili','哔哩哔哩|bilibili|b站'),
    ('画图','mspaint','画图软件|画图窗口|mspaint'),
    ('Discord','discord','discord'),
    ('Codex','codex','codex'),
    ('终端','windowsterminal','windows终端|终端|windowsterminal'),
    ('OBS','obs64 obs32 obs','obs|obs64'),
)
_NAMES = {k: (label, frozenset(exes.split())) for label, exes, keys in _APPS for k in keys.split('|')}
_KNOWN = re.compile('(?<![a-z0-9_])(?:' + '|'.join(sorted(_NAMES, key=len, reverse=True)) + r')(?![a-z0-9_])(?:\.exe)?')
_EXE = re.compile(r'(?<![a-z0-9_.-])([a-z][a-z0-9_.-]{0,40})(?![a-z0-9_.-])')
_DISPLAY = re.compile('主屏幕?|显示器|电脑桌面|电脑屏幕|桌面|屏幕|任务栏')
_WIN = re.compile('窗口|浏览器|网页')
_LIST = re.compile('后台|程序|软件|应用|进程')
_STATUS = re.compile('是否(?:在|还在)?运行|还?在运行|运行中|运行着|启动了|在后台|开着|打开了[吗没]|开了[吗没]|关了[吗没]|进程|有没有开|是否打开')
_LOOK = re.compile(r'^(?:小?洁(?:尔佩塔|哥)?[,、!]?|麻烦|请|能不能|能否|可以|能|现在|你|给我|帮我|替我|再|仅|只|先|来|帮忙|快|帮|让我|直接|就|一下|[,!])*'
                   r'(?:看一看|看(?:一下|下|看|到|见|清楚|清)?|瞅(?:瞅|一下|下)?|瞧(?:瞧|一下|下)?|查看|查(?:一下|下|查)|检查(?:一下|下)?|确认(?:一下|下)?|观察|识别|读(?:取|一下|读)?|截(?:取|个图|一下)|描述(?:一下)?|告诉我|说说)')
_NEG = re.compile(r'不必再|不用再|别让|不再|不方便|没必要|没人让|不该|别拍|不用你|不希望|不允许|不要|不用|不准|不许|禁止|别看|别再|别去|不想|不需要|不让|无需|不必|没让|不能|不可以|不希望|别读|别截|先别|停止|别帮|别查|暂时别|别动|不看|而非')
_META = re.compile('有权|做不到|能做到|能做吗|可不可以看|能看见吗|支持|不支持|有没有办法|可不可以实现|怎么做|快捷键|权限|规则|解释一下|是什么概念|介绍一下|啥意思|科普|对比一下|教程|优化|修复|原理|推荐|教程|怎么(?!样)|为什么|什么叫|什么是|是什么软件|是什么程序|是什么应用|多少寸|多少英寸|耗电|设置|安装|启动方法|会导致|比如说|只是假设|不是真的|如果|假如|假设|比如|例如|举例|怎样才能|如何|怎么让|怎么才能|怎么设置|怎么用|怎么查|怎么看|教我|上次|昨天|刚才让|你说|他说|她说|我说|复述|翻译|是什么意思|写一句|实现|功能|能力|权限|支持|教程|原理|开发|代码怎么|会不会|提醒我|下一次|下次|等我|自动|持续|一直|每隔|实时监控|轮询|桌面端|桌面宠物|后台接口|后台管理|后台服务|后台代码|后台开发')
_PICTURE = re.compile(r'这张|那张|附件|上传|发的图片|发你的图|发给你的图|图里|图中|照片里|这幅图|截图上|截图里|剪贴板|刚发|[“”「」『』"‘’\x27\x60]')
_REPEAT = re.compile(r'^(?:麻烦|请|你|帮我|现在|可以|能)*(?:再|重新|继续)(?:看看|看一下|看下|看|观察|查一下)(?:刚才的?|之前的?|同一个|同一)?(?:那里|那边|这里|那儿|那块|那一块|那个地方|这个地方|那个位置|位置|地方|范围|区域|那个窗口|那个程序|那个|同一处|同一块)(?:呢|嘛|吗|吧|呀|啊|好不好|怎么样|有什么变化|有什么不同|有变化吗)?[?!.。]*$')
_STOP = re.compile(r'^(?:请|你|好了|好啦|先|现在|可以|麻烦|[,!])*(?:别(?:再)?看|别再读|不要(?:再)?看|不(?:用)?看|停止(?:观察|读取|查看|看|共享|监控)|取消(?:观察|共享)|关闭(?:观察|共享)|不许看)(?:了|我|的|电脑|这个|桌面|屏幕|窗口|后台|程序|应用|画面|那边|那里|啦|吧|哦|了哈|[?!,.。])*?$')
_REGION = re.compile(r'(?:左|右|上|下)(?:上|下|半|边|侧|面|部|方|角|端|三分之|四分之|\d+[%/])|四角|中间|中央|中心|正中|底部|顶部|任务栏|坐标|区域|局部|部分|角落|一块|三分之|四分之|[%×]|\d+[,至到]\d+')
_POINT = r'\(?(\d{1,6}),(\d{1,6})\)?'
_PAIR = re.compile(_POINT + r'(?:到|至|~|→|-)' + _POINT)
_SIZE = re.compile(r'(?:(?:坐标|矩形|区域|xywh)[:=]?|从)' + _POINT + r'(?:,?(?:宽高|大小|尺寸|宽)[:=]?|,)(\d{1,6})(?:x|×|,高?|高)(\d{1,6})')
_FRACTION = re.compile(r'(?:(\d{1,3})%|(\d{1,2})/(\d{1,2})|([二三四五六七八九十])分之([一二三四五六七八九]))')


class _Scope(NamedTuple):
    kind: str
    label: str
    target: object = None
    region: tuple = ()


class _Clarify(ValueError):
    pass


def _app(q):
    matches = [_NAMES[h.group().removesuffix('.exe')] for h in _KNOWN.finditer(q)]
    if len(set(label for label, _ in matches)) > 1:
        raise _Clarify('请一次指定一个程序或一个窗口。')
    if matches:
        return matches[0]
    exe = _EXE.search(q)
    if exe and exe[1] not in ('xywh','x','y','px'):
        key = exe[1].removesuffix('.exe')
        return key, {key}


def _ratio(f):
    if not f:
        return .5
    if f[1]:
        num, den = int(f[1]), 100
    elif f[2]:
        num, den = int(f[2]), int(f[3])
    else:
        digits = '零一二三四五六七八九十'
        num, den = digits.index(f[5]), digits.index(f[4])
    if not 0 < num < den:
        raise _Clarify('局部比例需要在 0 和 100% 之间。')
    return num/den


def _region(q):
    """Reject ambiguous areas instead of silently widening the capture."""
    pixels = _PAIR.search(q) or _SIZE.search(q)
    if re.search('以外|之外|除了|除去|排除', q):
        raise _Clarify('请只指定要查看的一个矩形范围。')
    if pixels:
        if re.search(r'[-−\d]$', q[:pixels.start()]) or re.search(r'^\d', q[pixels.end():]):
            raise _Clarify('请用非负整数标出屏幕内的位置。')
        x, y, r, b = map(int, pixels.groups())
        if pixels.re == _SIZE:
            r += x
            b += y
        if x >= r or y >= b:
            raise _Clarify('请从左上角到右下角标出坐标。')
        return ('px', x, y, r, b), '(%d,%d)–(%d,%d)' % (x, y, r, b)
    if re.search(r'坐标|宽度|高度|像素|px|\d+[,至到]\d+|\d+x\d+|×', q):
        raise _Clarify('请写明两个点，例如“看屏幕 (20,30) 到 (400,300)”。')
    if '任务栏' in q:
        if re.search('左|右|上方|侧|[%/]', q):
            raise _Clarify('请指定更准确的范围，例如“看屏幕右下角”。')
        return ('taskbar',), '任务栏'
    dirs = re.findall(r'左上|右上|左下|右下|[左右](?=半|侧|边|面|部|方|端|中|三分|四分|\d|$)|[上下](?=半|侧|边|面|部|方|端|三分|四分|\d)|中间|中央|中心|正中|底部|顶部', q)
    if len(dirs)>1:
        raise _Clarify('请一次指定一个区域，例如“看右上角”。')
    f = _FRACTION.search(q)
    if not dirs:
        if re.search(r'顶端|底端|顶栏|菜单栏|边沿|边缘|上沿|下沿|侧栏|状态栏|标题栏|工具栏|地址栏|一角|半屏|正上|正下|一小片|一小条',q):
            raise _Clarify('还不能定位那一块，请指定屏幕方位或坐标。')
        if _REGION.search(q) or f or re.search('左|右|角落|小块|局部', q):
            raise _Clarify('请说清范围，例如“看屏幕左半边”或“看屏幕中间”。')
        return (), ''
    if len(_FRACTION.findall(q)) > 1 or re.search(r'\d{4,}%|\d{3,}/|/\d{3,}',q) or re.search(r'[-−.]\d+|\d+[%/]\d+[%/]|百分之', q) or (re.search('[%/]',q) and not f):
        raise _Clarify('请指定一个范围，例如“看屏幕左侧 30%”。')
    key = {'顶部':'上','底部':'下','中间':'中','中央':'中','正中':'中','中心':'中'}.get(dirs[0],dirs[0])
    ratio = _ratio(f)
    x, y, r, b = 0., 0., 1., 1.
    if '左' in key:r = ratio
    if '右' in key:x = 1-ratio
    if '上' in key:b = ratio
    if '下' in key:y = 1-ratio
    if key == '中':
        x = y = (1-ratio)/2
        r = b = 1-x
    label = key + ('角' if len(key)==2 else '部' if key=='中' else '侧')
    return ('ratio',x,y,r,b), label + (' '+f[0] if f else '')


def _bounds(area, w, h):
    if not area:
        return (0,0,w,h)
    if area[0]=='ratio':
        x,y,r,b = [round(k*size) for k,size in zip(area[1:],(w,h,w,h))]
    elif area[0]=='taskbar':
        import win32gui
        task = win32gui.FindWindow('Shell_TrayWnd',None)
        if not task or not win32gui.IsWindowVisible(task):
            raise _Clarify('没有找到可见的任务栏。')
        x,y,r,b = win32gui.GetWindowRect(task)
    else:
        _,x,y,r,b = area
    if x<0 or y<0 or r>w or b>h or r-x<2 or b-y<2:
        raise _Clarify('该范围超出画面或太小，请调整一下坐标或比例。')
    return x,y,r,b


def _process_name(pid):
    import psutil
    try:
        return psutil.Process(pid).name().casefold().removesuffix('.exe')
    except psutil.Error:
        return ''


def _desktop(area):
    import ctypes
    from PIL import ImageGrab
    panel.dpi()
    size = ctypes.windll.user32.GetSystemMetrics
    return ImageGrab.grab(bbox=_bounds(area, size(0), size(1)))


def _window(q, app):
    rows = panel.windows()
    if app:
        label, exes = app
        matches = [row for row in rows if _process_name(row[1]) in exes]
    elif '网页' in q and not re.search('标题|名为|叫做',q):
        label, exes = _NAMES['浏览器']
        matches = [row for row in rows if _process_name(row[1]) in exes]
    else:
        title = re.search(r'(?:标题(?:是|含有|包含|为)|名为|叫做?)([^，,。?!.]{2,42}?)(?:的)?窗口', q)
        if not title:
            title = re.search(r'^(?:我|的|后台|电脑上|当前|打开的|屏幕上|桌面上)*([\u3400-\u9fff]{2,18}?)(?:的)?窗口', q)
        if not title or title[1] in ('当前','后台','这个','那个','前台','屏幕','桌面','活动','打开'):
            raise _Clarify('请告诉我窗口的应用名，或者说“看标题包含项目笔记的窗口”。')
        label = '指定'
        matches = [row for row in rows if title[1] in row[2].casefold().replace(' ', '')]
    if not matches:
        raise _Clarify('没找到可读取的%s窗口。请确认窗口已打开并且没有最小化。' % label)
    if len(matches) > 1:
        raise _Clarify('找到多个%s窗口。请改用唯一的窗口标题，或只保留一个未最小化的窗口。' % label)
    return label + '窗口', matches[0]


def _programs(scope):
    names = panel.process_names()
    if scope.target:
        names = {n for n in names if n.casefold().removesuffix('.exe') in scope.target}
    data = panel.programs(names)
    data.pop('full_names', None)
    if scope.target:
        data['process_answer'] = ('这次查到%s正在运行。' if names else '这次没在运行列表里找到%s。') % scope.label
    return data


def _read(scope, before, after):
    if scope.kind == '运行程序':
        share = _programs(scope)
        label = scope.label + ' · 运行状态' if scope.target else '运行程序 · %d 项' % share['apps_count']
    else:
        panel.dpi()
        if scope.kind == '屏幕':
            try:
                if before:before()
                image = _desktop(scope.region)
            finally:
                if after:after()
        else:
            image = panel.capture(scope.target)
            if scope.region:
                with image:
                    image = image.crop(_bounds(scope.region, *image.size))
        with image:
            share = panel.encode(image, scope.kind)
        label = scope.label
    share.update(on_request=True, scope=label)
    return dict(share=share, label=label, error='')


def _request(raw, previous):
    q = re.sub(r'\s+', '', unicodedata.normalize('NFKC', raw)).casefold()
    if not q or len(q)>160 or _PICTURE.search(q):
        return None
    # Separate an explicit request from the problem it asks about. Keep
    # imaginary, future, quoted and negative requests outside the read path.
    direct=_LOOK.match(q)
    if direct and re.search('屏幕|主屏|桌面|窗口|浏览器|网页',q):
        if re.search('报错|异常|错误|提示|警告|故障|乱码|写了什么|写的什么|什么意思|翻译|看不懂',q):
            q=re.sub('怎么回事|怎么处理|怎么办|怎么解决|怎么修复|为什么|是什么意思|什么意思|翻译一下|翻译成中文|翻译|解释一下','',q)
    if previous and previous.kind in ('窗口','屏幕') and re.fullmatch(
        r'(?:那|换成|换到|再看|这次看|现在看)?(?:左上|右上|左下|右下|左半|右半|上半|下半|左|右|中间|中央)(?:角|边|侧|部分|面|那块)?(?:呢|呢\?|呢。|\?)',q):
        q='看'+q.lstrip('那').rstrip('呢。?')
    if re.search(r'猜(?:一猜|猜|下|一下|看)?|举个例子|想象|假装|换话题|换个话题|屏幕截图|桌面截图|我发的图|我给你的图|发过来的图',q):
        return None
    if _META.search(q):
        return None
    if _STOP.fullmatch(q):
        return 'stop'
    if re.search(r'^(?:你|你现在|现在你)?(?:能不能|可以|能|能否|会|可不可以)?看(?:到|得见|见|清楚)?(?:我|我的|电脑|电脑的|现在的|当前的|主)?(?:电脑|桌面|屏幕|后台|窗口|程序|应用)+(?:了|的内容|吗|呀|呢|吧|嘛|[?])+$', q):
        return None
    if re.search(r'^(?:你|你现在|现在你)?(?:能不能|可以|能|能否|会|能否直接|可以直接|能直接)?(?:看见|看到|看清|看得到|读取|访问|观察|看)(?!一下|看|下|一看).{0,25}(?:了没|么|吗|嘛|不|[?])[。!？?]*$', q) and not re.search('什么|哪些|几个|多少|写着|写的|是啥|帮我|替我', q):
        return None
    if _NEG.search(q) or re.search('过去|曾经|之前我|假装|模拟|演示|就像|当时|等下|待会儿|示例|生成一张|画一张', q):
        return None
    if re.search(r'后台(?:程序|进程|应用|服务)?(?:是什么|是啥|可以|有什么用)|玩游戏会|运行原理|平时|经常|曾经|近期|最近|之前开|刚才开|刚才关|过去|上周|前几天|通常|一般|为什么|是不是能|帮我写|写篇|一段话|举个例|做不到|你刚才|我让你|让你看|才让|不用我|当我|指令|口令|字样|这个词|这句话|台词|提示词', q):
        return None
    if _REPEAT.fullmatch(q):
        if not previous:
            raise _Clarify('上次的范围已失效，请重新指定屏幕区域或窗口。')
        return previous
    if re.search(r'(?:帮我|替我|请你|你去)?(?:给|跟|向|教|叫|让)(?:他|她|他们|别人|同学|朋友|助手)(?:说|查|看|读)|能否实现|要是|打个比方|我想让你以后|本来想|先不|不可以|暂时不|无需|我没叫|没叫你',q):
        return None
    verb = _LOOK.match(q)
    target = q[verb.end():] if verb else q
    display = _DISPLAY.search(target)
    win = _WIN.search(target)
    listing = _LIST.search(target)
    status = _STATUS.search(target)
    section = _REGION.search(target)
    # Bare screen/window mentions aren't requests. Allow specific present-tense
    # questions when a target and current information are both unambiguous.
    if not verb and not (
        re.search('什么|哪些|哪几个|几个|有没有|多少|能看见|是啥|怎么样|写的啥|什么样|是什么|在干嘛', q)
        or (status and re.search('吗|没|是否|有没有|呢|[?]', q))
    ):
        return None
    if not verb and re.search('放什么好|写什么好|适不适合|适合放|应该放|打算|准备|想买|想换|怎么办|为什么|有必要|需要|应该|怎么|能用|能不能|帮我找|可以用|推荐|区别|下载|起名|好不好|配置|安装|适合|有用|哪个更好', q):
        return None
    if not verb and section and not (display or win or listing or status or (previous and previous.kind in ("屏幕","窗口"))):
        return None
    if not (display or win or listing or status or section or _KNOWN.search(target) or re.search(r'[a-z0-9_]+\.exe',target)):
        return None
    if re.search('副屏|第二(块|个|台)?(显示器|屏)|双屏|屏幕[2-9]|显示器[2-9]', target):
        raise _Clarify('暂时只能看主屏或指定应用窗口，请说出应用名。')
    app = None if re.search('(?:标题(?:是|含有|包含|为)|名为|叫做?).{2,42}窗口',target) else _app(target)
    if display and not win and section:
        app=None
    if display and not win and app and not _KNOWN.search(target) and not re.search(r'\.exe',target):
        app=None
    if display and app and '窗口' not in target and '图标' in target:
        app = None
    if display and '图标' in target and '窗口' not in target:
        win = None
    if not verb and not (display or win or section or status or '后台' in q or '进程' in q or re.search('开了|打开|开着|运行',q)):
        return None
    if app and not verb and not status and not (win or listing):
        return None
    if (status or listing) and not display and (not win or status and '窗口' not in q) and not section:
        if not status and not re.search('开了|打开|开着|运行|进程|后台|在用|正在用',q):
            return None
        if app:
            return _Scope('运行程序', *app)
        if re.search('哪些|什么|几个|多少|列表|所有|全部|开了啥|有哪些|在干嘛|运行的|开着的|都在',target) or re.fullmatch(
                r'(?:一下|看|我|我的|这台|电脑|现在|当前|正在|的|后台|前台|运行|应用|进程|软件|程序|列表|里|[?!,。])*', target):
            return _Scope('运行程序', '运行程序')
        if verb:
            raise _Clarify('请说出程序名，或问“后台有哪些程序在运行”。')
        return None
    if not verb and not (display or win or section):
        return None
    if not display and not win and not section and not app:
        return None
    if not verb and not re.search('桌面上|屏幕上|屏幕里|屏幕中|桌面有|桌面里|画面上|窗口里|窗口上|任务栏|当前|现在|我[的]?(?:电脑)?(?:屏幕|桌面)', target) and not section:
        return None
    region, area = _region(target)
    if re.search('弹窗|对话框|那个框|那个程序|某个|鼠标|光标|选中|小窗|标签页|旁边|附近|红框|框选|图标旁|那块|一小块|按钮旁', target) or (not region and re.search('那一块|这块|这部分|这一块|一角|那一栏|那一片',target)):
        raise _Clarify('还不能精确定位那里，请说出窗口名、屏幕方位或坐标。')
    if app or win:
        if not verb and not (win or section):
            return None
        if region and region[0] == 'taskbar':
            raise _Clarify('任务栏属于主屏，请单独说“看任务栏”。')
        label, row = _window(target, app)
        return _Scope('窗口', ' · '.join(filter(None,(label,area))), row, region)
    if section and not display and not re.fullmatch(
            r'(?:一下|看|我|的|请|左|右|上|下|角|边|方|侧|中|间|央|心|正|部|半|底|顶|区域|里|那|一块|这|数字|写着|有|什么|东西|内容|是|啥|文字|任务栏|第|几|[一二三四五六七八九十分之]|[\d%/,.。?!])+',
            target):
        return None
    if section and not display and previous and previous.kind == '窗口':
        return _Scope('窗口', previous.label.split(' · ')[0] + ' · ' + area, previous.target, region)
    if display and not region and re.search(r'桌面(?:版|端|设置|布局怎么)|屏幕(?:亮度|尺寸|分辨率|刷新率|坏了|坏点|型号|录制|录屏|保护)|[其余这那]部分', target):
        return None
    if not display and not region:
        return None
    return _Scope('屏幕', ' · '.join(filter(None, ('主屏', area))), None, region)


class LookRequests:
    """Short-lived explicit follow-ups remember only scope, never the image."""
    def __init__(self, seconds=75, before_desktop=None, after_desktop=None):
        self.before_desktop = before_desktop
        self.after_desktop = after_desktop
        self._lock = threading.Lock()
        self._seconds = seconds
        self._serial = 0
        self._until = 0
        self._last = None

    def clear(self):
        with self._lock:
            self._serial += 1
            self._last = None
            self._until = 0

    def resolve(self, text):
        if not isinstance(text, str) or getattr(text, 'shared', None):
            self.clear()
            return None
        with self._lock:
            if time.monotonic() >= self._until:
                self._last = None
            previous = self._last
            self._serial += 1
            ticket = self._serial
        try:
            scope = _request(text, previous)
            if not scope:
                # Refusing access, discussing a different subject or sending
                # an ordinary message ends the previous capture sequence.
                with self._lock:
                    if self._serial==ticket:
                        self._last=None
                        self._until=0
                return None
            if scope == 'stop':
                raise _Clarify('已停止查看，已清除上次的范围。')
            with self._lock:
                if self._serial != ticket:
                    raise _Clarify('查看已取消。')
            def before():
                if self.before_desktop:
                    self.before_desktop()
                with self._lock:
                    if self._serial != ticket:
                        raise _Clarify('查看已取消。')
            result = _read(scope, before, self.after_desktop)
            with self._lock:
                if self._serial != ticket:
                    raise _Clarify('查看已取消。')
                self._last = scope
                self._until = time.monotonic() + self._seconds
            return result
        except Exception as exc:
            with self._lock:
                if self._serial == ticket:
                    self._last = None
                    self._until = 0
            message = str(exc) if isinstance(exc, ValueError) else '这次没有读到指定范围，请重试或更换窗口。'
            return dict(share=None, label='', error=message)
