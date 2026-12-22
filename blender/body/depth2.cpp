// Retain the first surface of each translucent material group.
// Each input pixel is [camera Z (negative), premultiplied R G B, opacity].
// rank[i][p] is the actual order at which surface i entered alpha-over.
#include <cstdint>
extern "C" void resolve(int n,int k,float** layers,float* bg,float* rgb,uint8_t* rank) {
    for(int p=0;p<n;p++){
        int order[16],count=0;
        for(int j=0;j<k;j++){
            const float *l=layers[j]+p*5;
            if(l[0]<-1e4f)continue;
            int a=count++;
            while(a>0 && layers[order[a-1]][5*p]<l[0]){
                order[a]=order[a-1];
                --a;
            }
            order[a]=j;
        }
        float sum[3]={},t=1;
        for(int r=0;r<count;r++){
            int j=order[r];
            rank[p*k+j]=r+1;
            auto l=layers[j]+p*5;
            for(int d=0;d<3;d++)sum[d]+=t*l[1+d];
            t*=1.f-l[4];
        }
        for(int d=0;d<3;d++)rgb[p*3+d]=sum[d]+t*bg[p*3+d];
    }
}
