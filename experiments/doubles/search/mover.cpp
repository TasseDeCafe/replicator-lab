// Cheapest way (gun intervals) to turn one small constellation into another far away, with one- and two-glider recipes.
// usage: mover recipes.txt frontier.txt origin startcells targetcells K threads smax maxcells out.json
#include <cstdio>
#include <vector>
#include <string>
#include <map>
#include <set>
#include <array>
#include <mutex>
#include <memory>
#include <fstream>
#include <iostream>
#include <sstream>
#include <chrono>
#include <random>
#include <unordered_map>
#include "multi.cpp"
#include "tiny.hpp"
static std::atomic<long> cat[4][3];static std::atomic<long> nsim{0},nbig{0},ncomp{0};
using u64=uint64_t;using std::vector;using P2=std::pair<int,int>;
struct Rec{int cost,st,fr,n,dpar,p1,dl,p2,dt;};static vector<Rec> R;static vector<int> sg[2][2];static vector<int> db[2][2];static int swimE[8][1000],swimC[8][1000];
struct Tr{int c,sx,sy;int cost,st,fr,n;int l1,p1,l2,p2,rec;}; // lanes relative to anchor
struct Con{vector<P2> cells;int lo,hi;vector<std::array<int,5>> res;vector<Tr> tr[2];std::once_flag f1,f2;int nc;std::unique_ptr<std::atomic<char>[]> done;};
static vector<std::unique_ptr<Con>> C;static std::map<vector<P2>,int> idx;static std::mutex im;static int MAXC=28,MAXB=70,DTC=130;
static int intern(vector<P2> v,int&sx,int&sy){if(v.empty()||(int)v.size()>MAXC)return -1;int x=1e9,y=1e9,X=-1e9,Y=-1e9;for(auto&p:v){x=std::min(x,p.first);y=std::min(y,p.second);X=std::max(X,p.first);Y=std::max(Y,p.second);}if(X-x>MAXB||Y-y>MAXB)return -1;sx=x;sy=y;for(auto&p:v){p.first-=x;p.second-=y;}std::sort(v.begin(),v.end());
  std::lock_guard<std::mutex>g(im);auto it=idx.find(v);if(it!=idx.end())return it->second;int id=C.size();auto c=std::make_unique<Con>();c->cells=v;c->nc=v.size();c->lo=1e9;c->hi=-1e9;for(auto&p:v){c->lo=std::min(c->lo,p.first+p.second);c->hi=std::max(c->hi,p.first+p.second);}c->lo-=8;c->hi+=8;C.push_back(std::move(c));idx[v]=id;return id;}
