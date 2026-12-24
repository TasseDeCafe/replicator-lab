#include "arm64.hpp"
std::array<std::vector<Pt>,4> gNW,gSE,gNE;
static std::vector<Pt> ev(const std::vector<Pt>&c){Bd a,b;memset(&a,0,sizeof a);b=a;for(auto p:c)orCell(a,p[0],p[1]);step(a,b);std::vector<Pt>r;for(int y=-20;y<20;y++)for(int x=-20;x<20;x++)if(getCell(b,x,y))r.push_back({x,y});return r;}
void initG(){
  std::vector<Pt> g={{0,0},{1,0},{2,0},{0,1},{1,2}};
  gNW[0]=g;for(int k=1;k<4;k++)gNW[k]=ev(gNW[k-1]);
  std::vector<Pt>s;for(auto p:g)s.push_back({-p[0],-p[1]});gSE[0]=s;for(int k=1;k<4;k++)gSE[k]=ev(gSE[k-1]);
  std::vector<Pt>n;for(auto p:g)n.push_back({-p[1]+2,p[0]});gNE[0]=n;for(int k=1;k<4;k++)gNE[k]=ev(gNE[k-1]);
}
