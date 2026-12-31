# Coinbase futures endpoint probe

## https://api.international.coinbase.com/api/v1/instruments/BTC-PERP/funding?result_limit=3

195536 bytes; product ids: 

```
<!DOCTYPE html><html lang="en" class="is-loading"><head><meta charSet="utf-8"/><meta name="viewport" content="width=device-width"/><title>Deribit - Crypto Options and Futures Exchange for Bitcoin, Ethereum, Solana and more.</title><meta name="next-head-count" content="3"/><script>
						if (window.location.pathname !== '/action/') {
							const url = new URL(window.location.toString());
							const params = url.searchParams;
						
							if (params.has('action') || params.has('reg')) {
								url.pathname = 'action';
								window.location.replace(url.toString());
							}
						}</script><script>
							const tokens = localStorage.getItem('deribitClientTokens');
							if (!tokens || tokens === '{}') {
								document.documentElement.classList.remove('is-loading');
							}
						</script><link rel="icon" sizes="any" href="https://www.deribit.com//favicon/prod/favicon.ico"/><link rel="icon" sizes="16x16" href="https://www.deribit.com//favicon/prod/favicon-16x16.png" type="image/png"/><link rel="icon" sizes="32x32" href="https://www.deribit.com//favicon/prod/favicon-32x32.png" type="image/png"/><link rel="icon" sizes="192x192" href="https://www.deribit.com//favicon/prod/favicon-192x192.png" type="image/png"/><link rel="icon" sizes="512x512" href="https://www.deribit.com//favicon/prod/favicon-512x512.png" type="image/png"/><link rel="apple-touch-icon" href="https://www.deribit.com//favicon/prod/apple-touch-icon.png"/><link rel="manifest" href="https://www.deribit.com//ma
```

## https://api.coinbase.com/api/v3/brokerage/market/products?product_type=FUTURE&contract_expiry_type=PERPETUAL

115 bytes; product ids: 

```
{"products":[],"num_products":0,"pagination":{"prev_cursor":"","next_cursor":"","has_next":false,"has_prev":false}}
```

## https://api.coinbase.com/api/v3/brokerage/market/products?product_type=FUTURE

438094 bytes; product ids: AAPL-31JAN89-CDE, ABBV-31JAN89-CDE, ADA-25MAR27-CDE, ADA-26FEB27-CDE, ADA-29JAN27-CDE, ADP-20DEC30-CDE, AIP-19DEC30-CDE, AMAT-31JAN89-CDE, AMD-31JAN89-CDE, AMGN-31JAN89-CDE, AMZN-31JAN89-CDE, ANT-31JAN89-CDE, AVA-25MAR27-CDE, AVA-26FEB27-CDE, AVA-29JAN27-CDE, AVE-20DEC30-CDE, AVGO-31JAN89-CDE, AVP-20DEC30-CDE, BA-31JAN89-CDE, BAC-31JAN89-CDE, BCH-25MAR27-CDE, BCH-26FEB27-CDE, BCH-29JAN27-CDE, BCP-20DEC30-CDE, BIP-20DEC30-CDE, BIT-25MAR27-CDE, BIT-26FEB27-CDE, BIT-29JAN27-CDE, BKNG-31JAN89-CDE, BNB-20DEC30-CDE, BNF-25MAR27-CDE, BNF-26FEB27-CDE, BNF-29JAN27-CDE, BRKB-31JAN89-CDE, CAT-31JAN89-CDE, CHN-19DEC30-CDE, COP-31JAN89-CDE, COST-31JAN89-CDE, CRM-31JAN89-CDE, CSCO-31JAN89-CDE, CU-24FEB27-CDE, CU-28APR27-CDE, CU-28JUN27-CDE, CVX-31JAN89-CDE, DEF-19DEC30-CDE, DIS-31JAN89-CDE, DOG-25MAR27-CDE, DOG-26FEB27-CDE, DOG-29JAN27-CDE, DOP-20DEC30-CDE, DOT-25MAR27-CDE, DOT-26FEB27-CDE, DOT-29JAN27-CDE, ENA-20DEC30-CDE, ET-25MAR27-CDE, ET-26FEB27-CDE, ET-29JAN27-CDE, ETP-20DEC30-CDE, GOL-26MAY27-CDE, GOL-27JAN27-CDE, GOL-29MAR27-CDE, GOOGL-31JAN89-CDE, HD-31JAN89-CDE, HED-25MAR27-CDE, HED-26FEB27-CDE, HED-29JAN27-CDE, HEP-20DEC30-CDE, HYF-25MAR27-CDE, HYF-26FEB27-CDE, HYF-29JAN27-CDE, HYP-20DEC30-CDE, IBM-31JAN89-CDE, INTC-31JAN89-CDE, JNJ-31JAN89-CDE, JPM-31JAN89-CDE, KO-31JAN89-CDE, LC-25MAR27-CDE, LC-26FEB27-CDE, LC-29JAN27-CDE, LCP-20DEC30-CDE, LLY-31JAN89-CDE, LMT-31JAN89-CDE, LNK-25MAR27-CDE, LNK-26FEB27-CDE, LNK-29JAN27-CDE, LNP-20DEC30-CDE, MA-31JAN89-CDE, MC-16SEP27-CDE, MC-17

```
{"products":[{"product_id":"BIP-20DEC30-CDE","price":"49095","price_percentage_change_24h":"1.48837209302326","volume_24h":"1037523","volume_percentage_change_24h":"85.72134360819483","base_increment":"1","quote_increment":"0.01","quote_min_size":"0","quote_max_size":"100000000","base_min_size":"1","base_max_size":"5000","base_name":"","quote_name":"US Dollar","watched":false,"is_disabled":false,"new":false,"status":"","cancel_only":false,"limit_only":false,"post_only":false,"trading_disabled":false,"auction_mode":false,"product_type":"FUTURE","quote_currency_id":"USD","base_currency_id":"","fcm_trading_session_details":{"is_session_open":true,"open_time":"2026-12-30T22:00:00Z","close_time":"2026-12-31T22:00:00Z","session_state":"FCM_TRADING_SESSION_STATE_OPEN","after_hours_order_entry_disabled":false,"closed_reason":"FCM_TRADING_SESSION_CLOSED_REASON_UNDEFINED","maintenance":null},"mid_market_price":"49095","alias":"","alias_to":[],"base_display_symbol":"","quote_display_symbol":"USD","view_only":false,"price_increment":"5","display_name":"BTC Perp","product_venue":"FCM","approximate_quote_24h_volume":"509371916.85","new_at":"2025-07-18T13:00:00Z","market_cap":"","base_cbrn":"","quote_cbrn":"","product_cbrn":"","icon_color":"","icon_url":"","display_name_overwrite":"","is_alpha_testing":false,"about_description":"","best_bid_price":"","best_ask_price":"","high_24h":"51690","low_24h":"48145","hidden_from_discovery":false,"high_52w":"","low_52w":"","future_product_details":{"v
```

## https://api.exchange.coinbase.com/products/BIP-20DEC30-CDE/candles?granularity=86400

failed: GET failed for https://api.exchange.coinbase.com/products/BIP-20DEC30-CDE/candles?granularity=86400: HTTP Error 404: Not Found

