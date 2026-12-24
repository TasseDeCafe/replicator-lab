// 64x64 slow-glider simulator for small constellations.
#pragma once
#include <cstdint>
#include <cstring>
#include <vector>
#include <utility>
#include <algorithm>
namespace tiny{
using u64=uint64_t;struct B{u64 r[66];};
static inline void step(const B&s,B&d,int lo,int hi){const u64*S=s.r;u64*D=d.r;
  #pragma clang loop vectorize(enable) interleave(enable)
  for(int i=lo;i<=hi;i++){u64 a=S[i-1],b=S[i],c=S[i+1];u64 al=a<<1,ar=a>>1,bl=b<<1,br=b>>1,cl=c<<1,cr=c>>1;u64 h0=al^a,s0=h0^ar,c0=(al&a)|(h0&ar),h1=cl^c,s1=h1^cr,c1=(cl&c)|(h1&cr),s2=bl^br,c2=bl&br,h=s0^s1,t0=h^s2,k0=(s0&s1)|(h&s2),x=c0^c1,z=c2^k0;D[i]=(x^z)&~((c0&c1)|(c2&k0))&(t0|b);}}
static inline int pop(const B&b){int p=0;for(int i=1;i<=64;i++)p+=__builtin_popcountll(b.r[i]);return p;}
static const int T[4][5][2]={{{0,0},{1,0},{1,1},{2,-1},{2,1}},{{0,0},{0,1},{1,-1},{1,1},{2,1}},{{0,0},{0,1},{1,1},{1,2},{2,0}},{{0,0},{0,1},{0,2},{1,2},{2,1}}};
// returns 1 settled (cells at even tick in out), 0 useless, 2 needs a larger board
static int run(const std::vector<std::pair<int,int>>&c,const int*lane,const int*ahead,int k,int maxt,std::vector<std::pair<int,int>>&out,int*qs=nullptr,int*qc=nullptr){
  int X=0,Y=0;for(auto&p:c){X=std::max(X,p.first);Y=std::max(Y,p.second);}if(X>41||Y>41)return 2;int ox=(63-X)/2,oy=(63-Y)/2;B R[4];memset(R,0,sizeof R);
  for(auto&p:c)R[0].r[p.second+oy+1]|=u64(1)<<(p.first+ox);
  int inj[2]={0,0},gx[2],gy[2],gj[2];
  for(int i=0;i<k;i++){int L=lane[i];bool ok=false;
    for(int x=std::max(3,L+ox+oy-60);x<=58&&!ok;x++){} // (position search below)
    // furthest NE placement: x+2<=60, y-1>=3
    int s2=L+ox+oy;int x=std::min(58,s2-4),y=s2-x;if(x<3||y>58)return 0;int D=(x-ox)-(y-oy);int q=-2*D;inj[i]=q-ahead[i];gx[i]=x;gy[i]=y;gj[i]=0;ok=true;(void)ok;}
  int pop0=c.size(),popo,pc=-1;step(R[0],R[1],1,64);popo=pop(R[1]);
  int t=inj[0];if(k>1&&inj[1]<t)t=inj[1];int cur=0;if(t&1)cur=1;R[(cur+3)&3]=R[cur^1];
  // cur indexes board at tick t; ring of four boards, board(t-2) kept
  int last=k>1?std::max(inj[0],inj[1]):inj[0];int end=last+maxt;int lo=1,hi=64;
  auto put=[&](int i){B&b=R[cur];int x=gx[i],y=gy[i];u64 m=u64(0x1F)<<(x-1);for(int r=y-2;r<=y+3;r++)if(b.r[r+1]&m)return false;for(auto&q:T[gj[i]])b.r[y+q[1]+1]|=u64(1)<<(x+q[0]);lo=std::min(lo,std::max(1,y-6));hi=std::max(hi,std::min(64,y+8));return true;};
  for(;;){for(int i=0;i<k;i++)if(t==inj[i]&&!put(i))return 0;
    if(t>=end)return 0;
    int nx=(cur+1)&3;step(R[cur],R[nx],lo,hi);cur=nx;t++;B&b=R[cur];
    if(qc&&pc<0&&t>last){int pp=0;for(int i=lo;i<=hi;i++)pp+=__builtin_popcountll(b.r[i]);if((t&1)==0?pp!=pop0+5:pp!=popo+5)pc=t+ahead[0];}
    if((t&3)==0){
      if(t>last+8){const B&p2=R[(cur+2)&3];bool eq=true;for(int i=lo;i<=hi;i++)if(b.r[i]!=p2.r[i]){eq=false;break;}if(eq)break;}
      u64 lr=0;int a=65,z=0,pp=0;for(int i=1;i<=64;i++){if(b.r[i]){lr|=b.r[i];if(a==65)a=i;z=i;pp+=__builtin_popcountll(b.r[i]);}}
      if(pp>170)return 0;
      bool hit=(lr&(u64(3)|u64(3)<<62))||a<=2||z>=63;
      if(hit){int fx=-1,fy=-1;for(int i=1;i<=64&&fx<0;i++){u64 m=(i<=2||i>=63)?b.r[i]:(b.r[i]&(u64(3)|u64(3)<<62));if(m){fy=i-1;fx=__builtin_ctzll(m);}}
        int cnt=0;int x0=std::max(0,fx-4),x1=std::min(63,fx+4);u64 m=((u64(1)<<(x1-x0+1))-1)<<x0;for(int y=std::max(0,fy-4);y<=std::min(63,fy+4);y++)cnt+=__builtin_popcountll(b.r[y+1]&m);
        return cnt==5?0:2;}
      int nl=std::max(1,a-6),nh=std::min(64,z+6);
      // rows leaving the active band must be empty in every ring board
      for(int i=lo;i<=hi;i++)if(i<nl||i>nh)for(auto&q:R)q.r[i]=0;
      if(nl<lo)for(auto&q:R)for(int i=nl;i<lo;i++)q.r[i]=0;if(nh>hi)for(auto&q:R)for(int i=hi+1;i<=nh;i++)q.r[i]=0;
      lo=nl;hi=nh;}}
  if(qs)*qs=t-4+ahead[0];if(qc)*qc=pc<0?t+ahead[0]:pc;
  const B&f=R[cur];out.clear();for(int y=0;y<64;y++)for(u64 w=f.r[y+1];w;w&=w-1)out.push_back({__builtin_ctzll(w)-ox,y-oy});return 1;}
}
