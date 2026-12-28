# Beat-and-raise + earnings gap screen — 2026-12-24 (Strategy Scout)

Analysis only. No trading, no repo changes. Scope per the owner's update (replaces the original 10-day / 5%-beat / 4-section brief).

## Criteria (updated)
- US stocks, market cap > $2B, average daily volume > 1M
- Reported quarterly earnings in the last 14 trading days: **Dec 4, 7, 8, 9, 10, 11, 14, 15, 16, 17, 18, 21, 22, 23, 2026** (Dec 4 had no US reporter > $1.5B)
- Beat BOTH consensus EPS and consensus revenue (any size; % shown)
- Raised full-year guidance
- Gapped up on the earnings reaction day on >= 2x average volume
- Currently holding above the earnings-day low
- Output: top 4 by fundamental catalyst strength, trade-card format

## Method / definitions
- Reporter list: Digrin daily earnings calendars (digrin_*.html, digrin_all.csv) cross-checked with Finviz screener earningsdate prevweek/thisweek and InvestingData weekly calendars. ~57 US-listed names >= ~$1.7B cap.
- Prices/volume: Yahoo Finance chart API daily bars (query1.finance.yahoo.com/v8/finance/chart), pulled 12:45 PM ET Dec 24 (half-day session, still open). "Current price" = intraday last at ~12:45 PM ET.
- Reaction day: report date if before open; next session if after close.
- Gap % = reaction-day open / prior close - 1.
- Average volume = 50-session average before the reaction day (20-session also computed; noted where they disagree). ADV filter = 63-session average volume excluding today.
- Guidance: company 8-K Exhibit 99.1 on SEC EDGAR (edgar/*_ex.txt).
- Consensus: TheFly headlines (via StockAnalysis news), Digrin calendar, 24/7 Wall St, GuruFocus, StockAnalysis, AlphaStreet, AllInvestView.

## Price / reaction table (all screened names) — see reactions.txt / reactions.json

## Guidance-raise scan of EDGAR releases — see raise_scan.txt
Raised FY guidance: JBL, AVAV, NAVN, CHWY, SUNB, CTAS, ASO (small raise), OLLI, CIEN, BB, PAYX (EPS-growth low end only).
Not raised / reaffirmed / initial: ORCL (reaffirmed FY27 >$90B rev, >$8.10 EPS), ACN (rev unchanged, EPS guide cut on FX), FDS (reaffirmed), GIS (reaffirmed), CPB, NKE, WLY, MTN, SNPS (FY27 consistent with investor day), BRC, CCL & ABM & NDSN & BIRK & TOL (initial next-FY outlook), KMX (no numeric FY guidance), DRI (narrowed), LULU (cut).

## Passes (all criteria)
| Rank | Ticker | Report | EPS act/cons (%beat) | Rev act/cons (%beat) | FY guide change | Gap | ED vol / 50d avg | Now vs ED low |
|---|---|---|---|---|---|---|---|---|
| 1 | JBL | Dec 16 BMO | core $4.96 / $4.05 (+22.5%) | $12.546B / $11.01B (+14.0%) | FY27 rev $44.5B -> $50.4B; core EPS $17.55 -> $22.25 | +20.8% | 4.69M / 1.22M = 3.83x | 300.80 vs 266.72 |
| 2 | AVAV | Dec 8 AMC | adj $0.89 / $0.42 (+111.9%) [Digrin cons $0.40; Barron's $0.44] | $549.5M / $509.57M (+7.8%) [Digrin $519.9M] | FY27 rev $2.125-2.225B -> $2.175-2.275B; adj EPS $3.02-3.34 -> $3.50-3.82 | +18.2% | 8.67M / 1.38M = 6.27x | 136.03 vs 121.05 |
| 3 | NAVN | Dec 8 AMC | adj $0.16 / $0.12 (+33%) [AlphaStreet $0.04; TheFly -$0.06] | $273.5M / $254.37M (+7.5%) | FY27 rev $927-933M -> $963-965M; non-GAAP op inc $82-86M -> $100-101M | +15.1% | 12.47M / 2.56M = 4.86x | 32.64 vs 32.17 |
| 4 | CHWY | Dec 9 BMO | adj $0.39 / $0.385 (+1.3%) | $3.375B / $3.34B (+1.0%) | FY26 net sales $13.46-13.57B -> $13.56-13.59B; adj EBITDA margin 6.7-6.8% -> 6.75-6.80% | +20.1% | 48.86M / 7.39M = 6.61x | 26.90 vs 24.40 |

Fifth qualifier: PAYX (Dec 22 BMO): adj EPS $1.30/$1.28 (+1.6%), rev $1.626B/$1.62B (+0.4%), FY27 adj EPS growth 7-9% -> 8-9%, revenue growth guide unchanged 5-6%; gap +2.9%, vol 5.87M/2.76M = 2.13x; 112.83 vs ED low 107.40. Qualifies but weakest catalyst.

## Near misses
- SUNB: beat (adj EPS +11.8% vs $1.27; rev +3.4% vs $3,232.6M), raised FY27, gap +4.9%, but ED volume 1.19x 50d avg (1.30x 20d) -> fails 2x volume.
- CTAS: beat (adj EPS $1.41/$1.36 +3.7%; rev $3.07B/$3.03B +1.3%), raised FY27 rev $12.15-12.27B -> $12.24-12.30B and adj EPS $5.45-5.54 -> $5.55-5.61; gap +2.0%; ED vol 1.50x -> fails 2x volume.
- BB: beat and raised FY27 outlook, but gapped down -2.5% (closed +8.6%).
- CIEN: raised FY27 revenue guide, but gapped down -6.5% and EPS missed (1.89 vs 2.13).
- ORCL: beat EPS +5.7% / rev +3.8%, gap +4.5%, 2.76x, holding — but FY27 guidance reaffirmed, not raised.
- KMX: beat EPS $0.76/$0.46, rev ~+0.3-0.6%, gap +7.2%, 3.06x — no full-year guidance raise found.
- ACN: beat, gap +2.8%, 2.07x — FY revenue guide unchanged, EPS guide lowered on FX.
- AVGO: gap +2.4%, revenue missed consensus (35.4B vs 35.6B); next-quarter guide only.
- CCL: beat EPS, gap +2.6%, 4.29x — initial FY27 outlook, not a raise.
- DRI: gap +6.6%, 3.65x — EPS missed, outlook narrowed.
- SNPS: gap +7.4%, 2.06x — now below ED low (428.21 vs 437.24); FY27 guide unchanged.
- WOR: gap +15.1%, 4.90x, beat both — ADV ~0.30M < 1M; no FY raise.
- NDSN/FDS/UNFI/BRC/AZO: ADV < 1M and/or volume/beat/guide fail.
- KBH: missed EPS and revenue.

## Macro calendar (Jan 2027)
Jobs (Dec) Fri Jan 8; CPI (Dec) Wed Jan 13; PPI Jan 14; retail sales Jan 15; FOMC Jan 26-27 (decision Jan 27, 2:00 PM ET); GDP/PCE Jan 28. Sources: federalreserve.gov FOMC calendar; priceisall.com, macro.markets, yxinsights.com 2027 calendars.

## Next earnings (not yet announced; prior-year timing from EDGAR 8-K Item 2.02 dates)
JBL Mar 18, 2026 -> ~mid-Mar 2027; AVAV Mar 10, 2026 -> ~early/mid-Mar 2027; NAVN Mar 25, 2026 -> ~late Mar 2027; CHWY Mar 25, 2026 -> ~late Mar 2027.

## Appendix: reaction data (reactions.txt)
```
tk    rep        tm react            pre     open   gap%   day%      low      cur cur/pre% cur>EDlo        vol      avg50 v/a50      adv3m
TOL   2026-12-07 a  2026-12-08    144.64   137.74   -4.8   -5.5   136.32   131.44     -9.1    False    2573600    1029332  2.50    1201200
GME   2026-12-07 u  2026-12-07     25.20    25.13   -0.3    2.0    25.10    22.16    -12.1    False    6747300    8448406  0.80    9116787
AZO   2026-12-08 b  2026-12-08   3237.06  3337.75    3.1   -6.7  3018.02  3046.62     -5.9     True     413200     189110  2.18     204546
SUNB  2026-12-08 b  2026-12-08     80.64    84.60    4.9    3.9    81.34    82.59      2.4     True    4117500    3458698  1.19    3444576
CNM   2026-12-08 b  2026-12-08     38.63    38.55   -0.2    3.6    37.81    38.63      0.0     True    5966500    2138088  2.79    2356792
OLLI  2026-12-08 b  2026-12-08     92.53    87.62   -5.3    0.4    86.00    98.70      6.7     True    4191800    1561564  2.68    1616294
KFY   2026-12-08 b  2026-12-08     72.23    70.81   -2.0    1.3    70.79    68.80     -4.7    False     645300     480524  1.34     555244
BRC   2026-12-08 b  2026-12-08     77.04    80.00    3.8    2.0    75.10    78.02      1.3     True     970600     329314  2.95     380311
ASO   2026-12-08 b  2026-12-08     62.03    59.09   -4.7   -3.0    56.00    57.19     -7.8     True    5378100    1459484  3.68    1612229
UNFI  2026-12-08 b  2026-12-08     48.65    50.54    3.9   13.9    49.59    54.49     12.0     True    1378500     554004  2.49     654214
WLY   2026-12-08 b  2026-12-08     47.05    47.51    1.0   13.3    47.19    46.19     -1.8    False     958943     383440  2.50     424525
SNPS  2026-12-08 a  2026-12-09    419.81   451.00    7.4    8.9   437.24   428.21      2.0    False    4457200    2164584  2.06    2242719
CASY  2026-12-08 a  2026-12-09    720.50   691.69   -4.0    2.4   672.88   782.45      8.6     True     855900     448844  1.91     471875
NAVN  2026-12-08 a  2026-12-09     28.75    33.10   15.1   17.7    32.17    32.64     13.5     True   12467800    2564762  4.86    3234397
AVAV  2026-12-08 a  2026-12-09    104.64   123.72   18.2   33.8   121.05   136.03     30.0     True    8671400    1382530  6.27    1540525
BRZE  2026-12-08 a  2026-12-09     46.64    46.68    0.1    0.2    46.63    46.69      0.1     True    1801300    5436230  0.33    4923402
CHWY  2026-12-09 b  2026-12-09     20.57    24.70   20.1   28.2    24.40    26.90     30.8     True   48858700    7389052  6.61    8924584
CPB   2026-12-09 b  2026-12-09     22.81    23.03    1.0   -4.3    21.52    20.64     -9.5    False   11407800    6838640  1.67    6946725
AVGO  2026-12-09 a  2026-12-10    316.37   323.92    2.4    2.0   322.03   399.54     26.3     True   57140800   26670840  2.14   29053968
ADBE  2026-12-09 a  2026-12-10    208.10   197.71   -5.0   -2.0   197.42   209.95      0.9     True   15634900    4246290  3.68    4661273
LULU  2026-12-09 a  2026-12-10     99.64    97.52   -2.1   -5.5    93.19    96.45     -3.2     True    5756900    3714014  1.55    3817754
MTN   2026-12-09 a  2026-12-10    137.15   137.39    0.2   -3.8   131.84   124.28     -9.4    False    1875200     666848  2.81     791602
IESC  2026-12-09 u  2026-12-09    183.97   182.79   -0.6    2.3   181.48   178.70     -2.9    False     419100     480686  0.87     454910
GEF   2026-12-09 u  2026-12-09     65.53    65.55    0.0    0.1    64.59    59.34     -9.4    False     307100     349524  0.88     375824
THO   2026-12-09 u  2026-12-09     68.08    68.03   -0.1    4.6    67.74    67.63     -0.7    False    1469700     894974  1.64     981927
CIEN  2026-12-10 b  2026-12-10    264.25   247.00   -6.5  -11.6   227.40   271.13      2.6     True    6410300    3107288  2.06    3197802
BIRK  2026-12-10 b  2026-12-10     32.50    27.57  -15.2  -23.0    24.83    28.40    -12.6     True   20103100    1772626 11.34    2515067
MANU  2026-12-10 b  2026-12-10     24.35    24.41    0.2   -2.9    23.07    22.53     -7.5    False    1004700     407088  2.47     428283
UEC   2026-12-10 b  2026-12-10      6.00     5.70   -5.0  -15.8     4.92     5.93     -1.2     True   27495400   10608306  2.59   11406283
COST  2026-12-10 a  2026-12-11   1066.32  1069.44    0.3   -1.6  1048.02  1051.35     -1.4     True    2457900    2370836  1.04    2417813
PL    2026-12-10 a  2026-12-11     12.36    11.05  -10.6   -4.1    10.45    12.68      2.6     True   36149200    8942258  4.04   10069067
ORCL  2026-12-14 a  2026-12-15     98.60   103.03    4.5    9.9   101.58   120.12     21.8     True   98575900   35715958  2.76   36321848
HEI   2026-12-15 a  2026-12-16    357.50   335.39   -6.2   -5.9   328.01   347.97     -2.7     True    1278200     453164  2.82     474867
NDSN  2026-12-15 a  2026-12-16    319.09   332.19    4.1    2.0   316.51   327.58      2.7     True     851900     345432  2.47     361768
TTC   2026-12-15 a  2026-12-16     99.21    96.72   -2.5   -3.4    92.60    92.60     -6.7     True    2345400     670118  3.50     760084
WOR   2026-12-15 a  2026-12-16     54.30    62.48   15.1   19.6    60.00    66.68     22.8     True    1259800     256848  4.90     297794
JBL   2026-12-16 b  2026-12-16    237.56   287.08   20.8   21.0   266.72   300.80     26.6     True    4694300    1224608  3.83    1440310
ABM   2026-12-16 b  2026-12-16     52.52    50.01   -4.8   -2.5    48.75    53.24      1.4     True    1170200     393546  2.97     432925
LEN   2026-12-16 a  2026-12-17     69.93    64.66   -7.5   -5.5    64.21    63.33     -9.4    False   16980000    4121704  4.12    4987457
WS    2026-12-16 u  2026-12-16     31.97    32.38    1.3    0.2    31.55    36.65     14.6     True     334800     398680  0.84     401911
ACN   2026-12-17 b  2026-12-17    220.90   227.11    2.8   -3.1   210.63   225.02      1.9     True   11688300    5648190  2.07    6489697
CTAS  2026-12-17 b  2026-12-17    217.59   222.00    2.0    3.6   217.88   228.03      4.8     True    3063500    2036398  1.50    2050671
GIS   2026-12-17 b  2026-12-17     30.29    30.43    0.5    1.7    30.02    30.96      2.2     True   14665900    9166074  1.60   10008854
FDS   2026-12-17 b  2026-12-17    302.51   327.54    8.3   -2.4   292.64   309.77      2.4     True    1142400     607346  1.88     655849
KMX   2026-12-17 b  2026-12-17     49.42    53.00    7.2   13.9    51.11    60.62     22.7     True    7541900    2468638  3.06    2950443
MU    2026-12-17 a  2026-12-18    859.81   797.88   -7.2   -6.2   764.38   767.88    -10.7     True   70158600   34521440  2.03   33602567
NKE   2026-12-17 a  2026-12-18     34.01    33.02   -2.9   -6.6    31.71    33.24     -2.3     True   73785100   25099884  2.94   31141138
BB    2026-12-17 a  2026-12-18     11.71    11.42   -2.5    8.6    11.24    13.12     12.1     True   66822900   12929032  5.17   15496578
CAG   2026-12-17 u  2026-12-17     13.00    12.78   -1.7   -0.2    12.75    13.48      3.7     True   15672700   11931462  1.31   13338608
CCL   2026-12-18 b  2026-12-18     29.34    30.10    2.6    6.5    29.96    30.59      4.3     True   75439900   17594464  4.29   20511992
DRI   2026-12-18 b  2026-12-18    231.51   246.80    6.6    6.0   240.30   244.91      5.8     True    3668900    1004242  3.65    1104308
LW    2026-12-18 u  2026-12-18     50.73    50.80    0.1    1.0    50.70    49.99     -1.4    False    2958100    1860032  1.59    2107479
DRVN  2026-12-21 u  2026-12-21     10.87    10.87    0.0    6.2    10.87    12.25     12.7     True    1892800    1184292  1.60    1166341
PAYX  2026-12-22 b  2026-12-22    107.46   110.59    2.9    1.9   107.40   112.83      5.0     True    5870100    2756896  2.13    2858148
KBH   2026-12-22 a  2026-12-23     38.70    39.01    0.8    2.3    38.55    39.92      3.2     True    3550300    1324616  2.68    1366344
EPAC  2026-12-22 u  2026-12-22     34.21    34.05   -0.5   -2.1    33.46    34.33      0.4     True     498000     500742  0.99     487662
GSHD  2026-12-23 u  2026-12-23     40.06    40.47    1.0    2.1    40.02    37.79     -5.7    False     258100     391226  0.66     399335
```

Working files: screens/beat-raise/ (Digrin calendars, Finviz pages, edgar/ 8-K exhibits, src/ transcripts and news pages, px/ Yahoo bars, react.py).
