"""Biểu đồ Plotly. Quy ước màu (đã kiểm bằng validate_palette, đạt cả chế độ sáng/tối):
- dòng tiền hai cực: MUA ròng = xanh lam, BÁN ròng = đỏ, giữa = xám trung tính (heatmap).
- đại lượng một chiều (giá, chỉ số, room): một màu xanh lam, không cần chú giải.
- không dùng hai trục y trên một biểu đồ: các đại lượng khác thang đo nằm ở các ô xếp chồng, chung trục thời gian.
"""
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from src.app.formatting import ty, vn_number

PALETTE = {
    "light": {"buy": "#2a78d6", "sell": "#e34948", "mid": "#f0efec", "line": "#2a78d6",
              "grid": "#e1e0d9", "axis": "#c3c2b7", "muted": "#898781", "ink": "#52514e"},
    "dark": {"buy": "#3987e5", "sell": "#e66767", "mid": "#383835", "line": "#3987e5",
             "grid": "#2c2c2a", "axis": "#383835", "muted": "#898781", "ink": "#c3c2b7"},
}
FONT = 'system-ui, -apple-system, "Segoe UI", sans-serif'


def _layout(fig: go.Figure, c: dict, height: int) -> go.Figure:
    fig.update_layout(
        height=height, margin=dict(l=8, r=8, t=28, b=8), font=dict(family=FONT, color=c["ink"], size=12),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", showlegend=False, bargap=0.25,
        hoverlabel=dict(font=dict(family=FONT)),
    )
    fig.update_xaxes(showgrid=False, linecolor=c["axis"], tickfont=dict(color=c["muted"]), zeroline=False)
    fig.update_yaxes(gridcolor=c["grid"], gridwidth=1, linecolor=c["axis"], tickfont=dict(color=c["muted"]),
                     zeroline=True, zerolinecolor=c["axis"], zerolinewidth=1)
    return fig


def _sign_colors(values, c: dict) -> list[str]:
    return [c["buy"] if (v or 0) >= 0 else c["sell"] for v in values]


def ranking_bars(rows: list[dict], side: str, mode: str = "light") -> go.Figure:
    """Top mua/bán ròng: thanh ngang, một màu theo chiều, nhãn giá trị ở đầu thanh.

    Cả hai phía vẽ ĐỘ LỚN (thanh luôn mọc sang phải từ 0) để nhãn không đè lên tên mã ở trục; nhãn giữ dấu."""
    c = PALETTE[mode]
    rows = list(reversed(rows))  # mã lớn nhất ở trên cùng
    values = [abs(r["net_val"]) / 1e9 for r in rows]
    peak = max(values, default=1) or 1
    fig = go.Figure(go.Bar(
        x=values, y=[r["symbol"] for r in rows], orientation="h",
        marker=dict(color=c["buy"] if side == "buy" else c["sell"], cornerradius=4),
        text=[ty(r["net_val"]) for r in rows], textposition="outside", cliponaxis=False,
        textfont=dict(color=c["ink"]),
        customdata=[[r.get("sector") or "–", vn_number(r.get("net_intensity"), 2, True)] for r in rows],
        hovertemplate="<b>%{y}</b> · %{customdata[0]}<br>Ròng %{text}<br>Cường độ %{customdata[1]}%<extra></extra>",
    ))
    fig = _layout(fig, c, height=max(220, 34 * len(rows) + 40))
    fig.update_xaxes(title_text=f"tỷ đồng ({'mua' if side == 'buy' else 'bán'} ròng)",
                     title_font=dict(color=c["muted"]), showgrid=True, gridcolor=c["grid"],
                     range=[0, peak * 1.25])  # chừa chỗ cho nhãn ở đầu thanh dài nhất
    fig.update_yaxes(showgrid=False, zeroline=False)
    return fig


def sector_heatmap(h: dict, mode: str = "light") -> go.Figure:
    """Ngành × ngày, thang hai cực có tâm 0: xanh = mua ròng, đỏ = bán ròng, xám = cân bằng."""
    c = PALETTE[mode]
    z = [[None if v is None else v / 1e9 for v in row] for row in h["values"]]
    peak = max((abs(v) for row in z for v in row if v is not None), default=1) or 1
    labels = [[ty(None if v is None else v * 1e9) for v in row] for row in z]
    fig = go.Figure(go.Heatmap(
        z=z, x=[f"{str(d)[8:10]}/{str(d)[5:7]}" for d in h["dates"]], y=h["sectors"], zmid=0, zmin=-peak, zmax=peak,
        colorscale=[[0, c["sell"]], [0.5, c["mid"]], [1, c["buy"]]], xgap=2, ygap=2,
        customdata=labels, hovertemplate="<b>%{y}</b><br>%{x}<br>Ròng %{customdata}<extra></extra>",
        colorbar=dict(title=dict(text="tỷ đồng", side="right"), thickness=10, outlinewidth=0,
                      tickfont=dict(color=c["muted"])),
    ))
    fig = _layout(fig, c, height=max(260, 30 * len(h["sectors"]) + 80))
    fig.update_yaxes(autorange="reversed", showgrid=False, zeroline=False)
    fig.update_xaxes(type="category", tickangle=0, nticks=10)
    return fig


