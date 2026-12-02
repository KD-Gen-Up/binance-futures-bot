from binance import AsyncClient


async def create_exchange(settings) -> AsyncClient:
    if not settings.binance_testnet:
        raise RuntimeError("Only Binance Futures Testnet is supported.")
    if not settings.binance_api_key or not settings.binance_api_secret:
        raise RuntimeError("Set BINANCE_API_KEY and BINANCE_API_SECRET in .env")
    client = await AsyncClient.create(
        api_key=settings.binance_api_key,
        api_secret=settings.binance_api_secret,
        testnet=True,
    )
    # Explicitly pin USDⓈ-M Futures Testnet endpoints. Never fall back to live URLs.
    client.FUTURES_URL = "https://testnet.binancefuture.com/fapi"
    client.FUTURES_DATA_URL = "https://testnet.binancefuture.com/futures/data"
    return client
