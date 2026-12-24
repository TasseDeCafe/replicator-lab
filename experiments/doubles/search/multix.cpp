// Batched local simulation of one or more slow gliders with real relative timing. Threads. Result = hash of settled p2 state.
#include <algorithm>
#include <cstdint>
#include <cstring>
#include <cstdlib>
#include <vector>
#include <thread>
#include <atomic>
#include <utility>
using Word=uint64_t;constexpr int size=4096,center=size/2,stride=size/64;using Grid=Word[size][stride];
struct Box{int left=stride,right=-1,top=size,bottom=-1;void include(int x,int y){left=std::min(left,x);right=std::max(right,x);top=std::min(top,y);bottom=std::max(bottom,y);}};
struct Count{Word low,high;};
static inline Count three(Word a,Word b,Word c){return{a^b^c,(a&b)|((a^b)&c)};}
static inline Count row(const Word*r,int k,bool mid){const Word c=r[k],l=(c<<1)|(k?r[k-1]>>63:0),h=(c>>1)|(k+1<stride?r[k+1]<<63:0);return three(l,mid?0:c,h);}
static inline Word life(const Grid&g,int y,int k){Count a=row(g[y-1],k,false),b=row(g[y],k,true),c=row(g[y+1],k,false),u=three(a.low,b.low,c.low);
  Word one=(a.high^b.high^c.high^u.high)&~(a.high&b.high)&~(c.high&u.high);return one&(u.low|g[y][k]);}
