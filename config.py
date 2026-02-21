# ===== SAFETY CONFIGURATION =====
# Update these values with your actual demo account details

# MT5 Connection Settings
MT5_PATH = r"C:/Program Files/MetaTrader 5/terminal64.exe"  # Default path, adjust if different

# Your demo account credentials - find these in MT5
DEMO_ACCOUNT = {
    "login": 103180414,           # ← CHANGE THIS to your demo login
    "password": "Lw*pQx2d",  # ← CHANGE THIS to your demo password  
    "server": "MetaQuotes-Demo"   # ← CHANGE THIS to your demo server
}

# Safety Settings - KEEP THESE AS IS FOR TESTING
ALLOW_REAL_TRADING = False       # NEVER change this while testing!
REQUIRE_DEMO_CONFIRMATION = True  # Ensures we only trade on demo

# Trading Parameters
SYMBOL = "XAUUSD"
RISK_PER_TRADE = 0.003           # 0.3% risk per trade (safe for demo)
MAX_OPEN_TRADES = 1               # Only one trade at a time