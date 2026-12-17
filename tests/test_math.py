import unittest
from tools.math_tools import parse_vietnamese_number, solve_vietnamese_math, calculate, evaluate_expression
from brain.tool_registry import TOOL_REGISTRY
from brain.agent import run_agent


class MathToolsTests(unittest.TestCase):
    def test_registry_registration(self):
        self.assertIn("calculate", TOOL_REGISTRY)
        self.assertEqual(TOOL_REGISTRY["calculate"]["permission"], "SAFE")

    def test_parse_vietnamese_number(self):
        self.assertEqual(parse_vietnamese_number("1 tỉ 250k"), 1000250000)
        self.assertEqual(parse_vietnamese_number("500k"), 500000)
        self.assertEqual(parse_vietnamese_number("2.5 triệu"), 2500000)
        self.assertEqual(parse_vietnamese_number("1 tỷ"), 1000000000)
        self.assertEqual(parse_vietnamese_number("1.000.250.000"), 1000250000)

    def test_solve_vietnamese_math_square(self):
        res = solve_vietnamese_math("bình phương của 1 tỉ 250k")
        self.assertIsNotNone(res)
        self.assertIn("1.000.250.000", res)
        self.assertIn("1.000.500.062.500.000.000", res)

    def test_solve_vietnamese_math_sqrt(self):
        res = solve_vietnamese_math("tính căn bậc hai của 144")
        self.assertIsNotNone(res)
        self.assertIn("12", res)

    def test_solve_vietnamese_math_percentage(self):
        res = solve_vietnamese_math("15% của 2 triệu")
        self.assertIsNotNone(res)
        self.assertIn("300.000", res)

    def test_solve_vietnamese_math_operations(self):
        res_add = solve_vietnamese_math("500k cộng 250k")
        self.assertIn("750.000", res_add)

        res_mul = solve_vietnamese_math("500k nhân 12")
        self.assertIn("6.000.000", res_mul)

        res_div = solve_vietnamese_math("1 tỉ chia cho 4")
        self.assertIn("250.000.000", res_div)

    def test_calculate_expression(self):
        res = calculate("25 * 4 + 100")
        self.assertTrue(res["success"])
        self.assertIn("200", res["text"])

        res_math = calculate("bình phương của 10k")
        self.assertTrue(res_math["success"])
        self.assertIn("100.000.000", res_math["text"])

    def test_fast_math_in_run_agent(self):
        res = run_agent("Jarvis ơi, bình phương của 1 tỉ 250k là bao nhiêu?")
        self.assertTrue(res["success"])
        self.assertEqual(res["type"], "message")
        self.assertIn("1.000.500.062.500.000.000", res["response"])
