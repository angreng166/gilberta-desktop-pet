import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import performance as p
from types import SimpleNamespace
def test():
    for mood,(ids,faces) in p.groups.items():
        assert not set(ids)&p.IDLE_ONLY
        for i in ids:
            for phase in '前中后重':
                plans=p.parse(f'{mood}中 {i:03} {faces[0]:02} {phase}续')
                out=p.resolve(SimpleNamespace(plans=plans),0,mood+'中','哈哈，我有点困',4100)
                assert (out['phase']==0 and out['pick']!=0)==bool(out['leadMs']),out
                assert out['leadMs']<=5000
    print('PASS',len(p.groups))
if __name__=='__main__':
    test()
    assert p.suspect_duration('来了……我在呢，肩膀借你靠会儿，别说话，我就在这儿陪着你。',30.51)
    assert p.suspect_duration('抱歉啊，是我太敷衍了，没听出你当时失落的心情，不该只讲道理。',1.86)
    assert not p.suspect_duration('来，先告诉我你遇到了什么问题。',3.8)
    assert len(p.parse('平静中 006 38 中续/害羞轻 003 59 中短'))==2
    assert not p.parse('无效')
    print('PASS timing and parse')
    import io,json,tempfile
    from companion import Chat
    with tempfile.TemporaryDirectory() as tmp:
        chat=Chat(pathlib.Path(tmp),None)
        chat.turn=SimpleNamespace(beats=())
        def answer(path,body):
            assert body['grammar']==p.grammar
            content='平静中 006 38 中续/害羞轻 003 59 中短\n今天的信送到了。你这样夸我，我有点不好意思啦。'
            return io.StringIO(json.dumps({'choices':[{'message':{'content':content}}]}))
        chat.request=answer
        output=list(chat.reply_stream('今天的信送到了吗'))
        assert len(output)==2 and '006' not in str(output) and '003' not in str(output),output
        assert chat.turn.beats[1]=='害羞轻' and chat.turn.plans[1][1]==3,chat.turn.beats
        assert output[1][0]=='害羞'
        print('PASS change of emotion')
    import re
    data=(pathlib.Path(__file__).resolve().parents[2]/'Gilberta/Assets/SpeechData.cs').read_text(encoding='utf-8-sig')
    selected={n for ids,_ in p.groups.values() for n in ids}
    assert selected==set(map(int,re.findall(r'new SpeechCue\((\d+),',data)))-{1,2,39}
    assert selected==set(map(int,re.findall(r'\d+',p.labels)))
    print('PASS catalogue',len(selected))
    p.recent.clear()
    turn=SimpleNamespace(plans=p.parse('解释中 024 38 重续'),accents=('注意',),beats=('解释中',))
    clip=SimpleNamespace(length=4600,text='我觉得，注意休息。',marks=[0,300,780,1800,2010,2600,3500])
    assert p.anchor_time(turn,clip,0,24)==1800
    assert p.resolve(turn,1,'解释中',clip.text,4600)['pick']!=0
    with tempfile.TemporaryDirectory() as tmp:
        chat=Chat(pathlib.Path(tmp),None)
        chat.turn=SimpleNamespace(beats=())
        def emphasis(path,body):
            content='解释中 024 38 重续\n我觉得，^注意休息最重要。'
            return io.StringIO(json.dumps({'choices':[{'message':{'content':content}}]}))
        chat.request=emphasis
        speech=list(chat.reply_stream('帮我分析一下今天要做什么'))
        assert '^' not in str(speech) and chat.turn.accents==('注意休息',)
        assert chat.turn.plans[0][3]==3
    print('PASS anchored speech and continuation')
    turn.accents=('休息',)
    clip.marks[-2]=4320
    assert p.anchor_time(turn,clip,0,24)==0
    for ms,expected in ((4000,29),(5400,24),(7200,152)):
        p.recent.clear()
        turn.plans=p.parse('解释中 152 38 中续')
        decision=p.resolve(turn,0,'解释中','今天要好好休息。',ms)
        assert decision['pick']==expected and decision['hold'],decision
    p.recent.clear()
    with tempfile.TemporaryDirectory() as tmp:
        chat=Chat(pathlib.Path(tmp),None)
        chat.turn=SimpleNamespace(beats=())
        assert list(chat.reply_stream('请说“谢谢你今天帮了我。”'))[0][1]=='谢谢你今天帮了我。'
        assert chat.turn.plans[0][1:4]==(12,60,2)
    print('PASS fit, quote and late anchor')
    for mood,first,phrase in [('问候',40,'你好呀，今天过得怎么样？'),('害羞',136,'说得我都不好意思了。'),('解释',24,'这件事需要从头说起。'),('安慰',117,'别着急，我在这里陪你。')]:
        p.recent.clear()
        turn=SimpleNamespace(plans=[(mood+'中',first,p.groups[mood][1][0],1,True)])
        picks=[p.resolve(turn,0,mood+'中',phrase,5300)['pick'] for _ in range(3)]
        assert len(set(picks))==3,(mood,picks)
        print('PASS',mood,picks)
    p.recent.clear()
    assert p.resolve(SimpleNamespace(),0,'问候中','你好呀。',2670)['pick']==40

    for mood,hand,phrase in [('问候',40,'嗨，挥挥手，欢迎你回来呀！'),('告别',41,'再见啦，明天见！')]:
        turn=SimpleNamespace(plans=[(mood+'中',hand,p.groups[mood][1][0],1,True)])
        for ms,words,expected in [(5500,phrase,True),(2650,phrase,False),(5900,'路上小心，我在这儿陪你。',False)]:
            p.recent.clear()
            decision=p.resolve(turn,0,mood+'中',words,ms)
            assert decision['pick']==hand and decision['hold']==expected,decision
    print('PASS wave timing')

    assert len(selected)==52 and len(p.IDLE_ONLY)==29
    for forbidden in p.IDLE_ONLY:
        assert p.parse(f'平静中 {forbidden:03d} 38 中短')[0][1]==0
        for mood,(keys,faces) in p.groups.items():
            out=p.resolve(SimpleNamespace(plans=[(mood+'中',forbidden,faces[0],1,True)]),0,mood+'中','好啊，那我就先讲第一步。',5450)
            assert out['pick'] in selected|{0},out
    print('PASS all idle-only IDs across all moods')

