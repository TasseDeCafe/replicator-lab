// Exhaustive search of pulse sequences (gaps>=90) from a clean p120 stream back to a clean stream.
// usage: dfs maxPulses cmax maxDur gmax minOuts threads popmax
#include "sim.hpp"
#include <thread>
#include <atomic>
#include <mutex>
#include <unordered_map>
#include <memory>
#include <string>
#include <chrono>
#include <cstdlib>
static int MP,CM,MD,GM,MO,TH,PM;static int LO=0; static std::mutex omx; static std::atomic<long> leaves{0},nodes{0},dups{0},hits{0},work{0};

static int NEED[12];static std::atomic<long> cut{0};
// number of isolated NE gliders still on the board
static int flying(const Bd&b){int tot=0;for(int j=0;j<4;j++){static thread_local int x0[4],y0[4];static thread_local bool init=false;if(!init){for(int q=0;q<4;q++){x0[q]=y0[q]=99;for(auto&p:gNE[q]){x0[q]=std::min(x0[q],p[0]);y0[q]=std::min(y0[q],p[1]);}}init=true;}
    int X[5],Y[5];for(int c=0;c<5;c++){X[c]=gNE[j][c][0]-x0[j];Y[c]=gNE[j][c][1]-y0[j];}
    u64 M[66];const u64*B=b.r;u64 any=0;for(int i=1;i<=62;i++){M[i]=(B[i+Y[0]]>>X[0])&(B[i+Y[1]]>>X[1])&(B[i+Y[2]]>>X[2])&(B[i+Y[3]]>>X[3])&(B[i+Y[4]]>>X[4]);any|=M[i];}
    if(!any)continue;for(int i=3;i<=60;i++)for(u64 m=M[i];m;m&=m-1){int x=__builtin_ctzll(m);if(x<2||x>58)continue;u64 w=u64(127)<<(x-2);int c=0;for(int r=i-2;r<=std::min(64,i+4);r++)c+=__builtin_popcountll(B[r]&w);if(c==5)tot++;}}
  return tot;}
struct Shard{std::mutex m;std::unordered_map<u64,int> h;};static Shard sh[256];
static inline u64 mix(u64 h,u64 v){h^=v;h*=0x9E3779B97F4A7C15ull;h^=h>>29;h*=0xBF58476D1CE4E5B9ull;h^=h>>32;return h;}
static u64 key(const Run&R,int D,int p){u64 h=p+17;for(int i=1;i<=64;i++)h=mix(h,R.b.r[i]);h=mix(h,(u64)(R.t-120*R.nextGun+100000));for(int i=0;i<R.nout;i++){h=mix(h,R.out[i].d+1000);h=mix(h,(u64)(R.out[i].tau-D+100000));}return h;}
static bool seen(u64 k,int v){auto&s=sh[k>>56];std::lock_guard<std::mutex>g(s.m);auto it=s.h.find(k);if(it==s.h.end()){s.h[k]=v;return false;}if(it->second<=v)return true;it->second=v;return false;}
struct Ctx{std::vector<std::unique_ptr<Run[]>> hist;std::string buf;};
static void emit(Ctx&C,const int*D,int n,const Run&R,int c,Out*o,int no){
  if(no<MO)return;hits++;std::sort(o,o+no);char s[256];int L=snprintf(s,256,"%d",D[0]);for(int i=1;i<n;i++)L+=snprintf(s+L,256-L," %d",D[i]-D[i-1]);
  L+=snprintf(s+L,256-L," | %d %d |",c,R.t);for(int i=0;i<no;i++)L+=snprintf(s+L,256-L," %d %d",o[i].d+6,o[i].tau);L+=snprintf(s+L,256-L,"\n");C.buf.append(s,L);
  if(C.buf.size()>1<<11){std::lock_guard<std::mutex>g(omx);fwrite(C.buf.data(),1,C.buf.size(),stdout);C.buf.clear();}}
constexpr int HL=420;
static int popMinusGun(const Run&R){ // approx: total - 5*guns that are intact is costly; use cleaned board
  Bd b=R.b;for(int n=R.nextGun-1;n>=0;n--){int e=R.t-120*n,q=e>>2,k=e&3;bool all=true;for(auto p:gSE[k]){int x=p[0]-5+q+O,y=p[1]-11+q+O;if(x<0||x>63||y<0||y>63||!(b.r[y+1]>>x&1)){all=false;break;}}if(!all)break;for(auto p:gSE[k]){int x=p[0]-5+q+O,y=p[1]-11+q+O;b.r[y+1]&=~(u64(1)<<x);}}
  return popc(b);}
