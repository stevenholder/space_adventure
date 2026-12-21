using System;
using static System.Math;
public class Studio {
static double sq(double x){return x*x;}
static double ga(double x){return Exp(-x*x);}
static double noise(int x,int y){unchecked{uint i=(uint)(x*635453+y*2736329);i^=i>>13;i*=1597334677u;i^=i>>15;return (i%10007)/10007.0-.5;}}
static byte c(double v){return (byte)Max(0,Min(255,v));}
public static void Render(byte[] a,byte[] ids,int w,int h,int s){
int n=w*h;
float[] d=new float[n];int[] k=new int[n];
for(int i=0;i<n;i++){k[i]=ids[4*i]+ids[4*i+1]*256; d[i]=999;}
for(int i=w+1;i<n-w-1;i++){
int j=k[i];if(j==0)continue;
d[i]=(j!=k[i-1]||j!=k[i+1]||j!=k[i-w]||j!=k[i+w])?.5f:Min(1+Min(d[i-1],d[i-w]),1.414f+Min(d[i-w-1],d[i-w+1]));
}
for(int i=n-w-2;i>w;i--)d[i]=Min(d[i],Min(1+Min(d[i+1],d[i+w]),1.414f+Min(d[i+w-1],d[i+w+1])));
float[] soft=new float[n],tmp=new float[n];
for(int i=w*10;i<n-w*10;i++){
if(k[i]==0)continue;
for(int j=-6;j<=6;j++)if(k[i+j]==k[i])tmp[i]+=d[i+j]*(7-Abs(j))/49;
}
for(int i=w*10;i<n-w*10;i++){
if(k[i]==0)continue;
for(int j=-6;j<=6;j++)if(k[i+j*w]==k[i])soft[i]+=tmp[i+j*w]*(7-Abs(j))/49;
}
for(int y=105*s;y<482*s;y++)for(int x=10*s;x<w-10*s;x++){
int i=y*w+x,b=i*4,m=ids[b+2],col=x/(500*s);
double u=x/(double)s-col*500,v=y/(double)s-126,z=d[i]/s;
double grain=noise(x,y),cloud=noise(x/5,y/5),fine=noise(x/2,y/2);
double R=a[b+2],G=a[b+1],B=a[b];
if(k[i]==0){
double cx=col==0?384:col==1?407:410;
double shadow=.39*ga((u-cx)/63)*ga((v-320)/5)+.21*ga((u-cx+43)/99)*ga((v-319)/12)+.13*ga((u-218)/154)*ga((v-315)/19);
shadow*=Min(1,Max(0,Min(u-10,490-u)/42));R-=shadow*205;G-=shadow*189;B-=shadow*153;
}else{
bool pearl=m==4,metal=m==2,gold=m==3,wrap=m==7,paint=gold||m==6;
double nx=0,ny=0;
for(int r=1;r<=s*2;r++){
nx+=((k[i+r]==k[i]?d[i+r]:0)-(k[i-r]==k[i]?d[i-r]:0))/r;
ny+=((k[i+r*w]==k[i]?d[i+r*w]:0)-(k[i-r*w]==k[i]?d[i-r*w]:0))/r;
}
nx=soft[i+2]-soft[i-2];ny=soft[i+2*w]-soft[i-2*w];z=.25*z+.75*soft[i];double len=Sqrt(nx*nx+ny*ny)+.34;nx/=len;ny/=len;
double l=nx*.52+ny*.85;
double radius=pearl?7:metal?2.3:paint?3.2:m==9?1:wrap?2:2.7;
double f=z/radius, rim=ga(f),hot=Max(0,l);
double hlight=ga((f-.21)/.16)*hot, edge=ga((f-.88)/.18);
double tex=grain*(pearl?2:paint?10:metal?11:13)+fine*4+cloud*3;
if(pearl){l*=.45;hot*=.6;}double val=1-.22*ga(z/1.1)+.50*rim*l+.14*ga(z/7)*l;
double shine=(pearl?65:154)*hlight+edge*hot*47+rim*hot*22;
if(m==9){shine*=.35;val=.9+.20*rim*l;}
if(m==1){
val*=.89; shine+=16*ga((v-54-u*.035)/9)+9*ga((u+v*.3-103)/22);
if(v>153)tex+=9*Sin(u*2.5)*Sin(v*2.5);
}
if(pearl){
shine+=25*ga((v-49-.00038*sq(u-335))/6)+18*ga((u+v*.6-341)/34);
val*=.94-.12*ga(z/7)+.07*Sin(u*.042+v*.016);
}
if(metal){
tex+=noise(x/29,y)*12+noise(x/11,y)*6;
shine+=33*ga((u+v*.4-272)/22)+25*ga((u+v*.24-389)/14);
val*=.94+.11*Sin(u*.052+v*.02);
}
if(paint){val*=1.05+.04*Sin(u*.05);shine+=17*ga((u+v*.41-208)/29);}
if(wrap){
double t=(v+.4*u),q=Sin(t*.32),thread=Sin(3.7*t+2.1*Sin(1.6*u));
val*=1.05+.15*q-.34*ga((q+.98)/.11);
tex+=23*thread+grain*21+fine*16+13*ga((q+.76)/.15);
}
if(m==8){val=1.2;shine+=50;}
if((paint||m==1||metal)&&v<154){
double flake=cloud+fine*.66+grain*.32+noise(x/12,y/12)*.6;
if(z<1.7&&flake>.54+z*.21){R=202;G=183;B=163;shine+=23;}
double scratch=Sin((x+y*.68)*.83+4*Sin(x*.008))+Sin(y*.044+x*.065)+Sin(x*.015-y*.019);
if(scratch>2.92)tex+=43;
}
if((metal||paint||m==1)&&z<1.45&&v<153&&cloud+fine*.52>.44)shine+=90;
if(m==8)shine+=64;
R=R*val+shine+tex;G=G*val+shine*.89+tex;B=B*val+shine*.76+tex;
}
a[b+2]=c(R);a[b+1]=c(G);a[b]=c(B);
}
}
}
