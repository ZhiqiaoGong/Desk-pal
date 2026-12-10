"""No paid calls: validates real-time schedule / AI planning / persistence and caps."""
import importlib.util, json, os, tempfile, threading
from pathlib import Path
from datetime import datetime as TrueDateTime
from http.server import ThreadingHTTPServer
from urllib.request import Request,urlopen
from unittest.mock import patch
HERE=Path(__file__).resolve().parent.parent
sp=importlib.util.spec_from_file_location('palv51',HERE/'server.py')
pal=importlib.util.module_from_spec(sp);sp.loader.exec_module(pal)
class Saturday(TrueDateTime):
    @classmethod
    def now(cls, tz=None):return cls(2026,10,24,15,0,0)

def req(base, route, body=None):
    if body is None:
        with urlopen(base+route,timeout=10) as r:return json.load(r)
    data=json.dumps(body).encode()
    request=Request(base+route,data=data,headers={'Content-Type':'application/json','Origin':base},method='POST')
    with urlopen(request,timeout=10) as r:return json.load(r)

with tempfile.TemporaryDirectory() as td:
    pal.DB=Path(td)/'pal.sqlite3'
    os.environ['PAL_MOCK_AI']='1'
    with patch.object(pal,'datetime',Saturday):
        pal.init()
        with pal.connect() as c:
            s=pal.get_state(c);s.update({'date':'2026-10-20','interest':'练习画街角的小速写','goal':'画完街角速写的一角',
                'goal_step':2,'goal_notes':['画好了街景轮廓'],'next_thought':0,'last_event':int(pal.time.time()),'emotion':'neutral'})
            pal.put_state(c,s)
            current=pal.refresh(c)
            assert current['goal_step']==2 and current['interest']=='练习画街角的小速写',current
            print('PASS across dates: unfinished goal remains unfinished')
        server=ThreadingHTTPServer(('127.0.0.1',0),pal.Handler)
        base='http://127.0.0.1:'+str(server.server_port)
        bg=threading.Thread(target=server.serve_forever,daemon=True);bg.start()
        try:
            thought=req(base,'/api/think',{})
            assert 'reply' in thought and thought['state']['activity']=='hobby',thought
            assert thought['state']['goal_step']==3,thought
            assert thought['state']['emotion']=='curious',thought
            state=req(base,'/api/state')['state']
            assert state['interest']=='练习画街角的小速写' and state['goal_step']==3,state
            assert state['goal_notes'][-1]=='记录了一条新的观察',state
            assert req(base,'/api/think',{}).get('reason')=='not_time'
            with pal.connect() as c:
                assert pal.get_state(c)['goal_step']==3
                assert pal.attempts_today(c,'thought')==1
            print('PASS autonomous mock AI: persists activity, emotion, objective, event, cooldown')
            # Mandatory work overrides flexible plan but doesn't erase it.
            class Weekday(TrueDateTime):
                @classmethod
                def now(cls,tz=None):return cls(2026,10,21,14,0,0)
            with patch.object(pal,'datetime',Weekday):
                with pal.connect() as c:
                    s=pal.get_state(c);s['date']='2026-10-21';pal.put_state(c,s)
                    assert pal.refresh(c)['activity']=='work'
            print('PASS work skeleton remains in place')
            # Casual sharing is allowed without a life event, even during work.
            with patch.object(pal,'datetime',Weekday):
                def prepare():
                    with pal.connect() as c:
                        s=pal.get_state(c);s.update(next_thought=0,last_share_at=0,share_count=0,quiet_until=0)
                        pal.put_state(c,s)
                prepare()
                payload={'reply':'如果书签也能记住读到哪就好了。','reply_kind':'casual','event':'','activity':'rest'}
                with patch.object(pal,'request_ai',return_value=(json.dumps(payload),{},'MOCK')):
                    shared=req(base,'/api/think',{})
                    assert shared['reply']==payload['reply'],shared
                    with pal.connect() as c:
                        assert pal.get_state(c)['recent_shares'][-1]['text']==payload['reply']
                        assert c.execute('SELECT text FROM messages ORDER BY id DESC LIMIT 1').fetchone()[0]==payload['reply']
                    prepare()
                    payload['reply']='';
                with patch.object(pal,'request_ai',return_value=(json.dumps(payload),{},'MOCK')):
                    assert req(base,'/api/think',{})['reply']==''
                prepare()
                payload.update(reply='我刚去散步了',reply_kind='event',event='散步')
                with patch.object(pal,'request_ai',return_value=(json.dumps(payload),{},'MOCK')):
                    assert req(base,'/api/think',{})['reply']==''
            print('PASS casual sharing without progress, silence, and unexecuted event blocked')
            with patch.object(pal,'datetime',Weekday), patch.dict(os.environ,DAILY_THOUGHT_LIMIT='12'):
                def generate(text,expects):
                    prepare()
                    data={'reply':text,'reply_kind':'casual','expects_response':expects,'event':''}
                    with patch.object(pal,'request_ai',return_value=(json.dumps(data),{},'MOCK')) as call:
                        result=req(base,'/api/think',{})
                        assert 'unanswered_proactive_question' in call.call_args.args[2]
                        prompt=call.call_args.args[2]
                        ctx=json.loads(prompt.split('角色状态与相关经历：',1)[1].splitlines()[0])
                        history=ctx['最近聊天']
                        assert len(history)<=6
                        assert {'role':'user','text':'昨天那杯冰沙','当地时间':TrueDateTime.fromtimestamp(yesterday).strftime('%Y-%m-%d %H:%M')} in history
                        return result
                with pal.connect() as c:
                    yesterday=int(pal.time.time())-86400
                    c.execute("INSERT INTO messages(at,role,text) VALUES(?,'user','昨天那杯冰沙')",(yesterday,))
                    s=pal.get_state(c)
                    s['recent_shares'].append({'at':yesterday,'text':'昨天的冷风'})
                    pal.put_state(c,s)
                assert generate('最近在忙什么',True)['reply']
                assert generate('搬家怎么样了？',False)['reply']==''
                assert generate('我现在想发会儿呆。',False)['reply']
                with pal.connect() as c:
                    c.execute('INSERT INTO messages(at,role,text) VALUES(?,?,?)',
                              (int(pal.time.time())-1300,'user','换个话题吧'))
                assert generate('今天在做什么',True)['reply']
                assert generate('我现在想发会儿呆。',False)['reply']==''
            print('PASS unanswered question blocks followups, allows sharing, resets on any user message')
            with patch.dict(os.environ,DAILY_THOUGHT_LIMIT='24'):
                learned='完成了青椒炒肉的调料配比最终化，达到了稳定复现的标准。'
                peeling='完成了西红柿去皮技巧的实践，优化了西红柿炒鸡蛋的口感处理。'
                with pal.connect() as c:
                    s=pal.get_state(c)
                    s.update(goal='学会一道便宜、好吃、稳定能复现的晚饭',goal_notes=[learned,peeling],goal_step=16)
                    pal.put_state(c,s)
                def decide(**choice):
                    prepare()
                    with patch.object(pal,'request_ai',return_value=(json.dumps(choice),{},'MOCK')):
                        return req(base,'/api/think',{})
                repeated=decide(goal_action='progress',goal_note=peeling,event='晚饭做了番茄炒蛋',
                                reply_kind='casual',reply='下雨的声音真好听。')
                assert repeated['state']['goal_step']==16 and repeated['reply']=='下雨的声音真好听。'
                assert decide(goal_action='complete',goal_note='尚未发生')['state']['goal_status']=='active'
                done=decide(goal_action='complete',goal_note=learned,new_goal='立刻研究新菜')['state']
                assert done['goal_status']=='idle' and not done['goal']
                assert decide(goal_action='hold')['state']['goal_status']=='idle'
                assert decide(goal_action='start',new_goal='画一张书店明信片')['state']['goal']=='画一张书店明信片'
                with pal.connect() as c:
                    assert c.execute("SELECT count(*) FROM memories WHERE text LIKE ?",('%'+learned+'%',)).fetchone()[0]==1
                print('PASS repeated practice, independent share, grounded completion, idle and restart')
            assert req(base,'/api/life-pause',{'paused':True})['paused']
            with patch.object(pal,'request_ai') as model:
                assert req(base,'/api/think',{})['reason']=='paused'
                assert req(base,'/api/state')['state']['life_paused']
                model.assert_not_called()
            assert req(base,'/api/chat',{'message':'你好'})['reply']
            req(base,'/api/life-pause',{'paused':False})
            resumed=req(base,'/api/state')['state']
            assert not resumed['life_paused'] and resumed['next_thought']>pal.time.time()
            print('PASS pause survives polling, skips AI, allows chat, resumes from now')
        finally:
            server.shutdown();server.server_close()
    os.environ.pop('PAL_MOCK_AI',None)