static void go(Ctx&C,Run R,int*D,int n){ // R: forked state with pulse n-1 just added
  bool leaf=n==MP; int Dl=D[n-1]; int tmax=120*CM+130; Out o[8];int no;
  if(leaf){leaves++;int p1=-1,p2=-2;
    while(!R.dead&&R.t<tmax){advance(R);if((R.t&3)==0){int p=popc(R.b);if(p==p1&&p1==p2&&p%5==0&&p<=45){int c=cleanCheck(R,o,no);if(c>=0){if(c<=CM)emit(C,D,n,R,c,o,no);return;}}
        if(p>110&&R.t>Dl+60)return; p2=p1;p1=p;}}
    return;}
  nodes++;
  Run*H=C.hist[n].get();int t0=R.t;int len=0;H[len++]=R;int tend=std::min(tmax,std::min(t0+HL-1,Dl+GM+80));int clean=-1;int p1=-1,p2=-2;bool checked=false;
  while(R.t<tend){advance(R);if(R.dead)break;H[len++]=R;
    if(R.t==Dl+60&&n>=2&&!checked){checked=true;if(seen(key(R,Dl,D[0]),Dl-D[0])){dups++;return;}}
    if((R.t&3)==0){int p=popc(R.b);if(p==p1&&p1==p2&&p%5==0&&p<=45){int c=cleanCheck(R,o,no);if(c>=0){clean=R.t;if(c<=CM)emit(C,D,n,R,c,o,no);break;}}p2=p1;p1=p;}}
  int left=MP-n-1; // pulses after child
  for(int g=left==0?std::max(90,LO+1-90-(Dl-D[0])):90;g<=GM;g++){int Dn=Dl+g;if(Dn-D[0]+90*left+90>MD)break;
    int s=std::max(t0,Dn+4*IQ);int tc=-1;for(int t=s;t-t0<len;t++)if(touch(H[t-t0].b,Dn,t)){tc=t;break;}
    if(tc<0)continue; if(tc==Dn+4*IQ)continue; // debris out of range
    if(left==0&&PM<999&&popMinusGun(H[tc-t0])>PM)continue;
    if(NEED[n]&&H[tc-t0].nout<NEED[n]&&H[tc-t0].nout+flying(H[tc-t0].b)<NEED[n]){cut++;continue;}Run F=H[tc-t0];addInput(F.b,Dn,tc);D[n]=Dn;go(C,F,D,n+1);}
}
int main(int ac,char**av){MP=atoi(av[1]);CM=atoi(av[2]);MD=atoi(av[3]);GM=atoi(av[4]);MO=atoi(av[5]);TH=atoi(av[6]);PM=atoi(av[7]);initG();if(getenv("NEED")){std::string z=getenv("NEED");for(size_t i=0;i<z.size()&&i<12;i++)NEED[i]=z[i]-'0';}if(getenv("LO"))LO=atoi(getenv("LO"));
  std::vector<std::array<int,2>> items;for(int p=1;p<=8;p++)for(int g=90;g<=GM;g++)items.push_back({p,g});
  auto T0=std::chrono::steady_clock::now();
  std::vector<std::thread> th;for(int i=0;i<TH;i++)th.emplace_back([&]{Ctx C;for(int k=0;k<8;k++)C.hist.emplace_back(new Run[HL+2]);
    for(;;){long w=work++;if(w>=(long)items.size())break;int p=items[w][0],g=items[w][1];
      Run R;memset(&R,0,sizeof R);R.t=-88;R.nextGun=0;while(120*R.nextGun+4*GQ<=R.t)R.nextGun++;int D[8];D[0]=p;
      std::vector<Run> H;bool in=false;while(R.t<p+GM+100){if(!in&&R.t==p+4*IQ){addInput(R.b,p,R.t);in=true;}H.push_back(R);advance(R);if(R.dead)break;Out o[8];int no;if((R.t&3)==0&&R.t>p+30){int c=cleanCheck(R,o,no);if(c>=0)break;}}
      int left=MP-2;int Dn=p+g;if(Dn-p+90*left+90>MD)continue;int tc=-1;for(int t=std::max(H[0].t,Dn+4*IQ);t-H[0].t<(int)H.size();t++)if(t>p+20&&touch(H[t-H[0].t].b,Dn,t)){tc=t;break;}
      if(tc<0||tc==Dn+4*IQ)continue;Run F=H[tc-H[0].t];addInput(F.b,Dn,tc);D[1]=Dn;go(C,F,D,2);
      if(w%50==0){fprintf(stderr,"%ld/%zu leaves %ld nodes %ld dups %ld hits %ld cut %ld %.0fs\n",w,items.size(),leaves.load(),nodes.load(),dups.load(),hits.load(),cut.load(),std::chrono::duration<double>(std::chrono::steady_clock::now()-T0).count());}
    }
    std::lock_guard<std::mutex>g(omx);fwrite(C.buf.data(),1,C.buf.size(),stdout);});
  for(auto&t:th)t.join();fprintf(stderr,"done leaves %ld nodes %ld dups %ld hits %ld cut %ld %.0fs\n",leaves.load(),nodes.load(),dups.load(),hits.load(),cut.load(),std::chrono::duration<double>(std::chrono::steady_clock::now()-T0).count());}
