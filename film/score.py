import json, os, numpy as np, subprocess
from scipy.io import wavfile
os.chdir(os.path.dirname(os.path.abspath(__file__)))
S=24000
lines=json.load(open('lines.json',encoding='utf-8'))
def stamp(t):
 m=round(t*1000)
 return f"00:{m//60000:02d}:{(m//1000)%60:02d},{m%1000:03d}"
out=np.zeros(S*165)
def add(a,x):
 i=round(S*a)
 out[i:i+len(x)]+=x[:len(out)-i]
def time(d):return np.arange(round(S*d))/S
def note(at,n,d,amp,pad=False):
 t=time(d);p=2*np.pi*440*2**((n-69)/12)*t
 env=(1-np.exp(-t/(.28 if pad else .006)))*np.exp(-t*(.42 if pad else 2.3))*np.minimum(1,(d-t)*6)
 add(at,amp*env*(np.sin(p)+.28*np.sin(p*2.003)+.14*np.sin(p*3)))
rng=np.random.default_rng(13)
for i in range(55):
 a=i*3
 chord=[[50,57,61,66,69],[45,52,57,61,64],[47,54,59,62,66],[43,50,57,59,62]][i%4]
 if 78<=a<84:continue
 for n in chord:note(a,n,4.6,.023,True)
 for j,k in enumerate([2,3,4,3,1,3,4,2]):
  if (a<15 or 78<a<96 or a>=153) and j%4:continue
  note(a+.375*j,chord[k]+12,1.7,.032 if j%2==0 else .016)
  note(a+.375*j+.56,chord[k]+12,1.3,.009)
 if 15<=a<153:
  for j in range(4):
   t=time(.31)
   add(a+j*.75,.061*np.sin(2*np.pi*(54*t+2*(1-np.exp(-t*48))))*np.exp(-t*19))
   t=time(.13);add(a+j*.75+.375,.009*rng.normal(size=len(t))*np.exp(-t*42))
for a,d in [(0,14),(78,7)]:
 t=time(d);add(a,.027*(np.sin(t*302)+np.sin(t*316)+.4*rng.normal(size=len(t)))*np.sin(np.pi*t/d))
 for b in np.arange(a,a+d,.57):
  for off in [0,.13]:
   t=time(.19);add(b+off,.04*np.exp(-t*35)*(rng.normal(size=len(t))+.7*np.sin(710*t)))
for a in [6.8,15,25,31,38,43,54,63,75,85,96,112,122,129,132.5,135,141,148,160]:
 note(a,81,.66,.051);note(a+.12,88,.82,.032)
for a in [14.6,47.6,62.6,95.6,147.6,159.6]:
 t=time(.85);add(a,.014*np.sin(np.pi*t/.85)**2*np.convolve(rng.normal(size=len(t)),np.ones(15)/4,'same'))
insert=101
cut=insert*S
out=np.concatenate([out[:cut],np.zeros(13*S),out[cut:]])
fade=np.linspace(1,0,S//8)
out[cut-len(fade):cut]*=fade
out[cut+13*S:cut+13*S+len(fade)]*=fade[::-1]
for j,chord in enumerate([[47,54,59,62],[43,50,57,59],[50,57,61,66],[45,52,57,61]]):
 for n in chord:note(101+j*3,n,4.4,.019,True)
 for k in range(8):note(101+j*3+k*.375,chord[k%4]+12,1.3,.021)
for tick in [.6,2.1,4.1,6.6,8.1,10.4]:note(101+tick,81,.58,.048)
timeline=[(i,a+13*(a>=insert),min(b,insert) if a<insert else b+13,s) for i,(a,b,s) in enumerate(lines)]
timeline.extend((len(lines)+j,a+insert,b+insert,s) for j,(a,b,s) in enumerate(json.load(open('aws-lines.json'))))
with open('Campus-Chalo.srt','w',encoding='utf8') as sub:
 for number,(i,a,b,s) in enumerate(sorted(timeline,key=lambda row:row[1]),1):
  sr,x=wavfile.read(f'build/{i}.wav');assert sr==S
  x=x.astype(float);x/=max(abs(x));r=len(x)/S/(b-a)
  if r>1:
   x=np.frombuffer(subprocess.run(['ffmpeg','-loglevel','error','-i',f'build/{i}.wav','-af',f'atempo={r*1.012}','-f','f32le','-'],capture_output=True,check=True).stdout,dtype='float32')
  x=x*(.132/np.sqrt(np.mean(x*x)))
  add(a,.88*np.tanh(x/.88))
  print(i,round(len(x)/S,2),round(r,2))
  sub.write(f'{number}\n{stamp(a)} --> {stamp(b)}\n{s}\n\n')
out[-S:]*=np.linspace(1,0,S)
wavfile.write('build/score.wav',S,(np.clip(out,-.99,.99)*32767).astype(np.int16))
