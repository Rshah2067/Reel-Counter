// Two-layer grid router with negotiated rip-up for this board. in: geometry from route.py, out: tracks and vias.
// Plane nets (GND, +3V3, +12V) only need to reach a legal via over their inner plane.
#include <bits/stdc++.h>
using namespace std;
const double G=0.1,MG=0.012,PI=acos(-1.0);
struct Pt{double x,y;};
struct Item{int net,layers;vector<Pt> p;double r;int kind,cl;};           // kind 0 pad 1 track 2 via 3 hole 4 keepout; polygon or capsule grown by r
struct Net{string name;double w,clr,neck,viad;int plane;vector<vector<int>> cl;};
int NX,NY;double W,H;vector<Item> it;vector<Net> nets;vector<vector<Pt>> planePoly;
double dseg(Pt a,Pt b,Pt q){double dx=b.x-a.x,dy=b.y-a.y,l=dx*dx+dy*dy,t=l>0?((q.x-a.x)*dx+(q.y-a.y)*dy)/l:0;t=max(0.,min(1.,t));return hypot(q.x-a.x-t*dx,q.y-a.y-t*dy);}
bool inside(const vector<Pt>&p,Pt q){bool c=false;for(size_t i=0,j=p.size()-1;i<p.size();j=i++)if((p[i].y>q.y)!=(p[j].y>q.y)&&q.x<(p[j].x-p[i].x)*(q.y-p[i].y)/(p[j].y-p[i].y)+p[i].x)c=!c;return c;}
double dist(const Item&i,Pt q){double d=1e9;size_t n=i.p.size();if(n==1)d=hypot(q.x-i.p[0].x,q.y-i.p[0].y);else if(n==2)d=dseg(i.p[0],i.p[1],q);
 else{if(inside(i.p,q))return -i.r;for(size_t k=0;k<n;k++)d=min(d,dseg(i.p[k],i.p[(k+1)%n],q));}return d-i.r;}
inline int id(int x,int y,int l){return (l*NY+y)*NX+x;}
template<class F>inline void raster(const Item&i,double grow,F f){double x0=1e9,x1=-1e9,y0=1e9,y1=-1e9;for(auto&q:i.p){x0=min(x0,q.x);x1=max(x1,q.x);y0=min(y0,q.y);y1=max(y1,q.y);}
 double e=i.r+grow;int a=max(0,(int)ceil((x0-e)/G)),b=min(NX-1,(int)floor((x1+e)/G)),c=max(0,(int)ceil((y0-e)/G)),d=min(NY-1,(int)floor((y1+e)/G));
 for(int y=c;y<=d;y++)for(int x=a;x<=b;x++)if(dist(i,{x*G,y*G})<grow)f(x,y);}
