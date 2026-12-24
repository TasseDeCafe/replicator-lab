// Simulated annealing over construction order, arrival choice and detours; recipe choice is exact (DP).
// usage: beam sec.txt recipes.txt frontier.txt beamN threads window lambda out.json [prices.txt] [bans.txt]
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <cstring>
#include <vector>
#include <string>
#include <algorithm>
#include <unordered_map>
#include <unordered_set>
#include <map>
#include <set>
#include <array>
#include <mutex>
#include <thread>
#include <atomic>
#include <memory>
#include <fstream>
#include <sstream>
#include <iostream>
#include <chrono>
#include "multix.cpp"
using u64=uint64_t;using std::vector;
struct RW{int i;u64 m,e,o;};struct DW{int i;u64 e,o;};
struct Gl{int l,p,t;};
struct Step{vector<Gl> g;vector<RW> R;vector<DW> D;};
struct Macro{int a,b;vector<Step> st;vector<int> ops;u64 mk[8];};static vector<int> pos,orig;static inline bool ov(const u64*x,const u64*y){for(int i=0;i<8;i++)if(x[i]&y[i])return true;return false;}
struct Rec{int cost,st,fr,n,dpar,p1,dl,p2,dt,id;}; // p: 1=even flag. single: dl=9999
static int n,W,H,X0,Y0,FX,origin,LIM;static int exI,exL,exP;static vector<u64> E0,O0,E1,O1;static vector<Macro> M;static vector<vector<int>> byop;
static vector<Rec> S,DR;static vector<int> sidx[2][2];static vector<int> didx[2][2][2][160]; // dpar(lane rel origin), p1,p2,dl+80
static int swimE[8][1024],swimC[8][1024];
struct Fr{int ready,spent,size;int trail;};
struct Trail{int parent;int m1;short s1,s2;int m2;int rec;int ready,start;};
struct Node{vector<u64> P;u64 mask[8];int prog[2];int lev;vector<Fr> F;std::mutex mx;double score;};
static inline bool bit(const u64*m,int i){return m[i>>6]>>(i&63)&1;}
static u64 mixh(u64 h,u64 v){h^=v;h*=0x9E3779B97F4A7C15ull;h^=h>>29;h*=0xBF58476D1CE4E5B9ull;h^=h>>32;return h;}
static inline bool match(const vector<u64>&P,const Step&s){const u64*e=P.data(),*o=e+W*H;for(auto&r:s.R)if((e[r.i]&r.m)!=r.e||(o[r.i]&r.m)!=r.o)return false;return true;}
static inline void apply(vector<u64>&P,const Step&s){u64*e=P.data(),*o=e+W*H;for(auto&d:s.D){e[d.i]^=d.e;o[d.i]^=d.o;}}
constexpr int SH=1024;struct Shard2{std::mutex m;std::unordered_map<u64,std::unique_ptr<Node>> h;};
static vector<vector<Shard2>> lev;
static vector<vector<Trail>> trails;static std::mutex tmx;
struct Anti{int m;vector<std::pair<int,u64>> k;};static vector<vector<Anti>> anti; // per op: macros covering it, later ops touching its region with hash
static vector<vector<Anti>> antiS; // per macro and step: later ops touching the region of the remaining steps
static bool dead(const Node&N){int hi=-1,lo=0;for(int w=7;w>=0;w--)if(N.mask[w]){hi=w*64+63-__builtin_clzll(N.mask[w]);break;}while(lo<n&&bit(N.mask,lo))lo++;
  u64 m2[8];memcpy(m2,N.mask,64);for(int q:N.prog)if(q>=0)for(int k:M[q/4].ops)m2[k>>6]&=~(u64(1)<<(k&63));
  for(int q:N.prog)if(q>=0){u64 h=0;for(auto&x:antiS[q/4][q%4].k)if(bit(m2,x.first))h^=x.second;if(h)return true;}
  for(int j=lo;j<hi;j++){if(bit(N.mask,j))continue;bool cov=false;for(int q:N.prog)if(q>=0&&bit(M[q/4].mk,j))cov=true;if(cov)continue;bool alive=false;
    for(auto&a:anti[j]){const Macro&Q=M[a.m];bool ok=true;if(Q.b-Q.a>1){if(ov(N.mask,Q.mk))ok=false;for(int q:N.prog)if(q>=0&&ov(M[q/4].mk,Q.mk))ok=false;}if(!ok)continue;
      u64 h=0;for(auto&x:a.k)if(bit(m2,x.first))h^=x.second;if(!h){alive=true;break;}}if(!alive)return true;}
  return false;}
static vector<double> price;static int LAMBDA;static double CRED=getenv("CRED")?atof(getenv("CRED")):2.9;static int FCAP=24;
static u64 keyOf(const Node&N){u64 h=1;for(int i=0;i<8;i++)h=mixh(h,N.mask[i]);h=mixh(h,(u64)(N.prog[0]+1)*4001+N.prog[1]+1);for(u64 w:N.P)h=mixh(h,w);return h;}
static Node* getNode(std::unique_ptr<Node> t){u64 k=keyOf(*t);auto&s=lev[t->lev][k%SH];std::lock_guard<std::mutex>g(s.m);auto&p=s.h[k];if(!p)p=std::move(t);return p.get();}
static void push(Node*v,int th,int ready,int spent,int size,const Trail&t){std::lock_guard<std::mutex>g(v->mx);auto&F=v->F;
  for(auto&f:F)if(f.ready<=ready&&(f.spent<spent||(f.spent==spent&&f.size<=size)))return;
  size_t j=0;for(size_t i=0;i<F.size();i++)if(!(ready<=F[i].ready&&(spent<F[i].spent||(spent==F[i].spent&&size<=F[i].size))))F[j++]=F[i];F.resize(j);
  auto&T=trails[th];T.push_back(t);F.push_back({ready,spent,size,(int)((T.size()-1)*16+th)});}
struct Succ{Node nd;};
static std::unique_ptr<Node> child(const Node&u,int m,int s){const Macro&Q=M[m];auto v=std::make_unique<Node>();v->P=u.P;apply(v->P,Q.st[s]);memcpy(v->mask,u.mask,64);v->prog[0]=u.prog[0];v->prog[1]=u.prog[1];v->lev=u.lev;
  if(s==0){v->mask[Q.ops[0]>>6]|=u64(1)<<(Q.ops[0]&63);v->lev++;if(Q.st.size()>1){int c=m*4+1;if(v->prog[0]<0)v->prog[0]=c;else v->prog[1]=c;if(v->prog[1]>=0&&v->prog[0]>v->prog[1])std::swap(v->prog[0],v->prog[1]);}}
  if(s+1==(int)Q.st.size()){for(int k:Q.ops){if(!bit(v->mask,k)){v->mask[k>>6]|=u64(1)<<(k&63);v->lev++;}}
    if(Q.st.size()>1){int c=m*4+s;if(v->prog[0]==c){v->prog[0]=v->prog[1];v->prog[1]=-1;}else if(v->prog[1]==c)v->prog[1]=-1;}}
  else if(s>0){int c=m*4+s;if(v->prog[0]==c)v->prog[0]=c+1;else if(v->prog[1]==c)v->prog[1]=c+1;int k=Q.ops[s];v->mask[k>>6]|=u64(1)<<(k&63);v->lev++;}
  return v;}
static void cands(const Node&u,int win,vector<std::pair<int,int>>&out){out.clear();int f=0;while(f<n&&bit(u.mask,f))f++;
  for(int q:u.prog)if(q>=0)out.push_back({q/4,q%4});
  for(int k=f;k<std::min(n,f+win);k++){if(bit(u.mask,k))continue;bool cov=false;for(int q:u.prog)if(q>=0&&bit(M[q/4].mk,k))cov=true;if(cov)continue;
    for(int m:byop[k]){const Macro&Q=M[m];bool ok=!ov(u.mask,Q.mk);for(int q:u.prog)if(q>=0&&ov(M[q/4].mk,Q.mk))ok=false;if(!ok)continue;if(Q.st.size()>1&&u.prog[1]>=0)continue;out.push_back({m,0});}}}