if __name__=='__main__':
    for k in (5,62):
        p.recent.clear()
        turn=SimpleNamespace(plans=[('开心中',k,29,1,False)])
        out=p.resolve(turn,0,'开心中','哈哈哈！',3300)
        assert out['pick'] in (5,62) and out['phase']==1 and not out['leadMs'],out
        p.recent.clear()
        out=p.resolve(turn,0,'开心中','哈哈哈，你也太有趣啦。',3400)
        assert out['pick'] not in (5,62) or out['phase']==0,out
    print('PASS laugh timing')

    for line,beat,key,phase in [('我有点紧张。','担心中',68,1),('你说得对。','认同中',208,0),('加油，你能做到！','认同强',208,1),('我想听听。','平静中',59,1),('悄悄告诉你。','平静中',147,1)]:
        p.recent.clear()
        out=p.resolve(SimpleNamespace(plans=[(beat,0,38,1,False)]),0,beat,line,3600)
        assert out['pick']==key and out['phase']==phase,out
        if key==68:assert out['expression']==83
    print('PASS semantic cues')

if __name__=='__main__':
    assert p.plan_context('一般的事情')[1]==p.grammar
    assert 'first ::=' in p.plan_context('一步一步教我怎么做')[1]
    assert p.nuance('给我打打气吧','你一定能行！','好奇中')=='认同强'
    assert p.nuance('','下午好，最近怎么样？','平静中')=='问候中'
    assert p.nuance('','你困了就先睡吧','平静中')=='安慰轻'
    for phase in range(4):
        p.recent.clear()
        plan=SimpleNamespace(plans=[('解释中',24,38,phase,False)])
        out=p.resolve(plan,0,'解释中','先把信纸对折，再把两个角折进去。',7200)
        assert out['pick']==24 and out['hold'] and out['phase']==1 and out['leadMs']==0,out
    with tempfile.TemporaryDirectory() as folder:
        pet=Chat(pathlib.Path(folder),None)
        pet.turn=SimpleNamespace(beats=())
        def scripted(path,body):
            value='台词：加油！我相信你一定能做到！\n表演：激动中 013 28 前短/认同强 208 60 中续'
            return io.StringIO(json.dumps({'choices':[{'message':{'content':value}}]}))
        pet.request=scripted
        clauses=list(pet.reply_stream('给我打打气'))
        assert len(clauses)==1 and clauses[0][1]=='加油！我相信你一定能做到！',clauses
        p.recent.clear()
        out=p.resolve(pet.turn,0,pet.turn.beats[0],clauses[0][1],3100)
        assert out['pick']==208 and out['phase']==1,out
        def truncated(path,body):
            return io.StringIO(json.dumps({'choices':[{'message':{'content':'台词：能见到你真好。\n表演：开心中 06'}}]}))
        pet.request=truncated
        assert pet._answer('今天过得怎样？')=='能见到你真好。'
    p.recent.clear()
    shy=SimpleNamespace(plans=[('害羞轻',11,59,0,False)])
    out=p.resolve(shy,0,'害羞轻','你夸得我有点不好意思了。',6300)
    assert out['pick']==136 and out['hold'] and out['phase']==1,out
    print('PASS spoken-first, timing, interjections and tap')
