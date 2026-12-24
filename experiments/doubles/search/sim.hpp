#pragma once
#include "arm64.hpp"
struct Run{ // a running board
  Bd b;int t;int nextGun;Out out[6];int nout;bool dead;
};
static inline void addInput(Bd&b,int D,int t){int e=t-D,q=e>>2,k=e&3;for(auto p:gNW[k])orCell(b,p[0]-q,p[1]-q);}
static inline void addGun(Bd&b,int n,int t){int e=t-120*n,q=e>>2,k=e&3;for(auto p:gSE[k])orCell(b,p[0]-5+q,p[1]-11+q);}
// is anything within distance 2 of the input glider's box at time t
static inline bool touch(const Bd&b,int D,int t){int e=t-D,q=e>>2,k=e&3;
  // bbox of gNW[k] : x in [xmin,xmin+2], y similarly
  static const int X[4]={0,0,0,-1},Y[4]={0,-1,-1,-1};
  int x=X[k]-q-2+O,y=Y[k]-q-2+O; // 7x7 window
  if(x<0||y<0)return true; if(x+7>64||y+7>64)return false;
  u64 m=u64(127)<<x;u64 a=0;for(int i=0;i<7;i++)a|=b.r[y+i+1];return a&m;}
static inline bool matchNE(const Bd&b,int bx,int by,int&sx,int&sy,int&j){return false;}
// Handle borders. returns false if dead.
static inline bool borders(Run&R){
  Bd&b=R.b;const u64 left=0xF,right=u64(0xF)<<60;
  u64 L=0,Rr=0;for(int i=1;i<=64;i++){L|=b.r[i]&left;Rr|=b.r[i]&right;}
  u64 T=b.r[1]|b.r[2]|b.r[3]|b.r[4],Bt=b.r[61]|b.r[62]|b.r[63]|b.r[64];
  if(!(L|Rr|T|Bt))return true;
  if(L|Bt)return false;
  // expect NE gliders only
  for(int guard=0;guard<3;guard++){
    int fx=-1,fy=-1;
    for(int i=1;i<=64&&fx<0;i++){u64 m=(i<=4)?b.r[i]:(b.r[i]&right);if(m){fy=i-1;fx=63-__builtin_clzll(m);}}
    if(fx<0)return true;
    // try to match each phase with bounding placement containing (fx,fy)
    bool ok=false;
    for(int j=0;j<4&&!ok;j++)for(auto&p:gNE[j]){
      int sx=fx-O-p[0],sy=fy-O-p[1];bool all=true;
      for(auto&q:gNE[j]){int X=sx+q[0]+O,Y=sy+q[1]+O;if(X<0||X>63||Y<0||Y>63||!(b.r[Y+1]>>X&1)){all=false;break;}}
      if(!all)continue;
      // isolated: 7x7 window has exactly 5 cells
      int cnt=0;int xa=99,ya=99,xb=-1,yb=-1;for(auto&q:gNE[j]){int X=sx+q[0]+O,Y=sy+q[1]+O;xa=std::min(xa,X);xb=std::max(xb,X);ya=std::min(ya,Y);yb=std::max(yb,Y);}
      int x0=std::max(0,xa-2),x1=std::min(63,xb+2);u64 m=((x1-x0==63)?~u64(0):((u64(1)<<(x1-x0+1))-1))<<x0;
      for(int Y=std::max(0,ya-2);Y<=std::min(63,yb+2);Y++)cnt+=__builtin_popcountll(b.r[Y+1]&m);
      if(cnt!=5)continue;
      if(R.nout>=6)return false;
      int tc=R.t-j;R.out[R.nout++]={sx+sy,tc-2*(sx-sy)};
      for(auto&q:gNE[j])b.r[sy+q[1]+O+1]&=~(u64(1)<<(sx+q[0]+O));
      ok=true;break;}
    if(!ok)return false;
  }
  return true;}
static inline void advance(Run&R){ Bd n;step(R.b,n);R.b=n;R.t++;
  if(R.t==120*R.nextGun+4*GQ){ // inject gun glider if region free
    addGun(R.b,R.nextGun,R.t);R.nextGun++; }
  if((R.t&3)==0&&!borders(R))R.dead=true; }
// Clean? all cells are gun gliders n>=c in place plus isolated NE gliders. Returns c or -1; appends outputs to o.
static inline int cleanCheck(const Run&R,Out*o,int&no){
  Bd b=R.b;int c=R.nextGun;
  for(int n=R.nextGun-1;n>=0;n--){int e=R.t-120*n,q=e>>2,k=e&3;bool all=true;
    for(auto p:gSE[k]){int x=p[0]-5+q+O,y=p[1]-11+q+O;if(x<0||x>63||y<0||y>63||!(b.r[y+1]>>x&1)){all=false;break;}}
    if(!all)break;for(auto p:gSE[k]){int x=p[0]-5+q+O,y=p[1]-11+q+O;b.r[y+1]&=~(u64(1)<<x);}c=n;}
  no=R.nout;for(int i=0;i<no;i++)o[i]=R.out[i];
  for(int g=0;g<5;g++){int fy=-1;for(int i=1;i<=64;i++)if(b.r[i]){fy=i-1;break;}if(fy<0)return c;
    int fx=__builtin_ctzll(b.r[fy+1]);bool ok=false;
    for(int j=0;j<4&&!ok;j++)for(auto&p:gNE[j]){int sx=fx-O-p[0],sy=fy-O-p[1];bool all=true;
      for(auto&q:gNE[j]){int X=sx+q[0]+O,Y=sy+q[1]+O;if(X<0||X>63||Y<0||Y>63||!(b.r[Y+1]>>X&1)){all=false;break;}}
      if(!all)continue;for(auto&q:gNE[j])b.r[sy+q[1]+O+1]&=~(u64(1)<<(sx+q[0]+O));
      if(no>=6)return -1;o[no++]={sx+sy,R.t-j-2*(sx-sy)};ok=true;break;}
    if(!ok)return -1;}
  return -1;}