#include <functional>
#include <unistd.h>

struct SecI{int n,W,H,X0,Y0,w0,wn,dl;};static SecI SC[2];static int NT; // NT total words per plane
static int offL(int q){return SC[q].dl;}static bool isFar(int m){return M[m].a<SC[0].n;}
static vector<int> cellsS(const vector<u64>&P,int q){const SecI&S=SC[q];vector<int> c;for(int y=0;y<S.H;y++)for(int w=0;w<S.W;w++)for(u64 b=P[S.w0+y*S.W+w];b;b&=b-1){c.push_back(S.X0+w*64+__builtin_ctzll(b));c.push_back(S.Y0+y);}return c;}
static void loadSec(int q,const char*fn,int dl,const std::function<void(Macro&)>&add){std::ifstream in(fn);SecI&S=SC[q];int fx,org,nm,a1,a2,a3;in>>S.n>>S.W>>S.H>>S.X0>>S.Y0>>fx>>org>>nm>>a1>>a2>>a3;S.dl=dl;S.w0=NT;S.wn=S.W*S.H;
  auto rd=[&](vector<u64>&v){for(int i=0;i<S.wn;i++){u64 x;in>>std::hex>>x>>std::dec;v.push_back(x);}};rd(E0);rd(O0);rd(E1);rd(O1);
  for(int i=0;i<nm;i++){Macro Q;int ns;in>>Q.a>>Q.b>>ns;int no=q?SC[0].n:0;Q.a+=no;Q.b+=no;for(int s=0;s<ns;s++){Step T;int g,r,d;in>>g;T.g.resize(g);for(auto&x:T.g){in>>x.l>>x.p>>x.t;x.l+=dl;}in>>r>>d;T.R.resize(r);T.D.resize(d);for(auto&x:T.R){in>>x.i>>std::hex>>x.m>>x.e>>x.o>>std::dec;x.i+=NT;}for(auto&x:T.D){in>>x.i>>std::hex>>x.e>>x.o>>std::dec;x.i+=NT;}Q.st.push_back(T);}
    if((int)Q.st.size()>Q.b-Q.a)continue;add(Q);Macro F=Q;for(auto&s:F.st){for(auto&g:s.g)g.p^=1;for(auto&r:s.R)std::swap(r.e,r.o);for(auto&d:s.D)std::swap(d.e,d.o);}add(F);}
  NT+=S.wn;}
static vector<u64> corrM[400];
struct PK{u64 a;int dt;bool operator==(const PK&o)const{return a==o.a&&dt==o.dt;}};struct PH{size_t operator()(const PK&k)const{return mixh(k.a,k.dt);}};
static std::mutex pm[64];static std::unordered_map<PK,bool,PH> pc[64];static std::atomic<long> sims{0},simok{0};
struct SecI;static vector<int> cellsS(const vector<u64>&P,int q);static bool isFar(int id);static int offL(int q);
static std::atomic<long> cross{0},crossok{0};
static std::set<std::array<int,3>> ban1;static std::set<std::array<int,6>> ban2;
static bool pairOK(Sim&sm,const Node&u,int m1,int s1,int m2,int s2,int l1,int p1,int l2,int dt,const vector<u64>&target){
  PK k{((u64)(m1*4+s1)<<32)|(unsigned)(m2*4+s2),dt};int q=(k.a*7+dt)&63;{std::lock_guard<std::mutex>g(pm[q]);auto it=pc[q].find(k);if(it!=pc[q].end())return it->second;}
  int qs=isFar(m1)?0:1;if(isFar(m1)!=isFar(m2)){const Step&ns=isFar(m1)?M[m2].st[s2]:M[m1].st[s1];int fl=isFar(m1)?l1:l2;bool touch=false;for(auto&r:ns.R)if(corrM[fl+150][r.i-SC[1].w0]&r.m){touch=true;break;}if(!touch){std::lock_guard<std::mutex>g(pm[q]);pc[q][k]=true;return true;}auto c=cellsS(u.P,1);auto t=cellsS(target,1);int LL[2]={l1,l2},AA[2]={p1,p1-dt};bool ok=sm.cross(c.data(),c.size()/2,LL,AA,2,t.data(),t.size()/2,isFar(m1)?0:1,1300);cross++;crossok+=ok;std::lock_guard<std::mutex>g(pm[q]);pc[q][k]=ok;return ok;}auto c=cellsS(u.P,qs);int L[2]={l1-offL(qs),l2-offL(qs)},A[2]={p1,p1-dt};int r=sm.run(c.data(),c.size()/2,L,A,2,1300);bool ok=false;if(r==1){int cnt;u64 h=sm.hash(cnt);auto t=cellsS(target,qs);ok=(h==hash_cells(t.data(),t.size()/2));}
  sims++;simok+=ok;std::lock_guard<std::mutex>g(pm[q]);pc[q][k]=ok;return ok;}
static void emitTo(Node*v,int th,const Node&u,const Rec&r,int l1,int m1,int s1,int m2,int s2){int b=5+4*(origin-l1);int start=b+r.st,fr=b+r.fr;
  for(auto&f:u.F){int ex=0,ec=0;if(start<f.ready){int miss=f.ready-start;if(miss>=1000)continue;ex=swimE[f.ready&7][miss];ec=swimC[f.ready&7][miss];}
    push(v,th,fr,f.spent+r.cost+ex,f.size+r.n+ec,Trail{f.trail,m1,(short)s1,(short)s2,m2,r.id,f.ready,start});}}

#include <random>
#include <functional>
#include <cmath>
using Rng=std::mt19937_64;
struct SI{int l,p,two,l2,p2,dt;const Step*st;int op;};static vector<vector<SI>> info;static vector<int> flipOf;static vector<vector<int>> singles; // macros with one step covering exactly op k
static vector<int> multi;
struct E{int ready,val,rec,two,par,start,pready;}; // val=1000*spent+pulses
struct Sol{vector<int> q;vector<vector<u64>> P;vector<vector<E>> F;int val;};
struct Loc{std::unordered_map<PK,bool,PH> c;Sim sm;Rng g;long tries=0,valid=0,acc=0;};
static vector<Fr> F0;static int LIMITV;
struct Lz{const vector<vector<u64>>*P;const vector<int>*q;int lo,sh,endP;vector<u64> tmp[2];const vector<u64>& get(int j,int slot)const;};
static bool pok(Loc&L,int id1,int id2,int dt,const Lz&Z,int j0,int j2){PK k{((u64)id1<<32)|(unsigned)id2,dt};auto it=L.c.find(k);if(it!=L.c.end())return it->second;
  const SI&a=info[id1/4][id1%4],&b=info[id2/4][id2%4];Node u;u.P=Z.get(j0,0);bool ok=pairOK(L.sm,u,id1/4,id1%4,id2/4,id2%4,a.l,a.p,b.l,dt,Z.get(j2,1));L.c[k]=ok;return ok;}
const vector<u64>& Lz::get(int j,int slot)const{if(!q||j<=lo)return (*P)[j];if(j>endP)return (*P)[j-sh];auto&t=const_cast<Lz*>(this)->tmp[slot];t=(*P)[lo];for(int k=lo;k<j;k++)::apply(t,*info[(*q)[k]/4][(*q)[k]%4].st);return t;}
static inline void addE(vector<E>&v,const E&e){for(auto&x:v)if(x.ready<=e.ready&&x.val<=e.val)return;size_t j=0;for(size_t i=0;i<v.size();i++)if(!(e.ready<=v[i].ready&&e.val<=v[i].val))v[j++]=v[i];v.resize(j);v.push_back(e);}
static inline void ext(vector<E>&out,const vector<E>&in,const Rec&r,int b,int two){int start=b+r.st,fr=b+r.fr;int bv=1<<30,bi=-1;for(int i=0;i<(int)in.size();i++){int v=in[i].val;if(start<in[i].ready){int m=in[i].ready-start;if(m>=1000)continue;v+=1000*swimE[in[i].ready&7][m]+swimC[in[i].ready&7][m];}if(v<bv){bv=v;bi=i;}}
  if(bi>=0)addE(out,E{fr,bv+1000*r.cost+r.n,r.id,two,bi,start,in[bi].ready});}
