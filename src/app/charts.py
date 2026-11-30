"""Biểu đồ Plotly. Quy ước màu (đã kiểm bằng validate_palette, đạt cả chế độ sáng/tối):
- dòng tiền hai cực: MUA ròng = xanh lam, BÁN ròng = đỏ, giữa = xám trung tính (heatmap).
- đại lượng một chiều (giá, chỉ số, room): một màu xanh lam, không cần chú giải.
- không dùng hai trục y trên một biểu đồ: các đại lượng khác thang đo nằm ở các ô xếp chồng, chung trục thời gian.
"""
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from src.app.formatting import vnd, vn_number

PALETTE = {
    "light": {"buy": "#1D4ED8", "buy_soft": "#60A5FA", "sell": "#DC2626", "sell_soft": "#F87171",
              "mid": "#F1F5F9", "line": "#1E40AF", "plot_bg": "#F8FAFF",
              "fill": "rgba(29,78,216,0.16)", "grid": "#CBD5E1", "axis": "#64748B",
              "muted": "#1E293B", "ink": "#0B1220", "hover_bg": "#FFFFFF", "hover_border": "#93C5FD"},
    "dark": {"buy": "#3987e5", "buy_soft": "#60a5fa", "sell": "#e66767", "sell_soft": "#f87171",
             "mid": "#383835", "line": "#3987e5", "plot_bg": "rgba(0,0,0,0)",
             "fill": "rgba(57,135,229,0.12)", "grid": "#2c2c2a", "axis": "#383835",
             "muted": "#898781", "ink": "#c3c2b7", "hover_bg": "#1a1a19", "hover_border": "#383835"},
}
MONEY_TICK = ",.0f"  # trục tiền: số đồng đầy đủ có phân nhóm (không rút gọn kiểu 400G)
FONT = '"Be Vietnam Pro", system-ui, -apple-system, "Segoe UI", sans-serif'

# Cấu hình tương tác mượt cho biểu đồ chuỗi thời gian: ẩn nút kéo hộp dễ gây zoom nhầm, luôn có nút Đặt lại & tải PNG.
INTERACTIVE_CONFIG = {
    "displayModeBar": "hover",
    "displaylogo": False,
    "scrollZoom": False,
    "modeBarButtonsToRemove": ["zoom2d", "select2d", "lasso2d", "autoScale2d", "toggleSpikelines"],
}
STATIC_CONFIG = {"displayModeBar": False, "scrollZoom": False}

_RANGE_BUTTONS = [
    dict(count=1, label="1T", step="month", stepmode="backward"),
    dict(count=3, label="3T", step="month", stepmode="backward"),
    dict(count=6, label="6T", step="month", stepmode="backward"),
    dict(step="all", label="Tất cả"),
]


def _configure_timeseries(fig: go.Figure, c: dict, last_row: int, tick_fmt: str = "%d/%m") -> go.Figure:
    """Chuẩn hoá biểu đồ thời gian: kéo ngang (pan), khoá trục Y khỏi lạc khung, bỏ khoảng trống cuối tuần, có thanh trượt."""
    fig.update_layout(dragmode="pan", hovermode="x unified", margin=dict(l=10, r=12, t=52, b=14))
    fig.update_yaxes(fixedrange=True)
    fig.update_xaxes(
        tickformat=tick_fmt, hoverformat="%d/%m/%Y",
        rangebreaks=[dict(bounds=["sat", "mon"])],
        showspikes=True, spikemode="across", spikesnap="cursor",
        spikethickness=1, spikecolor=c["axis"], spikedash="dot",
    )
    fig.update_xaxes(
        rangeselector=dict(
            buttons=_RANGE_BUTTONS, bgcolor="#EEF2FF", activecolor="#4F46E5",
            font=dict(color="#1E293B", size=11), bordercolor="#C7D2FE", borderwidth=1, y=1.08, x=0,
        ),
        row=1, col=1,
    )
    fig.update_xaxes(
        rangeslider=dict(visible=True, thickness=0.06, bgcolor="#F1F5F9", bordercolor="#CBD5E1", borderwidth=1),
        row=last_row, col=1,
    )
    return fig


