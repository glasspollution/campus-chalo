"""Run from the project root after the five shots and score are ready."""
import os, subprocess as sp
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)
segments=[('0',15),('15',51),('66',35),('165',13),('101',13),('votes',27),('141',24)]
for name,seconds in segments:
    output=sp.check_output(['ffprobe','-v','error','-show_entries','stream=nb_frames','-of','csv=p=0',f'build/{name}.mp4'])
    if int(output)!=30*seconds: raise RuntimeError('Check segment '+name)
Path('build/order.txt').write_text(''.join(f"file '{name}.mp4'\n" for name,_ in segments))
sp.run(['ffmpeg','-y','-loglevel','error','-f','concat','-safe','0','-i','build/order.txt','-i','build/score.wav','-c:v','copy','-c:a','aac','-ar','48000','-b:a','160k','-movflags','+faststart','-metadata','title=Campus Chalo | Back to campus, together.','Campus-Chalo.mp4'],check=True)