constexpr int MG=6;struct Mul{int cost,st,fr,n,dpar,m,id;int dl[MG],p[MG],dt[MG];u64 dk;};static vector<Mul> TR;static vector<int> tix[2][2];static int MAXM=2;
static vector<E> base,nearF;static int MK=-1,LIM0;static std::atomic<long> xs{0},xok{0},ps{0},pok2{0};
// F[k] = after k steps

static bool tok(Loc&L,const int*id,const Mul&T,const Lz&Z,int j0){u64 h=4242;for(int i=0;i<T.m;i++)h=mixh(h,id[i]);PK k{mixh(h,T.dk)|(u64(1)<<63),T.m};auto it=L.c.find(k);if(it!=L.c.end())return it->second;int q=(k.a*7+k.dt)&63;
  {std::lock_guard<std::mutex>g(pm[q]);auto i2=pc[q].find(k);if(i2!=pc[q].end()){bool v=i2->second;L.c[k]=v;return v;}}
  const SI*x[MG];for(int i=0;i<T.m;i++)x[i]=&info[id[i]/4][id[i]%4];bool ok=true;
  for(int site=0;site<2&&ok;site++){int LL[MG],A[MG],c=0,t0=0,p0=0;for(int i=0;i<T.m;i++)if(isFar(id[i]/4)==(site==0)){if(!c){t0=T.dt[i];p0=x[i]->p;}LL[c]=x[i]->l-offL(site);A[c]=p0-(T.dt[i]-t0);c++;}
    if(c<2)continue;auto a=cellsS(Z.get(j0,0),site);int r1=L.sm.run(a.data(),a.size()/2,LL,A,c,1300);ok=false;if(r1==1){int cnt;u64 h1=L.sm.hash(cnt);auto b=cellsS(Z.get(j0+T.m,1),site);ok=(h1==hash_cells(b.data(),b.size()/2));}sims++;}
  for(int i=0;i<T.m&&ok;i++)for(int j=i+1;j<T.m&&ok;j++)if(isFar(id[i]/4)!=isFar(id[j]/4)){int nn=isFar(id[i]/4)?j:i;Node u;u.P=Z.get(j0+nn,0);vector<u64> tg=Z.get(j0+nn+1,1);ok=pairOK(L.sm,u,id[i]/4,id[i]%4,id[j]/4,id[j]%4,x[i]->l,x[i]->p,x[j]->l,T.dt[j]-T.dt[i],tg);}
  L.c[k]=ok;std::lock_guard<std::mutex>g(pm[q]);pc[q][k]=ok;return ok;}
static int TA[4000],TZ[4000],TC[4000];static bool TH_[4000];static int GAPMAX=450,PEN=getenv("PEN")?atoi(getenv("PEN"))*1000:0;static std::atomic<long> gs{0},gok_{0};
static bool gok(Loc&L,int idY,int idX,int gap,const Lz&Z,int j){const SI&y=info[idY/4][idY%4],&x=info[idX/4][idX%4];if(!y.two&&!x.two)return pok(L,idY,idX,gap,Z,j-1,j+1);
  if(isFar(idY/4)!=isFar(idX/4))return true;PK k{(((u64)idY<<32)|(unsigned)idX)^(u64(1)<<62),gap};auto it=L.c.find(k);if(it!=L.c.end())return it->second;int q=(k.a*7+k.dt)&63;
  {std::lock_guard<std::mutex>g(pm[q]);auto i2=pc[q].find(k);if(i2!=pc[q].end()){bool v=i2->second;L.c[k]=v;return v;}}
  int site=isFar(idY/4)?0:1,LL[4],A[4],c=0,o=offL(site),t=0;LL[c]=y.l-o;A[c++]=y.p;if(y.two){t=y.dt;LL[c]=y.l2-o;A[c++]=y.p-t;}t+=gap;LL[c]=x.l-o;A[c++]=y.p-t;if(x.two){LL[c]=x.l2-o;A[c++]=y.p-t-x.dt;}
  auto a=cellsS(Z.get(j-1,0),site);int r1=L.sm.run(a.data(),a.size()/2,LL,A,c,1300);bool ok=false;if(r1==1){int cnt;u64 h1=L.sm.hash(cnt);auto b=cellsS(Z.get(j+1,1),site);ok=(h1==hash_cells(b.data(),b.size()/2));}
  gs++;gok_+=ok;L.c[k]=ok;std::lock_guard<std::mutex>g(pm[q]);pc[q][k]=ok;return ok;}

// joint check of gun stream, pulses and near site while the site is still close to the stream
#include "arm64.hpp"
static vector<vector<int>> RP;static vector<int> SOFF[8][1024];static int ZK=-151141,ZC=1,ZON=1,ZTH=-45;static vector<u64> closeM;static thread_local int curMK=1<<30;static std::atomic<long> zs{0},zok{0};
static bool zoneRun(Sim&S,const vector<int>&D,int guns,const vector<int>&c0,const vector<int>&c1,int nfar,int evenT){constexpr int FAR=90;S.clear();auto&g=S.g;int t=std::min(D[0],0)-4*FAR-8;while((t-evenT)&1)t--;int last=D.back(),tend=last+1000;while((tend-evenT)&1)tend++;
  int cur=0;auto put=[&](int x,int y){x+=center;y+=center;g[cur][y][x/64]|=Word(1)<<(x%64);S.dirty.include(x/64,y);};for(size_t i=0;i+1<c0.size();i+=2)put(35-c0[i],-2-c0[i+1]);
  int gn=0;while(120*gn-4*FAR<t)gn++;int g0=gn;size_t k=0;int gmax=(last+360)/120;
  for(;t<tend;t++){while(gn<=gmax&&t==120*gn-4*FAR){int e=t-120*gn,q=e>>2,kk=e&3;for(auto p:gSE[kk])put(p[0]-5+q,p[1]-11+q);gn++;}while(k<D.size()&&D[k]-4*FAR==t){int e=t-D[k],q=e>>2,kk=e&3;for(auto p:gNW[kk])put(p[0]-q,p[1]-q);k++;}
    auto&src=g[cur];auto&dst=g[1-cur];Box nx,a=S.dirty;if(a.right<0){cur=1-cur;continue;}if(a.top<8||a.bottom>size-8)return false;
    for(int j=a.top-1;j<=a.bottom+1;++j)for(int q=std::max(0,a.left-1);q<=std::min(stride-1,a.right+1);++q){Word v=life(src,j,q);dst[j][q]=v;if(v)nx.include(q,j);}
    for(int j=a.top;j<=a.bottom;j++)for(int q=a.left;q<=a.right;q++)src[j][q]=0;cur=1-cur;S.dirty=nx;}
  if(k<D.size())return false;auto has=[&](int x,int y){x+=center;y+=center;return x>=0&&y>=0&&x<size&&y<size&&(g[cur][y][x/64]>>(x%64)&1);};size_t want=c1.size()/2+5*nfar;for(size_t i=0;i+1<c1.size();i+=2)if(!has(35-c1[i],-2-c1[i+1]))return false;
  for(int n=std::max(guns,g0);n<gn;n++){int e=t-120*n,q=e>>2,kk=e&3;for(auto p:gSE[kk])if(!has(p[0]-5+q,p[1]-11+q))return false;want+=5;}
  size_t cnt=0;for(int j=S.dirty.top;j<=S.dirty.bottom;j++)for(int q=S.dirty.left;q<=S.dirty.right;q++)cnt+=__builtin_popcountll(g[cur][j][q]);return cnt==want;}