static Con* con(int i){std::lock_guard<std::mutex>g(im);return C[i].get();}
static vector<P2> grab(Sim&s){vector<P2> v;for(int j=s.dirty.top;j<=s.dirty.bottom;++j)for(int q=s.dirty.left;q<=s.dirty.right;++q)for(Word b=s.g[0][j][q];b;b&=b-1)v.push_back({q*64+__builtin_ctzll(b)-center,j-center});return v;}
static int simbig(Sim&s,const Con&c,const int*L,const int*A,int k,vector<P2>&v){static thread_local vector<int> f;f.clear();for(auto&p:c.cells){f.push_back(p.first);f.push_back(p.second);}int mx=0;for(auto&p:c.cells)mx=std::max(mx,p.first);s.fixX=mx+12;if(s.run(f.data(),f.size()/2,L,A,k,900)!=1)return 0;v=grab(s);std::sort(v.begin(),v.end());return 1;}
static bool BIG=getenv("USEBIG")!=nullptr;
static int sim(Sim&s,const Con&c,int l1,int a1,int l2,int a2,int k,int&sx,int&sy,int*qs=nullptr,int*qc=nullptr){static thread_local vector<P2> v;int L[2]={l1,l2},A[2]={a1,a2};nsim++;int r=tiny::run(c.cells,L,A,k,560,v,qs,qc);if(r==2){nbig++;if(!BIG)return -1;r=simbig(s,c,L,A,k,v);}if(r!=1)return -1;return intern(v,sx,sy);}
static void singles(Sim&s,Con&c){std::call_once(c.f1,[&]{int m=c.hi-c.lo+1;c.res.resize(2*m);c.done=std::make_unique<std::atomic<char>[]>(2*m);for(int i=0;i<2*m;i++)c.done[i]=0;});}
static const std::array<int,5>& get1(Sim&s,Con&c,int i){if(!c.done[i].load(std::memory_order_acquire)){int sx=0,sy=0,qs=1<<20,qc=-(1<<20);int r=sim(s,c,c.lo+i/2,i&1,0,0,1,sx,sy,&qs,&qc);c.res[i]={r,sx,sy,qs,qc};c.done[i].store(1,std::memory_order_release);}return c.res[i];}
static void expand(Sim&s,int id){Con&c=*con(id);std::call_once(c.f2,[&]{singles(s,c);std::map<std::array<int,3>,vector<Tr>> B[2];
  auto put=[&](int par,const Tr&t){if(t.c<0||(t.c==id&&!t.sx&&!t.sy))return;auto&V=B[par][{t.c,t.sx,t.sy}];int S=t.st-4*t.l1,F=t.fr-4*t.l1;size_t j=0;for(auto&q:V)if(q.cost<=t.cost&&q.st-4*q.l1>=S&&q.fr-4*q.l1<=F)return;for(size_t i=0;i<V.size();i++)if(!(t.cost<=V[i].cost&&S>=V[i].st-4*V[i].l1&&F<=V[i].fr-4*V[i].l1))V[j++]=V[i];V.resize(j);V.push_back(t);};
  int m=c.hi-c.lo+1;
  for(int l=0;l<m;l++)for(int p=0;p<2;p++){auto r=get1(s,c,2*l+p);int l1=c.lo+l;bool miss=(r[0]==id&&!r[1]&&!r[2]);
    if(!miss&&r[0]>=0)for(int dp=0;dp<2;dp++)for(int q:sg[dp][p])put(dp,Tr{r[0],r[1],r[2],R[q].cost,R[q].st,R[q].fr,R[q].n,l1,p,0,0,q});
    if(miss)continue;
    Con*c1=r[0]>=0?con(r[0]):nullptr;if(c1)singles(s,*c1);std::map<std::array<int,3>,std::array<int,3>> memo;
    for(int dp=0;dp<2;dp++)for(int q:db[dp][p]){const Rec&d=R[q];int l2=l1+d.dl;std::array<int,3> o{-1,0,0};
      bool comp=false;if(c1){int rl=l2-r[1]-r[2]-c1->lo;if(rl<0||rl>=(int)c1->res.size()/2)continue;auto z=get1(s,*c1,2*rl+d.p2);if(z[4]>-(1<<19)&&(z[4]-2*(r[1]-r[2]))-(p-d.dt)>=r[3]-p+6)comp=true;if(z[0]<0&&comp)continue;}
      if(comp||d.dt>=300){if(!c1)continue;ncomp++;int rl=l2-r[1]-r[2]-c1->lo;auto z=get1(s,*c1,2*rl+d.p2);if(z[0]<0)continue;if(z[0]==r[0]&&!z[1]&&!z[2])continue;o={z[0],z[1]+r[1],z[2]+r[2]};}
      else{if((!c1&&d.dt>=90)||d.dt>=170)continue;std::array<int,3> k{l2,d.p2,d.dt};auto it=memo.find(k);if(it!=memo.end())o=it->second;else{int sx=0,sy=0;int z=sim(s,c,l1,p,l2,p-d.dt,2,sx,sy);o={z,sx,sy};memo[k]=o;int g=(c1?0:2)+(d.dt>=100);cat[g][0]++;if(z>=0&&!(z==id&&!sx&&!sy))cat[g][1]++;}
        }
      if(o[0]<0)continue;put(dp,Tr{o[0],o[1],o[2],d.cost,d.st,d.fr,d.n,l1,p,l2,d.p2,q});}}
  for(int dp=0;dp<2;dp++)for(auto&kv:B[dp])for(auto&t:kv.second)c.tr[dp].push_back(t);});}
