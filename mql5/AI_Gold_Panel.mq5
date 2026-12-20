//+------------------------------------------------------------------+
//| AI_Gold_Panel.mq5  -  แผงแสดงผล AI Gold Bot บนกราฟ MT5             |
//| อ่านสถานะจากไฟล์ที่บอท Python เขียนไว้ (โฟลเดอร์ Common\Files)       |
//| เป็น Indicator: ไม่ส่งออเดอร์ ไม่ต้องเปิด AutoTrading               |
//+------------------------------------------------------------------+
#property copyright "AI Gold Bot"
#property version   "1.00"
#property indicator_chart_window
#property indicator_plots   0
#property indicator_buffers 0

input string StateFile     = "ai_gold_bot_state.txt";
input int    PanelX        = 12;      // ระยะจากขอบซ้าย
input int    PanelY        = 24;      // ระยะจากขอบบน
input long   Magic         = 750075;  // ต้องตรงกับ MAGIC ของบอท
input int    StaleSeconds  = 120;     // เกินกี่วินาทีถือว่าบอทหยุดส่งสถานะ
input bool   StartExpanded = false;   // เปิดรายชื่อ AI ตั้งแต่เริ่ม

#define P  "AGB_"
#define PW 340

const color cBG=C'20,30,40', cHead=C'11,18,26', cInk=C'230,237,243', cMute=C'147,161,173',
            cLine=C'43,57,71', cBuy=C'43,182,143', cSell=C'224,97,77', cHold=C'124,137,150', cGate=C'217,154,0';

struct SAgent { string name; string vote; double conf; string reason; };
SAgent g_ag[32];
int    g_n=0, g_buy=0, g_sell=0, g_hold=0, g_paused=0;
double g_pct=0, g_thr=0.75;
string g_mode="", g_dec="", g_lead="", g_action="", g_note="", g_time="";
long   g_upd=0;
bool   g_has=false, g_open=false;

//--- อ่านไฟล์สถานะ (UTF-8, key=value ต่อบรรทัด)
bool LoadState()
{
   int h=FileOpen(StateFile,FILE_READ|FILE_TXT|FILE_ANSI|FILE_COMMON|FILE_SHARE_READ|FILE_SHARE_WRITE,0,CP_UTF8);
   if(h==INVALID_HANDLE) return false;
   int n=0;
   while(!FileIsEnding(h))
   {
      string line=FileReadString(h);
      int p=StringFind(line,"=");
      if(p<1) continue;
      string k=StringSubstr(line,0,p), v=StringSubstr(line,p+1);
      if(k=="updated")        g_upd=StringToInteger(v);
      else if(k=="mode")      g_mode=v;
      else if(k=="paused")    g_paused=(int)StringToInteger(v);
      else if(k=="decision")  g_dec=v;
      else if(k=="lead")      g_lead=v;
      else if(k=="pct")       g_pct=StringToDouble(v);
      else if(k=="threshold") g_thr=StringToDouble(v);
      else if(k=="buy")       g_buy=(int)StringToInteger(v);
      else if(k=="sell")      g_sell=(int)StringToInteger(v);
      else if(k=="hold")      g_hold=(int)StringToInteger(v);
      else if(k=="action")    g_action=v;
      else if(k=="note")      g_note=v;
      else if(k=="time")      g_time=v;
      else if(StringSubstr(k,0,2)=="ag" && n<32)
      {
         string part[];
         if(StringSplit(v,'|',part)>=4)
         {
            g_ag[n].name=part[0]; g_ag[n].vote=part[1];
            g_ag[n].conf=StringToDouble(part[2]); g_ag[n].reason=part[3];
            n++;
         }
      }
   }
   FileClose(h);
   g_n=n; g_has=(g_upd>0);
   return g_has;
}

//--- ตัวช่วยวาด
void Box(string n,int x,int y,int w,int h,color bg,color bd=clrNONE)
{
   string o=P+n;
   if(ObjectFind(0,o)<0)
   {
      ObjectCreate(0,o,OBJ_RECTANGLE_LABEL,0,0,0);
      ObjectSetInteger(0,o,OBJPROP_CORNER,CORNER_LEFT_UPPER);
      ObjectSetInteger(0,o,OBJPROP_BORDER_TYPE,BORDER_FLAT);
      ObjectSetInteger(0,o,OBJPROP_SELECTABLE,false);
      ObjectSetInteger(0,o,OBJPROP_HIDDEN,true);
   }
   ObjectSetInteger(0,o,OBJPROP_XDISTANCE,PanelX+x);
   ObjectSetInteger(0,o,OBJPROP_YDISTANCE,PanelY+y);
   ObjectSetInteger(0,o,OBJPROP_XSIZE,w);
   ObjectSetInteger(0,o,OBJPROP_YSIZE,h);
   ObjectSetInteger(0,o,OBJPROP_BGCOLOR,bg);
   ObjectSetInteger(0,o,OBJPROP_COLOR,bd==clrNONE?bg:bd);
}