static bool zone(Loc&L,const vector<int>&q,const Lz&Z,int j,int two,const E*pe,int rid,int start,int ex){int jp=pe?j-1-pe->two:j,je=j+two+1;const vector<u64>&a=Z.get(jp,0);const SecI&S=SC[1];
  u64 cl=0;for(size_t i=0;i<closeM.size();i++)if(closeM[i])cl|=closeM[i]&(a[S.w0+i]|a[NT+S.w0+i]);
  const vector<u64>&b=Z.get(je,1);for(size_t i=0;i<closeM.size();i++)if(closeM[i])cl|=closeM[i]&(b[S.w0+i]|b[NT+S.w0+i]);if(!cl)return true;
  u64 h=mixh(991,rid);h=mixh(h,start);h=mixh(h,pe?pe->rec*100000ull+pe->start-150000:7);h=mixh(h,ex);for(int i=0;i<S.wn;i++){u64 v=a[S.w0+i];if(v)h=mixh(mixh(h,i),v);v=b[S.w0+i];if(v)h=mixh(mixh(h,i+7777),v);}for(int z=jp;z<je;z++)h=mixh(h,isFar(q[z]/4)?1:2);
  PK k{h|(u64(1)<<63),-5};auto it=L.c.find(k);if(it!=L.c.end())return it->second;int sh=(k.a*7+k.dt)&63;{std::lock_guard<std::mutex>g(pm[sh]);auto i2=pc[sh].find(k);if(i2!=pc[sh].end()){bool v=i2->second;L.c[k]=v;return v;}}
  vector<int> D;int sp=0;int fs=0,fr0=0;if(pe){int u=pe->start+ZK;fs=pe->start;fr0=pe->rec;D.push_back(u);for(int x:RP[pe->rec]){u+=x;D.push_back(u);}sp=TC[pe->rec];
    if(ex){int fr=pe->ready,m=fr-start;for(int o:SOFF[fr&7][m])D.push_back(fr+o+sp*120+ZK);sp+=ex;}}else{fs=start;fr0=rid;}
  int u=start+sp*120+ZK;D.push_back(u);for(int x:RP[rid]){u+=x;D.push_back(u);}sp+=TC[rid];int nf=0;for(int z=jp;z<je;z++)if(isFar(q[z]/4))nf+=info[q[z]/4][q[z]%4].two?2:1;
  int evenT=fs+ZK+TA[fr0]+info[q[jp]/4][q[jp]%4].p+ZC;auto c0=cellsS(a,1),c1=cellsS(b,1);bool ok=zoneRun(L.sm,D,sp,c0,c1,nf,evenT);zs++;zok+=ok;L.c[k]=ok;std::lock_guard<std::mutex>g(pm[sh]);pc[sh][k]=ok;return ok;}
static inline void extg(Loc&L,const vector<int>&q,const Lz&Z,int j,vector<E>&out,const vector<E>&in,const Rec&r,int b,int two){int start=b+r.st,fr=b+r.fr;bool chk=j>0&&q[j-1]/4!=MK&&TH_[r.id];
  static thread_local vector<std::array<int,3>> cv;cv.clear();for(int i=0;i<(int)in.size();i++){int v=in[i].val,ex=0;if(start<in[i].ready){int m=in[i].ready-start;if(m>=1000)continue;ex=swimE[in[i].ready&7][m];v+=1000*ex+swimC[in[i].ready&7][m];}cv.push_back({v,i,ex});}
  if(cv.size()>1)std::sort(cv.begin(),cv.end());
  for(auto&c:cv){const E&e=in[c[1]];int val=c[0]+1000*r.cost+r.n,pen=0;for(auto&x:out)if(x.ready<=fr&&x.val<=val)return;
    if(chk&&e.rec>=0&&TH_[e.rec]){int gap=start-e.start+120*(TC[e.rec]+c[2])+TA[r.id]-TZ[e.rec];if(gap<GAPMAX&&!(gap>0&&gok(L,q[j-1],q[j],gap,Z,j))){if(!PEN)continue;pen+=PEN;}}
    if(ZON&&j>curMK&&!zone(L,q,Z,j,two,q[j-1]/4==MK?nullptr:&e,r.id,start,c[2])){if(!PEN)continue;pen+=PEN;}
    addE(out,E{fr,val+pen,r.id,two,c[1],start,e.ready});if(!pen)return;}}
static void stepDP(Loc&L,const vector<int>&q,int k,const vector<E>*const*f,const Lz&Z,vector<E>&out){out.clear();const vector<E>&f1=*f[1];const vector<E>*f2=f[2];
  if(q[k]/4==MK){int b=1<<30,bi=-1;for(int i=0;i<(int)f1.size();i++)if(f1[i].ready<=LIM0&&f1[i].val<b){b=f1[i].val;bi=i;}if(bi>=0)for(int i=0;i<(int)nearF.size();i++)addE(out,E{nearF[i].ready,nearF[i].val+b,-1,0,bi,i,0});return;}
  if(k&&q[k-1]/4==MK)f2=nullptr;const SI&x=info[q[k]/4][q[k]%4];int dp=(origin-x.l)&1,b=5+4*(origin-x.l);
  if(x.two){for(int z:didx[dp][x.p][x.p2][x.l2-x.l+80])if(DR[z].dt==x.dt)extg(L,q,Z,k,out,f1,DR[z],b,0);return;}
  for(int z:sidx[x.p][dp])extg(L,q,Z,k,out,f1,S[z],b,0);
  if(k>0&&f2&&!f2->empty()){const SI&y=info[q[k-1]/4][q[k-1]%4];if(y.two)return;for(int m=3;m<=MAXM&&m<=k+1;m++){int id[MG];bool ok=f[m]&&!f[m]->empty();for(int i=0;i<m&&ok;i++){id[i]=q[k+1-m+i];if(id[i]/4==MK||info[id[i]/4][id[i]%4].two)ok=false;}if(!ok)break;const SI*g[MG];for(int i=0;i<m;i++)g[i]=&info[id[i]/4][id[i]%4];
      for(int z:tix[(origin-g[0]->l)&1][g[0]->p]){const Mul&T=TR[z];if(T.m!=m)continue;bool e=true;for(int i=1;i<m&&e;i++)e=g[i]->l-g[0]->l==T.dl[i]&&g[i]->p==T.p[i];if(!e||!tok(L,id,T,Z,k+1-m))continue;Rec rr;rr.cost=T.cost;rr.st=T.st;rr.fr=T.fr;rr.n=T.n;rr.id=T.id;extg(L,q,Z,k+1-m,out,*f[m],rr,5+4*(origin-g[0]->l),m-1);}}
    int dl=x.l-y.l;if(abs(dl)>=80)return;int d2=(origin-y.l)&1;auto&dv=didx[d2][y.p][x.p][dl+80];if(dv.empty())return;int b2=5+4*(origin-y.l);
    for(int z:dv)if(pok(L,q[k-1],q[k],DR[z].dt,Z,k-1,k+1))extg(L,q,Z,k-1,out,*f2,DR[z],b2,1);}}
static int finalVal(const vector<E>&v){int b=1<<30;for(auto&e:v)if(e.ready<=LIMITV)b=std::min(b,e.val);return b;}
static bool banned(int id){const SI&x=info[id/4][id%4];if(M[id/4].a==exI&&((x.l==exL&&x.p==exP)||(x.two&&x.l2==exL&&x.p2==exP)))return true;return ban1.size()&&ban1.count({M[id/4].a,x.l,x.p});}
static bool full(Loc&L,Sol&s){int N=s.q.size();s.P.assign(N+1,{});s.F.assign(N+1,{});s.P[0]=E0;s.P[0].insert(s.P[0].end(),O0.begin(),O0.end());s.F[0]=base;
  for(int k=0;k<N;k++){const Step&A=*info[s.q[k]/4][s.q[k]%4].st;if(!match(s.P[k],A)){fprintf(stderr,"mismatch at %d of %d\n",k,N);return false;}s.P[k+1]=s.P[k];apply(s.P[k+1],A);}
  curMK=0;while(curMK<N&&s.q[curMK]/4!=MK)curMK++;Lz Z{&s.P,nullptr,0,0,0};for(int k=0;k<N;k++){const vector<E>*f[MG+1]={};for(int m=1;m<=MG&&k+1-m>=0;m++)f[m]=&s.F[k+1-m];stepDP(L,s.q,k,f,Z,s.F[k+1]);}
  s.val=finalVal(s.F[N]);for(int i=0;i<W*H;i++)if(s.P[N][i]!=E1[i]||s.P[N][i+W*H]!=O1[i]){fprintf(stderr,"bad end\n");return false;}return true;}

