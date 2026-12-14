//+------------------------------------------------------------------+
//| XAU_Footprint_Sender.mq5                                          |
//| fmve1232/Trading-View-Xauusd -- operator instruction 2026-12-13   |
//|                                                                  |
//| DISPLAY ONLY. Sends the tick footprint of this chart's symbol to |
//| the website's relay (relay/worker.js, POST /footprint), so the   |
//| site can draw it under its chart. It never places, changes or    |
//| closes an order, and never reads or sends the account number,    |
//| login, password, balance or server name.                         |
//|                                                                  |
//| What it sends, every InpSendSeconds:                             |
//|   the 5-minute candles of the last 10 minutes (the forming one   |
//|   and the one before it), and once at start the last             |
//|   InpHistoryHours hours, 12 candles per request. Per candle: the |
//|   open / high / low / close of the mid price, the tick count,    |
//|   the average spread and, per price level of InpStep dollars,    |
//|   the up-ticks and the down-ticks.                               |
//|                                                                  |
//| A PROXY, NOT ORDERS: each tick is a change of the broker's       |
//| bid / ask; it is classed by the tick rule on the mid (higher     |
//| than the last = up, lower = down, unchanged = the last           |
//| direction), as quantum/mt5.py footprint() does. Spot gold has    |
//| no central exchange, so no source has its traded volume.         |
//|                                                                  |
//| Setup: mt5/README.md. It was written without a MetaTrader        |
//| compiler: compile it in MetaEditor (F7) before use.              |
//+------------------------------------------------------------------+
#property copyright   "fmve1232/Trading-View-Xauusd"
#property version     "1.00"
#property description "Tick footprint sender for the website. Display only: it never trades."

input string InpUrl          = "https://xau-stream.YOUR-SUBDOMAIN.workers.dev/footprint"; // Relay address, ending in /footprint
input string InpToken        = "";    // Write key: the FP_TOKEN secret (24+ characters; NOT your MT5 password)
input double InpStep         = 0.50;  // Price step of one footprint level, $ (0.1, 0.25, 0.5 or 1)
input int    InpSendSeconds  = 15;    // Send every N seconds (10 to 120)
input int    InpHistoryHours = 12;    // Hours of history sent once at start (1 to 12)

#define FP_TF         300     // 5-minute candles; the website adds them up to the chart's 15m / 30m / 1h / 4h
#define FP_RECENT     2       // the forming candle and the one before it, re-sent every time
#define FP_CHUNK      12      // candles per request while sending the history
#define FP_HEARTBEAT  60      // seconds between "still here" requests when nothing changed
#define FP_MAX_LEVELS 600     // a candle wider than this many levels is bad data and is skipped
#define FP_SEED_MS    60000   // ticks from the minute before the first candle seed the tick rule

long     g_offset   = 0;      // trade-server time minus UTC, seconds (rounded to 15 minutes)
long     g_backfill = 0;      // next history candle to send, UTC seconds; 0 = history sent
string   g_lastBars = "";     // the candles of the last successful live send
datetime g_lastOk   = 0;      // local time of the last successful send
int      g_fails    = 0;      // failed sends in a row
string   g_status   = "starting";
string   g_symbol   = "";     // _Symbol with only the characters the relay accepts

//+------------------------------------------------------------------+
int ClampInt(const int v, const int lo, const int hi)
  {
   if(v < lo)
      return(lo);
   if(v > hi)
      return(hi);
   return(v);
  }

long MinLong(const long a, const long b)
  {
   return(a < b ? a : b);
  }

bool StepAllowed(const double s)
  {
   return(MathAbs(s - 0.1) < 1e-9 || MathAbs(s - 0.25) < 1e-9 || MathAbs(s - 0.5) < 1e-9 || MathAbs(s - 1.0) < 1e-9);
  }

string CleanSymbol(const string s)
  {
   string out = "";
   int n = StringLen(s);
   for(int i = 0; i < n && StringLen(out) < 20; i++)
     {
      ushort ch = StringGetCharacter(s, i);
      bool ok = (ch >= '0' && ch <= '9') || (ch >= 'A' && ch <= 'Z') || (ch >= 'a' && ch <= 'z') ||
                ch == '.' || ch == '_' || ch == '#' || ch == '+' || ch == '-';
      if(ok)
         out += ShortToString(ch);
     }
   return(out);
  }