def _layout(fig: go.Figure, c: dict, height: int) -> go.Figure:
    fig.update_layout(
        height=height, margin=dict(l=10, r=12, t=28, b=12), font=dict(family=FONT, color=c["ink"], size=12),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor=c["plot_bg"], showlegend=False, bargap=0.3,
        separators=",.",  # kiểu Việt Nam: 1.234.567,8
        hoverlabel=dict(bgcolor=c["hover_bg"], bordercolor=c["hover_border"],
                        font=dict(family=FONT, color=c["ink"], size=12)),
    )
    fig.update_xaxes(showgrid=False, linecolor=c["axis"], tickfont=dict(color=c["muted"]), zeroline=False)
    fig.update_yaxes(gridcolor=c["grid"], gridwidth=1, griddash="dot", linecolor=c["axis"],
                     tickfont=dict(color=c["muted"]), zeroline=True, zerolinecolor=c["axis"], zerolinewidth=1)
    return fig


def _sign_colors(values, c: dict) -> list[str]:
    return [c["buy"] if (v or 0) >= 0 else c["sell"] for v in values]


def ranking_bars(rows: list[dict], side: str, mode: str = "light") -> go.Figure:
    """Top mua/bán ròng: thanh ngang, một màu theo chiều, nhãn giá trị ở đầu thanh.

    Cả hai phía vẽ ĐỘ LỚN (thanh luôn mọc sang phải từ 0) để nhãn không đè lên tên mã ở trục; nhãn giữ dấu."""
    c = PALETTE[mode]
    rows = list(reversed(rows))  # mã lớn nhất ở trên cùng
    values = [abs(r["net_val"]) for r in rows]
    peak = max(values, default=1) or 1
    fig = go.Figure(go.Bar(
        x=values, y=[r["symbol"] for r in rows], orientation="h",
        marker=dict(color=c["buy"] if side == "buy" else c["sell"], cornerradius=7),
        text=[vnd(r["net_val"]) for r in rows], textposition="outside", cliponaxis=False,
        textfont=dict(color=c["ink"], size=12),
        customdata=[[r.get("sector") or "–", vn_number(r.get("net_intensity"), 2, True)] for r in rows],
        hovertemplate="<b>%{y}</b> · %{customdata[0]}<br>Ròng %{text}<br>Cường độ %{customdata[1]}%<extra></extra>",
    ))
    fig = _layout(fig, c, height=max(230, 36 * len(rows) + 42))
    fig.update_xaxes(title_text=f"Đồng ({'mua' if side == 'buy' else 'bán'} ròng)",
                     title_font=dict(color=c["muted"]), showgrid=True, gridcolor=c["grid"],
                     range=[0, peak * 1.85], fixedrange=True, tickformat=MONEY_TICK, nticks=4)  # chừa chỗ nhãn số đầy đủ  # khoá zoom tránh bấm nhầm lệch trục
    fig.update_yaxes(showgrid=False, zeroline=False, tickfont=dict(color=c["ink"], size=12), fixedrange=True)
    return fig


def sector_heatmap(h: dict, mode: str = "light") -> go.Figure:
    """Ngành × ngày, thang hai cực có tâm 0: xanh = mua ròng, đỏ = bán ròng, xám = cân bằng."""
    c = PALETTE[mode]
    z = h["values"]
    peak = max((abs(v) for row in z for v in row if v is not None), default=1) or 1
    labels = [[vnd(v) for v in row] for row in z]
    fig = go.Figure(go.Heatmap(
        z=z, x=[f"{str(d)[8:10]}/{str(d)[5:7]}" for d in h["dates"]], y=h["sectors"], zmid=0, zmin=-peak, zmax=peak,
        colorscale=[[0, c["sell"]], [0.28, c["sell_soft"]], [0.5, c["mid"]], [0.72, c["buy_soft"]], [1, c["buy"]]],
        xgap=4, ygap=4,
        customdata=labels, hovertemplate="<b>%{y}</b><br>%{x}<br>Ròng %{customdata}<extra></extra>",
        colorbar=dict(title=dict(text="Đồng", side="right"), thickness=8, len=0.84, outlinewidth=0, tickformat=MONEY_TICK,
                      tickfont=dict(color=c["muted"])),
    ))
    fig = _layout(fig, c, height=max(280, 34 * len(h["sectors"]) + 85))
    fig.update_yaxes(autorange="reversed", showgrid=False, zeroline=False, fixedrange=True)
    fig.update_xaxes(type="category", tickangle=0, nticks=10, fixedrange=True)
    return fig