static vector<int> corrW[400]; // per physical lane+150: words of near plane inside the wide corridor
static void initCorr(){const SecI&S=SC[1];for(int l=-150;l<250;l++){auto&m=corrM[l+150];m.assign(S.wn,0);for(int y=0;y<S.H;y++)for(int x=0;x<S.W*64;x++){int d=(SC[1].X0+x)+(SC[1].Y0+y)-l;if(d>=-4&&d<=7)m[y*S.W+x/64]|=u64(1)<<(x%64);}for(int i=0;i<S.wn;i++)if(m[i])corrW[l+150].push_back(i);}}
static std::mutex cm[64];static std::unordered_map<u64,bool> cc[64];
static bool passes(Loc&L,const vector<u64>&P,int lane,int ph){ // can a glider on this lane fly through the near site untouched
  auto&w=corrW[lane+150];auto&m=corrM[lane+150];const SecI&S=SC[1];u64 h=mixh(77,(lane+150)*2+ph);bool any=false;for(int i:w){u64 a=P[S.w0+i]&m[i],b=P[NT+S.w0+i]&m[i];if(a|b){any=true;h=mixh(mixh(h,i),a);h=mixh(h,b);}}
  if(!any)return true;int q=h&63;{std::lock_guard<std::mutex>g(cm[q]);auto it=cc[q].find(h);if(it!=cc[q].end())return it->second;}
  auto c=cellsS(P,1);int LL[1]={lane},A[1]={ph};bool ok=L.sm.cross(c.data(),c.size()/2,LL,A,1,c.data(),c.size()/2,0,1000);ps++;pok2+=ok;std::lock_guard<std::mutex>g(cm[q]);cc[q][h]=ok;return ok;}
struct Tr{vector<int> q;int lo,hiNew,hiOld;}; // q[lo..hiNew) replaces old q[lo..hiOld)
struct Work{vector<u64> B;vector<vector<E>> F;};
// boards are rebuilt on demand
// evaluate; returns value or huge. On success W holds new P/F for lo+1..end index m, rest reused with shift
static int evalT(Loc&L,const Sol&s,Tr&t,Work&w,int&endP,int&endF,int&dv){int N=t.q.size(),sh=N-(int)s.q.size();
  if((int)w.F.size()<N+2)w.F.resize(N+2);w.B=s.P[t.lo];auto&B=w.B;static thread_local vector<std::pair<int,int>> fl;fl.clear();int k=t.lo;endP=-1;
  int mk=0;while(mk<N&&t.q[mk]/4!=MK)mk++;curMK=mk;
  for(;k<N;k++){if(k>=t.hiNew&&B==s.P[k-sh]&&fl.empty()){endP=k;break;}int id=t.q[k];if(id/4!=MK){bool fr=isFar(id/4);if(!fr&&k<mk)return 1<<30;if(fr&&k>mk){auto&x=info[id/4][id%4];if(!passes(L,B,x.l,x.p)||(x.two&&!passes(L,B,x.l2,x.p2)))return 1<<30;}}for(auto&f:fl)if(id/4==f.first)id=f.second*4+id%4;const Step*A=&info[id/4][id%4].st[0];
    if(!match(B,*A)){if(id%4||flipOf[id/4]<0||id!=t.q[k])return 1<<30;int id2=flipOf[id/4]*4;A=info[id2/4][0].st;if(!match(B,*A))return 1<<30;fl.push_back({id/4,id2/4});id=id2;}
    if(banned(id))return 1<<30;t.q[k]=id;::apply(B,*A);
    if(k>=t.hiNew&&fl.size()){bool pend=false;for(auto&f:fl)for(size_t z=1;z<info[f.first].size();z++)for(int j=k+1;j<N;j++)if(t.q[j]==f.first*4+(int)z)pend=true;if(!pend&&B==s.P[k+1-sh]){endP=k+1;break;}}}
  if(endP<0){endP=N;for(int i=0;i<W*H;i++)if(B[i]!=E1[i]||B[i+W*H]!=O1[i])return 1<<30;}
  static thread_local Lz Z;Z.P=&s.P;Z.q=&t.q;Z.lo=t.lo;Z.sh=sh;Z.endP=endP;
  auto FF=[&](int j)->const vector<E>&{return j<=t.lo?s.F[j]:w.F[j];};
  int from=t.lo;endF=N;dv=0;int chg=std::max(t.hiNew,endP);
  for(int j=from;j<N;j++){{const vector<E>*f[MG+1]={};for(int m=1;m<=MG&&j+1-m>=0;m++)f[m]=&FF(j+1-m);stepDP(L,t.q,j,f,Z,w.F[j+1]);}if(w.F[j+1].empty())return 1<<30;
    if(j>=chg+MAXM-1){ // same up to a shift?  need two consecutive levels with equal shift
      auto same=[&](int z,int&d){auto&a=w.F[z];auto&b=s.F[z-sh];if(a.size()!=b.size())return false;for(size_t i=0;i<a.size();i++){if(a[i].ready!=b[i].ready||a[i].rec!=b[i].rec||a[i].two!=b[i].two||a[i].par!=b[i].par)return false;int e=a[i].val-b[i].val;if(i==0)d=e;else if(e!=d)return false;}return true;};
      int d1;bool al=j<N-1&&j>t.lo+MAXM&&same(j+1,d1);for(int z=0;z<MAXM-1&&al;z++){int d2;al=same(j-z,d2)&&d2==d1;}if(al&&s.val<(1<<30)){endF=j+1;dv=d1;return s.val+d1;}}}
  return finalVal(w.F[N]);}
static void commit(Sol&s,Tr&t,Work&w,int endP,int endF,int dv,int val){int N=t.q.size(),sh=N-(int)s.q.size();
  if(sh){vector<vector<u64>> P(N+1);vector<vector<E>> F(N+1);for(int j=0;j<=N;j++){if(j<=t.lo){P[j].swap(s.P[j]);F[j].swap(s.F[j]);}else{if(j>endP)P[j].swap(s.P[j-sh]);if(j>endF)F[j].swap(s.F[j-sh]);}}s.P.swap(P);s.F.swap(F);}
  for(int j=t.lo+1;j<=std::min(N,endP);j++){s.P[j]=s.P[j-1];::apply(s.P[j],*info[t.q[j-1]/4][t.q[j-1]%4].st);}for(int j=t.lo+1;j<=std::min(N,endF);j++)s.F[j]=w.F[j];
  if(dv)for(int j=endF+1;j<=N;j++)for(auto&e:s.F[j])e.val+=dv;s.q.swap(t.q);s.val=val;}