// trade-server time minus UTC. Server clocks run on whole hours (UTC+2 / UTC+3 at most brokers);
// rounding to 15 minutes absorbs the PC clock's error.
long ServerOffset()
  {
   long d = (long)TimeTradeServer() - (long)TimeGMT();
   return((long)MathRound((double)d / 900.0) * 900);
  }

void StartHistory()
  {
   int hours = ClampInt(InpHistoryHours, 1, 12);
   long nowUtc = (long)TimeTradeServer() - ServerOffset();
   g_backfill = (nowUtc / FP_TF) * FP_TF - (long)hours * 3600;
  }

void ShowStatus()
  {
   string last = g_lastOk > 0 ? TimeToString(g_lastOk, TIME_DATE | TIME_SECONDS) : "never";
   Comment("Footprint sender (display only, never trades)\n",
           g_symbol, " -> ", InpUrl, "\n",
           "Last accepted: ", last, " (PC time)\n",
           "Status: ", g_status);
  }

//+------------------------------------------------------------------+
int OnInit()
  {
   if(StringLen(InpToken) < 24)
     {
      Print("Footprint: set InpToken to the FP_TOKEN write key (24+ characters). It is not your MT5 password.");
      return(INIT_PARAMETERS_INCORRECT);
     }
   if(StringFind(InpUrl, "https://") != 0 || StringFind(InpUrl, "/footprint") < 0 || StringFind(InpUrl, "YOUR-SUBDOMAIN") >= 0)
     {
      Print("Footprint: set InpUrl to https://<your relay>.workers.dev/footprint");
      return(INIT_PARAMETERS_INCORRECT);
     }
   if(!StepAllowed(InpStep))
     {
      Print("Footprint: InpStep must be 0.1, 0.25, 0.5 or 1");
      return(INIT_PARAMETERS_INCORRECT);
     }
   g_symbol = CleanSymbol(_Symbol);
   if(StringLen(g_symbol) == 0)
     {
      Print("Footprint: the chart symbol has no usable name");
      return(INIT_PARAMETERS_INCORRECT);
     }
   int sec = ClampInt(InpSendSeconds, 10, 120);
   if(!EventSetTimer(sec))
     {
      Print("Footprint: could not start the timer, error ", GetLastError());
      return(INIT_FAILED);
     }
   StartHistory();
   g_status = "sending the last " + IntegerToString(ClampInt(InpHistoryHours, 1, 12)) + " h";
   ShowStatus();
   Print("Footprint sender started on ", _Symbol, ", every ", sec, " s. Display only: it places no orders.");
   return(INIT_SUCCEEDED);
  }

void OnDeinit(const int reason)
  {
   EventKillTimer();
   Comment("");
  }

void OnTick()
  {
   // nothing: the timer does the work, and this EA never trades
  }

