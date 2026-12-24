// From each reference state search one- and two-glider recipes for cheaper ways to rejoin the reference path.
// usage: detour recipes.txt states.txt origin first last K threads smax reach out.json
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>
#include <string>
#include <map>
#include <array>
#include <mutex>
#include <memory>
#include <atomic>
#include <thread>
#include <algorithm>
#include <fstream>
#include <iostream>
#include <chrono>
#include <unordered_map>
#include <cmath>
#include "tiny.hpp"
using u64=uint64_t;using std::vector;using P2=std::pair<int,int>;using tiny::B;
struct Rec{int cost,st,fr,n,dpar,p1,dl,p2,dt;};static vector<Rec> R;static vector<int> sg[2][2],db[2][2];static int swimE[8][1000],swimC[8][1000];
static vector<vector<P2>> ref;
// ---- per start state context
struct Ctx{int X0,Y0;B zone,keep,s0;vector<char> laneok;int llo;} cx; // board coordinate = cell - (X0,Y0)
static inline int popdiff(const B&a,const B&b){int p=0;for(int i=1;i<=64;i++)p+=__builtin_popcountll(a.r[i]^b.r[i]);return p;}
static int run(const B&s,const int*lane,const int*ahead,int k,B&out,int&qs,int&qc,int&cnt){ // lanes in board coordinates
  B R[4];memset(R,0,sizeof R);R[0]=s;tiny::step(R[0],R[1],1,64);B bg[2]={R[0],R[1]};int inj[2]={0,0},gx[2],gy[2];
  for(int i=0;i<k;i++){int s2=lane[i];int x=std::min(58,s2-4),y=s2-x;if(x<3||y>58)return 0;inj[i]=-2*(x-y)-ahead[i];gx[i]=x;gy[i]=y;}
  int t=inj[0];if(k>1&&inj[1]<t)t=inj[1];int cur=t&1;R[(cur+3)&3]=R[cur^1];int last=k>1?std::max(inj[0],inj[1]):inj[0],end=last+560;int pp0=tiny::pop(bg[0])+5,pp1=tiny::pop(bg[1])+5;int pc=-1;
  for(;;){for(int i=0;i<k;i++)if(t==inj[i]){B&b=R[cur];u64 m=u64(0x1F)<<(gx[i]-1);for(int r=gy[i]-2;r<=gy[i]+3;r++)if(b.r[r+1]&m)return 0;for(auto&q:tiny::T[0])b.r[gy[i]+q[1]+1]|=u64(1)<<(gx[i]+q[0]);}
    if(t>=end)return 0;int nx=(cur+1)&3;tiny::step(R[cur],R[nx],1,64);cur=nx;t++;B&b=R[cur];
    if(k==1&&pc<0&&t>last){if(tiny::pop(b)!=((t&1)?pp1:pp0))pc=t+ahead[0];}
    if((t&3)==0){const B&g=bg[0];u64 bad=0,lr=0;for(int i=1;i<=64;i++){u64 d=b.r[i]^g.r[i];bad|=d&cx.zone.r[i];lr|=d;if(i<=2||i>=63)bad|=d;}if(bad||(lr&(u64(3)|u64(3)<<62)))return 0;
      if(t>last+8&&!memcmp(&b.r[1],&R[(cur+2)&3].r[1],512))break;}}
  qs=t-4+ahead[0];qc=pc<0?t+ahead[0]:pc;out=R[cur];out.r[0]=out.r[65]=0;cnt=tiny::pop(out);return 1;}
struct Tr{int c;int cost,st,fr,n;int l1,p1,l2,p2,rec;};
struct Con{B b;int nc;int h;vector<std::array<int,3>> res;std::unique_ptr<std::atomic<char>[]> done;vector<Tr> tr[2];std::once_flag f1,f2;};
static vector<std::unique_ptr<Con>> C;static std::unordered_map<u64,int> idx;static std::mutex im;static vector<std::pair<int,B>> goals;static int start;static double GA=0.22,PER=2.9;static int NCMAX;
static u64 hb(const B&b){u64 h=1;for(int i=1;i<=64;i++){h^=b.r[i];h*=0x9E3779B97F4A7C15ull;h^=h>>29;h*=0xBF58476D1CE4E5B9ull;h^=h>>32;}return h;}
static int intern(const B&b,int nc){if(nc>NCMAX)return -1;for(int i=1;i<=64;i++)if((b.r[i]^cx.s0.r[i])&cx.keep.r[i])return -1;u64 h=hb(b);{std::lock_guard<std::mutex>g(im);auto it=idx.find(h);if(it!=idx.end())return it->second;}
  auto c=std::make_unique<Con>();c->b=b;c->nc=nc;double v=1e9;for(auto&g:goals)v=std::min(v,GA*popdiff(b,g.second)-PER*(g.first-start));c->h=int(v*100);std::lock_guard<std::mutex>g(im);auto it=idx.find(h);if(it!=idx.end())return it->second;int id=C.size();C.push_back(std::move(c));idx[h]=id;return id;}
