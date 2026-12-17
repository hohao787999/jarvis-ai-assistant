"""Safe math calculation and natural language Vietnamese math solver."""
import ast
import math
import operator
import re
from decimal import Decimal, InvalidOperation

# Supported safe operators
SAFE_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}

SAFE_FUNCTIONS = {
    "sqrt": math.sqrt,
    "isqrt": math.isqrt,
    "pow": math.pow,
    "abs": abs,
    "round": round,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "pi": math.pi,
    "e": math.e,
}


def _safe_eval(node):
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)):
            return node.value
        raise ValueError(f"Giá trị không được hỗ trợ: {node.value}")
    elif isinstance(node, ast.UnaryOp):
        op_type = type(node.op)
        if op_type in SAFE_OPERATORS:
            return SAFE_OPERATORS[op_type](_safe_eval(node.operand))
        raise ValueError(f"Toán tử một ngôi không hợp lệ: {op_type}")
    elif isinstance(node, ast.BinOp):
        op_type = type(node.op)
        if op_type in SAFE_OPERATORS:
            left = _safe_eval(node.left)
            right = _safe_eval(node.right)
            if op_type is ast.Pow and (abs(right) > 100 or abs(left) > 1000000000 and right > 10):
                raise ValueError("Số mũ quá lớn để tránh tràn bộ nhớ.")
            return SAFE_OPERATORS[op_type](left, right)
        raise ValueError(f"Toán tử nhị phân không hợp lệ: {op_type}")
    elif isinstance(node, ast.Call):
        if isinstance(node.func, ast.Name) and node.func.id in SAFE_FUNCTIONS:
            func = SAFE_FUNCTIONS[node.func.id]
            args = [_safe_eval(arg) for arg in node.args]
            return func(*args)
        elif isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) and node.func.value.id == "math":
            if node.func.attr in SAFE_FUNCTIONS:
                func = SAFE_FUNCTIONS[node.func.attr]
                args = [_safe_eval(arg) for arg in node.args]
                return func(*args)
        raise ValueError("Chỉ cho phép gọi các hàm toán học cơ bản.")
    elif isinstance(node, ast.Name):
        if node.id in SAFE_FUNCTIONS:
            return SAFE_FUNCTIONS[node.id]
        raise ValueError(f"Biến không xác định: {node.id}")
    elif isinstance(node, ast.Expression):
        return _safe_eval(node.body)
    raise ValueError(f"Cú pháp không an toàn hoặc không được hỗ trợ: {type(node)}")


def evaluate_expression(expr_str):
    """Đánh giá biểu thức toán học an toàn tuyệt đối qua AST."""
    if not isinstance(expr_str, str) or len(expr_str) > 1000:
        raise ValueError('Biểu thức tối đa 1.000 ký tự.')
    cleaned = expr_str.strip().replace("^", "**").replace("x", "*").replace("X", "*")
    parsed = ast.parse(cleaned, mode="eval")
    if sum(1 for _ in ast.walk(parsed)) > 150:
        raise ValueError('Biểu thức quá phức tạp.')
    return _safe_eval(parsed)