struct Route{vector<Item> tr;};
vector<Route> rt;vector<float> hist;
double clr2(const Net&n,int o){return o<0?n.clr:max(n.clr,nets[o].clr);}
int main(int c,char**v){ifstream f(v[1]);ofstream o(v[2]);int maxit=atoi(v[3]);string t;f>>W>>H;NX=lround(W/G)+1;NY=lround(H/G)+1;
 while(f>>t){if(t=="net"){Net n;f>>n.name>>n.w>>n.clr>>n.neck>>n.viad>>n.plane;nets.push_back(n);}
  else if(t=="item"){Item i;int k;f>>i.net>>i.layers>>i.kind>>i.cl>>i.r>>k;i.p.resize(k);for(auto&q:i.p)f>>q.x>>q.y;it.push_back(i);}
  else if(t=="plane"){int k;f>>k;vector<Pt>p(k);for(auto&q:p)f>>q.x>>q.y;planePoly.push_back(p);}}
 int N=nets.size(),S=NX*NY*2;rt.resize(N);hist.assign(S,0);
 for(int i=0;i<(int)it.size();i++)if(it[i].net>=0&&it[i].kind<3){auto&cl=nets[it[i].net].cl;if((int)cl.size()<=it[i].cl)cl.resize(it[i].cl+1);cl[it[i].cl].push_back(i);}
 vector<int> order;for(int i=0;i<N;i++)if(nets[i].cl.size()>1||nets[i].plane)order.push_back(i);
 auto span=[&](int n){double a=1e9,b=-1e9,c=1e9,d=-1e9;for(auto&q:nets[n].cl)for(int i:q)for(auto&p:it[i].p){a=min(a,p.x);b=max(b,p.x);c=min(c,p.y);d=max(d,p.y);}return (b-a)+(d-c);};
 sort(order.begin(),order.end(),[&](int a,int b){auto k=[&](int n){return nets[n].plane?1e6+n:span(n);};return k(a)<k(b);});
 vector<uint8_t> hw(S),hn(S),hv(NX*NY),nearp(NX*NY);vector<float> sw(S),sn(S),sv(NX*NY),g(S);vector<int> par(S),own(S);vector<int> touched;fill(g.begin(),g.end(),1e18f);
 // fixed copper, cached per width and clearance: which net blocks a node (-1 none, -3 more than one or no net)
 map<array<int,3>,vector<int>> cache;
 auto fixedMap=[&](double rad,double clr,int mode)->vector<int>&{array<int,3> k={(int)lround(rad*1e4),(int)lround(clr*1e4),mode};auto f=cache.find(k);if(f!=cache.end())return f->second;
   vector<int>&m=cache[k];m.assign(mode?NX*NY:S,-1);
   for(auto&i:it){double cl=i.kind==3?.26:i.kind==4?0:i.net<0?clr:max(clr,nets[i.net].clr);auto put=[&](int q){int v=i.net<0?-3:i.net;m[q]=m[q]==-1||m[q]==v?v:-3;};
     if(mode){double e=cl+rad+MG;if(i.kind==0&&i.layers==3)e=max(e,.4);raster(i,e,[&](int x,int y){put(y*NX+x);});}
     else for(int l=0;l<2;l++)if(i.layers>>l&1)raster(i,cl+rad+MG,[&](int x,int y){put(id(x,y,l));});}
   for(int y=0;y<NY;y++)for(int x=0;x<NX;x++){double e=min(min(x*G,W-x*G),min(y*G,H-y*G));if(e<.3+rad){if(mode)m[y*NX+x]=-3;else m[id(x,y,0)]=m[id(x,y,1)]=-3;}}
   return m;};
 vector<uint8_t> v2(NX*NY,0),v3(NX*NY,0);
 for(int y=0;y<NY;y++)for(int x=0;x<NX;x++){bool a=inside(planePoly[0],{x*G,y*G});double d=1e9;for(size_t k=0;k<planePoly[0].size();k++)d=min(d,dseg(planePoly[0][k],planePoly[0][(k+1)%planePoly[0].size()],{x*G,y*G}));v2[y*NX+x]=a||d<.65;v3[y*NX+x]=!a||d<.35;}
 vector<char> redo(N,1),bad(N,0);vector<set<int>> rc(N);vector<map<int,int>> dep(N);int curk=0;
 float pf=0.6;int best=1e9;
 for(int iter=0;iter<maxit;iter++){int fails=0;
  for(int n:order){if(!redo[n])continue;Net&M=nets[n];if(M.plane&&iter){for(bool g2=true;g2;){g2=false;for(auto&[a,b]:dep[n])if(rc[n].count(b)&&!rc[n].count(a)){rc[n].insert(a);g2=true;}}auto&t=rt[n].tr;t.erase(remove_if(t.begin(),t.end(),[&](const Item&i){return rc[n].count(i.cl);}),t.end());}else rt[n].tr.clear();redo[n]=0;bad[n]=0;
   fill(hw.begin(),hw.end(),0);fill(hn.begin(),hn.end(),0);fill(hv.begin(),hv.end(),0);fill(nearp.begin(),nearp.end(),0);fill(sw.begin(),sw.end(),0);fill(sn.begin(),sn.end(),0);fill(sv.begin(),sv.end(),0);
   double vr=M.viad/2;
   {auto&a=fixedMap(M.w/2,M.clr,0);auto&b=fixedMap(M.neck/2,M.clr,0);auto&c=fixedMap(vr,M.clr,1);
    for(int q=0;q<S;q++){hw[q]=a[q]!=-1&&a[q]!=n;hn[q]=b[q]!=-1&&b[q]!=n;}
    for(int q=0;q<NX*NY;q++){hv[q]=c[q]!=-1&&c[q]!=n;if(!hv[q]&&((M.plane==2&&v2[q])||(M.plane==3&&v3[q])))hv[q]=2;}}
   for(auto&i:it)if(i.net==n){if(i.kind==0){raster(i,vr+.05,[&](int x,int y){hv[y*NX+x]=1;});raster(i,2.2,[&](int x,int y){nearp[y*NX+x]=1;});}
      if(i.kind==2)raster(i,.56,[&](int x,int y){hv[y*NX+x]=1;});if(i.kind==1)raster(i,1.2,[&](int x,int y){nearp[y*NX+x]=1;});}
   for(int m:order)if(m!=n)for(auto&i:rt[m].tr){double cl=clr2(M,m);for(int l=0;l<2;l++)if(i.layers>>l&1){raster(i,cl+M.w/2+MG,[&](int x,int y){sw[id(x,y,l)]+=1;});raster(i,cl+M.neck/2+MG,[&](int x,int y){sn[id(x,y,l)]+=1;});}
     raster(i,max(cl+vr,i.kind==2?.56:0)+MG,[&](int x,int y){sv[y*NX+x]+=1;});}
   // tree growth
   int C=M.cl.size();vector<char> in(C,0);fill(own.begin(),own.end(),-1);
   for(int k=0;k<C;k++)for(int i:M.cl[k])for(int l=0;l<2;l++)if(it[i].layers>>l&1){int cnt=0;raster(it[i],it[i].kind==0?-.04:.0,[&](int x,int y){own[id(x,y,l)]=k;cnt++;});if(!cnt)raster(it[i],.06,[&](int x,int y){own[id(x,y,l)]=k;});}
   vector<vector<int>> cn(C);for(int q=0;q<S;q++)if(own[q]>=0)cn[own[q]].push_back(q);vector<char> planed(C,0);if(M.plane)for(int k=0;k<C;k++)for(int i:M.cl[k])if(it[i].layers==3)planed[k]=1;
   vector<int> tree; // for signal nets
   auto addc=[&](int k){in[k]=1;for(int q:cn[k])tree.push_back(q);};
   auto run=[&](vector<int> src,function<bool(int)> goal,bool toVia)->bool{
     for(int q:touched)g[q]=1e18f;touched.clear();typedef pair<float,int> P;priority_queue<P,vector<P>,greater<P>> q;for(int s:src){g[s]=0;touched.push_back(s);par[s]=-1;q.push({0,s});}
     int end=-1;bool ev=false;
     float bestv=1e18;int bv=-1;
     while(!q.empty()){auto [d,u]=q.top();q.pop();if(d>g[u])continue;if(toVia&&bestv<=d){end=bv;ev=true;break;}if(goal(u)){end=u;break;}
       int l=u/(NX*NY),y=u/NX%NY,x=u%NX,xy=y*NX+x;
       int pd=-1;if(par[u]>=0&&par[u]/(NX*NY)==l){int py=par[u]/NX%NY,px=par[u]%NX;pd=(x-px+1)*3+(y-py+1);}
       for(int dx=-1;dx<=1;dx++)for(int dy=-1;dy<=1;dy++)if(dx||dy){int X=x+dx,Y=y+dy;if(X<0||Y<0||X>=NX||Y>=NY)continue;int w=id(X,Y,l);float s;bool mine=own[w]>=0;
         if(!hw[w])s=1+(sw[w]>0?pf*sw[w]*3:0)+hist[w];else if((nearp[Y*NX+X]||mine)&&!hn[w])s=(M.w>M.neck+.01?1.4f:1)+(sn[w]>0?pf*sn[w]*3:0)+hist[w];else continue;
         float k=s*((dx&&dy)?1.4142f:1);int nd=(dx+1)*3+(dy+1);if(pd>=0&&nd!=pd)k+=.25;if(g[u]+k<g[w]){if(g[w]>1e17f)touched.push_back(w);g[w]=g[u]+k;par[w]=u;q.push({g[w],w});}}
       if(!hv[xy]||(hv[xy]==2&&!toVia)){float k=(toVia?6:14)+(sv[xy]>0?pf*sv[xy]*6:0)+hist[id(x,y,0)]+hist[id(x,y,1)];
         if(toVia){if(!hv[xy]&&d+k<bestv){bestv=d+k;bv=u;}}
         int w=id(x,y,1-l);if(!hv[xy]||hv[xy]==2){k+=toVia?8:0;if(!hw[w]||!hn[w])if(g[u]+k<g[w]){if(g[w]>1e17f)touched.push_back(w);g[w]=g[u]+k;par[w]=u;q.push({g[w],w});}}}}
     if(end<0&&toVia&&bv>=0){end=bv;ev=true;}
     if(end<0)return false;
     // trace
     vector<int> p;for(int u=end;u>=0;u=par[u])p.push_back(u);
     auto wd=[&](int u){return !hw[u]?M.w:M.neck;};
     auto pt=[&](int u){return Pt{(u%NX)*G,(u/NX%NY)*G};};
     if(ev)rt[n].tr.push_back({n,3,{pt(end)},vr,2,curk});
     for(size_t i=0;i+1<p.size();){int a=p[i],b=p[i+1];if(a/(NX*NY)!=b/(NX*NY)){rt[n].tr.push_back({n,3,{pt(a)},vr,2,curk});i++;continue;}
       double w=min(wd(a),wd(b));size_t j=i+1;int st=b-a;while(j+1<p.size()&&p[j+1]-p[j]==st&&p[j+1]/(NX*NY)==a/(NX*NY)&&min(wd(p[j]),wd(p[j+1]))==w)j++;
       rt[n].tr.push_back({n,1<<(a/(NX*NY)),{pt(a),pt(p[j])},w/2,1,curk});i=j;}
     for(int u:p)tree.push_back(u);
     return true;};
   if(M.plane){vector<char> done=planed;if(iter){for(int k=0;k<C;k++)if(!rc[n].count(k)&&!done[k])done[k]=1;for(auto&i:rt[n].tr){for(int l=0;l<2;l++)if(i.layers>>l&1)raster(i,0,[&](int x,int y){int&q=own[id(x,y,l)];if(q<0)q=i.cl;});if(i.kind==2)raster(i,.56,[&](int x,int y){hv[y*NX+x]=1;});}}rc[n].clear();for(int k=0;k<C;k++)if(!done[k]){curk=k;tree.clear();vector<int> src=cn[k];
       if(!run(src,[&](int u){return own[u]>=0&&own[u]!=k&&done[own[u]];},true)){fails++;bad[n]=1;rc[n].insert(k);if(iter==1||iter==maxit-1||iter%10==9)cerr<<"fail "<<M.name<<" cluster "<<k<<" at "<<it[M.cl[k][0]].p[0].x<<","<<it[M.cl[k][0]].p[0].y<<"\n";}
       else{done[k]=1;dep[n].erase(k);for(int u:tree)if(own[u]>=0&&own[u]!=k)dep[n][k]=own[u];for(int u:tree)if(own[u]<0)own[u]=k;for(auto&i:rt[n].tr)if(i.kind==2)raster(i,.56,[&](int x,int y){hv[y*NX+x]=1;});}}}
   else{addc(0);for(int s=1;s<C;s++){if(!run(tree,[&](int u){return own[u]>=0&&!in[own[u]];},false)){fails++;bad[n]=1;if(iter==1||iter==maxit-1||iter%10==9)cerr<<"fail "<<M.name<<"\n";break;}
       int k=own[tree.back()];for(int u:tree)if(own[u]>=0&&!in[own[u]]){k=own[u];break;}addc(k);}}
  }
  // conflicts
  static int confl=99;int conf=0;vector<uint8_t> hit(S,0);for(int n:order)if(bad[n]){redo[n]=1;}
  for(size_t a=0;a<order.size();a++)for(auto&i:rt[order[a]].tr){int n=order[a];for(size_t b=a+1;b<order.size();b++){int m=order[b];double cl=clr2(nets[n],m);for(auto&j:rt[m].tr){if(!(i.layers&j.layers))continue;
      double need=cl+i.r+j.r-.004;auto D=[&](const Item&A,const Item&B){double d=1e9;Item z=B;z.r=0;for(auto&q:A.p)d=min(d,dist(z,q));return d;};
      double d=min(D(i,j),D(j,i));if(i.p.size()==2&&j.p.size()==2){auto cr=[](Pt a,Pt b,Pt c){return (b.x-a.x)*(c.y-a.y)-(b.y-a.y)*(c.x-a.x);};if(cr(i.p[0],i.p[1],j.p[0])*cr(i.p[0],i.p[1],j.p[1])<0&&cr(j.p[0],j.p[1],i.p[0])*cr(j.p[0],j.p[1],i.p[1])<0)d=0;}
      if(i.kind==2&&j.kind==2)need=max(need,.55);
      if(d<need){conf++;if(confl<8)cerr<<"  conflict "<<nets[n].name<<" "<<nets[m].name<<" at "<<i.p[0].x<<","<<i.p[0].y<<"\n";redo[n]=redo[m]=1;rc[n].insert(i.cl);rc[m].insert(j.cl);for(int l=0;l<2;l++)if(i.layers&j.layers&(1<<l)){Item z=i;raster(z,.2,[&](int x,int y){if(dist(j,{x*G,y*G})<.35)hit[id(x,y,l)]=1;});}}}}}
  for(int q=0;q<S;q++)if(hit[q])hist[q]+=.6;
  confl=conf;cerr<<clock()/1000000<<"s iter "<<iter<<" conflicts "<<conf<<" fails "<<fails<<"\n";
  fails=0;for(int n:order)fails+=bad[n];int score=conf+fails*5;if(score<best){best=score;o.close();o.open(v[2]);for(int n:order)for(auto&i:rt[n].tr){if(i.kind==2)o<<"via "<<nets[n].name<<" "<<i.p[0].x<<" "<<i.p[0].y<<" "<<i.r*2<<"\n";else o<<"track "<<nets[n].name<<" "<<(i.layers==1?0:1)<<" "<<i.p[0].x<<" "<<i.p[0].y<<" "<<i.p[1].x<<" "<<i.p[1].y<<" "<<i.r*2<<"\n";}o.flush();}
  // stuck: take up a random third of the nets as well and try again
  static int still=0,low=1e9;static mt19937 rng(c>4?atoi(v[4]):1);if(score<low){low=score;still=0;}else if(++still>=5){still=0;low=1e9;pf=2;for(int n:order)if(!nets[n].plane&&rng()%3==0){redo[n]=1;for(auto&i:rt[n].tr)rc[n].insert(i.cl);}}
  if(!score)break;pf=min(pf*1.35f,60.f);
 }
 cerr<<"best "<<best<<"\n";return best?1:0;}