static Con* con(int i){std::lock_guard<std::mutex>g(im);return C[i].get();}
static int LN=125;static std::atomic<long> nsim{0};
static const std::array<int,3>& get1(Con&c,int i){std::call_once(c.f1,[&]{c.res.resize(2*LN);c.done=std::make_unique<std::atomic<char>[]>(2*LN);for(int j=0;j<2*LN;j++)c.done[j]=0;});
  if(!c.done[i].load(std::memory_order_acquire)){int L[1]={i/2},A[1]={i&1};B o;int qs=1<<20,qc=-(1<<20),cnt=0;int r=-1;if(cx.laneok[i/2]){nsim++;r=run(c.b,L,A,1,o,qs,qc,cnt)==1?intern(o,cnt):-1;}c.res[i]={r,qs,qc};c.done[i].store(1,std::memory_order_release);}return c.res[i];}
static void expand(int id){Con&c=*con(id);std::call_once(c.f2,[&]{std::unordered_map<int,vector<Tr>> Bk[2];
  auto put=[&](int par,const Tr&t){if(t.c<0||t.c==id)return;auto&V=Bk[par][t.c];int S=t.st-4*t.l1,F=t.fr-4*t.l1;for(auto&q:V)if(q.cost<=t.cost&&q.st-4*q.l1>=S&&q.fr-4*q.l1<=F)return;size_t j=0;for(size_t i=0;i<V.size();i++)if(!(t.cost<=V[i].cost&&S>=V[i].st-4*V[i].l1&&F<=V[i].fr-4*V[i].l1))V[j++]=V[i];V.resize(j);V.push_back(t);};
  for(int l=4;l<LN;l++){if(!cx.laneok[l])continue;for(int p=0;p<2;p++){auto r=get1(c,2*l+p);
    if(r[0]==id)continue; if(r[0]>=0)for(int dp=0;dp<2;dp++)for(int q:sg[dp][p])put(dp,Tr{r[0],R[q].cost,R[q].st,R[q].fr,R[q].n,l,p,0,0,q});
    Con*c1=r[0]>=0?con(r[0]):nullptr;std::map<std::array<int,3>,int> memo;
    for(int dp=0;dp<2;dp++)for(int q:db[dp][p]){const Rec&d=R[q];int l2=l+d.dl;if(l2<4||l2>=LN||!cx.laneok[l2])continue;int o=-1;bool comp=false;
      if(c1){auto z=get1(*c1,2*l2+d.p2);if(z[2]>-(1<<19)&&z[2]-(p-d.dt)>=r[1]-p+6){comp=true;o=z[0];}}
      if(!comp){if((!c1&&d.dt>=90)||d.dt>=170)continue;std::array<int,3> k{l2,d.p2,d.dt};auto it=memo.find(k);if(it!=memo.end())o=it->second;else{int L[2]={l,l2},A[2]={p,p-d.dt};B b;int qs,qc,cnt=0;nsim++;o=run(c.b,L,A,2,b,qs,qc,cnt)==1?intern(b,cnt):-1;memo[k]=o;}}
      if(o>=0)put(dp,Tr{o,d.cost,d.st,d.fr,d.n,l,p,l2,d.p2,q});}}}
  for(int dp=0;dp<2;dp++)for(auto&kv:Bk[dp])for(auto&t:kv.second)c.tr[dp].push_back(t);});}