def parse_vietnamese_number(text):
    """
    Trích xuất và chuẩn hóa số tự nhiên tiếng Việt.
    Ví dụ: '1 tỉ 250k' -> 1000250000, '500k' -> 500000, '2.5 triệu' -> 2500000.
    """
    if not isinstance(text, str):
        return None
    raw = text.lower().strip()
    raw = raw.replace("nghìn", "k").replace("ngàn", "k").replace("triệu", "tr").replace("tỷ", "ti").replace("tỉ", "ti")
    
    val = Decimal(0)
    found = False

    m_ti = re.search(r"([\d\.,]+)\s*ti", raw)
    m_tr = re.search(r"([\d\.,]+)\s*tr", raw)
    m_k = re.search(r"([\d\.,]+)\s*k", raw)

    if m_ti:
        part = m_ti.group(1).replace(",", ".")
        try:
            val += Decimal(part) * 1_000_000_000
            found = True
        except (ValueError, InvalidOperation):
            pass
    if m_tr:
        part = m_tr.group(1).replace(",", ".")
        try:
            val += Decimal(part) * 1_000_000
            found = True
        except (ValueError, InvalidOperation):
            pass
    if m_k:
        part = m_k.group(1).replace(",", ".")
        try:
            val += Decimal(part) * 1_000
            found = True
        except (ValueError, InvalidOperation):
            pass

    if found:
        return int(val) if val == val.to_integral_value() else float(val)

    # Số thuần túy (hỗ trợ cả dấu chấm hàng nghìn 1.000.000 hoặc số thập phân)
    m_num = re.search(r"[\d\.,]+", raw)
    if m_num:
        num_str = m_num.group(0)
        # Nếu có cả chấm và phẩy, ví dụ 1.250,5
        if "." in num_str and "," in num_str:
            num_str = num_str.replace(".", "").replace(",", ".")
        elif "." in num_str and len(num_str.split(".")[-1]) == 3 and len(num_str.split(".")) > 1:
            # 1.000 hoặc 1.250.000
            num_str = num_str.replace(".", "")
        elif "," in num_str and len(num_str.split(",")[-1]) == 3 and len(num_str.split(",")) > 1:
            num_str = num_str.replace(",", "")
        else:
            num_str = num_str.replace(",", ".")
        try:
            f = Decimal(num_str)
            return int(f) if f == f.to_integral_value() else float(f)
        except (ValueError, InvalidOperation):
            pass
    return None


def format_number(n):
    """Định dạng số theo chuẩn tiếng Việt với dấu chấm phân tách hàng nghìn."""
    if isinstance(n, int):
        s = f"{n:,}".replace(",", ".")
        if abs(n) >= 1_000_000_000_000:
            exp = f"{n:.4e}".replace("e+", " × 10^")
            return f"{s} (khoảng {exp})"
        return s
    elif isinstance(n, float):
        if n.is_integer():
            return format_number(int(n))
        formatted = f"{n:,.4f}".rstrip("0").rstrip(".").replace(",", "_").replace(".", ",").replace("_", ".")
        return formatted
    return str(n)