struct Sim{ Grid*g;Grid*bg=nullptr,*U=nullptr;bool track=false;int fixX=INT32_MIN;Box dirty; Sim(){g=(Grid*)calloc(2,sizeof(Grid));}~Sim(){free(g);free(bg);free(U);}
  void clear(){for(int p=0;p<2;p++)for(int y=dirty.top;y<=dirty.bottom;++y)std::fill(g[p][y]+dirty.left,g[p][y]+dirty.right+1,0);dirty=Box();}
  bool bad=false;int lim;
  void add(int x,int y){x+=center;y+=center;if(std::min({x,y,size-1-x,size-1-y})<lim+3){bad=true;return;}g[0][y][x/64]|=Word(1)<<(x%64);dirty.include(x/64,y);}
  // gliders: lane, ahead (ticks ahead of a phase-0 glider at reference); first glider ahead=phase
  // returns 0 unsettled, 1 ok; result at an even tick
  int run(const int*c,int n,const int*lane,const int*ahead,int k,int ticks){
    clear();bad=false;lim=ticks;int mx=-100000;for(int i=0;i<n;i++){add(c[2*i],c[2*i+1]);mx=std::max(mx,c[2*i]);}
    static const int T[4][5][2]={{{0,0},{1,0},{1,1},{2,-1},{2,1}},{{0,0},{0,1},{1,-1},{1,1},{2,1}},{{0,0},{0,1},{1,1},{1,2},{2,0}},{{0,0},{0,1},{0,2},{1,2},{2,1}}};
    // template check done in python (selftest)
    if(track){if(!bg){bg=(Grid*)malloc(2*sizeof(Grid));U=(Grid*)malloc(sizeof(Grid));}memset(bg,0,2*sizeof(Grid));memset(U,0,sizeof(Grid));memcpy(bg[0],g[0],sizeof(Grid));for(int y=dirty.top-1;y<=dirty.bottom+1;y++)for(int q=dirty.left-1;q<=dirty.right+1;q++)bg[1][y][q]=life(bg[0],y,q);}
    int X=(fixX>INT32_MIN?fixX:mx+45);int R0=2*X-lane[0]; // x-y of first at phase 0
    for(int i=0;i<k;i++){bool ok=false;for(int j=0;j<4&&!ok;j++){ // ahead = j - 2*(D-R0)
        int num=j-ahead[i];if(num&1)continue;int D=R0+num/2;int s=D+lane[i];if(s&1)continue;int x=s>>1,y=lane[i]-x;ok=true;for(auto&p:T[j])add(x+p[0],y+p[1]);}
      if(!ok)return 0;}
    if(bad)return -1;
    if(track)for(int y=0;y<size;y++)for(int q=0;q<stride;q++)U[0][y][q]|=g[0][y][q]^bg[0][y][q];
    Box act=dirty;--act.left;++act.right;
    int bl=0,bb=0,br=0,bt=0;if(k>1){int mnx=1e9,mxy=-1e9;for(int i=0;i<n;i++){mnx=std::min(mnx,c[2*i]);mxy=std::max(mxy,c[2*i+1]);}bl=(mnx-70+center)>>6;bb=mxy+70+center;br=dirty.right+1;bt=dirty.top-60;}
    for(int t=1;t<=ticks+2;++t){const auto&src=g[1-t%2];auto&dst=g[t%2];Box nx;
      for(int j=act.top-1;j<=act.bottom+1;++j)for(int q=act.left;q<=act.right;++q){Word v=life(src,j,q),d=v^dst[j][q];if(track)U[0][j][q]|=v^bg[t&1][j][q];if(!d)continue;dst[j][q]=v;dirty.include(q,j);nx.include(q,j);
          if((d&1)&&q)nx.left=std::min(nx.left,q-1);if((d>>63)&&q+1<stride)nx.right=std::max(nx.right,q+1);}
      if(t==1){nx.include(act.left,act.top);nx.include(act.right,act.bottom);}else if(nx.right<0)return 1;
      act=nx;if(k>1&&(act.left<bl||act.bottom>bb||act.right>br||act.top<bt))return 0;}
    return 0;}
  // near state c + gliders; the glider with index fi must leave untouched, the rest must turn c into t. board compared after a fixed time
  bool cross(const int*c,int n,const int*lane,const int*ahead,int k,const int*t,int tn,int fi,int ticks){
    clear();bad=false;lim=400;int mx=-100000;for(int i=0;i<n;i++){add(c[2*i],c[2*i+1]);mx=std::max(mx,c[2*i]);}
    static const int T[4][5][2]={{{0,0},{1,0},{1,1},{2,-1},{2,1}},{{0,0},{0,1},{1,-1},{1,1},{2,1}},{{0,0},{0,1},{1,1},{1,2},{2,0}},{{0,0},{0,1},{0,2},{1,2},{2,1}}};
    if(n==0)mx=0;int X=mx+45;int R0=2*X-lane[0];ticks&=~1;
    auto put=[&](int i,int ah,auto&&fn){for(int j=0;j<4;j++){int num=j-ah;if(num&1)continue;int D=R0+num/2;int s=D+lane[i];if(s&1)continue;int x=s>>1,y=lane[i]-x;for(auto&p:T[j])fn(x+p[0],y+p[1]);return true;}return false;};
    for(int i=0;i<k;i++)if(!put(i,ahead[i],[&](int x,int y){add(x,y);}))return false;if(bad)return false;
    Box act=dirty;--act.left;++act.right;
    for(int t0=1;t0<=ticks;++t0){const auto&src=g[1-t0%2];auto&dst=g[t0%2];Box nx;
      for(int j=act.top-1;j<=act.bottom+1;++j)for(int q=act.left;q<=act.right;++q){Word v=life(src,j,q),d=v^dst[j][q];if(!d)continue;dst[j][q]=v;dirty.include(q,j);nx.include(q,j);if((d&1)&&q)nx.left=std::min(nx.left,q-1);if((d>>63)&&q+1<stride)nx.right=std::max(nx.right,q+1);}
      if(t0==1){nx.include(act.left,act.top);nx.include(act.right,act.bottom);}else if(nx.right<0)return false;act=nx;}
    // compare
    std::vector<std::pair<int,int>> want;for(int i=0;i<tn;i++)want.push_back({t[2*i],t[2*i+1]});put(fi,ahead[fi]+ticks,[&](int x,int y){want.push_back({x,y});});
    size_t cnt=0;for(int j=dirty.top;j<=dirty.bottom;++j)for(int q=dirty.left;q<=dirty.right;++q)cnt+=__builtin_popcountll(g[0][j][q]);if(cnt!=want.size())return false;
    for(auto&p:want){int x=p.first+center,y=p.second+center;if(x<0||y<0||x>=size||y>=size||!(g[0][y][x/64]>>(x%64)&1))return false;}return true;}
  uint64_t hash(int&cnt){uint64_t h=0;cnt=0;for(int j=dirty.top;j<=dirty.bottom;++j)for(int q=dirty.left;q<=dirty.right;++q)for(Word b=g[0][j][q];b;b&=b-1){
      uint64_t v=(uint64_t)(q*64+__builtin_ctzll(b)-center+5000)*100003ull+(uint64_t)(j-center+5000);v*=0x9E3779B97F4A7C15ull;v^=v>>31;v*=0xBF58476D1CE4E5B9ull;v^=v>>29;h+=v*(v|1);cnt++;}return h;}
};
extern "C" {
// returns number of touched cells (ever different from background), written to out
int region(const int*c,int n,const int*lane,const int*ahead,int k,int ticks,int fixX,int*out,int cap){static Sim*S=new Sim();S->track=true;S->fixX=fixX;int r=S->run(c,n,lane,ahead,k,ticks);if(r!=1)return r==0?0:-1;int m=0;for(int j=0;j<size;++j)for(int q=0;q<stride;++q)for(Word b=S->U[0][j][q];b;b&=b-1){if(m>=cap)return -2;out[2*m]=q*64+__builtin_ctzll(b)-center;out[2*m+1]=j-center;m++;}return m;}
uint64_t hash_cells(const int*c,int n){uint64_t h=0;for(int i=0;i<n;i++){uint64_t v=(uint64_t)(c[2*i]+5000)*100003ull+(uint64_t)(c[2*i+1]+5000);v*=0x9E3779B97F4A7C15ull;v^=v>>31;v*=0xBF58476D1CE4E5B9ull;v^=v>>29;h+=v*(v|1);}return h;}
// jobs: state index, k gliders each (lane, ahead); out hash (0 = unsettled/err)
void batch(const int*cells,const int64_t*off,const int*jobs,int64_t nj,int k,int ticks,int threads,uint64_t*out){std::atomic<int64_t> w{0};std::vector<std::thread> th;
  for(int i=0;i<threads;i++)th.emplace_back([&]{Sim*S=new Sim();for(;;){int64_t a=w.fetch_add(64);if(a>=nj)break;for(int64_t j=a;j<std::min(nj,a+64);j++){const int*J=jobs+j*(1+2*k);int L[4],A[4];for(int q=0;q<k;q++){L[q]=J[1+2*q];A[q]=J[2+2*q];}
      int s=J[0];int r=S->run(cells+2*off[s],off[s+1]-off[s],L,A,k,ticks);if(r!=1){out[j]=r==0?0:1;continue;}int cnt;out[j]=S->hash(cnt);}}delete S;});
  for(auto&t:th)t.join();}
int one(const int*c,int n,const int*lane,const int*ahead,int k,int ticks,int*out,int cap){static Sim*S=new Sim();int r=S->run(c,n,lane,ahead,k,ticks);if(r!=1)return r==0?0:-1;int m=0;for(int j=S->dirty.top;j<=S->dirty.bottom;++j)for(int q=S->dirty.left;q<=S->dirty.right;++q)for(Word b=S->g[0][j][q];b;b&=b-1){if(m>=cap)return -2;out[2*m]=q*64+__builtin_ctzll(b)-center;out[2*m+1]=j-center;m++;}return m;}
}