static bool propose(Loc&L,const Sol&s,Tr&t){Rng&g=L.g;int N=s.q.size();auto U=[&](int m){return (int)(g()%m);};int r=U(100);t.q=s.q;auto&q=t.q;
  auto mv=[&](int i,int j){if(i==j)return false;int x=q[i];q.erase(q.begin()+i);q.insert(q.begin()+j,x);t.lo=std::min(i,j);t.hiNew=std::max(i,j)+1;return true;};
  if(r<2){int i=0;while(i<N&&q[i]/4!=MK)i++;int d=1+U(U(2)?4:40);int j=U(4)?i-d:i+d;if(j<0||j>=N)return false;return mv(i,j);}
  if(TR.size()&&U(100)<12){int i=U(N);const SI&x=info[q[i]/4][q[i]%4];if(x.two||q[i]/4==MK)return false;auto&tv=tix[(origin-x.l)&1][x.p];if(tv.empty())return false;const Mul&T=TR[tv[U(tv.size())]];int span=U(2)?25:70;int pick[MG];pick[0]=i;
    for(int m=1;m<T.m;m++){int c[64],nc=0;for(int j=std::max(0,i-span);j<std::min(N,i+span+1)&&nc<64;j++){if(q[j]/4==MK)continue;const SI&y=info[q[j]/4][q[j]%4];if(y.two||y.l!=x.l+T.dl[m]||y.p!=T.p[m])continue;bool dup=false;for(int z=0;z<m;z++)dup|=pick[z]==j;if(!dup)c[nc++]=j;}if(!nc)return false;pick[m]=c[U(nc)];}
    int at=pick[U(T.m)],lo=N,hi=0;vector<char> rem(N,0);vector<int> v;for(int m=0;m<T.m;m++){lo=std::min(lo,pick[m]);hi=std::max(hi,pick[m]+1);rem[pick[m]]=1;v.push_back(q[pick[m]]);}
    vector<int> o;o.reserve(N);for(int z=0;z<N;z++){if(z==at)for(int y:v)o.push_back(y);if(!rem[z])o.push_back(q[z]);}q.swap(o);t.lo=lo;t.hiNew=hi;return true;}
  if(r<20){int i=U(N),d=1+(int)(-log((U(1000000)+1)/1e6)*8);int j=U(2)?i+d:i-d;if(j<0||j>=N)return false;return mv(i,j);}
  if(r<45){ // bring together two steps that have a joint recipe
    int i=U(N);const SI&x=info[q[i]/4][q[i]%4];if(x.two)return false;int c[64],nc=0;int span=U(2)?15:60;for(int j=std::max(0,i-span);j<std::min(N,i+span+1)&&nc<64;j++){if(abs(j-i)<1)continue;const SI&y=info[q[j]/4][q[j]%4];if(y.two)continue;const SI&a=x,&b=y;int dl=b.l-a.l;if(abs(dl)>=80)continue;if(j!=i+1&&didx[(origin-a.l)&1][a.p][b.p][dl+80].size())c[nc++]=j;}
    if(!nc)return false;int j=c[U(nc)];if(U(2)){ // move j right after i
      return j>i?mv(j,i+1):mv(j,i);}
    return i<j?mv(i,j-1):mv(i,j);}
  if(r<55){int a=U(N),l1=1+U(12),l2=1+U(12);if(a+l1+l2>N)return false;std::rotate(q.begin()+a,q.begin()+a+l1,q.begin()+a+l1+l2);t.lo=a;t.hiNew=a+l1+l2;return true;}
  int m;if(r<75){int i=U(N);int id=q[i];if(M[id/4].b-M[id/4].a!=1){return false;}auto&v=singles[M[id/4].a];if(v.size()<2)return false;m=v[U(v.size())];if(m==id/4)return false;q[i]=m*4;t.lo=i;t.hiNew=i+1;
    if(U(2)){int d=1+U(6);int j=U(2)?i+d:i-d;if(j>=0&&j<N)mv(i,j);}return true;}
  if(r<95){m=multi[U(multi.size())];}else{ // break up a macro
    m=-1;for(int z=0;z<20;z++){int id=q[U(N)];if(M[id/4].b-M[id/4].a>1){m=id/4;break;}}if(m<0)return false;}
  const Macro&Q=M[m];bool brk=r>=95;std::set<int> old;vector<int> slot;int lo=n,hi=-1;for(int i=0;i<N;i++){const Macro&Z=M[q[i]/4];if(Z.a<Q.b&&Q.a<Z.b){if(!brk&&q[i]/4==m)return false;slot.push_back(i);lo=std::min(lo,Z.a);hi=std::max(hi,Z.b);}}
  // macros overlapping partially may include ops outside [a,b)
  vector<int> nw;auto sg=[&](int k){auto&v=singles[k];if(v.empty())return false;nw.push_back(v[U(v.size())]*4);return true;};
  if(brk){for(int k=Q.a;k<Q.b;k++)if(!sg(k))return false;}else{std::set<int> cov;for(int i:slot)for(int k=M[q[i]/4].a;k<M[q[i]/4].b;k++)cov.insert(k);for(int k:cov)if(k<Q.a&&!sg(k))return false;for(size_t z=0;z<Q.st.size();z++)nw.push_back(m*4+z);for(int k:cov)if(k>=Q.b&&!sg(k))return false;}
  // choose slots
  vector<int> pos2;int ns=slot.size(),nn=nw.size();if(nn<=ns){vector<int> ix(ns);for(int i=0;i<ns;i++)ix[i]=i;std::shuffle(ix.begin(),ix.end(),g);ix.resize(nn);std::sort(ix.begin(),ix.end());for(int i:ix)pos2.push_back(slot[i]);}
  else{for(int i=0;i<nn;i++)pos2.push_back(slot[U(ns)]);std::sort(pos2.begin(),pos2.end());}
  vector<int> out;size_t a=0,b=0;for(int i=0;i<N;i++){bool rem=a<slot.size()&&slot[a]==i;if(rem)a++;while(b<pos2.size()&&pos2[b]==i)out.push_back(nw[b++]);if(!rem)out.push_back(q[i]);}
  int l0=slot.front(),h0=slot.back()+1;t.lo=l0;t.hiNew=h0+(int)out.size()-N;q.swap(out);return true;}
static unsigned dhash(int m){const SecI&S=SC[isFar(m)?0:1];u64 h=0;int z=0;for(auto&st:M[m].st){z++;for(auto&d:st.D)for(int p=0;p<2;p++)for(u64 b=p?d.o:d.e;b;b&=b-1){int i=d.i-S.w0,x=S.X0+(i%S.W)*64+__builtin_ctzll(b),y=S.Y0+i/S.W;h+=mixh(mixh((x+5000)*20011ull+y+5000,p+7),z);}}return (unsigned)(h>>33)|1;}
static void saveDesc(const Sol&s,const char*f){FILE*o=fopen(f,"w");for(int id:s.q){if(id/4==MK){fprintf(o,"M 0 0 0 0\n");continue;}const Macro&Q=M[id/4];bool fr=isFar(id/4);int no=fr?0:SC[0].n,dl=fr?SC[0].dl:0;fprintf(o,"%c %d %d %d %zu",fr?'F':'N',Q.a-no,Q.b-no,id%4,Q.st.size());for(auto&st:Q.st){fprintf(o," %zu",st.g.size());for(auto&g:st.g)fprintf(o," %d %d %d",g.l-dl,g.p,g.t);}fprintf(o," %u\n",dhash(id/4));}fclose(o);}
static bool loadDesc(const char*fn,vector<int>&q){std::map<vector<int>,vector<int>> ix;std::map<vector<int>,int> used;vector<u64> P=E0;P.insert(P.end(),O0.begin(),O0.end());auto key=[&](bool fr,int a,int b,const vector<vector<Gl>>&g){vector<int> k{fr,a,b};for(auto&x:g){k.push_back(-99);for(auto&y:x){k.push_back(y.l);k.push_back(y.p);k.push_back(y.t);}}return k;};
  for(int i=(int)M.size()-1;i>=0;i--){if(i==MK)continue;bool fr=isFar(i);int no=fr?0:SC[0].n,dl=fr?SC[0].dl:0;vector<vector<Gl>> g;for(auto&s:M[i].st){auto v=s.g;for(auto&x:v)x.l-=dl;g.push_back(v);}ix[key(fr,M[i].a-no,M[i].b-no,g)].push_back(i);}
  struct Ln{bool mk;vector<int> k;int s0;unsigned dh;};vector<Ln> ln;std::ifstream f(fn);std::string line;while(std::getline(f,line)){std::istringstream z(line);char c;int a,b,s0,ns;z>>c>>a>>b>>s0>>ns;if(c=='M'){ln.push_back({true,{},0,0});continue;}vector<vector<Gl>> g(ns);for(auto&v:g){int m;z>>m;v.resize(m);for(auto&x:v)z>>x.l>>x.p>>x.t;}unsigned dh=0;z>>dh;ln.push_back({false,key(c=='F',a,b,g),s0,dh});}
  q.clear();size_t deep=0;long cnt=0;std::function<bool(size_t,const vector<u64>&)> rec=[&](size_t i,const vector<u64>&P)->bool{if(i>deep)deep=i;if(++cnt>300000)return false;if(i==ln.size())return true;auto&l=ln[i];if(l.mk){q.push_back(4*MK);if(rec(i+1,P))return true;q.pop_back();return false;}
    vector<int> c;if(used.count(l.k)&&l.s0){c.push_back(used[l.k]);}else for(int m:ix[l.k])if(!l.dh||dhash(m)==l.dh)c.push_back(m);
    for(int m:c){if(!match(P,M[m].st[l.s0]))continue;vector<u64> Q=P;::apply(Q,M[m].st[l.s0]);used[l.k]=m;q.push_back(m*4+l.s0);if(rec(i+1,Q))return true;q.pop_back();}return false;};
  if(!rec(0,P)){fprintf(stderr,"desc: stuck at line %zu of %zu\n",deep,ln.size());return false;}return true;}
