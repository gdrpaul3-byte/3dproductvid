from image import *
setup=Setup()
frames=[]
for k in [14,18,19]:
    lens.chosen=k
    s=Insert(setup)
    pair=[]
    for i in [53,78]:
        im,stats=s.render(i)
        print(k,i,np.round(stats['rgb'],1),round(stats['S'],1),stats['visible'])
        cv2.imwrite(str(WORK/f'a{k}_{i}.png'),im)
        pair.append(im)
    frames.append(np.hstack(pair))
    del s
cv2.imwrite(str(OUT/'relax_v1_look_03.jpg'),cv2.resize(np.vstack(frames),(1408,1188),interpolation=cv2.INTER_AREA),[cv2.IMWRITE_JPEG_QUALITY,96])
