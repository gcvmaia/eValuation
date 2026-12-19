# test_sec.py
# Testa a leitura dos dados da SEC com um JSON pequeno e inventado (sem internet).

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sec import extract, is_financial, search_companies  # noqa: E402


def flow(val, fy=2024, filed="2025-02-20", form="10-K", start="2024-01-01", end="2024-12-31"):
    return {"val": val, "fy": fy, "fp": "FY", "form": form, "filed": filed, "start": start, "end": end, "accn": "A-2024"}


def instant(val, filed="2025-02-20", end="2024-12-31"):
    return {"val": val, "fy": 2024, "fp": "FY", "form": "10-K", "filed": filed, "end": end, "accn": "A-2024"}


FAKE = {
    "entityName": "FAKE DRINKS CO",
    "facts": {
        "dei": {"EntityCommonStockSharesOutstanding": {"units": {"shares": [
            {"val": 4_300_000_000, "end": "2025-02-10", "form": "10-K", "filed": "2025-02-20", "accn": "A-2024"}]}}},
        "us-gaap": {
            "NetCashProvidedByUsedInOperatingActivities": {"units": {"USD": [
                flow(9_000, fy=2023, start="2023-01-01", end="2023-12-31", filed="2024-02-20"),
                flow(10_000), flow(10_500, filed="2025-06-01", form="10-K/A")]}},
            "PaymentsToAcquirePropertyPlantAndEquipment": {"units": {"USD": [flow(2_000)]}},
            # Dívida como a da Coca-Cola: longo prazo + parcela atual + commercial paper
            "LongTermDebtNoncurrent": {"units": {"USD": [instant(40_000)]}},
            "LongTermDebtCurrent": {"units": {"USD": [instant(1_000)]}},
            "CommercialPaper": {"units": {"USD": [instant(4_000)]}},
            "OtherShortTermBorrowings": {"units": {"USD": [instant(56)]}},
            "CashAndCashEquivalentsAtCarryingValue": {"units": {"USD": [instant(10_000)]}},
            "EarningsPerShareDiluted": {"units": {"USD/shares": [flow(2.47)]}},
            "Assets": {"units": {"USD": [instant(100_000)]}},
            "Liabilities": {"units": {"USD": [instant(74_000)]}},
            "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest": {"units": {"USD": [instant(26_000)]}},
        },
    },
}


class Extract(unittest.TestCase):
    def test_values_and_checks(self):
        data = extract(FAKE)
        self.assertEqual(data["period_end"], "2024-12-31")
        # 10-K/A entregue depois diverge: usa o mais recente e avisa
        self.assertEqual(data["parts"]["ocf"], 10_500)
        self.assertEqual(data["values"]["fcf"], 8_500)
        self.assertEqual(data["parts"]["total_debt"], 45_056)  # curto prazo incluído
        self.assertEqual(data["values"]["debt"], 35_056)
        self.assertEqual(data["values"]["shares"], 4_300_000_000)
        self.assertEqual(data["values"]["eps"], 2.47)
        keys = [w["key"] for w in data["warnings"]]
        self.assertIn("wDiverge", keys)
        self.assertNotIn("wBalance", keys)

    def test_no_annual_report(self):
        self.assertTrue(extract({"entityName": "FOREIGN", "facts": {}})["no_data"])


class Search(unittest.TestCase):
    COMPANIES = [
        {"cik": 21344, "ticker": "KO", "name": "COCA COLA CO"},
        {"cik": 1, "ticker": "COKE", "name": "Coca-Cola Consolidated, Inc."},
        {"cik": 320193, "ticker": "AAPL", "name": "Apple Inc."},
    ]

    def test_by_ticker_and_name(self):
        self.assertEqual(search_companies("ko", self.COMPANIES)[0]["cik"], 21344)
        names = [c["ticker"] for c in search_companies("Coca-Cola", self.COMPANIES)]
        self.assertEqual(names[0], "KO")
        self.assertIn("COKE", names)
        self.assertEqual(search_companies("apple", self.COMPANIES)[0]["ticker"], "AAPL")
        # "aple" não acha "Maplebear" só por estar no meio da palavra
        self.assertEqual(search_companies("aple", self.COMPANIES + [{"cik": 9, "ticker": "CART", "name": "Maplebear Inc."}]), [])

    def test_financial_sector(self):
        self.assertTrue(is_financial("6021"))   # banco
        self.assertFalse(is_financial("2080"))  # bebidas


if __name__ == "__main__":
    unittest.main()
