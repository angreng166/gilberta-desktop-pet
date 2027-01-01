"""Unity-only audio transport. Voice samples stay in the original Python TTS pipeline.

The PortAudio callback supplies a DAC-time anchor. The HTTP consumer and the
subtitle worker both read this same clock. No I/O or network work in the callback.
"""
from collections import deque
import json
import math
import queue
import threading
import time

import numpy as np
import sounddevice as sd
from streaming import StreamingSpeaker


def _vowels(audio, rate, step, rms):
    """Lightweight mouth-shape hints. Never used for text or audio timing."""
    # Four overlapping windows at 10 ms spacing. A broad-band estimate is
    # intentionally conservative on fricatives and quiet consonants.
    size = 4 * step
    padded = np.pad(audio, (step, (len(rms) + 3) * step - len(audio)))
    frames = np.lib.stride_tricks.sliding_window_view(padded, size)[::step][:len(rms)]
    energy = np.abs(np.fft.rfft(frames * np.hanning(size), axis=1)) ** 2
    f = np.fft.rfftfreq(size, 1. / rate)
    bands = [energy[:, (f >= low) & (f < high)].sum(1)
             for low, high in ((140, 550), (550, 1050), (1050, 1675),
                               (1675, 2300), (2300, 3500), (3500, 7600))]
    result = []
    stable = candidate = ''
    count = 0
    for volume, (bass, mid, round_, front, bright, noise) in zip(rms, zip(*bands)):
        low = bass + mid
        if volume < .012 or noise > low or low < 1e-6:
            result.append('')
            count, stable = 0, ''
            continue
        if bright > max(front, round_, .055 * low) and bass > mid:
            hint = 'I'
        elif front > max(round_, .07 * low):
            hint = 'E'
        elif mid > bass * .55:
            hint = 'A'
        elif round_ > max(front, bright, .09 * low):
            hint = 'O'
        elif bass > mid * 12 and bright + front < .008 * bass:
            hint = 'U'
        else:
            hint = 'A'
        count = count + 1 if hint == candidate else 1
        candidate = hint
        if count >= 4:
            stable = hint
        result.append(stable)
    return result


