import sys, subprocess, numpy as np
f=sys.argv[1]; W,H=384,216
raw=subprocess.run(['ffmpeg','-v','error','-i',f,'-vf',f'scale={W}:{H},format=gray','-f','rawvideo','-'],capture_output=True).stdout
fr=np.frombuffer(raw,np.uint8).reshape(-1,H,W).astype(np.float32)
def pc(a,b):
    wy=np.hanning(a.shape[0])[:,None]; wx=np.hanning(a.shape[1])[None,:]
    A=np.fft.fft2((a-a.mean())*wy*wx); B=np.fft.fft2((b-b.mean())*wy*wx)
    R=A*np.conj(B); R/=np.abs(R)+1e-6; r=np.fft.ifft2(R).real
    y,x=np.unravel_index(np.argmax(r),r.shape)
    # subpixel
    def sp(v,i,n):
        l=v[(i-1)%n]; c=v[i]; rr=v[(i+1)%n]; d=(l-2*c+rr); o=0 if abs(d)<1e-9 else 0.5*(l-rr)/d
        p=i+o; return p-n if p>n/2 else p
    return sp(r[:,x],y,r.shape[0]), sp(r[y,:],x,r.shape[1])
# 4 quadrant blocks centres
bl=[(0,H//2,0,W//2),(0,H//2,W//2,W),(H//2,H,0,W//2),(H//2,H,W//2,W)]
cx=np.array([-W/4,W/4,-W/4,W/4]); cy=np.array([-H/4,-H/4,H/4,H/4])
out=[]
for i in range(1,len(fr)):
    d=[pc(fr[i][a:b,c:e],fr[i-1][a:b,c:e]) for a,b,c,e in bl]
    dy=np.array([q[0] for q in d]); dx=np.array([q[1] for q in d])
    tx,ty=np.median(dx),np.median(dy)
    zoom=np.mean((dx-dx.mean())*cx+(dy-dy.mean())*cy)/np.mean(cx*cx+cy*cy)*100
    rot=np.mean((dy-dy.mean())*cx-(dx-dx.mean())*cy)/np.mean(cx*cx+cy*cy)*100
    out.append((tx,ty,zoom,rot))
o=np.array(out); k=np.ones(5)/5
sm=np.stack([np.convolve(o[:,j],k,'same') for j in range(4)],1)
fps=30
def rev(v,th):
    s=np.sign(np.where(np.abs(v)<th,0,v)); s=s[s!=0]; return int(np.sum(s[1:]!=s[:-1]))
print("sec  tx    ty    zoom% rot%  | jitter(px) rev_tx rev_ty rev_zoom")
for s in range(0,len(o),fps):
    seg=sm[s:s+fps]; rawseg=o[s:s+fps]
    jit=np.sqrt(np.mean((rawseg[:,:2]-seg[:,:2])**2))
    print(f"{s//fps:3d} {seg[:,0].sum():6.2f} {seg[:,1].sum():6.2f} {seg[:,2].sum():6.2f} {seg[:,3].sum():6.2f} | {jit:5.2f} {rev(seg[:,0],0.05)} {rev(seg[:,1],0.05)} {rev(seg[:,2],0.02)}")
