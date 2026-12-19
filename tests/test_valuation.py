# test_valuation.py
# Confere o cálculo com o exemplo de referência e as regras de validação.
# Rodar com: python -m unittest discover tests

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from formatting import format_diff, format_input, format_number, parse_number  # noqa: E402
from translations import t  # noqa: E402
from valuation import EXAMPLE, complete_saved, compute_all, validate  # noqa: E402


class ReferenceExample(unittest.TestCase):
    def setUp(self):
        self.res = compute_all(dict(EXAMPLE))

    def test_dcf_steps(self):
        d = self.res["dcf"]
        for row in d["rows"]:
            self.assertAlmostEqual(row["pv"], 100.00, places=2)
        self.assertAlmostEqual(d["sum_pv"], 500.00, places=2)
        self.assertAlmostEqual(d["terminal"], 2369.75, places=2)
        self.assertAlmostEqual(d["pv_terminal"], 1471.43, places=2)
        self.assertAlmostEqual(d["enterprise"], 1971.43, places=2)
        self.assertAlmostEqual(d["equity"], 1771.43, places=2)
        self.assertAlmostEqual(d["per_share"], 177.14, places=2)

    def test_multiples_and_scenarios(self):
        self.assertAlmostEqual(self.res["mult"]["per_share"], 100.00)
        dcf = [round(s["dcf"], 2) for s in self.res["scenarios"]]
        mult = [round(s["mult"], 2) for s in self.res["scenarios"]]
        self.assertEqual(dcf, [161.58, 177.14, 193.81])
        self.assertEqual(mult, [85.00, 100.00, 115.00])

    def test_sensitivity_dash_with_rounding(self):
        # r 5,9 e gt 2,9: a célula r−2 / gt+1 é 3,9 contra 3,9 e deve virar "—"
        res = compute_all(dict(EXAMPLE, r=5.9, gt=2.9))
        self.assertIsNone(res["sens"]["grid"][0][4])

    def test_old_saved_analysis_gets_each_scenario(self):
        # Análise salva antes da 2.6: sem a conta de cada cenário nem o modelo
        res = compute_all(EXAMPLE)
        for s in res["scenarios"]:
            del s["detail"]
        del res["model"]
        res = complete_saved(res, EXAMPLE)
        for s in res["scenarios"]:
            self.assertAlmostEqual(s["detail"]["per_share"], s["dcf"], places=9)
        self.assertEqual(res["model"]["shares"], EXAMPLE["shares"])


class Validation(unittest.TestCase):
    def test_rules(self):
        errors = validate(dict(EXAMPLE, gt=10), lambda key: key)
        self.assertEqual(errors.get("gt"), "eRgt")
        self.assertIn("shares", validate(dict(EXAMPLE, shares=0), lambda key: key))
        self.assertIn("var_dcf", validate(dict(EXAMPLE, var_dcf=None), lambda key: key))
        self.assertEqual(validate(dict(EXAMPLE, price=None), lambda key: key), {})


class Numbers(unittest.TestCase):
    def test_parse_and_format(self):
        self.assertEqual(parse_number("1.971,43", "pt"), 1971.43)
        self.assertEqual(parse_number("2.5", "pt"), 2.5)
        self.assertEqual(parse_number("1,971.43", "en"), 1971.43)
        with self.assertRaises(ValueError):
            parse_number("10,5", "en")
        self.assertEqual(format_number(1971.43, "pt"), "1.971,43")
        self.assertEqual(format_number(1971.43, "en"), "1,971.43")
        self.assertEqual(format_input(0.000000123, "pt"), "0,000000123")
        self.assertEqual(t("save", "en"), "Save analysis")
        # Diferença que arredonda para zero não ganha sinal
        self.assertEqual(format_diff(0.0004, "pt"), "0,0%")
        self.assertEqual(format_diff(-0.0004, "pt"), "0,0%")
        self.assertEqual(format_diff(0.181, "pt"), "+18,1%")


if __name__ == "__main__":
    unittest.main()