static void save(const Sol&s,const char*f){saveDesc(s,(std::string(f)+".desc").c_str());FILE*o=fopen(f,"w");int N=s.q.size();int b=1<<30,bi=-1;for(int i=0;i<(int)s.F[N].size();i++)if(s.F[N][i].ready<=LIMITV&&s.F[N][i].val<b){b=s.F[N][i].val;bi=i;}
  fprintf(o,"[{\"ready\":%d,\"spent\":%d,\"size\":%d,\"trail\":[",s.F[N][bi].ready,b/1000,b%1000);int k=N;bool c=false;while(k>0){const E&e=s.F[k][bi];int id2=-1,id1=s.q[k-1];if(id1/4==MK){fprintf(o,"%s[-9,%d]",c?",":"",e.start);c=true;k--;bi=e.par;continue;}vector<int> rest;if(e.two){id1=s.q[k-1-e.two];id2=s.q[k-e.two];for(int z=2;z<=e.two;z++)rest.push_back(s.q[k-1-e.two+z]);}const SI&x=info[id1/4][id1%4];int two=0,l2=0,p2=0;if(e.two){const SI&y=info[id2/4][id2%4];two=1;l2=y.l;p2=y.p;}else if(x.two){two=1;l2=x.l2;p2=x.p2;}
    fprintf(o,"%s[%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d]",c?",":"",M[id1/4].a,x.l,x.p,two,l2,p2,e.rec,e.pready,e.start,id2>=0?M[id2/4].a:-1,M[id1/4].b,id1%4,id2>=0?M[id2/4].b:-1,id2>=0?id2%4:0,id1/4,id2>=0?id2/4:-1);if(rest.size()){fseek(o,-1,SEEK_CUR);for(int z:rest)fprintf(o,",%d,%d,%d",M[z/4].a,info[z/4][z%4].l,info[z/4][z%4].p);fprintf(o,"]");}c=true;k-=1+e.two;bi=e.par;}
  fprintf(o,"],\"root\":%d}]\n",bi);fclose(o);}