//+------------------------------------------------------------------+
//| The candles from `from` (inclusive) to `to` (exclusive), UTC      |
//| seconds on the 5-minute grid, as JSON objects joined by commas.   |
//| Returns the number of candles with ticks, or -1 if the terminal   |
//| has not loaded the ticks yet.                                     |
//+------------------------------------------------------------------+
int BuildBars(const long from, const long to, string &out)
  {
   out = "";
   int i, k, j, d;
   long t, idx;
   double mid;
   int nb = (int)((to - from) / FP_TF);
   if(nb <= 0)
      return(0);
   MqlTick ticks[];
   ulong a = (ulong)((from + g_offset) * 1000 - FP_SEED_MS);
   ulong b = (ulong)((to + g_offset) * 1000 - 1);
   ResetLastError();
   int n = CopyTicksRange(_Symbol, ticks, COPY_TICKS_INFO, a, b);
   if(n < 0)
     {
      g_status = "ticks not loaded yet (error " + IntegerToString(GetLastError()) + "); retrying";
      return(-1);
     }

   // pass 1: each candle's OHLC, tick count, spread and level range
   double o[], h[], l[], c[], spSum[];
   int    cnt[], up[], dn[];
   long   lo[], hi[];
   ArrayResize(o, nb); ArrayResize(h, nb); ArrayResize(l, nb); ArrayResize(c, nb); ArrayResize(spSum, nb);
   ArrayResize(cnt, nb); ArrayResize(up, nb); ArrayResize(dn, nb); ArrayResize(lo, nb); ArrayResize(hi, nb);
   for(k = 0; k < nb; k++)
     {
      o[k] = 0; h[k] = 0; l[k] = 0; c[k] = 0; spSum[k] = 0;
      cnt[k] = 0; up[k] = 0; dn[k] = 0; lo[k] = 0; hi[k] = 0;
     }
   for(i = 0; i < n; i++)
     {
      if(ticks[i].bid <= 0 || ticks[i].ask <= 0)
         continue;
      t = ticks[i].time_msc / 1000 - g_offset;
      if(t < from || t >= to)
         continue;
      k = (int)((t - from) / FP_TF);
      mid = (ticks[i].bid + ticks[i].ask) / 2.0;
      idx = (long)MathFloor(mid / InpStep + 1e-7);
      if(cnt[k] == 0)
        {
         o[k] = mid; h[k] = mid; l[k] = mid; lo[k] = idx; hi[k] = idx;
        }
      h[k] = MathMax(h[k], mid);
      l[k] = MathMin(l[k], mid);
      c[k] = mid;
      if(idx < lo[k]) lo[k] = idx;
      if(idx > hi[k]) hi[k] = idx;
      spSum[k] += ticks[i].ask - ticks[i].bid;
      cnt[k]++;
     }

   // level arrays, one block per candle
   int base[];
   ArrayResize(base, nb);
   int total = 0;
   for(k = 0; k < nb; k++)
     {
      base[k] = total;
      if(cnt[k] > 0 && hi[k] - lo[k] + 1 <= FP_MAX_LEVELS)
         total += (int)(hi[k] - lo[k] + 1);
     }
   int lvUp[], lvDn[];
   ArrayResize(lvUp, total > 0 ? total : 1);
   ArrayResize(lvDn, total > 0 ? total : 1);
   ArrayInitialize(lvUp, 0);
   ArrayInitialize(lvDn, 0);

   // pass 2: the tick rule on the mid, in time order (the minute before `from` only seeds it)
   bool   havePrev = false;
   double prev = 0;
   int    lastDir = 0;
   for(i = 0; i < n; i++)
     {
      if(ticks[i].bid <= 0 || ticks[i].ask <= 0)
         continue;
      mid = (ticks[i].bid + ticks[i].ask) / 2.0;
      if(!havePrev)
        {
         prev = mid;
         havePrev = true;
         continue;
        }
      d = mid > prev ? 1 : (mid < prev ? -1 : lastDir);   // an unchanged mid keeps the last direction
      lastDir = d;
      prev = mid;
      if(d == 0)
         continue;
      t = ticks[i].time_msc / 1000 - g_offset;
      if(t < from || t >= to)
         continue;
      k = (int)((t - from) / FP_TF);
      if(cnt[k] == 0 || hi[k] - lo[k] + 1 > FP_MAX_LEVELS)
         continue;
      idx = (long)MathFloor(mid / InpStep + 1e-7);
      j = base[k] + (int)(idx - lo[k]);
      if(d > 0) { lvUp[j]++; up[k]++; }
      else      { lvDn[j]++; dn[k]++; }
     }

   // JSON
   int digits = (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS) + 1;
   int made = 0;
   for(k = 0; k < nb; k++)
     {
      if(cnt[k] == 0)
         continue;
      if(hi[k] - lo[k] + 1 > FP_MAX_LEVELS)
        {
         Print("Footprint: skipped a candle wider than ", FP_MAX_LEVELS, " levels (bad tick?) at ",
               TimeToString((datetime)(from + (long)k * FP_TF)), " UTC");
         continue;
        }
      string lv = "";
      for(idx = hi[k]; idx >= lo[k]; idx--)
        {
         j = base[k] + (int)(idx - lo[k]);
         if(lvUp[j] == 0 && lvDn[j] == 0)
            continue;
         if(StringLen(lv) > 0)
            lv += ",";
         lv += "[" + DoubleToString((double)idx * InpStep, 2) + "," + IntegerToString(lvUp[j]) + "," + IntegerToString(lvDn[j]) + "]";
        }
      if(made > 0)
         out += ",";
      out += "{\"t\":" + IntegerToString(from + (long)k * FP_TF) +
             ",\"o\":" + DoubleToString(o[k], digits) + ",\"h\":" + DoubleToString(h[k], digits) +
             ",\"l\":" + DoubleToString(l[k], digits) + ",\"c\":" + DoubleToString(c[k], digits) +
             ",\"n\":" + IntegerToString(cnt[k]) + ",\"up\":" + IntegerToString(up[k]) + ",\"dn\":" + IntegerToString(dn[k]) +
             ",\"sp\":" + DoubleToString(spSum[k] / cnt[k], 3) + ",\"lv\":[" + lv + "]}";
      made++;
     }
   return(made);
  }

