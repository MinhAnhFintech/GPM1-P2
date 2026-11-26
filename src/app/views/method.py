"""Trang Phương pháp: thuật ngữ cho người mới, cách tính, đánh giá mô hình học máy."""
from pathlib import Path

import pandas as pd
import streamlit as st

from src.app import common
from src.app.api_client import ApiError
from src.app.formatting import pct, vn_number

import html as _html

common.hero_banner(
    "TÀI LIỆU & KIỂM CHỨNG · MINH BẠCH",
    "Phương pháp và thuật ngữ",
    "Định nghĩa chỉ báo, quy tắc cảnh báo, đánh giá ngoài mẫu mô hình Isolation Forest và giới hạn dữ liệu.",
    dot_color="#0284C7",
    chips=["Công thức không nhìn trước", "Kiểm chứng ngoài mẫu"],
    variant="method",
)

common.section_title("Thuật ngữ cho người mới")
cols = st.columns(2)
for i, (term, meaning) in enumerate(common.GLOSSARY):
    cols[i % 2].html(
        "<div class='ffr-glossary'>"
        f"<div class='ffr-glossary-head'><span class='ffr-glossary-term'>{_html.escape(term)}</span>"
        f"<span class='ffr-glossary-idx'>{i + 1:02d}</span></div>"
        f"<div class='ffr-glossary-desc'>{_html.escape(meaning)}</div></div>"
    )

with st.container(border=True):
    st.markdown((Path(__file__).resolve().parents[1] / "method.md").read_text(encoding="utf-8"))

common.section_title("Đánh giá mô hình học máy (ngoài mẫu)", "So sánh Isolation Forest với baseline z-score trên cùng tỷ lệ gắn cờ.")
try:
    ev = common.fetch("/anomaly/evaluation")
except ApiError as err:
    st.info(f"Chưa có mô hình ({err}). Huấn luyện: python -m scripts.train_anomaly", icon=":material/model_training:")
    st.stop()

p = ev["params"]
st.caption(f"Run {ev['run_id']} · train {p['train_start']} → {p['train_end']} · valid → {p['valid_end']} · test "
           f"{ev['test_period']['start']} → {ev['test_period']['end']} · contamination {p['contamination']} · "
           f"sự kiện: |lợi suất vượt VN30 5 phiên tới| ≥ {pct(ev['event_threshold'] * 100, signed=False)}")
ROWS = [("Số cờ / số dòng test", "n_flags", None), ("Tỷ lệ gắn cờ", "flag_rate", 100),
        ("P(sự kiện) chung", "event_base_rate", 100), ("P(sự kiện | cờ)", "event_hit_rate", 100),
        ("Lift (gấp bao nhiêu lần ngẫu nhiên)", "lift", None),
        ("Chênh lợi suất theo chiều dòng tiền, 5 phiên", "fwd_ret_diff", 100), ("p (Welch)", "p_value", None),
        ("Chênh biên độ giá 5 phiên", "fwd_abs_diff", 100), ("p (Mann-Whitney, một phía)", "p_value_abs", None)]


def cell(metrics: dict, key: str, scale) -> str:
    value = metrics[key]
    if key == "n_flags":
        return f"{value} / {metrics['n']}"
    if value is None:
        return "–"
    return pct(value * scale, signed=key.startswith("fwd")) if scale else vn_number(value, 3)


st.dataframe(pd.DataFrame([{"Chỉ số": label, "Isolation Forest": cell(ev["iforest"], key, scale),
                            "Baseline z-score (cùng số cờ)": cell(ev["baseline"], key, scale)}
                           for label, key, scale in ROWS]), hide_index=True, width="stretch")
s = ev["seed_stability"]
st.caption(f"Ổn định theo seed {s['seeds']}: Jaccard trung bình {vn_number(s['jaccard_mean'], 2)}, "
           f"thấp nhất {vn_number(s['jaccard_min'], 2)}. Mỗi bên chỉ vài chục cờ: kết quả mang tính gợi ý.")
