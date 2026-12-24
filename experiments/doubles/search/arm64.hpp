// p120 oncoming-stream arm on a 64x64 board. Upstream frame: input NW, gun SE, wanted output NE.
#pragma once
#include <cstdint>
#include <cstring>
#include <vector>
#include <array>
#include <algorithm>
#include <cstdio>
#include <cstdlib>
using u64=uint64_t; using Pt=std::array<int,2>;
constexpr int O=36;
struct Bd{u64 r[66];};
static inline void step(const Bd&s,Bd&d){
  const u64*S=s.r;u64*D=d.r;
  #pragma clang loop vectorize(enable) interleave(enable)
  for(int i=1;i<=64;i++){
    u64 a=S[i-1],b=S[i],c=S[i+1];
    u64 al=a<<1,ar=a>>1,bl=b<<1,br=b>>1,cl=c<<1,cr=c>>1;
    u64 h0=al^a,s0=h0^ar,c0=(al&a)|(h0&ar);
    u64 h1=cl^c,s1=h1^cr,c1=(cl&c)|(h1&cr);
    u64 s2=bl^br,c2=bl&br;
    u64 h=s0^s1,t0=h^s2,k0=(s0&s1)|(h&s2);
    u64 x=c0^c1,z=c2^k0;
    D[i]=(x^z)&~((c0&c1)|(c2&k0))&(t0|b);
  }
  D[0]=D[65]=0;
}
static inline int popc(const Bd&b){int n=0;for(int i=1;i<=64;i++)n+=__builtin_popcountll(b.r[i]);return n;}
extern std::array<std::vector<Pt>,4> gNW,gSE,gNE;
void initG();
static inline int fdiv4(int a){return a>>2;}
static inline void orCell(Bd&b,int x,int y){b.r[y+O+1]|=u64(1)<<(x+O);}
static inline void xorCell(Bd&b,int x,int y){b.r[y+O+1]^=u64(1)<<(x+O);}
static inline bool getCell(const Bd&b,int x,int y){return b.r[y+O+1]>>(x+O)&1;}
constexpr int GQ=-18, IQ=-20; // injection displacement of gun and input gliders
static inline bool inGun(int n,int t){return t>=120*n+4*GQ;}
struct Out{int d,tau;bool operator==(const Out&o)const{return d==o.d&&tau==o.tau;}bool operator<(const Out&o)const{return tau!=o.tau?tau<o.tau:d<o.d;}};
