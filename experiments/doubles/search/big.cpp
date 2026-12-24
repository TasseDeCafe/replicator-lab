// exact replay of pulse sequences against the p120 gun on a large board.
// stdin: absolute pulse times per line. output: "consumed guns ; outputs lane,time ; other cells"
#include "arm64.hpp"
#include "multix.cpp"
#include <cstdio>
#include <string>
#include <iostream>
#include <sstream>
#include <set>
#include <map>
#include <algorithm>
constexpr int FAR=200; // cells from the origin where gliders are injected
static std::string solve(const std::vector<int>&D,Sim&S,int tail){
  S.clear();auto&g=S.g;int t=std::min(D[0],0)-4*FAR-8;t&=~3;int nmin=(t+4*FAR+119)/120-1;std::vector<std::pair<int,std::pair<int,int>>> ev; // time, (kind,value)
  int last=D.back(),tend=(last+tail+3)&~3;nmin=0;while(120*nmin-4*FAR<t)nmin++;int nmax=nmin;for(int n=nmin;120*n-4*FAR<=tend-4*FAR-400||n<=nmin+3;n++){ev.push_back({120*n-4*FAR,{0,n}});nmax=n;}for(int d:D){ev.push_back({d-4*FAR,{1,d}});}std::sort(ev.begin(),ev.end());
  int cur=0; // plane holding the present
  auto put=[&](int x,int y){x+=center;y+=center;g[cur][y][x/64]|=Word(1)<<(x%64);S.dirty.include(x/64,y);};size_t k=0;Box act;auto wake=[&](int x,int y){x+=center;y+=center;act.include(std::max(0,x/64-1),y-2);act.include(std::min(stride-1,x/64+1),y+2);};
  for(;t<tend;t++){while(k<ev.size()&&ev[k].first==t){int e,q,kk;if(ev[k].second.first==0){int n=ev[k].second.second;e=t-120*n;q=e>>2;kk=e&3;for(auto p:gSE[kk]){put(p[0]-5+q,p[1]-11+q);wake(p[0]-5+q,p[1]-11+q);}}else{int d=ev[k].second.second;e=t-d;q=e>>2;kk=e&3;for(auto p:gNW[kk]){put(p[0]-q,p[1]-q);wake(p[0]-q,p[1]-q);}}k++;}
    if(act.right<0)continue;auto&src=g[cur];auto&dst=g[1-cur];Box nx;
    Box a=S.dirty; // recompute the whole dirty box (both planes stay consistent)
    for(int j=std::max(1,a.top-1);j<=std::min(size-2,a.bottom+1);++j)for(int q=std::max(0,a.left-1);q<=std::min(stride-1,a.right+1);++q){Word v=life(src,j,q);dst[j][q]=v;if(v)nx.include(q,j);}
    // keep a tight box, clear what is left behind lazily
    for(int j=a.top;j<=a.bottom;j++)for(int q=a.left;q<=a.right;q++)src[j][q]=0;cur=1-cur;S.dirty=nx;act=nx;if(nx.right<0)act=Box();}
  // read out
  std::set<std::pair<int,int>> C;if(S.dirty.right>=0)for(int j=S.dirty.top;j<=S.dirty.bottom;j++)for(int q=S.dirty.left;q<=S.dirty.right;q++)for(Word b=g[cur][j][q];b;b&=b-1)C.insert({q*64+__builtin_ctzll(b)-center,j-center});
  std::string out="G";for(int n=nmin;n<=nmax;n++){int e=t-120*n,q=e>>2,kk=e&3;if(e<-4*FAR)continue;bool all=true;for(auto p:gSE[kk])if(!C.count({p[0]-5+q,p[1]-11+q}))all=false;if(all)for(auto p:gSE[kk])C.erase({p[0]-5+q,p[1]-11+q});else out+=" "+std::to_string(n);}
  out+=" ; O";std::vector<std::pair<int,int>> o;bool more=true;while(more){more=false;for(auto c:C){for(int j=0;j<4&&!more;j++)for(auto&p:gNE[j]){int sx=c.first-p[0],sy=c.second-p[1];bool all=true;for(auto&q:gNE[j])if(!C.count({sx+q[0],sy+q[1]})){all=false;break;}if(!all)continue;
        int cnt=0;for(int dx=-3;dx<=5;dx++)for(int dy=-3;dy<=5;dy++)cnt+=C.count({sx+dx,sy+dy});if(cnt<5)continue;for(auto&q:gNE[j])C.erase({sx+q[0],sy+q[1]});o.push_back({t-j-2*(sx-sy),sx+sy});more=true;break;}if(more)break;}}
  std::sort(o.begin(),o.end());for(auto&x:o)out+=" "+std::to_string(x.second)+","+std::to_string(x.first);out+=" ; X "+std::to_string(C.size());return out;}
int main(int ac,char**av){initG();int TH=ac>1?atoi(av[1]):8,tail=ac>2?atoi(av[2]):1000;std::vector<std::string> L;std::string l;while(std::getline(std::cin,l))L.push_back(l);std::vector<std::string> R(L.size());std::atomic<long> w{0};std::vector<std::thread> th;
  for(int i=0;i<TH;i++)th.emplace_back([&]{Sim S;for(;;){long k=w++;if(k>=(long)L.size())break;std::stringstream ss(L[k]);std::vector<int>D;int x;while(ss>>x)D.push_back(x);R[k]=solve(D,S,tail);}});for(auto&x:th)x.join();for(auto&s:R)puts(s.c_str());}
