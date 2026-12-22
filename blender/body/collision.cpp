// Full triangle test after a refittable AABB hierarchy. Coordinates in mm.
#include <algorithm>
#include <cmath>
#include <vector>
#include <numeric>
using namespace std;
struct V {
    double x,y,z;
    V operator-(V b)const{return {x-b.x,y-b.y,z-b.z};}
    double dot(V b)const{return x*b.x+y*b.y+z*b.z;}
    V cross(V b)const{return {y*b.z-z*b.y,z*b.x-x*b.z,x*b.y-y*b.x};}
};
struct Box {
    float lo[3],hi[3];
    void load(const float*v,const int*f) {
        for(int j=0;j<3;++j) {
            auto a=v[3*f[0]+j],b=v[3*f[1]+j],c=v[3*f[2]+j];
            lo[j]=min({a,b,c});hi[j]=max({a,b,c});
        }
    }
    void add(const Box &b) {
        for(int j=0;j<3;j++){lo[j]=min(lo[j],b.lo[j]);hi[j]=max(hi[j],b.hi[j]);}
    }
    bool meets(const Box &b)const {
        for(int j=0;j<3;j++)if(lo[j]>b.hi[j]||hi[j]<b.lo[j])return false;
        return true;
    }
};
struct Tri{
    V p[3],e[3],n;
    Tri(const float*v,const int*f) {
        for(int i=0;i<3;i++){auto s=v+f[i]*3;p[i]={s[0],s[1],s[2]};}
        for(int i=0;i<3;i++)e[i]=p[(i+1)%3]-p[i];
        n=e[0].cross(e[1]);
    }
    bool hits(const Tri &b)const {
        auto sep=[&](V a) {
            double i=a.dot(p[0]),j=a.dot(p[1]),k=a.dot(p[2]),l=a.dot(b.p[0]),m=a.dot(b.p[1]),r=a.dot(b.p[2]);
            double eps=1e-8*sqrt(a.dot(a));
            return max({i,j,k})+eps<min({l,m,r})||max({l,m,r})+eps<min({i,j,k});
        };
        if(sep(n)||sep(b.n))return false;
        for(V i:e)for(V j:b.e)if(sep(i.cross(j)))return false;
        for(V i:e)if(sep(n.cross(i)))return false;
        for(V j:b.e)if(sep(b.n.cross(j)))return false;
        return true;
    }
};
struct Node {Box b;int start,end,l=-1,r=-1;};
struct Tree {
    vector<Node> nodes;
    vector<int> order;
    vector<Box> boxes;
    const int *f;const float*v;
    Tree(const float*vert,const int*faces,int n):order(n),boxes(n),f(faces),v(vert) {
        iota(order.begin(),order.end(),0);
        for(int i=0;i<n;i++)boxes[i].load(v,f+3*i);
        build(0,n);
    }
    int build(int a,int b){
        int i=nodes.size();
        Node n{boxes[order[a]],a,b};
        for(int j=a+1;j<b;j++)n.b.add(boxes[order[j]]);
        nodes.push_back(n);
        if(b-a>5){
            int d=0;for(int j=1;j<3;j++)if(n.b.hi[j]-n.b.lo[j]>n.b.hi[d]-n.b.lo[d])d=j;
            int mid=(a+b)/2;
            nth_element(order.begin()+a,order.begin()+mid,order.begin()+b,[&](int u,int w){
                return boxes[u].lo[d]+boxes[u].hi[d]<boxes[w].lo[d]+boxes[w].hi[d];});
            int l=build(a,mid),r=build(mid,b);nodes[i].l=l;nodes[i].r=r;
        }return i;
    }
    void update(const float*vert){
        v=vert;
        for(size_t i=0;i<order.size();i++)boxes[i].load(v,f+3*i);
        for(int i=int(nodes.size())-1;i>=0;i--){
            auto &n=nodes[i];if(n.l<0){
                n.b=boxes[order[n.start]];
                for(int j=n.start+1;j<n.end;j++)n.b.add(boxes[order[j]]);
            }else{n.b=nodes[n.l].b;n.b.add(nodes[n.r].b);}
        }
    }
    int overlap(const Tree &other,int u,int w)const{
        auto &a=nodes[u],&b=other.nodes[w];if(!a.b.meets(b.b))return 0;
        if(a.l>=0 && (b.l<0||a.end-a.start>b.end-b.start))
            return overlap(other,a.l,w)+overlap(other,a.r,w);
        if(b.l>=0)return overlap(other,u,b.l)+overlap(other,u,b.r);
        int count=0;
        for(int i=a.start;i<a.end;i++)for(int j=b.start;j<b.end;j++){
            int x=order[i],y=other.order[j];
            if(boxes[x].meets(other.boxes[y])&&Tri(v,f+3*x).hits(Tri(other.v,other.f+3*y)))count++;
        }
        return count;
    }
};
extern "C" Tree* makeTree(const float*v,const int*f,int n){return new Tree(v,f,n);}
extern "C" void refit(Tree*t,const float*v){t->update(v);}
extern "C" int check(Tree*a,Tree*b){return a->overlap(*b,0,0);}
extern "C" void release(Tree*t){delete t;}
