"""Local review reference used only for comparison and colour measurement."""
import subprocess
from pathlib import Path
import numpy as np
from atlas import OUT,CACHE
import cv2
FF=str(Path.home()/'.local/bin/ffmpeg')
def capture():
    for i in [430,600,990]:
        d=subprocess.check_output([FF,'-loglevel','error','-ss',str(i/30),'-i',str(OUT.parent/'review_chair/combo1/preview.mp4'),'-frames:v','1','-f','rawvideo','-pix_fmt','bgr24','pipe:1'])
        im=np.frombuffer(d,'uint8').reshape(540,960,3)
        cv2.imwrite(str(CACHE/f'combo{i}.png'),im)
        hsv=cv2.cvtColor(im,cv2.COLOR_BGR2HSV)
        print(i,im[:40,-40:].mean((0,1))[::-1],im[:40,:40].mean((0,1))[::-1])
        for lo in (42,62,78):
            mask=(hsv[:,:,0]>=122)&(hsv[:,:,0]<=156)&(hsv[:,:,1]>lo)&(hsv[:,:,2]>95)
            print(lo,mask.sum(),im[mask].mean(0)[::-1],hsv[mask].mean(0))
if __name__=='__main__':capture()