def symbol_panels(points: list[dict], symbol: str, mode: str = "light", view: str = "all") -> go.Figure:
    """Biểu đồ theo mã: xem đủ 4 ô ('all'), hoặc tách gọn 2 ô ('flow' = ròng+luỹ kế, 'price' = giá+room)."""
    c = PALETTE[mode]
    dates = [p["date"] for p in points]
    net = [p["net_val"] for p in points]
    cum = [p["cum_net_20"] for p in points]
    traces = {
        "net": ("Ròng mỗi phiên (đồng)", go.Bar(
            x=dates, y=net,
            marker=dict(color=_sign_colors(net, c), cornerradius=3),
            customdata=[vnd(v) for v in net], hovertemplate="%{x}<br>Ròng %{customdata}<extra></extra>")),
        "cum": ("Ròng cộng dồn 20 phiên (đồng)", go.Scatter(
            x=dates, y=cum, mode="lines",
            line=dict(color=c["line"], width=2.2), customdata=[vnd(v) for v in cum],
            hovertemplate="%{x}<br>Cộng dồn 20 phiên %{customdata}<extra></extra>")),
        "price": ("Giá đóng cửa điều chỉnh (đồng)", go.Scatter(
            x=dates, y=[p["close_adj"] for p in points], mode="lines",
            line=dict(color="#7C3AED", width=2.2),
            hovertemplate="%{x}<br>Giá %{y:,.0f} đ<extra></extra>")),
        "room": ("Room khối ngoại đã dùng (%)", go.Scatter(
            x=dates, y=[p["room_used_pct"] for p in points], mode="lines",
            line=dict(color="#0284C7", width=2.2),
            hovertemplate="%{x}<br>Room đã dùng %{y:.2f}%<extra></extra>")),
    }
    groups = {"flow": ("net", "cum"), "price": ("price", "room"), "all": ("net", "cum", "price", "room")}
    keys = groups.get(view, groups["all"])
    heights = [0.55, 0.45] if len(keys) == 2 else [0.32, 0.24, 0.24, 0.20]
    fig = make_subplots(rows=len(keys), cols=1, shared_xaxes=True,
                        vertical_spacing=0.1 if len(keys) == 2 else 0.065,
                        row_heights=heights, subplot_titles=[traces[k][0] for k in keys])
    for idx, k in enumerate(keys, 1):
        fig.add_trace(traces[k][1], row=idx, col=1)
    fig = _layout(fig, c, height=480 if len(keys) == 2 else 780)
    fig = _configure_timeseries(fig, c, last_row=len(keys), tick_fmt="%d/%m")
    for idx, k in enumerate(keys, 1):
        if k in ("net", "cum"):
            fig.update_yaxes(tickformat=MONEY_TICK, row=idx, col=1)
    fig.update_annotations(font=dict(size=12, color=c["ink"]), x=0, xanchor="left")
    return fig


def intraday_height(n_symbols: int) -> int:
    """Chiều cao chung cho cặp biểu đồ trong phiên (đặt cạnh nhau nên phải cao bằng nhau): đủ chỗ cho n mã."""
    return max(420, 17 * n_symbols + 90)