void Txt(string n,int x,int y,string s,color c,int sz=9,bool bold=false,ENUM_ANCHOR_POINT a=ANCHOR_LEFT_UPPER,string tip="")
{
   string o=P+n;
   if(ObjectFind(0,o)<0)
   {
      ObjectCreate(0,o,OBJ_LABEL,0,0,0);
      ObjectSetInteger(0,o,OBJPROP_CORNER,CORNER_LEFT_UPPER);
      ObjectSetInteger(0,o,OBJPROP_SELECTABLE,false);
      ObjectSetInteger(0,o,OBJPROP_HIDDEN,true);
   }
   ObjectSetInteger(0,o,OBJPROP_ANCHOR,a);
   ObjectSetInteger(0,o,OBJPROP_XDISTANCE,PanelX+x);
   ObjectSetInteger(0,o,OBJPROP_YDISTANCE,PanelY+y);
   ObjectSetString(0,o,OBJPROP_TEXT,s);
   ObjectSetString(0,o,OBJPROP_FONT,bold?"Segoe UI Semibold":"Segoe UI");
   ObjectSetInteger(0,o,OBJPROP_FONTSIZE,sz);
   ObjectSetInteger(0,o,OBJPROP_COLOR,c);
   ObjectSetString(0,o,OBJPROP_TOOLTIP,tip==""?"\n":tip);
}

void Del(string n) { ObjectDelete(0,P+n); }
color  VC(string v) { if(v=="BUY") return cBuy; if(v=="SELL") return cSell; return cHold; }
string Pct(double v) { return IntegerToString((int)MathRound(v*100))+"%"; }
string Clip(string s,int n) { return StringLen(s)>n ? StringSubstr(s,0,n)+"..." : s; }

