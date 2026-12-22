"""Read-only streaming diagnostics of the two chair edits in local frame numbers."""

import csv
import json

import cv2 as cv
import numpy as np

from camera_check import cameras, project, rocker
from film import OUT, plan, axis_angle, sample
from film_edit import reader


def caption(img, txt, x, y, size=.49, rgb=(239,238,239)):
    cv.putText(img, txt, (x, y), cv.FONT_HERSHEY_SIMPLEX, size, rgb, 1, cv.LINE_AA)


def profile():
    # Upper roller, outside crown only. Interpolate radial stations from
    # mechanism.roller. Stay on the illuminated side away from the cup.
    p = plan(531)
    x = np.array([-40,-38,-36,-34,-32,-30,-28,-26,-24,-22,-20,-18,-16])
    r = np.interp(x, [-40,-34,-25,-15], [69,73,75.2,74.3])[:, None]
    a = np.radians(np.arange(-5, 136))[None,:]
    local = np.stack([np.broadcast_to(x[:,None],(len(x),a.size)), r*np.cos(a),r*np.sin(a)],-1)
    rot = np.diag([-1.,1.,1.]) @ axis_angle(sample(p.source)[3:6])
    pts = (local*[.906,.965,.965]) @ rot.T + p.anchors[0]
    xyz = (pts-p.eye) @ p.basis.T
    return (xyz[...,:2]*[1,-1]*(960*p.distance/p.width)/(-xyz[...,2:])
            + [479.5,269.5] + p.shift / 2).astype(np.float32)


def rim_stats(values):
    # Only a 13x141 strip per instant is needed. Remove position-dependent
    # illumination, then measure correlation at offsets of either sign.
    a = np.array(values, dtype=np.float32)
    # Exclude the editorial dip (646-650) from the energy measurement.
    steady = a[:-5]
    val = {'mean_temporal_sd': float(steady.std(0).mean()),
           'p95_temporal_sd': float(np.percentile(steady.std(0),95))}
    a -= np.median(steady,axis=0)
    # The hub, overlay, skin silhouette and light cards are excluded.
    # Align one frame later by 0, +/-1 ... +/-14 degrees. Restrict to cruise.
    u = a[14:-15,:,17:-17]
    scores=[]
    for shift in range(-14,15):
        v = a[15:-14,:,17+shift:-17+shift]
        scores.append(float(np.mean(u*v)/np.sqrt(np.mean(u*u)*np.mean(v*v))))
    val.update(best_offset_deg=int(np.argmax(scores))-14,
               score={str(k):v for k,v in zip(range(-14,15),scores)})
    return val


def measure(stream, key, sheet, macro):
    j = 0 if key == 'r6' else 1
    bg = (187,216,129)
    xy = profile()
    old = None
    motion = []
    rows = {}
    times = [548,552,556,560,564,568]
    for i, img in enumerate(stream):
        assert img.shape == (540,960,3)
        if 531 <= i <= 650:
            gray = cv.cvtColor(img,cv.COLOR_BGR2GRAY)
            motion.append(cv.remap(gray,xy,None,cv.INTER_LINEAR))
            if i in times:
                x = 15 + times.index(i)*245
                y = 90 + 333*j
                caption(macro, f"{key.upper()}   f{i}", x,y-9,.48, bg if j else (240,240,240))
                macro[y:y+298,x:x+236] = img[120:418,383:619]
        if 75 <= i <= 94 or 185 <= i <= 205 or 798 <= i <= 845:
            g = cv.cvtColor(img, cv.COLOR_BGR2GRAY)
            if old is not None and i == old[0]+1:
                d = cv.absdiff(g,old[1])
                rows[i] = [float(g.mean()), float(d.mean()), float(d[380:,220:500].mean()),
                           float(d[390:,350:660].mean()),float(np.percentile(d,99.5))]
            old = (i,g)
        for n,start in enumerate([81,825]):
            if start<=i<start+10:
                x = 20 + (i-start)*156
                y = 110 + (n*2+j)*150
                x0 = [234,340][j]
                tile = img[389:540,x0:x0+316]
                sheet[y:y+74,x:x+152] = cv.resize(tile,(152,74),interpolation=cv.INTER_AREA)
                caption(sheet,f"{key.upper()}  f{i}",x,y-10,.47,bg if j else (240,240,240))
                caption(sheet,"%.2f   /   %.2f"%(rows[i][1],rows[i][2]),x,y+96,.42)
    assert i == 899 and len(motion)==120
    with (OUT/f'{key}_transition_luma.csv').open('w',newline='') as fp:
        w=csv.writer(fp)
        w.writerow(['frame','mean_luma','delta_y','lower_reference_delta','lower_new_delta','p99.5'])
        w.writerows([k,*row] for k,row in rows.items())
    ret={'rim':rim_stats(motion),
         'fade_max_gain':max(rows[k][0]-rows[k-1][0] for k in range(811,831)),
         'differences':rows}
    return ret


def main():
    sheet = np.full((704,1592,3), (26,21,18),np.uint8)
    macro = np.full((751,1494,3), (26,21,18),np.uint8)
    caption(sheet,"LOWER COVER    /   OPEN & RETURN    /    30 fps         mean absolute luma change: full frame  /  x220-499, y380-539",20,41,.66)
    caption(macro,"UPPER ROLLER   /   CROWN & SHOULDER    /    4 frames per step    /   960 x 540 clean",15,33,.62)
    report={}
    a,b=cameras()
    assert np.array_equal(a['anchors'][201:],b['anchors'][201:])
    for key, camera in zip(['r6','r7'],[a,b]):
        rec=measure(reader(OUT/f'preview_{key}_clean.mp4'),key,sheet,macro)
        rec['steady_kneading']=rocker(camera['anchors'][201:369])
        rec['initial_speed_r_lower_px']=np.linalg.norm(
            np.diff(project(camera,camera['anchors'][:,3])[189:202],axis=0),axis=1).tolist()
        rec['initial_speed_r_lower_mm']=np.linalg.norm(
            np.diff(camera['anchors'][189:202,3],axis=0),axis=1).tolist()
        rec['initial_speed_r_lower_mm']=[x*.43 for x in rec['initial_speed_r_lower_mm']]
        report[key]=rec
        print(key, rec['rim']['mean_temporal_sd'], rec['rim']['best_offset_deg'],
              rec['fade_max_gain'],rec['initial_speed_r_lower_px'])
    assert cv.imwrite(str(OUT/'cover_r7_compare.jpg'),sheet,[cv.IMWRITE_JPEG_QUALITY,96])
    assert cv.imwrite(str(OUT/'crown_r7_compare.jpg'),macro,[cv.IMWRITE_JPEG_QUALITY,97])
    (OUT/'review_r7.json').write_text(json.dumps(report,indent=2))


if __name__ == '__main__':
    main()