def intraday_bars(rows: list[dict], mode: str = "light", height: int | None = None) -> go.Figure:
    """Ròng luỹ kế trong phiên của từng mã: thanh hai cực quanh 0 (không nhãn trên thanh; số ở bảng và tooltip)."""
    c = PALETTE[mode]
    rows = list(reversed(rows))  # mua ròng lớn nhất ở trên cùng
    nets = [r["net_val"] for r in rows]
    fig = go.Figure(go.Bar(
        x=nets, y=[r["symbol"] for r in rows], orientation="h",
        marker=dict(color=_sign_colors(nets, c), cornerradius=3), customdata=[vnd(v) for v in nets],
        hovertemplate="<b>%{y}</b><br>Ròng từ đầu phiên %{customdata}<extra></extra>",
    ))
    fig = _layout(fig, c, height=height or intraday_height(len(rows)))
    fig.update_layout(bargap=0.28, margin=dict(l=10, r=18, t=12, b=10))
    # số đồng đầy đủ dài: ít mốc và giữ nhãn nằm ngang để không xoay chéo, đè nhau
    fig.update_xaxes(title_text="Đồng", title_font=dict(color=c["muted"]), showgrid=True, gridcolor=c["grid"],
                     zeroline=True, zerolinecolor=c["axis"], zerolinewidth=1.4, fixedrange=True,
                     tickformat=MONEY_TICK, nticks=3, tickangle=0, automargin=True)
    fig.update_yaxes(showgrid=False, zeroline=False, tickfont=dict(size=11, color=c["ink"]), fixedrange=True,
                     automargin=True)
    return fig


def intraday_line(points: list[dict], mode: str = "light", height: int | None = None) -> go.Figure:
    """Ròng luỹ kế của một mã theo thời gian trong phiên."""
    c = PALETTE[mode]
    nets = [p["net_val"] for p in points]
    fig = go.Figure(go.Scatter(
        x=[p["ts"] for p in points], y=nets, mode="lines",
        line=dict(color=c["line"], width=2.2, shape="hv"), fill="tozeroy", fillcolor=c["fill"],
        customdata=[vnd(v) for v in nets],
        hovertemplate="%{x|%H:%M:%S}<br>Ròng từ đầu phiên %{customdata}<extra></extra>",
    ))
    fig = _layout(fig, c, height=height or 420)
    fig.update_layout(dragmode="pan", margin=dict(l=10, r=18, t=12, b=10))
    fig.update_xaxes(tickformat="%H:%M", showgrid=True, gridcolor=c["grid"], automargin=True)
    fig.update_yaxes(title_text="Đồng", title_font=dict(color=c["muted"]), fixedrange=True, tickformat=MONEY_TICK,
                     nticks=6, zerolinewidth=1.4, automargin=True)
    return fig


def market_panels(rows: list[dict], index: str, mode: str = "light") -> go.Figure:
    """Chỉ số và khối ngoại ròng toàn sàn: 2 ô chung trục thời gian (không ghép hai trục y)."""
    c = PALETTE[mode]
    dates = [r["date"] for r in rows]
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.1, row_heights=[0.55, 0.45],
                        subplot_titles=(f"{index} (điểm)", "Khối ngoại ròng toàn sàn (đồng)"))
    # Không dùng fill='tozeroy' cho chỉ số (trục Y không bắt đầu từ 0 → dễ tô xanh đặc cả khung khi phóng to).
    fig.add_trace(go.Scatter(x=dates, y=[r["close"] for r in rows], mode="lines",
                             line=dict(color=c["line"], width=2.4),
                             customdata=[vn_number(r.get("pct"), 2, True) for r in rows],
                             hovertemplate="%{x}<br>%{y:,.2f} điểm (%{customdata}%)<extra></extra>"), row=1, col=1)
    fnet = [r["foreign_net_val"] for r in rows]
    fig.add_trace(go.Bar(x=dates, y=fnet,
                         marker=dict(color=_sign_colors(fnet, c), cornerradius=3), customdata=[vnd(v) for v in fnet],
                         hovertemplate="%{x}<br>Khối ngoại ròng %{customdata}<extra></extra>"), row=2, col=1)
    fig = _layout(fig, c, height=520)
    fig = _configure_timeseries(fig, c, last_row=2, tick_fmt="%d/%m/%Y")
    fig.update_yaxes(tickformat=MONEY_TICK, row=2, col=1)
    fig.update_annotations(font=dict(size=12, color=c["ink"]), x=0, xanchor="left")
    return fig