def solve_vietnamese_math(query):
    """
    Phát hiện và giải trực tiếp các phép tính toán học bằng ngôn ngữ tự nhiên tiếng Việt.
    Trả về None nếu câu hỏi không phải là toán học.
    """
    if not isinstance(query, str) or not query.strip():
        return None
    q = query.lower().strip()
    q = re.sub(r"^(?:jarvis|hãy|bạn|vui lòng|cho tôi biết|tính giúp tôi)[,\s]*", "", q)

    # 1. Bình phương
    if "bình phương của" in q or "bình phương" in q or "mũ 2" in q or "^2" in q:
        before, _, after = re.split(r"(bình phương(?: của)?|mũ 2|\^2)", q, maxsplit=1)
        sub = before if re.search(r"\d", before) else after
        sub = re.sub(r"\s*(?:bằng bao nhiêu|là bao nhiêu|\?|mũ 2|\^2).*", "", sub)
        num = parse_vietnamese_number(sub)
        if num is not None:
            ans = num ** 2
            return f"Bình phương của {format_number(num)} là {format_number(ans)}."

    # 2. Lập phương
    if "lập phương của" in q or "lập phương" in q or "mũ 3" in q or "^3" in q:
        before, _, after = re.split(r"(lập phương(?: của)?|mũ 3|\^3)", q, maxsplit=1)
        sub = before if re.search(r"\d", before) else after
        sub = re.sub(r"\s*(?:bằng bao nhiêu|là bao nhiêu|\?|mũ 3|\^3).*", "", sub)
        num = parse_vietnamese_number(sub)
        if num is not None:
            ans = num ** 3
            return f"Lập phương của {format_number(num)} là {format_number(ans)}."

    # 3. Căn bậc hai
    if "căn bậc hai" in q or "căn bậc 2" in q or "căn của" in q or "căn" in q:
        sub = re.sub(r".*?(?:căn bậc hai của|căn bậc 2 của|căn của|căn)\s*", "", q)
        sub = re.sub(r"\s*(?:bằng bao nhiêu|là bao nhiêu|\?).*", "", sub)
        num = parse_vietnamese_number(sub)
        if num is not None and num >= 0:
            if isinstance(num, int) and math.isqrt(num)**2 == num:
                ans = math.isqrt(num)
            else:
                ans = math.sqrt(num)
            return f"Căn bậc hai của {format_number(num)} là {format_number(ans)}."

    # 4. Phần trăm (%)
    m_pct = re.search(r"([\d\.,]+)\s*(?:%|phần trăm)\s*(?:của)?\s*(.+)", q)
    if m_pct:
        pct_val = float(m_pct.group(1).replace(",", "."))
        target_str = re.sub(r"\s*(?:bằng bao nhiêu|là bao nhiêu|\?).*", "", m_pct.group(2))
        target = parse_vietnamese_number(target_str)
        if target is not None:
            ans = (pct_val / 100.0) * target
            return f"{pct_val}% của {format_number(target)} là {format_number(ans)}."

    # 5. Phép toán 2 số (cộng, trừ, nhân, chia)
    operations = [
        ("cộng với", "+", operator.add),
        ("cộng", "+", operator.add),
        ("trừ đi", "-", operator.sub),
        ("trừ", "-", operator.sub),
        ("nhân với", "x", operator.mul),
        ("nhân cho", "x", operator.mul),
        ("nhân", "x", operator.mul),
        ("chia cho", "/", lambda a, b: a / b if b != 0 else None),
        ("chia", "/", lambda a, b: a / b if b != 0 else None),
    ]

    for op_name, op_sym, op_func in operations:
        pattern = rf"\s{op_name}\s"
        if re.search(pattern, q):
            parts = re.split(pattern, q, maxsplit=1)
            p1 = re.sub(r"^(?:tính|cho biết|kết quả của)\s*", "", parts[0].strip())
            p2 = re.sub(r"\s*(?:bằng bao nhiêu|là bao nhiêu|\?).*", "", parts[1].strip())
            n1 = parse_vietnamese_number(p1)
            n2 = parse_vietnamese_number(p2)
            if n1 is not None and n2 is not None:
                ans = op_func(n1, n2)
                if ans is None:
                    return "Không thể thực hiện phép chia cho số 0."
                return f"Kết quả {format_number(n1)} {op_sym} {format_number(n2)} = {format_number(ans)}."

    # 6. Biểu thức dạng số thuần (ví dụ: "tính 15000 * 20", "200 + 450 / 5")
    m_expr = re.search(r"^(?:tính\s+)?([\d\s\+\-\*\/\(\)\.\^\%]+)$", q)
    if m_expr and any(op in m_expr.group(1) for op in ["+", "-", "*", "/", "^", "%"]):
        try:
            expr_str = m_expr.group(1).strip()
            res = evaluate_expression(expr_str)
            return f"Kết quả phép tính {expr_str} là {format_number(res)}."
        except Exception:
            pass

    return None


def calculate(expression):
    """
    Công cụ tính toán số học an toàn cho Jarvis.
    """
    try:
        # Trước tiên thử giải toán tự nhiên tiếng Việt
        nat_res = solve_vietnamese_math(expression)
        if nat_res:
            return {"success": True, "result": nat_res, "text": nat_res}

        # Đánh giá biểu thức đại số thông thường
        res = evaluate_expression(expression)
        formatted = format_number(res)
        return {
            "success": True,
            "result": str(res),
            "text": f"Kết quả của {expression} là: {formatted}"
        }
    except Exception as exc:
        return {
            "success": False,
            "error": f"Không thể tính toán biểu thức '{expression}': {exc}"
        }