//+------------------------------------------------------------------+
//| POST the body; returns the HTTP status, or -1 (reason in g_status)|
//+------------------------------------------------------------------+
int Post(const string body, string &reply)
  {
   char data[], res[];
   string resHeaders;
   int len = StringToCharArray(body, data, 0, WHOLE_ARRAY, CP_UTF8);
   if(len > 0)
      ArrayResize(data, len - 1);   // without the terminating zero
   string headers = "Content-Type: application/json\r\nAuthorization: Bearer " + InpToken + "\r\n";
   ResetLastError();
   int code = WebRequest("POST", InpUrl, headers, 8000, data, res, resHeaders);
   reply = CharArrayToString(res, 0, WHOLE_ARRAY, CP_UTF8);
   if(code == -1)
     {
      int e = GetLastError();
      if(e == 4014)
         g_status = "MT5 blocks the address: Tools > Options > Expert Advisors > tick 'Allow WebRequest for listed URL' and add " + InpUrl;
      else
         g_status = "no connection (error " + IntegerToString(e) + "); retrying";
     }
   return(code);
  }

string Body(const string bars)
  {
   return("{\"v\":1,\"sym\":\"" + g_symbol + "\",\"tf\":" + IntegerToString(FP_TF) +
          ",\"step\":" + DoubleToString(InpStep, 2) + ",\"off\":" + IntegerToString(g_offset) +
          ",\"sent\":" + IntegerToString((long)TimeGMT() * 1000) + ",\"bars\":[" + bars + "]}");
  }

//+------------------------------------------------------------------+
void OnTimer()
  {
   g_offset = ServerOffset();
   long nowUtc = (long)TimeTradeServer() - g_offset;
   long cur = (nowUtc / FP_TF) * FP_TF;                      // the forming candle
   long recentFrom = cur - (long)(FP_RECENT - 1) * FP_TF;

   // history first, a chunk per timer event (empty hours, e.g. a weekend, are skipped at once)
   string bars = "";
   bool history = false;
   long to = 0;
   int got = 0;
   for(int guard = 0; guard < 200 && g_backfill > 0 && g_backfill < recentFrom; guard++)
     {
      to = MinLong(g_backfill + (long)FP_CHUNK * FP_TF, recentFrom);
      got = BuildBars(g_backfill, to, bars);
      if(got < 0) { ShowStatus(); return; }
      if(got > 0) { history = true; break; }
      g_backfill = to;
     }
   if(!history)
     {
      if(g_backfill > 0 && g_backfill >= recentFrom)
         g_backfill = 0;
      got = BuildBars(recentFrom, cur + FP_TF, bars);
      if(got < 0) { ShowStatus(); return; }
      // unchanged: only a "still here" every FP_HEARTBEAT seconds, with no candles
      if(bars == g_lastBars && g_lastOk > 0 && (long)TimeLocal() - (long)g_lastOk < FP_HEARTBEAT)
         return;
     }

   string sendBars = (!history && bars == g_lastBars) ? "" : bars;
   string reply = "";
   int code = Post(Body(sendBars), reply);
   if(code == 200)
     {
      if(history)
        {
         g_backfill = to;
         g_status = "sending history: up to " + TimeToString((datetime)to, TIME_DATE | TIME_MINUTES) + " UTC";
        }
      else
        {
         g_lastBars = bars;
         g_status = "live";
         if(g_fails > 0)
            StartHistory();   // the relay may have been restarted while unreachable: send the history again
        }
      g_fails = 0;
      g_lastOk = TimeLocal();
     }
   else
     {
      g_fails++;
      if(code > 0)
        {
         g_status = "relay answered HTTP " + IntegerToString(code) + ": " + StringSubstr(reply, 0, 160);
         if(code == 401)
            g_status += " (the write key differs from the FP_TOKEN secret)";
        }
      if(g_fails == 1 || g_fails % 20 == 0)
         Print("Footprint: ", g_status);
     }
   ShowStatus();
  }
//+------------------------------------------------------------------+