struct En{int ready,spent,size;int par;};struct Tl{int par;int st_c,ox,oy;Tr t;int ready,start;};
static vector<vector<Tl>> TL;
struct St{int c,ox,oy;vector<En> F;std::mutex m;};
struct SK{int c,x,y;bool operator==(const SK&o)const{return c==o.c&&x==o.x&&y==o.y;}};struct SH{size_t operator()(const SK&k)const{u64 h=k.c*1000003ull+(k.x+2000)*4001ull+(k.y+2000);h*=0x9E3779B97F4A7C15ull;return h^(h>>31);}};
static vector<P2> parse(const char*f){std::ifstream i(f);vector<P2> v;int x,y;while(i>>x>>y)v.push_back({x,y});return v;}
static void selftest(){std::mt19937 g(1);Sim*S=new Sim();int same=0,bad=0,tot=0;Con c;for(int it=0;it<4000;it++){c.cells={{0,0},{1,0},{0,1},{1,1}};int ox=g()%12+4,oy=g()%20-6;if(g()&1)for(auto p:{P2{0,0},P2{1,0},P2{2,0}})c.cells.push_back({p.first+ox,p.second+oy});int mn=0;for(auto&p:c.cells)mn=std::min(mn,p.second);for(auto&p:c.cells)p.second-=mn;std::sort(c.cells.begin(),c.cells.end());
    int L[2]={(int)(g()%36)-8,(int)(g()%36)-8},A[2];A[0]=g()&1;int dt=30+g()%180;A[1]=A[0]-dt;int k=1+(g()&1);vector<P2> v,w;int r=tiny::run(c.cells,L,A,k,600,v);int q=simbig(*S,c,L,A,k,w);tot++;if(r==2)continue;if(r==1){std::sort(v.begin(),v.end());if(q==1&&v==w)same++;else bad++;}else if(q==1)bad++;}
  fprintf(stderr,"selftest same %d bad %d of %d\n",same,bad,tot);}
