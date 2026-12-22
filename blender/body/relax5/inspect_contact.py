from pathway import *
S=Setup()
for i in map(int,sys.argv[1:]):
    r=S.pose(i,True)
    print(i, [(round(a['dent_mm'],2),round(a['lip_mm'],2)) for a in crowns(S,i)],r['intersections'])
    p=S.parts['FJ2810']
    back=field([(p['v'],p['f'])])
    print('load',power(i),r['vin'],r['vout'])
    for k in (0,1):
        g='arm'+str(k)
        front=-field([((S.v[g]*[1,-1,1]).astype('f'),S.mesh[g]['f'])])
        u=front-back
        a=np.unravel_index(u.argmin(),u.shape)
        print(g,u.min(),a[1]*.25-160,a[0]*.25+750,'need',S.delta[a],front[a],back[a],S.seq[i][1][k*2].round(1))