def _mandarin(text, rms, threshold, step_seconds, marks=None, aligned=None, used=None):
    """Match Mandarin syllables to local energy valleys, excluding silent gaps."""
    import re
    chars = re.sub(r'[\W_]', '', text or '')
    if not re.fullmatch(r'[一-鿿]{1,160}', chars):
        return None
    from pypinyin import lazy_pinyin, Style
    finals = lazy_pinyin(chars, style=Style.FINALS, strict=True)
    syllables = lazy_pinyin(chars)
    n = len(chars)
    if len(finals) != n or len(syllables) != n:
        return None
    active = np.flatnonzero(rms >= threshold)
    m = len(active)
    if m < n * 5 or m > n * 80:
        return None
    power = np.minimum(1., rms[active] / max(.001, np.percentile(rms[active], 80)))
    contour = np.convolve(power, [.25, .5, .25], mode='same')
    cuts = np.r_[0., contour[1:], 0.]
    cuts[1:m][np.diff(active) >= 3] = -.65
    # Global segmentation avoids assigning the same valley to two syllables.
    mean = m / n
    prev, cost, trace = np.array([0]), np.array([0.]), []
    for k in range(1, n):
        center = mean * k
        points = np.arange(max(k*4, int(center-mean*1.5)),
                           min(m-(n-k)*4, int(center+mean*1.5))+1)
        widths = points[:, None] - prev
        scores = cost + 1.55 * (widths/mean-1)**2
        scores[widths < 4] = np.inf
        best = scores.argmin(axis=1)
        cost = scores[np.arange(len(points)), best] + cuts[points] + .22*((points-center)/mean)**2
        trace.append((points,best))
        prev = points
    pos = int((cost + 1.55*((m-prev)/mean-1)**2).argmin())
    edges = [m]
    for points, best in reversed(trace):
        edges.append(int(points[pos]))
        pos = int(best[pos])
    edges.append(0)
    edges.reverse()
    # Map acoustic word boundaries to voiced samples only. Do not span quiet gaps.
    if aligned is not None and len(aligned)==n:
        pos=np.searchsorted(active,aligned[1:,0]/(1000*step_seconds))
        proposed=np.r_[0,pos,m]
        widths=np.diff(proposed)
        # A plosive can leave one or two active samples before the next
        # boundary. Borrow at most 20 ms locally, preserving all other marks.
        if (widths<3).sum()<=2 and np.min(widths)>=1:
            for k in np.flatnonzero(widths<3):
                need=3-(proposed[k+1]-proposed[k])
                if 0<need<=2:
                    if k+1<n and proposed[k+2]-proposed[k+1]>=3+need:
                        proposed[k+1]+=need
                    elif k and proposed[k]-proposed[k-1]>=3+need:
                        proposed[k]-=need
            widths=np.diff(proposed)
        if np.all(widths>=3) and np.max(widths)<=max(65,mean*3.8):
            edges=proposed.tolist()
            if used is not None: used.append(True)
        else:
            aligned=None
    result = ['N'] * len(rms)
    for j, final in enumerate(finals):
        span = active[edges[j]:edges[j+1]]
        if marks is not None and len(span):
            marks.append(int(round((span[0]-active[0])*step_seconds*1000)))
        final = final.replace('ü','v')
        shape = next((c.upper() for c in 'aoeiu' if c in final), 'U' if 'v' in final else 'E')
        if chars[j] in '嗯哼唔' and (j==0 or chars[j-1] in '嗯哼唔' or re.search(r'[，。？！、；\s][嗯哼唔]',text)):
            if chars[j]=='哼' and len(span)>=4:
                for index in span[:len(span)//4]:result[index]='E'
            continue
        if final.startswith('uo'):
            shape = 'O'
        if final in ('iou','iu'):
            shape = 'U'
        close = min(round(.035/step_seconds), len(span)//4) if syllables[j].startswith(('b','p','m')) else 0
        for index in span[close:]:
            result[index] = shape
    return result


class Clip:
    """One immutable sample buffer. Only cursor and epoch are written by PortAudio."""
    def __init__(self, audio, rate, emotion, text, visemes=None, align_budget=0):
        self.audio = np.ascontiguousarray(audio, dtype='float32').reshape(-1)
        self.rate = int(rate)
        self.text, self.emotion = text, emotion
        self.marks=[]
        self.alignment="estimate"
        preset=visemes.get("character_times") if isinstance(visemes,dict) else None
        if isinstance(visemes,dict):visemes=None
        self.cursor = self.seq = 0
        self.epoch = None
        self.step = max(1, self.rate // 100)
        self.underflows = 0
        self.duration = len(self.audio) / self.rate
        # Use sustained energy rather than the first nonzero sample. TTS buffers
        # commonly contain leading/trailing silence and low-level breath noise.
        padded = np.pad(self.audio, (0, (-len(self.audio)) % self.step))
        rms = np.sqrt(np.mean(padded.reshape(-1, self.step)**2, axis=1))
        threshold = max(.002, float(rms.max(initial=0)) * .028)
        voiced = np.flatnonzero(rms >= threshold)
        if len(voiced) < 2:
            self.length = 0
            self.lead = 0.
            return
        self.lead = int(voiced[0]) * self.step / self.rate
        end = min(self.duration, (int(voiced[-1]) + 1) * self.step / self.rate)
        self.length = max(1, round((end - self.lead) * 1000))
        # Preserve breaths. Only shorten a long, effectively silent tail.
        quiet=np.flatnonzero(rms>=.0003)
        last=(int(quiet[-1])+1)*self.step if len(quiet) else len(self.audio)
        if len(self.audio)-last>self.rate:
            self.audio=self.audio[:last+int(.28*self.rate)]
            self.duration=len(self.audio)/self.rate
            rms=rms[:(len(self.audio)+self.step-1)//self.step]
        self.reactions=[]
        if getattr(audio,'cue_timeline',None):
            try:
                from reaction_director import measure
                self.reactions=measure(self,audio,rms,threshold)
            except Exception as err:
                print('Voice timing fallback',type(err).__name__,flush=True)
        self.level = np.minimum(rms * 5., 1.).tolist()
        try:
            if visemes:
                self.vowels = [StreamingSpeaker._viseme_now(visemes, i * self.step / self.rate) or ''
                               for i in range(len(rms))]
            else:
                try:
                    aligned=preset
                    used=[]
                    if align_budget and aligned is None:
                        from word_alignment import align
                        aligned=align(self.audio,self.rate,text,align_budget)
                    self.vowels=None
                    if self.reactions:
                        try:
                            from reaction_director import local_mouth
                            self.vowels=local_mouth(self,rms,threshold,_mandarin,aligned)
                        except Exception as err:
                            print('Speech marks fallback',type(err).__name__,flush=True)
                    if not self.vowels:self.vowels = _mandarin(text, rms, threshold, self.step / self.rate,self.marks,aligned,used)
                    if used:
                        self.alignment="fa-zh"
                        bounds=np.asarray(aligned)
                        if bounds.shape==(len(self.marks),2):
                            self.syllable_ends=np.rint(bounds[:,1]-1000*self.lead).astype(int)
                except Exception:
                    self.vowels = None
                if not self.vowels:
                    self.vowels = _vowels(self.audio, self.rate, self.step, rms)
        except Exception:
            self.vowels = [''] * len(rms)  # volume-only lip sync still works

        # Two printable characters per 10 ms frame. Precompute outside the audio thread.
        self.mouth = ''.join(chr(33 + round(90 * level)) + (v if v in ('A','I','U','E','O','N') else '-')
                             for level, v in zip(self.level, self.vowels))

    @property
    def onset(self):
        return self.epoch + self.lead

    def sample(self, now):
        elapsed = math.floor((now - self.onset) * 1000)
        if elapsed < 0 or elapsed >= self.length:
            return elapsed, 0., ''
        i = max(0, min(len(self.level)-1, int((now-self.epoch)*self.rate/self.step)))
        return elapsed, self.level[i], self.vowels[i]


def _continuation_tail(clip):
    """Drop only excess digital silence before a queued continuation.
    Keep consonants, room noise and breath, as well as all preparation frames.
    Nothing is changed once a clip is visible to the audio callback.
    """
    nonzero=np.flatnonzero(clip.audio)
    if not len(nonzero):return
    # Respect the existing acoustic decay. Only adjust trailing all-zero PCM.
    # Pauses remain cancellable by the existing transport, never sleep in fill().
    end=clip.text.rstrip('”」 \n')
    pause=.100
    if end.endswith(('，','、',',','：',':')):pause=.071
    elif end.endswith(('……','…','...')):pause=.208
    elif end.endswith(('？','?','；')):pause=.158
    elif end.endswith(('。','！','!')):
        pause=.146 if clip.emotion in ('悲伤','温柔','平静','严肃') else .108
    natural=max(0.,(int(nonzero[-1])+1)/clip.rate-clip.lead-clip.length*.001)
    reserve=pause if pause==.100 else max(.052,pause-min(.078,natural))
    keep=int(nonzero[-1])+1+round(reserve*clip.rate)
    keep=((keep+clip.step-1)//clip.step)*clip.step
    if keep>=len(clip.audio):
        if pause<=.1 or keep==len(clip.audio):return
        # Preserve the active speech clock when a very dry decoder omits tail padding.
        keep=min(keep,((len(clip.audio)+clip.step-1)//clip.step+8)*clip.step)
        clip.audio=np.pad(clip.audio,(0,keep-len(clip.audio)))
        frames=keep//clip.step
        extra=max(0,frames-len(clip.level))
        clip.level.extend([0.]*extra);clip.vowels.extend(['']*extra)
        clip.mouth+='!-'*extra
        clip.duration=keep/clip.rate
        return
    clip.audio=clip.audio[:keep]
    clip.duration=keep/clip.rate
    frames=keep//clip.step
    clip.level=clip.level[:frames]
    clip.vowels=clip.vowels[:frames]
    clip.mouth=clip.mouth[:2*frames]


class Output:
    """Keep one output device open between clauses; gaps are silence, not cues."""
    def __init__(self, turn):
        self.turn = turn
        self.ready = deque()
        self.latency = 0.
        self.silent_check = getattr(turn,"silent_check",False)
        self.last_write = time.perf_counter()
        self.previous_end = None

    def fill(self, out, frames, stamp, status):
        out.fill(0.)
        if self.turn.cancel.is_set():
            raise sd.CallbackAbort
        if not self.ready:
            return
        now = time.perf_counter()
        self.last_write = now
        lag = stamp.outputBufferDacTime - stamp.currentTime
        # Some Windows host APIs have no DAC timestamp. In that case use the
        # actual latency reported by the stream, not the time of synthesis.
        dac = now + (lag if 0. < lag < 1. else self.latency)
        offset = 0
        while offset < frames and self.ready:
            clip = self.ready[0]
            if clip.epoch is None or (status.output_underflow and not offset):
                if clip.epoch is not None:
                    clip.underflows += 1
                elif self.previous_end is not None:
                    clip.queue_gap_ms = max(0,round((dac+offset/clip.rate-self.previous_end)*1000))
                clip.epoch = dac + (offset-clip.cursor) / clip.rate
            n = min(frames-offset, len(clip.audio)-clip.cursor)
            if not self.silent_check: out[offset:offset+n, 0] = clip.audio[clip.cursor:clip.cursor+n]
            clip.cursor += n
            offset += n
            if clip.cursor >= len(clip.audio):
                self.previous_end = dac + offset / clip.rate
                self.ready.popleft()


def aligned_clock(clip):
    import re
    if getattr(clip,'alignment','') not in ('fa-zh','cue+speech'):return
    text=re.sub(r'[\W_]', '', clip.text or '')
    marks=getattr(clip,'marks',None)
    if (not re.fullmatch('[一-鿿]{1,160}',text) or marks is None or len(text)!=len(marks)):return
    try:
        clock=[int(x) for x in marks]
    except (ValueError,TypeError,OverflowError):
        return
    if clock[0]<0 or clock[-1]>=clip.length or any(a>=b for a,b in zip(clock,clock[1:])):return
    return clock


def stage_clip(turn,clip,index):
    if not getattr(turn,'user_text','') or not turn.enabled:return
    try:
        from performance import resolve,anchor_time,add_change,opening_beat,budget_gestures
        beat=turn.beats[min(index,len(turn.beats)-1)] if turn.beats else ''
        if not beat and not getattr(turn,'plans',None) and not getattr(clip,'reactions',None):
            beat='平静轻'
        if beat and index<len(getattr(turn,'plans',())) and turn.plans[index][3] in (1,3):
            beat=opening_beat(beat,clip)
        cues=[]
        if beat:
            try:
                from emotion_flow import classify
                from mandarin_expression import scene_beat
                beat=scene_beat(turn.user_text,clip.text,beat)
                beat,cues=classify(turn.user_text,clip,beat)
            except Exception as exc:
                # No model file / older runtime: keep the existing plan.
                print("Optional emotion head:",type(exc).__name__,flush=True)
        from performance import recent
        previous=recent.copy()
        original=turn.beats[min(index,len(turn.beats)-1)] if turn.beats else beat
        timed=getattr(clip,'reactions',())
        # The same voice labels occur with and without interjections. Resolve
        # them after the emotion head, keeping the original for vocal colour.
        from performance import director_beat
        beat=director_beat(beat)
        from phrase_direction import local_plan
        story=bool(getattr(turn,'narration',''))
        plan=None
        if story and not timed:
            # Keep an authored contour. A neutral placeholder may still be
            # refined by a confident opening clause in the aligned speech.
            from spoken_arc import narrative_beat
            beat=narrative_beat(original,beat,cues,clip,turn)
            plan=local_plan(turn,index,clip,previous,beat)
            if plan is not None and plan['pick']:
                recent.append(plan['pick']);del recent[:-10]
        if plan is None:
            plan=resolve(turn,index,beat,clip.text,clip.length,reactions=timed)
        if (plan is not None and not plan.get('quiet') and not timed and not plan.get('pick')
                and index>0 and not story and index<len(getattr(turn,'plans',()) or ()) and
                (index>=getattr(turn,'line_start',999) or len(turn.plans)>2)):
            backup=local_plan(turn,index,clip,previous,plan['beat'])
            if backup and backup['pick']:
                plan=backup
                recent.append(plan['pick']);del recent[:-10]
        if plan is not None:
            try:
                from everyday_direction import adjust
                richer=adjust(plan,turn,clip,index,previous)
                if richer is not plan:
                    plan=richer
                    recent[:]=(list(previous)+[plan['pick']])[-10:]
            except Exception as exc:
                print('Scene selection fallback',type(exc).__name__,flush=True)
            if plan['phase']==1 and plan['pick']:
                plan['anchorMs']=anchor_time(turn,clip,index,plan['pick'])
            if plan['pick'] and (plan['phase']==1 or plan['pick']==608):
                hint=getattr(turn,'phrase_hint',None) if index==0 and len(turn.beats)==1 else None
                if not story or clip.length>=6700:
                    from reply_variety import day_question
                    if day_question(turn.user_text):
                        # “陪着你聊天” in a personal update is not an invitation
                        # for contact. Discard a mistaken comfort handoff before
                        # either the portrait or the motion timeline is built.
                        original_plan=plan.copy()
                        history_before=recent.copy()
                        add_change(plan,clip,turn.user_text,hint)
                        if any(plan.get(field) in (287,289) for field in ('pick','changePick','finalPick')):
                            plan=original_plan
                            recent[:]=history_before
                    else:
                        add_change(plan,clip,turn.user_text,hint)
                budget_gestures(plan,clip)
            elif not plan.get('quiet'):
                # A bow or victory pose may follow speech. Her face still
                # follows the voice while waiting for the body action.
                from performance import face_cues
                face_cues(plan,clip)
            if cues and not plan.get('quiet'):plan["emotionTrack"]=cues
            try:
                from voice_act import attach
                sequence=getattr(turn,'plans',()) or ()
                key=sequence[index][1] if index<len(sequence) else 0
                attach(plan,turn.user_text,clip,original,key)
            except Exception as exc:
                print('Voice portrait fallback',type(exc).__name__,flush=True)
        if timed:
            try:
                from reaction_director import apply
                plan=apply(turn,clip,index,plan,original,previous)
            except Exception as exc:print('Reaction fallback',type(exc).__name__,flush=True)
        if plan is not None:
            from speech_contract import verify,refine_cues
            if not timed and not plan.get('quiet'):
                # A missing optional feature or an invalid alignment must
                # never drop the already scheduled gesture or speech.
                checkpoint=recent.copy()
                try:
                    from spoken_arc import time_arc
                    refined=plan.copy()
                    time_arc(refined,turn,clip,story)
                    plan=refined
                except Exception as exc:
                    recent[:]=checkpoint
                    print('Clause timing fallback',type(exc).__name__,flush=True)
            try:
                from phrase_motion import arrange as arrange_motion
                next_plan,motion_reason=arrange_motion(plan,turn,clip,index,previous)
                if next_plan is not plan:
                    motion_ids=[next_plan.get(k) for k in ('pick','changePick','finalPick')]
                    motion_ids.extend(item['pick'] for item in next_plan.get('extraGestures',()))
                    recent[:]=(list(previous)+[k for k in motion_ids if k])[-10:]
                    plan=next_plan
                clip.motion_reason=motion_reason
            except Exception as exc:
                print('Gesture timeline fallback',type(exc).__name__,flush=True)
            verify(plan,turn,index,clip)
            if story and not timed and not plan.get('quiet') and getattr(turn,'bedtime',False):
                # Gentle narrator, not a distressed character. Use the line's
                # chosen portrait in place of a generic serious/sad voice hint.
                if original[:2] in ('安慰','困倦','思考') and plan.get('expression') in (49,36,60,63,76,77,78):
                    plan['voiceFace']=plan['expression']+1

            try:
                from everyday_direction import finish
                finish(plan,turn,clip,index,previous)
            except Exception as exc:
                print('Portrait selection fallback',type(exc).__name__,flush=True)
            # Absolute syllable onsets on the audible clock, excluding the
            # existing lead-in. Do not label estimated or mixed-language
            # time grids as aligned Mandarin. Unity keeps legacy anchors.
            clock=aligned_clock(clip)
            if clock:plan['wordClock']=clock
            clip.performance=plan
            try:refine_cues(plan,clip,turn)
            except (TypeError,ValueError,IndexError,AttributeError):pass
            lead=plan['leadMs']
        else:
            from acting import actor
            if not actor:return
            beat,tag,lead=actor.plan(turn.user_text,clip.text,beat,clip.length,index==0)
            if not tag:return
            clip.performance=dict(beat=beat,gesture=tag,leadMs=lead)
        if lead:
            frames=round(lead*.001*clip.rate/clip.step)
            samples=frames*clip.step
            clip.audio=np.pad(clip.audio,(samples,0))
            clip.duration=len(clip.audio)/clip.rate
            clip.lead+=samples/clip.rate
            clip.level=[0.]*frames+clip.level
            clip.vowels=['']*frames+clip.vowels
            clip.mouth='!N'*frames+clip.mouth
    except Exception as err:
        print('Director fallback',type(err).__name__,flush=True)

class Turn:
    def __init__(self, number, enabled):
        self.number = number
        self.enabled = enabled
        self.cancel = threading.Event()
        self.clip = None
        self.beats = ()
        self.part = -1
        # Estimated DAC finish of committed speech, in perf_counter seconds.
        self.audio_buffer_until = None
        self.done = False
        self.error = None


class DirectorAudio:
    """Own request cancellation, per-turn identity, and /state presentation."""
    def __init__(self, trace_path=None):
        self.enabled = True
        self.lock = threading.RLock()
        self.active = None
        self.turn_id = self.seq = self.generation = 0
        self.trace_path = trace_path

    def interrupt(self, jobs):
        with self.lock:
            if not self.enabled:
                return
            self.generation += 1
            while True:
                try:
                    jobs.get_nowait()
                except queue.Empty:
                    break
            if self.active and self.active.enabled and not self.active.done:
                self.active.cancel.set()

    def submit(self, jobs, path, text):
        with self.lock:
            if path == '/say':
                self.interrupt(jobs)
            jobs.put_nowait((path, text, self.generation))

    def begin(self, generation=None):
        with self.lock:
            # A new reply can replace a job between dequeue and begin.
            if generation is not None and generation != self.generation:
                return None
            self.turn_id += 1
            self.active = Turn(self.turn_id, self.enabled)
            return self.active

    def prepare(self, turn, clip):
        with self.lock:
            self.seq += 1
            clip.seq = self.seq
            turn.part = getattr(clip,'source_index',turn.part+1)
            turn.clip = clip

    def finish(self, turn):
        with self.lock:
            turn.done = True

    def snapshot(self, data, enabled, now=None):
        with self.lock:
            self.enabled = enabled
            turn = self.active if enabled else None
            status = dict(turn=0, seq=0, text='', emotion='', elapsedMs=0, durationMs=0,
                          speaking=False, interrupted=False, done=True)
            data['director'] = status
            if not turn or not turn.enabled:
                return
            cancelled = turn.cancel.is_set()
            status.update(turn=turn.number, done=turn.done or cancelled, interrupted=cancelled)
            clip = turn.clip
            if clip is None:
                return
            if now is None:
                now = time.perf_counter()
            elapsed, level, vowel = clip.sample(now)
            speaking = not status['done'] and 0 <= elapsed < clip.length
            if not status['done']:
                start = math.floor((now-clip.epoch)*clip.rate/clip.step)
                pad = min(20, max(0, -start))
                start = max(0, start)
                status['lips'] = ('!N'*pad + clip.mouth[2*start:2*(start+20-pad)]).ljust(40,'!')
            beats = turn.beats
            if beats and not cancelled:
                status['beat'] = beats[min(turn.part, len(beats)-1)]
            if not cancelled:status.update(getattr(clip,"performance",{}))
            status.update(seq=clip.seq, text=clip.text, emotion=clip.emotion,
                          elapsedMs=elapsed, durationMs=clip.length, speaking=speaking)
            data.update(level=round(level, 3) if speaking else 0., viseme=vowel if speaking else '',
                        speaking=speaking)

    def trace(self, turn, clip, announced):
        if self.trace_path is None:
            return
        try:
            with self.trace_path.open('a', encoding='utf8') as f:
                print(json.dumps(dict(turn=turn.number, seq=clip.seq,
                    onsetMs=round(getattr(clip,'first_onset',clip.onset)*1000), durationMs=clip.length,
                    announceErrorMs=round((announced-getattr(clip,'first_onset',clip.onset))*1000, 1),
                    peak=round(max(clip.level), 3), underflows=clip.underflows, alignment=clip.alignment,
                    queueGapMs=getattr(clip,'queue_gap_ms',0))), file=f)
        except Exception:
            pass

    def speaker(self, *args, **kwargs):
        turn = self.active
        if not turn or turn.done or not turn.enabled:
            return StreamingSpeaker(*args, **kwargs)
        return TimedSpeaker(self, turn, *args, **kwargs)


class TimedSpeaker(StreamingSpeaker):
    """Reuse the native TTS worker and its ordering; instrument only local audio."""
    def __init__(self, director, turn, *args, **kwargs):
        self.director, self.turn = director, turn
        if kwargs.get('aligner') is None and len(args)<5:
            from word_alignment import MandarinTimeline
            kwargs["aligner"]=MandarinTimeline()
        super().__init__(*args, **kwargs)

    def stop(self):
        # Do not drain queue sentinels. The existing worker consumes the pending
        # text without synthesizing and releases join() even during cancellation.
        self.turn.cancel.set()
        self.stop_evt.set()

    @staticmethod
    def _notify(callback, *args):
        # Lost captions/animation must not silence the device.
        if callback is not None:
            try:
                callback(*args)
            except Exception:
                pass

    def _head_start(self,clip,index,ready_at):
        # Let the next synthesis get ahead of the DAC if it is likely to
        # outlast a short opener. Only reserve time once per reply. Do not
        # add a second wait after an actual gap or a scripted preparation.
        if index or len(self.clauses)<2:return 0.
        first=max(.1,ready_at-getattr(self,'_submitted',ready_at))
        following=sum(c.isalnum() for c in self.clauses[1][1])
        chars=sum(c.isalnum() for c in self.clauses[0][1])
        scale=min(1.65,max(.7,(following+6)/(chars+6)))
        # A fixed prediction ceiling used to disable buffering altogether
        # on multi-second openers, even if synthesis ran slower than realtime.
        # Always count authored lead-in and device preparation toward the budget.
        # A ready successor releases this hold immediately in _play_loop.
        expected=first*scale+.12
        cap=min(1.15,max(.42,1.15-.27*max(0.,clip.duration-1.8)))
        budget=min(cap,max(0.,expected-clip.duration))
        return ready_at+budget if budget else 0.

    def say(self,text,emotion="默认"):
        if not self.clauses and (text or '').strip():
            self._submitted=time.perf_counter()
        super().say(text,emotion)

    def _open(self, rate, output):
        # The synthesizer and FA-ZH can both run while the first clause is
        # on the device. Reserve a little more time only for these overlaps.
        overlap=len(getattr(self.turn,'beats',()))>1 or len(self.clauses)>1
        # A callback sharing CPU time with the next local synthesis needs
        # room to tolerate brief scheduling stalls. Use the device clock
        # below, so the extra queue time is never added to the lip phase.
        initial=((0,.235) if overlap else
                 (0,.150) if getattr(self.turn,'user_text','') else (0,'low'))
        for attempt,(block,latency) in enumerate((initial,(max(1,int(rate*.03)),'high'))):
            stream = None
            try:
                stream = sd.OutputStream(samplerate=rate, channels=1, dtype='float32',
                                         blocksize=block, latency=latency, device=self.device,
                                         callback=output.fill)
                output.latency = float(stream.latency)
                stream.start()
                return stream
            except Exception:
                if stream is not None:
                    stream.close()
                if attempt:
                    raise

    def _play_loop(self):
        start = time.perf_counter()
        self.started_at = time.time()
        stream = None
        output = Output(self.turn)
        pending = deque()
        hold_until = 0.
        complete = False
        source_index = -1
        clock = None
        try:
            while not self.turn.cancel.is_set() and (not complete or pending):
                if not complete:
                    try:
                        item = self.audio_q.get(timeout=.007)
                    except queue.Empty:
                        item = ()
                    if item is None:
                        complete = True
                    elif item:
                        # The worker emits an item even on synthesis failure.
                        # A missing clause must not shift the remaining gestures.
                        source_index += 1
                        audio, sr, emo, text, visemes = item
                        if isinstance(audio, str):
                            self.turn.error = '语音合成失败'
                            continue
                        ready_at=time.perf_counter()
                        clip = Clip(audio, sr, emo, text, visemes)
                        if not clip.length:
                            self.turn.error = '没有检测到有效语音'
                            continue
                        if stream is None:
                            stream = self._open(clip.rate, output)
                        if abs(clip.rate-stream.samplerate) > max(1, clip.rate*.005):
                            self.turn.error = '语音采样率发生变化'
                            continue
                        if not pending:
                            output.last_write = time.perf_counter()
                        index=clip.source_index=source_index
                        if len(self.clauses)>index+1:_continuation_tail(clip)
                        stage_clip(self.turn,clip,index)
                        if not pending:
                            hold_until=self._head_start(clip,index,ready_at)
                        pending.append(clip)
                        # Supply the synthesis thread with a conservative queue
                        # deadline. Never count guessed future synthesis time.
                        now=time.perf_counter()
                        until=self.turn.audio_buffer_until or 0.
                        self.turn.audio_buffer_until=max(until,now+output.latency,hold_until)+clip.duration
                        if hold_until<=0:output.ready.append(clip)
                else:
                    self.turn.cancel.wait(.007)
                if hold_until and (complete or len(pending)>1 or time.perf_counter()>=hold_until):
                    output.ready.extend(pending)
                    hold_until=0.
                if stream is not None and not stream.active:
                    if not self.turn.cancel.is_set():
                        self.turn.error = '音频输出已停止'
                    break
                if not pending:
                    continue
                if time.perf_counter()-output.last_write > 3.:
                    self.turn.error = '音频设备没有响应'
                    break
                clip = pending[0]
                if clip.epoch is None:
                    continue
                now = time.perf_counter()
                # Replace the estimate with DAC time on start and recovery.
                # Keep this bookkeeping outside the real-time device callback.
                if clock!=(clip.source_index,clip.epoch):
                    clock=clip.source_index,clip.epoch
                    self.turn.audio_buffer_until=clip.epoch+sum(c.duration for c in pending)
                if not clip.seq:
                    self.director.prepare(self.turn, clip)
                if now >= clip.onset and not getattr(clip, 'announced', False):
                    clip.announced = True
                    if self.first_audio_at is None:
                        self.first_audio_at = max(.0001, clip.onset - start)
                    if not self.turn.cancel.is_set():
                        self._notify(self.on_clause, clip.text, clip.emotion)
                    clip.announced_at=now
                    clip.first_onset=clip.onset
                if self.on_level:
                    _, level, vowel = clip.sample(now)
                    self._notify(self.on_level, level, vowel)
                if clip.cursor == len(clip.audio) and now >= clip.epoch + clip.duration:
                    pending.popleft()
                    if hasattr(clip,'announced_at'):
                        # Underflows can occur long after the initial announcement.
                        self.director.trace(self.turn,clip,clip.announced_at)
        except Exception as e:
            self.turn.error = '音频输出异常 · ' + type(e).__name__
        finally:
            if self.turn.cancel.is_set() or self.turn.error:
                self.stop_evt.set()
            if stream is not None:
                try:
                    if self.turn.cancel.is_set() or self.turn.error or not hasattr(stream,'stop'):
                        stream.abort()
                    else:
                        stream.stop()
                finally:
                    stream.close()
            self._notify(self.on_level, 0., None)