struct En{int ready,spent,size;int par;int rin;};struct Tl{int par;Tr t;int ready,start;};
int main(int ac,char**av){std::ifstream rc(av[1]);int nr;rc>>nr;for(int i=0;i<nr;i++){Rec r;rc>>r.cost>>r.st>>r.fr>>r.n>>r.dpar>>r.p1>>r.dl>>r.p2>>r.dt;(r.dl==9999?sg:db)[r.dpar][r.p1].push_back(i);R.push_back(r);}for(int a=0;a<8;a++)for(int m=0;m<1000;m++)rc>>swimE[a][m]>>swimC[a][m];
  {std::ifstream f(av[2]);int m;f>>m;ref.resize(m);for(auto&v:ref){int k;f>>k;v.resize(k);for(auto&p:v)f>>p.first>>p.second;}}
  int origin=atoi(av[3]),I0=atoi(av[4]),I1=atoi(av[5]),K=atoi(av[6]),TH=atoi(av[7]),SM=atoi(av[8]),reach=atoi(av[9]);FILE*out=fopen(av[10],"w");auto T0=std::chrono::steady_clock::now();
  auto objects=[&](const vector<P2>&v){vector<vector<P2>> o;std::map<P2,int> id;for(auto&p:v)id[p]=-1;for(auto&p:v){if(id[p]>=0)continue;int k=o.size();o.push_back({});vector<P2> st{p};id[p]=k;while(!st.empty()){auto q=st.back();st.pop_back();o[k].push_back(q);for(int a=-2;a<=2;a++)for(int b=-2;b<=2;b++){auto it=id.find({q.first+a,q.second+b});if(it!=id.end()&&it->second<0){it->second=k;st.push_back(it->first);}}}}return o;};
  int n=ref.size()-1;
  for(int I=I0;I<std::min(I1,n-1);I++){start=I;C.clear();idx.clear();goals.clear();
    std::map<P2,int> cs;auto diff=[&](int a,int b){vector<P2> d;std::set_symmetric_difference(ref[a].begin(),ref[a].end(),ref[b].begin(),ref[b].end(),std::back_inserter(d));return d;};
    // centre the board on the next few steps
    int x0=1e9,x1=-1e9,y0=1e9,y1=-1e9;int used=0;for(int j=I;j<std::min(n,I+reach);j++){int a=x0,b=x1,c=y0,d=y1;for(auto&p:diff(j,j+1)){a=std::min(a,p.first);b=std::max(b,p.first);c=std::min(c,p.second);d=std::max(d,p.second);}if(b-a>43||d-c>43)break;x0=a;x1=b;y0=c;y1=d;used=j+1;}
    if(used<I+2){fprintf(stderr,"%d skipped\n",I);continue;}
    cx.X0=(x0+x1)/2-32;cx.Y0=(y0+y1)/2-32;memset(&cx.zone,0,sizeof(B));cx.laneok.assign(LN,1);
    auto board=[&](const vector<P2>&v,bool zone){B b;memset(&b,0,sizeof b);for(auto&o:objects(v)){bool in=true;for(auto&p:o){int x=p.first-cx.X0,y=p.second-cx.Y0;if(x<3||x>60||y<3||y>60)in=false;}
        if(in){for(auto&p:o)b.r[p.second-cx.Y0+1]|=u64(1)<<(p.first-cx.X0);}else if(zone){for(auto&p:o){int x=p.first-cx.X0,y=p.second-cx.Y0;for(int a=-4;a<=4;a++)for(int c=-4;c<=4;c++){int X=x+a,Y=y+c;if(X>=0&&X<64&&Y>=0&&Y<64)cx.zone.r[Y+1]|=u64(1)<<X;}
            int lane=x+y;if(x-y>-10)for(int l=lane-5;l<=lane+6;l++)if(l>=0&&l<LN&&(x>58||y<4||x-y>=0))if(x>57||y<5)cx.laneok[l]=0;}}}return b;};
    B s0=board(ref[I],true);NCMAX=tiny::pop(s0)+34;
    std::vector<P2> r0=ref[I];auto tick=[&](const vector<P2>&v){std::map<P2,int> c;for(auto&p:v)for(int a=-1;a<=1;a++)for(int b=-1;b<=1;b++)if(a||b)c[{p.first+a,p.second+b}]++;vector<P2> o;for(auto&k:c)if(k.second==3||(k.second==2&&std::binary_search(v.begin(),v.end(),k.first)))o.push_back(k.first);return o;};
    std::map<u64,std::pair<int,int>> goalof;for(int j=I+1;j<=used;j++){B b=board(ref[j],false);goals.push_back({j,b});goalof[hb(b)]={j,0};B o=board(tick(ref[j]),false);if(memcmp(&o,&b,sizeof b)){goals.push_back({j,o});goalof.insert({hb(o),{j,1}});}}
    // objects untouched by every goal must survive
    memset(&cx.keep,0,sizeof(B));cx.s0=s0;for(auto&o:objects(ref[I])){bool in=true,same=true;for(auto&p:o){int x=p.first-cx.X0,y=p.second-cx.Y0;if(x<3||x>60||y<3||y>60)in=false;}if(!in)continue;for(int j=I+1;j<=used;j++)for(auto&p:o)if(!std::binary_search(ref[j].begin(),ref[j].end(),p))same=false;if(same)for(auto&p:o)cx.keep.r[p.second-cx.Y0+1]|=u64(1)<<(p.first-cx.X0);}
    {int lo=1e9,hi=-1e9;for(int j=I;j<used;j++)for(auto&p:diff(j,j+1)){int l=p.first+p.second-cx.X0-cx.Y0;lo=std::min(lo,l);hi=std::max(hi,l);}for(int l=0;l<LN;l++)if(l<lo-9||l>hi+9)cx.laneok[l]=0;}
    int id0=intern(s0,tiny::pop(s0));std::unordered_map<int,vector<En>> F;std::mutex fm[64];vector<vector<Tl>> TL(TH+1);vector<vector<int>> bucket(SM+12);std::mutex bm;std::unordered_map<int,int> dummy;
    struct SF{vector<En> F;std::mutex m;};vector<std::unique_ptr<SF>> sf;std::mutex sfm;auto st=[&](int c){std::lock_guard<std::mutex>g(sfm);if((int)sf.size()<=c)sf.resize(c+4096);if(!sf[c])sf[c]=std::make_unique<SF>();return sf[c].get();};
    {double lc=0;int cnt=0;for(auto&p:diff(I,I+1)){lc+=p.first+p.second;cnt++;}int bc=5+4*(origin-int(std::floor(lc/std::max(1,cnt))));for(int r:{-1000000,-90,-60,-30,0,30,60,90})st(id0)->F.push_back({r<-1000?r:bc+r,0,0,-1,r<-1000?-1000000:r});}bucket[0].push_back(id0);
    for(int sp=0;sp<=SM;sp++){auto v=bucket[sp];std::sort(v.begin(),v.end());v.erase(std::unique(v.begin(),v.end()),v.end());vector<std::pair<int,int>> w;for(int c:v){bool ok=false;for(auto&f:st(c)->F)if(f.spent==sp)ok=true;if(ok)w.push_back({con(c)->h,c});}
      if((int)w.size()>K){std::nth_element(w.begin(),w.begin()+K,w.end());w.resize(K);}
      std::atomic<size_t> i{0};vector<std::thread> ts;for(int th=0;th<TH;th++)ts.emplace_back([&,th]{for(;;){size_t j=i++;if(j>=w.size())break;int c=w[j].second;if(sp+3>SM)break;expand(c);Con&k=*con(c);SF*s=st(c);vector<En> fr;{std::lock_guard<std::mutex>g(s->m);for(auto&f:s->F)if(f.spent==sp)fr.push_back(f);}
          for(int e=0;e<2;e++)for(auto&t:k.tr[e]){int lane=t.l1+cx.X0+cx.Y0;if(((origin-lane)&1)!=e)continue;int b=5+4*(origin-lane),start=b+t.st,free=b+t.fr;SF*d=st(t.c);
            for(auto&f:fr){int ex=0,ec=0;if(start<f.ready){int miss=f.ready-start;if(miss>=1000)continue;ex=swimE[f.ready&7][miss];ec=swimC[f.ready&7][miss];}int ns=sp+t.cost+ex,nz=f.size+t.n+ec;if(ns>SM)continue;bool nw=true;
              {std::lock_guard<std::mutex>g(d->m);bool dom=false;for(auto&q:d->F)if(q.rin>=f.rin&&q.ready<=free&&(q.spent<ns||(q.spent==ns&&q.size<=nz))){dom=true;break;}if(dom)continue;for(auto&q:d->F)if(q.spent==ns)nw=false;TL[th].push_back({f.par,t,f.ready,start});d->F.push_back({free,ns,nz,(int)((TL[th].size()-1)*16+th),f.rin});}
              if(nw){std::lock_guard<std::mutex>g(bm);bucket[ns].push_back(t.c);}}}}});
      for(auto&t:ts)t.join();}
    int nh=0;std::map<int,int> bestj;for(auto&g:goalof){auto it=idx.find(g.first);if(it==idx.end())continue;SF*s=st(it->second);int j=g.second.first;for(auto&f:s->F){if(f.spent>3.3*(j-I)+1.5||f.spent==0)continue;if(!bestj.count(j)||f.spent<bestj[j])bestj[j]=f.spent;
        fprintf(out,"{\"a\":%d,\"b\":%d,\"flip\":%d,\"spent\":%d,\"trail\":[",I,j,g.second.second,f.spent);int t=f.par;bool cm=false;int off=cx.X0+cx.Y0;while(t>=0){Tl&T=TL[t&15][t>>4];bool two=R[T.t.rec].dl!=9999;fprintf(out,"%s[-1,%d,%d,%d,%d,%d,%d,%d,%d]",cm?",":"",T.t.l1+off,T.t.p1,two?1:0,two?T.t.l2+off:0,T.t.p2,T.t.rec,T.ready,T.start);cm=true;t=T.par;}fprintf(out,"]}\n");nh++;}}
    fflush(out);fprintf(stderr,"%d->%d states %zu sims %ld hits %d :",I,used,C.size(),nsim.load(),nh);for(auto&k:bestj)fprintf(stderr," +%d:%d",k.first-I,k.second);fprintf(stderr,"  %.0fs\n",std::chrono::duration<double>(std::chrono::steady_clock::now()-T0).count());}
  fclose(out);}
