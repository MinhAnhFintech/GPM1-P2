"""Payload SSI thật (rút gọn) ghi lại ngày 07/11/2026, dùng làm dữ liệu test."""

FPT_SUMMARY = [
    {"symbol": "FPT", "tradingDate": "2026/11/06", "priceChange": "-2100", "priceChangePercentage": "-3.97",
     "close": "50800", "totalMatch": "12162200", "totalMatchValue": "622449450000",
     "totalForeignBuy": "1512506", "totalForeignBuyValue": "77446610400", "totalForeignSell": "4467288",
     "totalForeignSellValue": "228827666200", "remainForeignRoom": "419489551", "totalForeignRoom": "924006547",
     "totalDeal": "647000", "totalDealValue": "33591473000"},
    {"symbol": "FPT", "tradingDate": "2026/11/05", "priceChangePercentage": "-1.86", "close": "52900",
     "totalMatch": "8006200", "totalMatchValue": "427886770000", "totalForeignBuy": "1833782",
     "totalForeignBuyValue": "97918604000", "totalForeignSell": "2702233", "totalForeignSellValue": "144464713600",
     "remainForeignRoom": "418413706", "totalForeignRoom": "924006547", "totalDeal": "2380000",
     "totalDealValue": "135009160000"},
    {"symbol": "FPT", "tradingDate": "2026/11/04", "priceChangePercentage": "6.94", "close": "53900",
     "totalMatch": "12822500", "totalMatchValue": "677218330000", "totalForeignBuy": "4186413",
     "totalForeignBuyValue": "220644126200", "totalForeignSell": "713873", "totalForeignSellValue": "37447319800",
     "remainForeignRoom": "417533165", "totalForeignRoom": "924006547", "totalDeal": "620000",
     "totalDealValue": "29910000000"},
]

VNINDEX_2026_11_06 = {
    "tradingDate": "2026/11/06", "indexChange": "-15.37", "indexChangePercentage": "-0.88", "indexValue": "1725.36",
    "totalAdvanceStock": "99", "totalDeclineStock": "206", "totalNoChangeStock": "55",
    "totalPropBuyValue": "970027144000", "totalPropSellValue": "741604643000",
    "netPurchasesForeignValue": "393494391420",
}

# Dữ liệu cũ sai thang đo: số mã tăng = 0, % thay đổi là tỷ lệ
VNINDEX_2024_12_03 = {
    "tradingDate": "2024/12/03", "indexChange": "-1.38", "indexChangePercentage": "-0.001", "indexValue": "1249.83",
    "totalAdvanceStock": "0", "totalDeclineStock": "222", "totalNoChangeStock": "82",
    "totalPropBuyValue": "399800000000", "totalPropSellValue": "400000000000",
    "netPurchasesForeignValue": "-226300000000",
}


def board_row(symbol, icb_code="8355", icb_name="Ngân hàng", stock_type="Stock", board="HOSE"):
    return {"symbol": symbol, "symbolNameVi": f"Công ty {symbol}", "board": board, "listedShare": "1000000",
            "icbCode": icb_code, "icbName": icb_name, "stockType": stock_type}