def symbol_panels(points: list[dict], symbol: str, mode: str = "light") -> go.Figure:
    """4 ô chung trục thời gian: ròng theo phiên, luỹ kế 20 phiên, giá điều chỉnh, % room đã dùng."""
    c = PALETTE[mode]
    dates = [p["date"] for p in points]
    fig = make_subplots(rows=4, cols=1, shared_xaxes=True, vertical_spacing=0.06, row_heights=[0.32, 0.24, 0.24, 0.2],
                        subplot_titles=("Ròng mỗi phiên (tỷ đồng)", "Ròng cộng dồn 20 phiên (tỷ đồng)",
                                        "Giá đóng cửa điều chỉnh (đồng)", "Room khối ngoại đã dùng (%)"))
    net = [p["net_val"] for p in points]
    fig.add_trace(go.Bar(x=dates, y=[None if v is None else v / 1e9 for v in net],
                         marker=dict(color=_sign_colors(net, c), cornerradius=2),
                         customdata=[ty(v) for v in net], hovertemplate="%{x}<br>Ròng %{customdata}<extra></extra>"),
                  row=1, col=1)
    cum = [p["cum_net_20"] for p in points]
    fig.add_trace(go.Scatter(x=dates, y=[None if v is None else v / 1e9 for v in cum], mode="lines",
                             line=dict(color=c["line"], width=2), customdata=[ty(v) for v in cum],
                             hovertemplate="%{x}<br>Cộng dồn 20 phiên %{customdata}<extra></extra>"), row=2, col=1)
    fig.add_trace(go.Scatter(x=dates, y=[p["close_adj"] for p in points], mode="lines",
                             line=dict(color=c["line"], width=2),
                             hovertemplate="%{x}<br>Giá %{y:,.0f} đ<extra></extra>"), row=3, col=1)
    fig.add_trace(go.Scatter(x=dates, y=[p["room_used_pct"] for p in points], mode="lines",
                             line=dict(color=c["line"], width=2),
                             hovertemplate="%{x}<br>Room đã dùng %{y:.2f}%<extra></extra>"), row=4, col=1)
    fig = _layout(fig, c, height=760)
    fig.update_layout(hovermode="x unified")
    fig.update_xaxes(tickformat="%d/%m", hoverformat="%d/%m/%Y")  # tránh tên tháng tiếng Anh
    fig.update_annotations(font=dict(size=12, color=c["ink"]), x=0, xanchor="left")
    return fig


def intraday_bars(rows: list[dict], mode: str = "light") -> go.Figure:
    """Ròng luỹ kế trong phiên của từng mã: thanh hai cực quanh 0 (không nhãn trên thanh; số ở bảng và tooltip)."""
    c = PALETTE[mode]
    rows = list(reversed(rows))  # mua ròng lớn nhất ở trên cùng
    nets = [r["net_val"] for r in rows]
    fig = go.Figure(go.Bar(
        x=[None if v is None else v / 1e9 for v in nets], y=[r["symbol"] for r in rows], orientation="h",
        marker=dict(color=_sign_colors(nets, c), cornerradius=3), customdata=[ty(v) for v in nets],
        hovertemplate="<b>%{y}</b><br>Ròng từ đầu phiên %{customdata}<extra></extra>",
    ))
    fig = _layout(fig, c, height=max(260, 22 * len(rows) + 60))
    fig.update_xaxes(title_text="tỷ đồng", title_font=dict(color=c["muted"]), showgrid=True, gridcolor=c["grid"],
                     zeroline=True, zerolinecolor=c["axis"])
    fig.update_yaxes(showgrid=False, zeroline=False, tickfont=dict(size=11, color=c["muted"]))
    return fig


def intraday_line(points: list[dict], mode: str = "light") -> go.Figure:
    """Ròng luỹ kế của một mã theo thời gian trong phiên."""
    c = PALETTE[mode]
    nets = [p["net_val"] for p in points]
    fig = go.Figure(go.Scatter(
        x=[p["ts"] for p in points], y=[None if v is None else v / 1e9 for v in nets], mode="lines",
        line=dict(color=c["line"], width=2, shape="hv"), customdata=[ty(v) for v in nets],
        hovertemplate="%{x|%H:%M:%S}<br>Ròng từ đầu phiên %{customdata}<extra></extra>",
    ))
    fig = _layout(fig, c, height=320)
    fig.update_xaxes(tickformat="%H:%M")
    fig.update_yaxes(title_text="tỷ đồng", title_font=dict(color=c["muted"]))
    return fig


def market_panels(rows: list[dict], index: str, mode: str = "light") -> go.Figure:
    """Chỉ số và khối ngoại ròng toàn sàn: 2 ô chung trục thời gian (không ghép hai trục y)."""
    c = PALETTE[mode]
    dates = [r["date"] for r in rows]
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.1, row_heights=[0.55, 0.45],
                        subplot_titles=(f"{index} (điểm)", "Khối ngoại ròng toàn sàn (tỷ đồng)"))
    fig.add_trace(go.Scatter(x=dates, y=[r["close"] for r in rows], mode="lines", line=dict(color=c["line"], width=2),
                             customdata=[vn_number(r.get("pct"), 2, True) for r in rows],
                             hovertemplate="%{x}<br>%{y:,.2f} điểm (%{customdata}%)<extra></extra>"), row=1, col=1)
    fnet = [r["foreign_net_val"] for r in rows]
    fig.add_trace(go.Bar(x=dates, y=[None if v is None else v / 1e9 for v in fnet],
                         marker=dict(color=_sign_colors(fnet, c), cornerradius=2), customdata=[ty(v) for v in fnet],
                         hovertemplate="%{x}<br>Khối ngoại ròng %{customdata}<extra></extra>"), row=2, col=1)
    fig = _layout(fig, c, height=480)
    fig.update_layout(hovermode="x unified")
    fig.update_xaxes(tickformat="%d/%m/%Y", hoverformat="%d/%m/%Y")
    fig.update_annotations(font=dict(size=12, color=c["ink"]), x=0, xanchor="left")
    return fig
