// CPU z buffer shared by posterior depth fields and supersampled X-ray passes.
// Input columns: screen x,y, depth (larger = nearer), reciprocal w, interpolants.
#include <cmath>
#include <algorithm>
using namespace std;
extern "C" void draw(int W,int H,int K,float* dst,float* v,int* faces,int nf){
 for(int j=0;j<nf;j++,faces+=3){
  float *a=v+faces[0]*(K+3), *b=v+faces[1]*(K+3), *c=v+faces[2]*(K+3);
  int x0=max(0,(int)ceilf(min({a[0],b[0],c[0]}))), x1=min(W-1,(int)floorf(max({a[0],b[0],c[0]})));
  int y0=max(0,(int)ceilf(min({a[1],b[1],c[1]}))), y1=min(H-1,(int)floorf(max({a[1],b[1],c[1]})));
  if(x0>x1||y0>y1)continue;
  float bx=b[0]-a[0],by=b[1]-a[1],cx=c[0]-a[0],cy=c[1]-a[1];
  float det=bx*cy-by*cx;
  if(fabsf(det)<1e-10f)continue;
  for(int y=y0;y<=y1;y++) for(int x=x0;x<=x1;x++){
   float u=((x-a[0])*cy-(y-a[1])*cx)/det, t=((y-a[1])*bx-(x-a[0])*by)/det, s=1-u-t;
   if(min({u,t,s})<-1e-6f)continue;
   s*=a[3];u*=b[3];t*=c[3];
   float inv=1/(s+u+t), z=(s*a[2]+u*b[2]+t*c[2])*inv;
   float* p=dst+(y*W+x)*K;
   if(z<=p[0]) continue;
   p[0]=z;
   for(int k=1;k<K;k++)p[k]=(s*a[k+3]+u*b[k+3]+t*c[k+3])*inv;
  }
 }
}
