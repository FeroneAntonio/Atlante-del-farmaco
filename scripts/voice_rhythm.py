"""Ritmo leggibile: riduce solo pause lunghe e cambia tempo senza alzare il timbro."""
import io
import subprocess
import numpy as np
import soundfile as sf


def compact_pauses(audio,rate,threshold=0.0015,max_pause=0.30,minimum_pause=0.52):
    values=np.asarray(audio,dtype=np.float32)
    if values.ndim!=1 or not len(values):
        raise ValueError('Audio mono non vuoto richiesto')
    block=max(1,int(rate*0.01)); padded=np.pad(values,(0,(-len(values))%block))
    rms=np.sqrt(np.mean(padded.reshape(-1,block)**2,axis=1))
    quiet=rms<threshold
    voiced=np.flatnonzero(~quiet)
    if not len(voiced):return values
    # Mantiene almeno 80 ms alle estremità, non taglia il parlato.
    begin=max(0,int(voiced[0]*block-rate*0.08));end=min(len(values),int((voiced[-1]+1)*block+rate*0.08))
    result=[];cursor=begin
    changes=np.diff(np.r_[False,quiet,False].astype(np.int8));starts=np.flatnonzero(changes==1)*block;ends=np.flatnonzero(changes==-1)*block
    for start,stop in zip(starts,ends):
        start=max(begin,start);stop=min(end,stop)
        if stop-start>=rate*minimum_pause:
            keep=int(rate*max_pause);half=keep//2
            result.extend([values[cursor:start+half],values[stop-(keep-half):stop]])
            cursor=stop
    result.append(values[cursor:end])
    return np.concatenate(result).astype(np.float32)


def natural_rhythm(audio,rate,pace=1.12):
    if not 1<=pace<=1.25:raise ValueError('Ritmo fuori intervallo')
    original=np.asarray(audio,dtype=np.float32)
    compact=compact_pauses(original,rate)
    if pace==1:return compact
    source=io.BytesIO();sf.write(source,compact,rate,format='WAV',subtype='PCM_16')
    result=subprocess.run(['/usr/bin/ffmpeg','-hide_banner','-loglevel','error','-i','pipe:0','-af',f'atempo={pace:.4f}','-f','wav','-ac','1','-ar',str(rate),'pipe:1'],input=source.getvalue(),stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=12,check=True)
    output,sr=sf.read(io.BytesIO(result.stdout),dtype='float32')
    if sr!=rate or not len(output) or not np.isfinite(output).all():raise ValueError('Conversione ritmo non valida')
    return output