//--- วาดแผงทั้งหมด (สร้างครั้งแรก แล้วอัปเดตค่าเดิม)
void Redraw()
{
   long age=TimeGMT()-g_upd;
   bool fresh=g_has && age<=StaleSeconds;
   int  n=g_has?g_n:0;
   int  need=(n>0)?(int)MathCeil(g_thr*n-1e-9):0;
   int  H=270+(g_open?(n*18+14):0);

   Box("bg",0,0,PW,H,cBG,cLine);
   Box("hd",0,0,PW,34,cHead,cHead);
   Txt("tt",12,8,"AI GOLD BOT  "+_Symbol,cInk,10,true);

   string stx=!g_has?"NO DATA":(!fresh?"OFFLINE":(g_paused==1?"PAUSED":"RUNNING"));
   color  sc =!fresh?cSell:(g_paused==1?cGate:cBuy);
   if(!g_has) sc=cHold;
   Txt("st",PW-12,10,"● "+stx,sc,9,true,ANCHOR_RIGHT_UPPER);

   //--- ผลตัดสินล่าสุด
   if(!g_has)
   {
      Txt("vt",12,42,"WAITING FOR BOT",cMute,16,true);
      Txt("vs",12,74,"No data yet - start main.py ("+StateFile+")",cMute,8);
      Del("mb"); Del("mt");
   }
   else
   {
      bool go=(g_dec=="BUY"||g_dec=="SELL");
      Txt("vt",12,42,go?g_dec+"  "+Pct(g_pct):"NO ENTRY",go?VC(g_dec):cMute,20,true);
      Txt("vs",12,74,StringFormat("Top agreement: %s %s  |  need %s (%d of %d AI)",g_lead,Pct(g_pct),Pct(g_thr),need,n),cMute,8);
      bool live=(g_mode=="LIVE");
      Box("mb",PW-12-80,46,80,20,live?cSell:cGate);
      Txt("mt",PW-12-40,56,live?"LIVE":"DRY RUN",live?clrWhite:cHead,8,true,ANCHOR_CENTER);
   }

   //--- แถบโหวต 16 ช่อง เรียง: ฝั่งนำ > HOLD > ฝั่งตรงข้าม
   int ord[32]; int m=0;
   for(int r=0;r<3;r++)
      for(int i=0;i<n;i++)
      {
         int rk=(g_ag[i].vote==g_lead)?0:(g_ag[i].vote=="HOLD"?1:2);
         if(rk==r) ord[m++]=i;
      }
   int gap=3;
   int cw=(n>0)?MathMax(4,(PW-24-gap*(n-1))/n):16;
   for(int i=0;i<32;i++)
   {
      if(i<n)
      {
         int a=ord[i];
         Box("c"+IntegerToString(i),12+i*(cw+gap),96,cw,22,VC(g_ag[a].vote));
         ObjectSetString(0,P+"c"+IntegerToString(i),OBJPROP_TOOLTIP,g_ag[a].name+": "+g_ag[a].vote);
      }
      else Del("c"+IntegerToString(i));
   }
   if(n>0)
   {
      int gc=MathMin(n,(int)MathCeil(g_thr*n-1e-9));
      int gx=12+gc*(cw+gap)-gap/2-1;
      Box("gate",gx,90,2,34,cGate);
      Txt("gl",gx+4,124,Pct(g_thr),cGate,8,true);
   }
   else { Del("gate"); Del("gl"); }

   //--- บัญชี (อ่านสดจาก MT5)
   double pl=0; int np=0;
   for(int i=PositionsTotal()-1;i>=0;i--)
   {
      ulong t=PositionGetTicket(i);
      if(t==0) continue;
      if(PositionGetInteger(POSITION_MAGIC)!=Magic) continue;
      pl+=PositionGetDouble(POSITION_PROFIT)+PositionGetDouble(POSITION_SWAP);
      np++;
   }
   string lb[4]={"BALANCE","EQUITY","BOT P/L","OPEN"};
   string vl[4];
   vl[0]=DoubleToString(AccountInfoDouble(ACCOUNT_BALANCE),2);
   vl[1]=DoubleToString(AccountInfoDouble(ACCOUNT_EQUITY),2);
   vl[2]=(pl>=0?"+":"")+DoubleToString(pl,2);
   vl[3]=IntegerToString(np);
   for(int i=0;i<4;i++)
   {
      Txt("l"+IntegerToString(i),12+i*79,146,lb[i],cMute,8);
      Txt("v"+IntegerToString(i),12+i*79,160,vl[i],(i==2)?(pl>0?cBuy:(pl<0?cSell:cInk)):cInk,11,true);
   }
   Box("ln",12,186,PW-24,1,cLine);

   //--- การกระทำล่าสุด
   if(g_has)
   {
      Txt("ac",12,194,Clip(g_action,40),cInk,9,true);
      Txt("no",12,212,Clip(g_note,56),cMute,8);
      Txt("tm",12,228,"Bar decision: "+g_time,cMute,8);
   }
   else { Del("ac"); Del("no"); Del("tm"); }

   //--- ท้ายแผง + ปุ่มเปิด/ปิดรายชื่อ AI
   Txt("up",12,246,g_has?(age<3600?StringFormat("Updated %ds ago",(int)age):"Updated >1h ago"):"",cMute,8);
   string bn=P+"btn";
   if(ObjectFind(0,bn)<0)
   {
      ObjectCreate(0,bn,OBJ_BUTTON,0,0,0);
      ObjectSetInteger(0,bn,OBJPROP_CORNER,CORNER_LEFT_UPPER);
      ObjectSetInteger(0,bn,OBJPROP_HIDDEN,true);
      ObjectSetString(0,bn,OBJPROP_FONT,"Segoe UI");
      ObjectSetInteger(0,bn,OBJPROP_FONTSIZE,8);
      ObjectSetInteger(0,bn,OBJPROP_COLOR,cInk);
      ObjectSetInteger(0,bn,OBJPROP_BGCOLOR,cHead);
      ObjectSetInteger(0,bn,OBJPROP_BORDER_COLOR,cLine);
   }
   ObjectSetInteger(0,bn,OBJPROP_XDISTANCE,PanelX+PW-12-96);
   ObjectSetInteger(0,bn,OBJPROP_YDISTANCE,PanelY+242);
   ObjectSetInteger(0,bn,OBJPROP_XSIZE,96);
   ObjectSetInteger(0,bn,OBJPROP_YSIZE,22);
   ObjectSetString(0,bn,OBJPROP_TEXT,g_open?"AI list  [-]":"AI list  [+]");

   //--- รายชื่อ AI ทั้งหมด (เอาเมาส์ชี้ชื่อเพื่ออ่านเหตุผล)
   if(g_open && n>0)
   {
      for(int i=0;i<n;i++)
      {
         string k=IntegerToString(i);
         int y=276+i*18;
         Txt("rn"+k,12,y,Clip(g_ag[i].name,26),cInk,9,false,ANCHOR_LEFT_UPPER,g_ag[i].reason);
         Txt("rc"+k,PW-12-52,y+1,IntegerToString((int)MathRound(g_ag[i].conf*100))+"%",cMute,8,false,ANCHOR_RIGHT_UPPER);
         Box("rv"+k,PW-12-44,y,44,15,VC(g_ag[i].vote));
         Txt("rt"+k,PW-12-22,y+8,g_ag[i].vote,clrWhite,8,true,ANCHOR_CENTER);
      }
      for(int i=n;i<32;i++)
      { string k=IntegerToString(i); Del("rn"+k); Del("rc"+k); Del("rv"+k); Del("rt"+k); }
   }
   else ObjectsDeleteAll(0,P+"r");

   ChartRedraw(0);
}

int OnInit()
{
   IndicatorSetString(INDICATOR_SHORTNAME,"AI Gold Panel");
   g_open=StartExpanded;
   EventSetTimer(1);
   LoadState();
   Redraw();
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason)
{
   EventKillTimer();
   ObjectsDeleteAll(0,P);
   ChartRedraw(0);
}

void OnTimer()
{
   LoadState();
   Redraw();
}

void OnChartEvent(const int id,const long &lparam,const double &dparam,const string &sparam)
{
   if(id==CHARTEVENT_OBJECT_CLICK && sparam==P+"btn")
   {
      g_open=!g_open;
      ObjectSetInteger(0,P+"btn",OBJPROP_STATE,false);
      Redraw();
   }
}

int OnCalculate(const int rates_total,const int prev_calculated,const int begin,const double &price[])
{
   return rates_total;
}
