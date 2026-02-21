                    ┌─────────────────────┐
                    │   MARKET SCAN       │
                    │  H4/H1/H4/M30/M15   │
                    └──────────┬──────────┘
                               │
                    ┌──────────▼──────────┐
                    │  TRADE FILTERS       │
                    │ • SMC Confluence     │
                    │ • Session Check      │
                    │ • Volatility Filter  │
                    │ • Spread Check       │
                    │ • AI Quality Score   │
                    └──────────┬──────────┘
                               │
                    ┌──────────▼──────────┐
                    │  SCORE ≥ 85?         │───No──→ Wait
                    └──────────┬──────────┘
                               │ Yes
                    ┌──────────▼──────────┐
                    │  OPEN TRADE #1       │
                    │  Risk: $30 | TP: $90 │
                    └──────────┬──────────┘
                               │
                    ┌──────────▼──────────┐
                    │  MONITOR POSITIONS   │
                    └──────────┬──────────┘
                               │
              ┌────────────────┼────────────────┐
              │                │                │
     ┌────────▼────────┐ ┌─────▼─────┐ ┌───────▼──────┐
     │ TRADE #1 HIT SL │ │TRADE #1 WIN│ │NEW SIGNAL ≥90│
     │    LOSS -$30    │ │ PROFIT +$90│ │   QUALITY    │
     └────────┬────────┘ └─────┬─────┘ └───────┬──────┘
              │                 │               │
     ┌────────▼────────┐       │        ┌──────▼──────┐
     │CHECK RECOVERY   │       │        │ OPEN TRADE  │
     │CONDITIONS:      │       │        │    #2       │
     │• Daily loss left│       │        │ Risk: $30   │
     │• Quality score  │       │        │ TP: $90     │
     │• Market aligns  │       │        └──────┬──────┘
     └────────┬────────┘       │               │
              │ Yes/No          │               │
     ┌────────▼────────┐       │        ┌──────▼──────┐
     │ OPEN RECOVERY   │       │        │ MONITOR     │
     │ TRADE (if yes)  │       │        │ BASKET      │
     │ Risk: $30-40    │       │        └──────┬──────┘
     │ TP: $60-80      │       │               │
     └────────┬────────┘       │               │
              │                 │               │
              └────────┬────────┴───────────────┘
                       │
            ┌──────────▼──────────┐
            │  BASKET MANAGEMENT  │
            │  • Track cumulative │
            │  • Max 2 trades     │
            │  • Daily loss: -$90 │
            │  • Daily win: +$60  │
            └──────────┬──────────┘
                       │
            ┌──────────▼──────────┐
            │  END CONDITIONS     │
            │  • +$60 reached?    │──Yes→ Stop
            │  • -$90 reached?    │──Yes→ Stop
            │  • 3 trades done?   │──Yes→ Stop
            │  • End of day?      │──Yes→ Reset
            └─────────────────────┘



<!-- 🏗️ GOLDZILLA V7 - THREE-LAYER ARCHITECTURE -->

┌─────────────────────────────────────────────────────────────┐
│ LAYER 3 - AI ADAPTIVE │
│ • Market Regime Detection │
│ • Strategy Activation │
│ • Trade Learning Engine │
│ • Drawdown Defense Mode │
│ • Performance Boost Mode │
│ • Session Optimization │
│ • Opportunity Layer (Continuation/Breakout) │
├─────────────────────────────────────────────────────────────┤
│ LAYER 2 - EXECUTION FILTERS │
│ • Spread/Volatility Filters │
│ • Confirmation Candles │
│ • Quality Scoring System │
│ • Multi-Timeframe Confluence │
├─────────────────────────────────────────────────────────────┤
│ LAYER 1 - SMART MONEY ENGINE │
│ • Market Structure (BOS/CHOCH) │
│ • Liquidity Sweeps │
│ • Order Blocks │
│ • Fair Value Gaps │
│ • Fibonacci Entries │
│ • Momentum Entries │
└─────────────────────────────────────────────────────────────┘
