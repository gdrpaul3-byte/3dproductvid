"""Local delivery checks. Invoke with Blender's bundled python3.13 and ffmpeg on PATH."""
import subprocess as sp
import json, struct, re
from pathlib import Path
import numpy as np
D=Path(__file__).parent.resolve()
O=D.parent/'out'/'daesung-heatpump'
Q=O/'qc_v3'
V=D/'heatpump_principle_v3_6s.mp4'
def boxes(data,start,end):
    while start+8<=end:
        n,k=struct.unpack_from('>I4s',data,start)
        if n==1:
            n=struct.unpack_from('>Q',data,start+8)[0];pad=16
        else:pad=8
        if not n:n=end-start
        assert n>=pad and n<=end-start
        yield k.decode('latin1'),start+pad,start+n
        if k in (b'moov',b'trak',b'mdia',b'minf',b'stbl'):
            yield from boxes(data,start+pad,start+n)
        start+=n
def verify():
    data=V.read_bytes()
    tracks=[];results={}
    for k,a,b in boxes(data,0,len(data)):
        if k=='hdlr':tracks.append(data[a+8:a+12].decode())
        if k=='mdhd':
            assert data[a]==0
            scale,duration=struct.unpack_from('>II',data,a+12)
        if k=='stts':
            n=struct.unpack_from('>I',data,a+4)[0]
            stts=[struct.unpack_from('>II',data,a+8+i*8) for i in range(n)]
        if k=='stsz':count=struct.unpack_from('>I',data,a+8)[0]
        if k=='stsd':
            fmt=data[a+12:a+16].decode()
            w,h=struct.unpack_from('>HH',data,a+40)
            col=data.index(b'colrnclx',a,b)+8
            levels=struct.unpack_from('>HHHB',data,col)
    assert tracks==['vide'] and count==144 and len(stts)==1 and stts[0][0]==144 and stts[0][1]*24==scale
    print("Movie header",duration,scale,fmt,w,h,levels,stts,tracks)
    assert duration==6*scale and fmt=='avc1' and (w,h)==(1920,1080) and levels==(1,1,1,0)
    assert b'crf=10.0' in data
    info=sp.run(['ffmpeg','-hide_banner','-nostats','-i',str(V),'-f','null','-'],capture_output=True,check=True,text=True).stderr
    assert 'yuv420p(tv, bt709' in info and '24 fps' in info and 'Audio:' not in info
    header=sp.run(['ffmpeg','-hide_banner','-i',str(V),'-frames:v','1','-c','copy','-bsf:v','trace_headers','-f','null','-'],
                  capture_output=True,text=True,check=True).stderr
    for field,value in [('colour_primaries',1),('transfer_characteristics',1),('matrix_coefficients',1),
                        ('video_full_range_flag',0),('chroma_format_idc',1),('bit_depth_luma_minus8',0)]:
        assert re.search(r'\b'+field+r'\s+[01]+ = '+str(value)+r'\b',header)
    (Q/'decode.log').write_text(info)
    return dict(video=fmt,size=[w,h],media_timescale=scale,duration_ticks=duration,stts=stts,tracks=tracks,frames=count,seconds=duration/scale,CRF=10,colour_nclx=levels)
def feed(cmd):
    # Full-range 8-bit luma. Use the same BT.709 matrix on PNG and decoded movie.
    with sp.Popen(['ffmpeg','-hide_banner','-loglevel','error','-threads','3']+cmd+['-vf','scale=in_color_matrix=bt709:out_color_matrix=bt709:out_range=full,format=gray','-pix_fmt','gray','-f','rawvideo','-'],stdout=sp.PIPE) as p:
        while True:
            block=p.stdout.read(1920*1080)
            if not block:break
            yield np.frombuffer(block,dtype=np.uint8).reshape(1080,1920)
        assert p.wait()==0
def temporal(cmd):
    # Static surface ROIs. No motion compensation for airborne snow, so it is included.
    rois={'gable':[1160,206,1448,274],'panel':[589,684,669,790],
          'right_wall':[1507,382,1595,530],'snow':[748,953,1076,1049],
          'rotor':[395,704,523,812]}
    stats={k:[] for k in rois}
    prev=None;last={};full=[];frames=0
    for f,g in enumerate(feed(cmd),1):
        frames=f
        if prev is not None:
            d=g.astype('i2')-prev;full.append(float(np.mean(np.abs(d))))
            for k,(x,y,r,b) in rois.items():
                if k in ('rotor','panel') and f>41:continue
                if k=='right_wall' and f>102:continue
                delta=d[y:b,x:r].astype('f')
                # Median temporal change removes a uniform exposure ramp.
                err=delta-np.median(delta)
                residual=err-last.get(k,err);last[k]=err
                stats[k].append([float(np.mean(np.abs(delta))),float(np.mean(np.abs(err))),
                                 float(np.mean(np.abs(residual))*.5),float(np.mean(np.abs(err)>3)*100)])
        prev=g
    assert frames==144
    out={}
    for k,values in stats.items():
        a=np.array(values)
        out[k]={'region_xyxy':rois[k],'pairs':len(a),'mean_abs_delta':a[:,0].mean(),
                'max_mean_abs_delta':a[:,0].max(),'mean_abs_residual':a[:,1].mean(),
                'mean_abs_2nd_diff_halved':a[1:,2].mean(),'mean_percent_over_3':a[:,3].mean()}
    out['global']={'mean_abs_delta':np.mean(full),'peak':max(full),'to_frame':int(np.argmax(full))+2,'pairs':len(full)}
    return out
