import MetaTrader5 as mt5
import config

def test_mt5_connection():
    """Test MT5 connection with safety checks"""
    
    print("=" * 50)
    print("GOLDZILLA v5 - CONNECTION TEST")
    print("=" * 50)
    
    print("\n1️⃣ Initializing MT5 connection...")
    if not mt5.initialize():
        print(f"❌ Initialize failed: {mt5.last_error()}")
        return False
    
    print("2️⃣ Getting terminal info...")
    terminal = mt5.terminal_info()
    if terminal:
        print(f"   MT5 Path: {terminal.path}")
        print(f"   Connected: {terminal.connected}")
    
    print("3️⃣ Getting account info...")
    account = mt5.account_info()
    if account is None:
        print(f"❌ No account connected: {mt5.last_error()}")
        mt5.shutdown()
        return False
    
    print(f"\n📊 ACCOUNT DETAILS:")
    print(f"   Server: {account.server}")
    print(f"   Login: {account.login}")
    print(f"   Balance: ${account.balance:.2f}")
    print(f"   Equity: ${account.equity:.2f}")
    print(f"   Leverage: 1:{account.leverage}")
    
    # Safety check
    if 'demo' not in account.server.lower():
        print("\n⚠️  WARNING: Connected to LIVE account!")
        if config.REQUIRE_DEMO_CONFIRMATION:
            print("❌ SAFETY: Stopping - DEMO account required in config.py")
            mt5.shutdown()
            return False
    else:
        print("\n✅ SAFETY: Connected to DEMO account")
    
    print("4️⃣ Checking symbol availability...")
    symbol_info = mt5.symbol_info(config.SYMBOL)
    if symbol_info is None:
        print(f"❌ Symbol {config.SYMBOL} not found")
        print(f"   Available symbols: {mt5.symbols_get()[:5]}...")
        mt5.shutdown()
        return False
    
    print(f"\n📈 {config.SYMBOL} INFO:")
    print(f"   Spread: {symbol_info.spread} points")
    print(f"   Min lot: {symbol_info.volume_min}")
    print(f"   Max lot: {symbol_info.volume_max}")
    print(f"   Trade allowed: {symbol_info.trade_mode == mt5.SYMBOL_TRADE_MODE_FULL}")
    
    mt5.shutdown()
    print("\n" + "=" * 50)
    return True

if __name__ == "__main__":
    success = test_mt5_connection()
    
    if success:
        print("\n✅ ALL CHECKS PASSED! You're ready to run the bot.")
        print("\nNext steps:")
        print("1. Make sure MT5 is open and logged into your demo account")
        print("2. Run: python goldzilla_bot.py")
    else:
        print("\n❌ CONNECTION FAILED. Common fixes:")
        print("• Is MT5 open and running?")
        print("• Are your login credentials correct in config.py?")
        print("• Is the symbol XAUUSD available on your broker?")