static void sa(vector<Fr>&f0,const char*outf,double secs,int TH,const char*init,double T0,double T1,int lim,int rounds){F0=f0;LIMITV=lim;for(int i=0;i<(int)f0.size();i++)base.push_back(E{f0[i].ready,1000*f0[i].spent+f0[i].size,-1,0,i,0,0});
  auto keyM=[&](const Macro&Q,bool fl){vector<u64> k{(u64)Q.a,(u64)Q.b};for(auto&s:Q.st){for(auto&g:s.g){k.push_back(g.l+5000);k.push_back(g.p^(fl?1:0));k.push_back(g.t);}for(auto&r:s.R){k.push_back(r.i);k.push_back(r.m);k.push_back(fl?r.o:r.e);k.push_back(fl?r.e:r.o);}for(auto&d:s.D){k.push_back(d.i);k.push_back(fl?d.o:d.e);k.push_back(fl?d.e:d.o);}}return k;};
  std::map<vector<u64>,int> mm;for(int i=0;i<(int)M.size();i++)mm[keyM(M[i],false)]=i;flipOf.assign(M.size(),-1);info.resize(M.size());singles.resize(n);
  for(int i=0;i<(int)M.size();i++){auto it=mm.find(keyM(M[i],true));if(it!=mm.end())flipOf[i]=it->second;for(auto&s:M[i].st){SI x;x.l=s.g[0].l;x.p=s.g[0].p;x.two=s.g.size()==2;x.l2=x.two?s.g[1].l:0;x.p2=x.two?s.g[1].p:0;x.dt=x.two?s.g[1].t:0;x.st=&s;x.op=M[i].a;info[i].push_back(x);}if(M[i].b-M[i].a==1&&M[i].st.size()==1)singles[M[i].a].push_back(i);else multi.push_back(i);}
  {Macro Z;Z.a=Z.b=n;Z.st.resize(1);Z.st[0].g.push_back(Gl{100000,0,0});memset(Z.mk,0,64);MK=M.size();M.push_back(Z);flipOf.push_back(-1);SI x;x.l=100000;x.p=0;x.two=0;x.l2=x.p2=x.dt=0;x.op=n;info.push_back({x});}
  for(int i=0;i<(int)M.size();i++)for(size_t z=0;z<M[i].st.size();z++)info[i][z].st=&M[i].st[z];
  {std::ifstream f(getenv("NEARF"));int k;f>>k;for(int i=0;i<k;i++){int a,b,c;f>>a>>b>>c;nearF.push_back(E{a,1000*b+c,-1,0,i,0,0});}}LIM0=atoi(getenv("LIM0"));initCorr();{const SecI&S=SC[1];closeM.assign(S.wn,0);for(int y=0;y<S.H;y++)for(int x=0;x<S.W*64;x++)if((S.X0+x)-(S.Y0+y)>ZTH)closeM[y*S.W+x/64]|=u64(1)<<(x%64);}
  if(getenv("TRI")){std::ifstream f(getenv("TRI"));int k;f>>k;for(int i=0;i<k;i++){Mul T;f>>T.cost>>T.st>>T.fr>>T.n>>T.dpar>>T.m>>T.id;for(int z=0;z<T.m;z++)f>>T.dl[z]>>T.p[z]>>T.dt[z];T.dk=99;for(int z=1;z<T.m;z++)T.dk=mixh(T.dk,T.dt[z]+5000);MAXM=std::max(MAXM,T.m);tix[T.dpar][T.p[0]].push_back(TR.size());TR.push_back(T);}}
  if(getenv("CACHE")){FILE*f=fopen(getenv("CACHE"),"rb");long c=0;if(f){u64 a;int d[2];while(fread(&a,8,1,f)==1&&fread(d,4,2,f)==2){PK k{a,d[0]};int q=(k.a*7+d[0])&63;pc[q][k]=d[1];c++;}fclose(f);}fprintf(stderr,"cache %ld\n",c);}
  Sol best;{Loc L;if(std::string(init).substr(0,5)=="desc:"){if(!loadDesc(init+5,best.q))exit(1);}
    else if(std::string(init)=="base"){
      // depth first over macros whose steps are all single gliders
      std::function<bool(int,vector<u64>)> rec=[&](int k,vector<u64> P)->bool{if(k==n)return true;vector<int> c=singles[k];for(int m:byop[k])if(M[m].b-M[m].a>1)c.push_back(m);
        for(int m:c){if(M[m].a!=k)continue;vector<u64> Q=P;bool ok=true;for(size_t z=0;z<M[m].st.size()&&ok;z++){if(info[m][z].two||banned(m*4+z)||!match(Q,M[m].st[z])){ok=false;break;}const SI&x=info[m][z];if(sidx[x.p][(origin-x.l)&1].empty()){ok=false;break;}::apply(Q,M[m].st[z]);}
          if(!ok)continue;size_t s0=best.q.size();for(size_t z=0;z<M[m].st.size();z++)best.q.push_back(m*4+z);static long cnt=0;if(++cnt>200000)return false;if(rec(M[m].b,Q))return true;best.q.resize(s0);}
        return false;};
      vector<u64> P=E0;P.insert(P.end(),O0.begin(),O0.end());if(!rec(0,P)){fprintf(stderr,"no base route\n");exit(1);}}
    else{std::ifstream f(init);int k;f>>k;best.q.resize(k);for(auto&x:best.q)f>>x;if(getenv("INIT2")){int m0=0;while(m0<(int)M.size()&&isFar(m0))m0++;best.q.push_back(4*MK);std::ifstream f2(getenv("INIT2"));f2>>k;for(int i=0;i<k;i++){int x;f2>>x;best.q.push_back(x+4*m0);}}}if(!full(L,best)){fprintf(stderr,"bad start\n");exit(1);}}
  fprintf(stderr,"start %d steps %zu multi %zu\n",best.val,best.q.size(),multi.size());std::mutex mx;unsigned sd=getenv("SEED")?atoi(getenv("SEED")):1;
  vector<std::unique_ptr<Loc>> LL;for(int i=0;i<TH;i++){LL.emplace_back(new Loc());LL[i]->g.seed(sd*1000+i);}
  vector<Sol> cur(TH,best);
  for(int R=0;R<rounds;R++){vector<std::thread> ts;auto t0=std::chrono::steady_clock::now();
    for(int th=0;th<TH;th++)ts.emplace_back([&,th]{Loc&L=*LL[th];Sol s=(R==0||th%2==0)?best:cur[th];Sol mine=s;Tr t;Work w;double T=T0;for(long it=0;;it++){if((it&255)==0){double x=std::chrono::duration<double>(std::chrono::steady_clock::now()-t0).count()/secs;if(x>=1)break;T=T0*pow(T1/T0,x);}
        if(!propose(L,s,t))continue;L.tries++;int a,b,d;int v=evalT(L,s,t,w,a,b,d);if(v>=1<<30)continue;L.valid++;double de=(v-s.val)/1000.0;if(de<=0||exp(-de/T)*1e9>(double)(L.g()%1000000000)){L.acc++;commit(s,t,w,a,b,d,v);if(s.val<mine.val)mine=s;}}
      cur[th]=mine;std::lock_guard<std::mutex>g(mx);if(mine.val<best.val){best=mine;}});
    for(auto&x:ts)x.join();long a=0,b=0,c=0;for(auto&l:LL){a+=l->tries;b+=l->valid;c+=l->acc;}fprintf(stderr,"round %d best %d.%03d  threads:",R,best.val/1000,best.val%1000);for(auto&s:cur)fprintf(stderr," %d",s.val/1000);{int c3[MG+1]={},k=best.q.size(),b=1<<30,bi=0;for(int i=0;i<(int)best.F[k].size();i++)if(best.F[k][i].ready<=LIMITV&&best.F[k][i].val<b){b=best.F[k][i].val;bi=i;}while(k>0){const E&e=best.F[k][bi];c3[1+e.two]++;if(best.q[k-1]/4==MK){k--;bi=e.par;continue;}k-=1+e.two;bi=e.par;}fprintf(stderr,"  sizes %d/%d/%d/%d/%d",c3[1],c3[2],c3[3],c3[4],c3[5]);}fprintf(stderr," zone %ld/%ld",zok.load(),zs.load());fprintf(stderr," pass %ld/%ld cross %ld/%ld ",pok2.load(),ps.load(),crossok.load(),cross.load());fprintf(stderr,"  tries %ld valid %ld acc %ld sims %ld\n",a,b,c,sims.load());
    Loc L;Sol z;z.q=best.q;if(!full(L,z)||z.val!=best.val)fprintf(stderr,"CHECK value %d vs %d\n",z.val,best.val);save(z.val<(1<<30)?z:best,outf);std::string sf=std::string(outf)+".seq";FILE*o=fopen(sf.c_str(),"w");fprintf(o,"%zu",best.q.size());for(int x:best.q)fprintf(o," %d",x);fprintf(o,"\n");fclose(o);}
  if(getenv("CACHEOUT")){std::string t=std::string(getenv("CACHEOUT"))+".tmp"+std::to_string(getpid());FILE*f=fopen(t.c_str(),"wb");for(auto&m:pc)for(auto&kv:m){int d[2]={kv.first.dt,(int)kv.second};fwrite(&kv.first.a,8,1,f);fwrite(d,4,2,f);}fclose(f);rename(t.c_str(),getenv("CACHEOUT"));}
}
int main(int ac,char**av){{std::ifstream t("taus.txt");int a,c,x,y;while(t>>a>>c>>x>>y){TC[a]=c;TA[a]=x;TZ[a]=y;TH_[a]=true;}{std::ifstream g("gapsall.txt");int i,p,n;while(g>>i>>p>>n){if((int)RP.size()<=i)RP.resize(i+1);RP[i].resize(n);for(auto&v:RP[i])g>>v;}std::ifstream w("swimoff.txt");int a1,m1,e1;while(w>>a1>>m1>>e1>>n){SOFF[a1][m1].resize(n);for(auto&v:SOFF[a1][m1])w>>v;}initG();if(getenv("ZON"))ZON=atoi(getenv("ZON"));if(getenv("ZC"))ZC=atoi(getenv("ZC"));}if(getenv("GAPMAX"))GAPMAX=atoi(getenv("GAPMAX"));} // sam far.txt near.txt dl origin recipes frontier threads out
  std::set<vector<u64>> uniq;exI=-1;origin=atoi(av[4]);
  auto addm=[&](Macro&Q){vector<u64> k{(u64)Q.a,(u64)Q.b};for(auto&s:Q.st){for(auto&g:s.g){k.push_back(g.l+5000);k.push_back(g.p);k.push_back(g.t);}for(auto&r:s.R){k.push_back(r.i);k.push_back(r.m);k.push_back(r.e);k.push_back(r.o);}for(auto&d:s.D){k.push_back(d.i);k.push_back(d.e);k.push_back(d.o);}}if(!uniq.insert(k).second)return;Macro Z=Q;for(int k=Q.a;k<Q.b;k++)Z.ops.push_back(k);memset(Z.mk,0,64);M.push_back(Z);};
  std::ifstream t0(av[1]),t1(av[2]);int n0,n1;t0>>n0;t1>>n1;n=n0+n1;
  loadSec(0,av[1],atoi(av[3]),addm);loadSec(1,av[2],0,addm);W=NT;H=1;byop.resize(n);for(int i=0;i<(int)M.size();i++)byop[M[i].a].push_back(i);
  {const char*rf=av[5],*ff=av[6];av[2]=(char*)rf;av[3]=(char*)ff;av[5]=av[7];av[8]=av[8];}
  std::ifstream rc(av[2]);int nr;rc>>nr;for(int i=0;i<nr;i++){Rec r;rc>>r.cost>>r.st>>r.fr>>r.n>>r.dpar>>r.p1>>r.dl>>r.p2>>r.dt;r.id=i;if(r.dl==9999){sidx[r.p1][r.dpar].push_back(S.size());S.push_back(r);}else{if(abs(r.dl)>=80)continue;didx[r.dpar][r.p1][r.p2][r.dl+80].push_back(DR.size());DR.push_back(r);}}
  for(int a=0;a<8;a++)for(int m=0;m<1000;m++)rc>>swimE[a][m]>>swimC[a][m];
  vector<Fr> f0;{std::ifstream fr(av[3]);int k;fr>>k;for(int i=0;i<k;i++){Fr f;fr>>f.ready>>f.spent>>f.size;f.trail=-(i+2);f0.push_back(f);}}
  int TH=atoi(av[5]);
  sa(f0,av[8],atof(getenv("SECS")?getenv("SECS"):"60"),TH,getenv("INIT"),atof(getenv("T0")?getenv("T0"):"1.0"),atof(getenv("T1")?getenv("T1"):"0.15"),atoi(getenv("LIMIT")),atoi(getenv("ROUNDS")?getenv("ROUNDS"):"1"));}