def safety():
    # The blue background and snow share hues with the diagram. Only register bright
    # saturated cyan, and verify geometric bounds independently in projection.json.
    raw=sp.check_output(['ffmpeg','-v','error','-i',str(V),'-vf',
        "select='eq(n,0)+eq(n,12)+eq(n,143)',scale=in_color_matrix=bt709:out_range=full,format=rgb24",
        '-fps_mode','vfr','-f','rawvideo','-'])
    frames=np.frombuffer(raw,dtype=np.uint8).reshape(3,1080,1920,3)
    result={}
    for frame,img in zip((1,13,144),frames):
        r,g,b=[img[:,:,i].astype('f') for i in range(3)]
        lum=.2126*r+.7152*g+.0722*b
        orange=(r>175)&(r-g>32)&(r-b>70)
        cyan=(b>207)&(b-r>82)&(g>135)
        view={}
        for name,(i,j,m,n) in {'lower':[0,930,1920,1080],'upper':[0,0,420,140]}.items():
            sl=np.s_[j:n,i:m]
            view[name]={'mean_y':round(float(lum[sl].mean()),2),
                        'p99_y':round(float(np.quantile(lum[sl],.99)),2),
                        'orange_count':int(orange[sl].sum()),'cyan_count':int(cyan[sl].sum())}
        for k,mask in [('orange',orange),('cyan_left',cyan[:,:650])]:
            ys,xs=np.where(mask)
            view[k]=[int(xs.min()),int(ys.min()),int(xs.max()),int(ys.max())] if len(ys)>0 else []
        view['wall_luma_p99']=round(float(np.percentile(lum[400:580,1511:1586],99)),2)
        view['clipped_wall_255']=int(np.all(img[400:580,1511:1586]==255,axis=2).sum())
        result[frame]=view
    (Q/'safe_pixels.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result)

def rgb_frames(cmd, filt=''):
    with sp.Popen(['ffmpeg','-loglevel','error','-threads','3']+cmd+['-vf',filt+
            'scale=in_color_matrix=bt709:out_range=full,format=rgb24','-fps_mode','vfr','-f','rawvideo','-'],stdout=sp.PIPE) as decoder:
        while True:
            block=decoder.stdout.read(1920*1080*3)
            if not block:break
            yield np.frombuffer(block,dtype=np.uint8).reshape(1080,1920,3)
        assert decoder.wait()==0
def mean_linear(img):
    a=img.astype('f')/255
    return float((np.where(a<.04045,a/12.92,((a+.055)/1.055)**2.4)@np.array([.2126,.7152,.0722],dtype='f')).mean())
def metrics(cmd):
    cols={};widths={};static=None;static_delta=0
    for frame,img in enumerate(rgb_frames(cmd),1):
        def add(key,x):cols.setdefault(key,[]).append(x)
        def luma(x,y,r,b):
            roi=img[y:b,x:r].astype('f')
            return (roi[:,:,0]*.2126+roi[:,:,1]*.7152+roi[:,:,2]*.0722)
        if 31<=frame<=42:add('fan',luma(395,704,523,800))
        if frame<=49:add('air',luma(10,312,311,601))
        if 46<=frame<=57:
            c=img[275:599,:469].astype('f');w=np.clip((c[:,:,2]-c[:,:,0]-67)/83,0,1)*np.clip((c[:,:,1]-85)/57,0,1)
            add('tail_area',round(float(w.sum()),2))
            add('tail_x',round(float(np.sum(w*np.arange(w.shape[1]))/max(.01,w.sum())),1))
        if frame<=104:
            # Warm-up starts after this range. Test the whole opening for moving flakes.
            crop=img[338:707,922:1697].astype('i2')
            if static is None:static=crop.copy()
            static_delta=max(static_delta,int(np.abs(crop-static).max()))
        if frame==92:floor_reference=img[765:799,:,0].astype('f')
        if 98<=frame<=102:
            d=img[765:799,:,0].astype('f')-floor_reference
            widths[frame]={}
            for x in [818,855,884,915,946,972,991]:
                col=d[:,x];peak=col.max()
                widths[frame][x]=int(np.count_nonzero(col>peak*.5)) if peak>35 else None
        if frame<=104 and frame%4==1:add('cold_room',mean_linear(img[343:733,920:1680]))
        add('lamp',img[363:455,1290:1426].max(axis=(0,1)))
        add('neon_shade',img[365:416,1310:1411].max(axis=(0,1)))
        add('speck',int((img[435:461,455:511,0].astype('i2')-img[435:461,455:511,2]).max()))
        add('wall',float(luma(1507,382,1595,530).mean()))
        for zone,sample in [('logo',img[:140,:420]),('subs',img[930:])]:
            r,g,b=np.moveaxis(sample.astype('i2'),-1,0)
            add(zone,int((((r>175)&(r-g>32)&(r-b>70))|((b>207)&(b-r>82)&(g>135))).sum()))
    assert frame==144
    out={}
    for key in ('fan','air'):
        y=np.stack(cols[key]);r={}
        for lag in (1,2,3,4,5):
            diff=np.abs(y[lag:]-y[:-lag])
            r['lag%d'%lag]=round(float(diff.mean()),5)
            if lag==1:
                r['p99']=round(float(np.percentile(diff,99)),3)
                r['over30_percent']=round(float((diff>30).mean()*100),4)
        r['ratio_3_to_1']=round(r['lag3']/r['lag1'],4)
        out[key]=r
    for k in ('lamp','neon_shade'):
        out[k]=np.max(cols[k],axis=0).tolist()
    for k in ('logo','subs','speck'):out[k]=max(cols[k])
    out['widths_px']=widths
    out['static_max_delta']=static_delta
    out['room_Y']=np.mean(cols['cold_room'])
    out['wall']=np.array(cols['wall'])
    out['tail_mass_f46_57']=cols['tail_area'];out['tail_x_f46_57']=cols['tail_x']
    return out
def wall_increment(mov, png):
    # Compare coded Y' to the precise 8-bit Y' the encoder received, before RGB round-trip.
    def series(inputs, prep):
        filters = "select='between(n,114,129)',"+prep+"extractplanes=y,crop=88:148:1507:382"
        raw=sp.check_output(['ffmpeg','-v','error','-threads','3']+inputs+
             ['-vf',filters,'-fps_mode','vfr','-pix_fmt','gray','-f','rawvideo','-'])
        return np.frombuffer(raw,dtype=np.uint8).reshape(16,148,88).mean(axis=(1,2))*(255/219)
    err=series(['-i',str(mov)],'')-series(png,'scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p,')
    diff=np.diff(err)
    return dict(frames=[115,130],roi_xywh=[1507,382,88,148],
                period4_amplitude=float(2*abs(np.fft.rfft(err)[4])/len(err)),
                max_increment_error=float(abs(diff).max()),mean_abs_increment_error=float(abs(diff).mean()))
def compare():
    result={}
    for v in ['v2','v3']:
        mov=D/('heatpump_principle_'+v+'_6s.mp4')
        png=['-framerate','24','-start_number','1','-i',str(O/('png_'+v)/'f%04d.png')]
        mp=metrics(['-i',str(mov)])
        source=metrics(png)
        # Difference between decoded and PNG wall means. Remove slow DC error,
        # then evaluate the period-4 Fourier component over exactly 4 cycles.
        residual=(mp.pop('wall')-source.pop('wall'))[114:130]
        amp=2*abs(np.fft.rfft(residual)[4])/len(residual)
        result[v]=dict(movie=mp,png=source,coded_wall=wall_increment(mov,png),wall_period4_amplitude=round(float(amp),5),
                     wall_error_absolute_max=round(float(np.abs(residual).max()),5))
    result['relative_room_Y']=result['v3']['movie']['room_Y']/result['v2']['movie']['room_Y']
    return result
if __name__=='__main__':
    safety()
    files=sorted((O/'png_v3').glob('*.png'))
    assert [x.name for x in files]==['f%04d.png'%i for i in range(1,145)]
    result={'mp4':verify(),'motion':temporal(['-i',str(V)]),'comparison':compare()}
    report=json.dumps(result,indent=2)
    print(report);(Q/'metrics.json').write_text(report+'\n')
    cmp=result['comparison']
    assert .35<=cmp['relative_room_Y']<=.45
    for mode in ['movie','png']:
        v=cmp['v3'][mode]
        assert max(v['lamp'])<240 and max(v['neon_shade'])<240
        assert v['fan']['ratio_3_to_1']>1
        assert v['air']['lag1']<cmp['v2'][mode]['air']['lag1']
    assert json.loads((Q/'projection.json').read_text())['pad'][3]<=910