static bool obst=false;static int obx=0,oby=0;
static bool laneOK(int l){if(!obst)return true;int o=obx+oby;return l<o-6||l>o+8;}
int main(int ac,char**av){if(getenv("OBST")){obst=!getenv("SPLITOUT");sscanf(getenv("OBST"),"%d %d",&obx,&oby);}if(ac==3){std::ifstream rc(av[1]);int nr;rc>>nr;Sim*S=new Sim();Con c;c.cells={{0,0},{0,1},{1,0},{1,1}};int a=0,b=0,cc=0;for(int i=0;i<nr;i++){Rec r;rc>>r.cost>>r.st>>r.fr>>r.n>>r.dpar>>r.p1>>r.dl>>r.p2>>r.dt;if(r.dl==9999)continue;for(int l=-8;l<=10;l++){int L[2]={l,l+r.dl},A[2]={r.p1,r.p1-r.dt};vector<P2> v,w;int x=tiny::run(c.cells,L,A,2,900,v),y=simbig(*S,c,L,A,2,w);std::sort(v.begin(),v.end());if(x==1&&y==1&&v==w)a++;else if(x==1||y==1){b++;if(cc++<12)fprintf(stderr,"l %d dl %d p1 %d dt %d tiny %d(%zu) big %d(%zu)\n",l,r.dl,r.p1,r.dt,x,v.size(),y,w.size());}}}fprintf(stderr,"same %d diff %d\n",a,b);return 0;}
 if(ac==2){selftest();return 0;}std::ifstream rc(av[1]);int nr;rc>>nr;for(int i=0;i<nr;i++){Rec r;rc>>r.cost>>r.st>>r.fr>>r.n>>r.dpar>>r.p1>>r.dl>>r.p2>>r.dt;(r.dl==9999?sg:db)[r.dpar][r.p1].push_back(i);R.push_back(r);}
  for(int a=0;a<8;a++)for(int m=0;m<1000;m++)rc>>swimE[a][m]>>swimC[a][m];
  int origin=atoi(av[3]);int K=atoi(av[6]),TH=atoi(av[7]),SM=atoi(av[8]);MAXC=atoi(av[9]);double wl=ac>11?atof(av[11]):0.5,pen=ac>12?atof(av[12]):0.3,wr=ac>13?atof(av[13]):0.02;
  auto sc=parse(av[4]),tc=parse(av[5]);int sx,sy,tx,ty;int s0=intern(sc,sx,sy),t0=intern(tc,tx,ty);
  std::unordered_map<SK,std::unique_ptr<St>,SH> Q[64];std::mutex qm[64];TL.resize(TH+1);vector<vector<St*>> bucket(SM+20);std::mutex bm;
  auto state=[&](int c,int x,int y){SK k{c,x,y};int h=SH()(k)&63;std::lock_guard<std::mutex>g(qm[h]);auto&p=Q[h][k];if(!p){p=std::make_unique<St>();p->c=c;p->ox=x;p->oy=y;}return p.get();};
  auto push=[&](St*v,int th,int ready,int spent,int size,const Tl&t){if(spent>SM)return;{std::lock_guard<std::mutex>g(v->m);for(auto&f:v->F)if(f.ready<=ready&&(f.spent<spent||(f.spent==spent&&f.size<=size)))return;bool nw=true;for(auto&f:v->F)if(f.spent==spent)nw=false;size_t j=0;for(size_t i=0;i<v->F.size();i++){auto&f=v->F[i];if(!(ready<=f.ready&&(spent<f.spent||(spent==f.spent&&size<=f.size))))v->F[j++]=f;}v->F.resize(j);TL[th].push_back(t);v->F.push_back({ready,spent,size,(int)((TL[th].size()-1)*16+th)});if(!nw)return;}
    std::lock_guard<std::mutex>g(bm);bucket[spent].push_back(v);};
  {std::ifstream f(av[2]);int k;f>>k;St*s=state(s0,sx,sy);for(int i=0;i<k;i++){int r,a,b;f>>r>>a>>b;s->F.push_back({r,a,b,-(i+2)});bucket[a].push_back(s);}}
  if(getenv("SEEDS")){for(auto&b:bucket)b.clear();for(auto&q:Q)q.clear();std::ifstream f(getenv("SEEDS"));int m;f>>m;for(int i=0;i<m;i++){int r,a,b,nc;f>>r>>a>>b>>nc;vector<P2> v(nc);for(auto&p:v)f>>p.first>>p.second;int x,y;int id=intern(v,x,y);if(id<0)continue;St*s=state(id,x,y);s->F.push_back({r,a,b,-(i+2)});bucket[a].push_back(s);}}
  auto T0=std::chrono::steady_clock::now();St*goal=state(t0,tx,ty);
  double fw=ac>14?atof(av[14]):0.0;double gx=0,gy=0,gf=-1e9;for(auto&p:tc){gx+=p.first;gy+=p.second;gf=std::max(gf,double(p.second-p.first)/2);}gx/=tc.size();gy/=tc.size();
  auto H=[&](St*s,int sp){Con&c=*con(s->c);double mx=0,my=0,fr=-1e9;for(auto&p:c.cells){mx+=p.first;my+=p.second;fr=std::max(fr,double(p.second-p.first)/2);}mx=mx/c.nc+s->ox;my=my/c.nc+s->oy;fr+=(s->oy-s->ox)/2.0;double a=fw*fabs(gf-fr)+(1-fw)*fabs(((gy-my)-(gx-mx))/2),b=(gx-mx)+(gy-my);int r=1e9;for(auto&f:s->F)if(f.spent==sp)r=std::min(r,f.ready);return a+wl*fabs(b)+pen*c.nc+wr*r;};
  int found=-1;for(int sp=0;sp<=SM;sp++){auto v=bucket[sp];std::sort(v.begin(),v.end());v.erase(std::unique(v.begin(),v.end()),v.end());
    vector<std::pair<double,St*>> w;for(auto*s:v){bool ok=false;for(auto&f:s->F)if(f.spent==sp)ok=true;if(ok&&s!=goal)w.push_back({H(s,sp),s});}
    size_t tot=w.size();if((int)w.size()>K){std::nth_element(w.begin(),w.begin()+K,w.end());w.resize(K);}
    if(!w.empty()&&(sp%8==0)){auto m=*std::min_element(w.begin(),w.end());if(sp==0)fprintf(stderr,"target centre %.1f %.1f front %.1f wl %.2f pen %.2f wr %.3f fw %.2f\n",gx,gy,gf,wl,pen,wr,fw);fprintf(stderr,"spent %d states %zu con %zu best h %.1f at (%d,%d) cells %d  %.0fs goal %d\n",sp,tot,C.size(),m.first,m.second->ox,m.second->oy,con(m.second->c)->nc,std::chrono::duration<double>(std::chrono::steady_clock::now()-T0).count(),found);}
    std::atomic<size_t> i{0};vector<std::thread> ts;for(int th=0;th<TH;th++)ts.emplace_back([&,th]{Sim*sm=new Sim();for(;;){size_t j=i++;if(j>=w.size())break;St*s=w[j].second;expand(*sm,s->c);Con&c=*con(s->c);int an=s->ox+s->oy;int dp=(origin-an)&1;
        vector<En> F;{std::lock_guard<std::mutex>g(s->m);for(auto&f:s->F)if(f.spent==sp)F.push_back(f);}
        for(int e=0;e<2;e++)for(auto&t:c.tr[e]){int lane=an+t.l1;if(((origin-lane)&1)!=e)continue;if(!laneOK(lane)||(R[t.rec].dl!=9999&&!laneOK(an+t.l2)))continue;if(obst){Con&d=*con(t.c);bool bad=false;for(auto&p:d.cells){int x=p.first+s->ox+t.sx-obx,y=p.second+s->oy+t.sy-oby;if(x>=-4&&x<=5&&y>=-4&&y<=5){bad=true;break;}}if(bad)continue;}St*v=state(t.c,s->ox+t.sx,s->oy+t.sy);int b=5+4*(origin-lane);int start=b+t.st,fr=b+t.fr;
          for(auto&f:F){int ex=0,ec=0;if(start<f.ready){int miss=f.ready-start;if(miss>=1000)continue;ex=swimE[f.ready&7][miss];ec=swimC[f.ready&7][miss];}
            push(v,th,fr,sp+t.cost+ex,f.size+t.n+ec,Tl{f.par,s->c,s->ox,s->oy,t,f.ready,start});}}}delete sm;});
    for(auto&t:ts)t.join();
    for(auto&f:goal->F)if(found<0||f.spent<found)found=f.spent;
    if(found>=0&&sp>=found+4)break;}
  if(getenv("SPLITOUT")){ // every visited state that contains an untouched block at the obstacle position
    FILE*f=fopen(getenv("SPLITOUT"),"w"),*g=fopen((std::string(getenv("SPLITOUT"))+".json").c_str(),"w");long m=0;std::string body;fprintf(g,"[");for(auto&q:Q)for(auto&kv:q){St&s=*kv.second;Con&c=*con(s.c);if(s.F.empty())continue;int in=0;bool near=false;vector<P2> rest;for(auto&p:c.cells){int x=p.first+s.ox-obx,y=p.second+s.oy-oby;if(x>=0&&x<2&&y>=0&&y<2)in++;else{if(x>=-4&&x<=5&&y>=-4&&y<=5)near=true;rest.push_back({p.first+s.ox,p.second+s.oy});}}
      if(in!=4||near||rest.empty())continue;for(auto&e:s.F){char b[64];snprintf(b,64,"%d %d %d %zu",e.ready,e.spent,e.size,rest.size());body+=b;for(auto&p:rest){snprintf(b,64," %d %d",p.first,p.second);body+=b;}body+="\n";
        fprintf(g,"%s{\"trail\":[",m?",\n":"");int t=e.par;bool cm=false;while(t>=0){Tl&T=TL[t&15][t>>4];int an=T.ox+T.oy;bool two=R[T.t.rec].dl!=9999;fprintf(g,"%s[%d,%d,%d,%d,%d,%d,%d,%d,%d]",cm?",":"",-1,an+T.t.l1,T.t.p1,two?1:0,two?an+T.t.l2:0,T.t.p2,T.t.rec,T.ready,T.start);cm=true;t=T.par;}fprintf(g,"],\"root\":%d}",-t-2);m++;}}
    fprintf(f,"%ld\n%s",m,body.c_str());fclose(f);fprintf(g,"]\n");fclose(g);fprintf(stderr,"splits %ld\n",m);}
  if(getenv("LIB")){FILE*f=fopen(getenv("LIB"),"w");for(auto&q:Q)for(auto&kv:q){St&s=*kv.second;if(s.c!=s0||s.F.empty())continue;for(auto&e:s.F)fprintf(f,"%d %d %d %d\n",s.ox-sx,s.oy-sy,e.spent,e.ready);}fclose(f);}
  FILE*o=fopen(av[10],"w");fprintf(o,"[");bool first=true;std::sort(goal->F.begin(),goal->F.end(),[](const En&a,const En&b){return a.spent<b.spent;});
  for(auto&f:goal->F){fprintf(o,"%s{\"ready\":%d,\"spent\":%d,\"size\":%d,\"trail\":[",first?"":",\n",f.ready,f.spent,f.size);first=false;int t=f.par;bool c=false;while(t>=0){Tl&T=TL[t&15][t>>4];int an=T.ox+T.oy;bool two=R[T.t.rec].dl!=9999;fprintf(o,"%s[%d,%d,%d,%d,%d,%d,%d,%d,%d]",c?",":"",-1,an+T.t.l1,T.t.p1,two?1:0,two?an+T.t.l2:0,T.t.p2,T.t.rec,T.ready,T.start);c=true;t=T.par;}fprintf(o,"],\"root\":%d}",-t-2);
    fprintf(stderr,"goal spent %d ready %d\n",f.spent,f.ready);}
  fprintf(o,"]\n");fclose(o);for(int g=0;g<4;g++)fprintf(stderr,"c1 %s dt>=100 %d: sims %ld useful %ld\n",g<2?"ok":"none",g&1,cat[g][0].load(),cat[g][1].load());fprintf(stderr,"sims %ld big %ld composed %ld\n",nsim.load(),nbig.load(),ncomp.load());fprintf(stderr,"done %.0fs constellations %zu\n",std::chrono::duration<double>(std::chrono::steady_clock::now()-T0).count(),C.size());}
