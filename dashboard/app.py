
from pathlib import Path
import duckdb
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from dash import Dash, dcc, html, Input, Output

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data/processed/pipeline_warehouse.duckdb"

def query(sql):
    with duckdb.connect(str(DB), read_only=True) as con:
        return con.execute(sql).df()

detail = query("SELECT * FROM vw_food_prices_detail")
monthly = query("SELECT * FROM vw_monthly_commodity_prices")
macro = query("SELECT * FROM vw_monthly_macro_indicators")
coverage = query("SELECT * FROM vw_yearly_coverage")

for frame in (detail, monthly, macro):
    frame["month"] = pd.to_datetime(frame["month"])

commodities = sorted(detail["commodity"].unique())
markets = sorted(detail["market"].unique())

app = Dash(__name__)
app.title = "Lebanon Food Price Monitor"

CARD = {
    "backgroundColor": "#ffffff",
    "border": "1px solid #e2e8f0",
    "borderRadius": "12px",
    "padding": "16px"
}

app.layout = html.Div(
    style={
        "fontFamily": "Arial, sans-serif",
        "backgroundColor": "#f4f7fb",
        "padding": "28px",
        "color": "#172033",
        "maxWidth": "1500px",
        "margin": "0 auto"
    },
    children=[
        html.H1("Lebanon Food Price Monitor"),
        html.P(
            "WFP food prices · CAS Food CPI · World Bank exchange rates"
        ),

        html.Div(
            style={
                "display": "grid",
                "gridTemplateColumns": "repeat(3, 1fr)",
                "gap": "12px",
                "marginBottom": "18px"
            },
            children=[
                html.Div([
                    html.Small("Food-price observations"),
                    html.H2(f"{len(detail):,}")
                ], style=CARD),
                html.Div([
                    html.Small("Markets represented"),
                    html.H2(str(detail["market_key"].nunique()))
                ], style=CARD),
                html.Div([
                    html.Small("Commodity variants"),
                    html.H2(str(detail["commodity_key"].nunique()))
                ], style=CARD)
            ]
        ),

        html.Div(
            style={
                "display": "grid",
                "gridTemplateColumns": "1fr 1fr 1fr",
                "gap": "12px",
                "marginBottom": "18px"
            },
            children=[
                html.Div([
                    html.Label("Commodity"),
                    dcc.Dropdown(
                        id="commodity",
                        options=[
                            {"label": c, "value": c}
                            for c in commodities
                        ],
                        value=commodities[0],
                        clearable=False
                    )
                ]),
                html.Div([
                    html.Label("Market"),
                    dcc.Dropdown(
                        id="market",
                        options=[
                            {"label": "All markets", "value": "ALL"}
                        ] + [
                            {"label": m, "value": m}
                            for m in markets
                        ],
                        value="ALL",
                        clearable=False
                    )
                ]),
                html.Div([
                    html.Label("Price currency"),
                    dcc.RadioItems(
                        id="currency",
                        options=[
                            {"label": "LBP", "value": "LBP"},
                            {"label": "USD (unofficial FX)", "value": "USD"}
                        ],
                        value="LBP",
                        inline=True
                    )
                ])
            ]
        ),

        html.Div([
            html.Div(
                dcc.Graph(
                    id="price-trend",
                    style={"height": "420px"}
                ),
                style=CARD
            ),
            html.Div(
                dcc.Graph(
                    id="market-coverage",
                    style={"height": "420px"}
                ),
                style=CARD
            ),
            html.Div(
                dcc.Graph(
                    id="exchange-rates",
                    style={"height": "420px"}
                ),
                style=CARD
            ),
            html.Div(
                dcc.Graph(
                    id="food-cpi",
                    style={"height": "420px"}
                ),
                style=CARD
            ),
            html.Div(
                dcc.Graph(
                    id="yearly-coverage",
                    style={"height": "420px"}
                ),
                style={
                    **CARD,
                    "gridColumn": "1 / -1"
                }
            )
        ], style={
            "display": "grid",
            "gridTemplateColumns":
                "repeat(auto-fit, minmax(min(100%, 500px), 1fr))",
            "gap": "18px",
            "marginTop": "20px"
        }),

        html.P(
            "Notes: May 2020 CAS Food CPI is unavailable. "
            "World Bank annual official FX is unavailable for 2026. "
            "Price series are per kg or liter depending on commodity. "
            "Market coverage varies over time.",
            style={"fontSize": "13px", "marginTop": "20px"}
        )
    ]
)

@app.callback(
    Output("price-trend", "figure"),
    Output("market-coverage", "figure"),
    Input("commodity", "value"),
    Input("market", "value"),
    Input("currency", "value")
)
def update_prices(commodity, market, currency):
    filtered = detail[detail["commodity"] == commodity].copy()

    if market != "ALL":
        filtered = filtered[filtered["market"] == market]

    column = (
        "price_standard_lbp"
        if currency == "LBP"
        else "price_standard_usd_unofficial"
    )

    trend = (
        filtered.groupby("month", as_index=False)
        .agg(
            price=(column, "mean"),
            markets=("market_key", "nunique")
        )
        .sort_values("month")
    )

    unit = (
        filtered["standard_unit"].iloc[0]
        if not filtered.empty else "unit"
    )

    fig_price = px.line(
        trend,
        x="month",
        y="price",
        markers=True,
        title=f"{commodity}: average price ({currency}/{unit})",
        labels={"month": "Month", "price": f"{currency}/{unit}"}
    )

    fig_price.update_layout(template="plotly_white")

    fig_markets = px.bar(
        trend,
        x="month",
        y="markets",
        title="Markets represented each month",
        labels={"month": "Month", "markets": "Market count"}
    )

    fig_markets.update_layout(template="plotly_white")

    return fig_price, fig_markets


@app.callback(
    Output("exchange-rates", "figure"),
    Output("food-cpi", "figure"),
    Output("yearly-coverage", "figure"),
    Input("commodity", "value")
)
def update_macro(_commodity):
    # Ensure Plotly connects points in chronological order.
    chart_macro = macro.sort_values("month").reset_index(drop=True)

    # Exchange-rate chart: monthly unofficial vs annual official FX.
    fig_fx = go.Figure()

    fig_fx.add_trace(go.Scatter(
        x=chart_macro["month"],
        y=chart_macro["unofficial_fx_lbp_per_usd"],
        name="Unofficial FX (monthly)",
        mode="lines",
        connectgaps=False,
        line={"width": 2.5},
        hovertemplate="%{x|%b %Y}<br>"
                      "Unofficial: %{y:,.2f} LBP/USD"
                      "<extra></extra>"
    ))

    fig_fx.add_trace(go.Scatter(
        x=chart_macro["month"],
        y=chart_macro["official_fx_lbp_per_usd"],
        name="Official FX (annual)",
        mode="lines",
        connectgaps=False,
        line={
            "dash": "dash",
            "shape": "hv",
            "width": 2.5
        },
        hovertemplate="%{x|%b %Y}<br>"
                      "Annual official: %{y:,.2f} LBP/USD"
                      "<extra></extra>"
    ))

    fig_fx.update_layout(
        title="Lebanon exchange rates: unofficial vs official",
        xaxis_title="Month",
        yaxis_title="LBP per USD",
        template="plotly_white",
        hovermode="x unified",
        legend={
            "orientation": "h",
            "y": 1.12,
            "x": 0
        },
        margin={"l": 65, "r": 25, "t": 100, "b": 65},
        annotations=[{
            "text": "Official FX is annual; 2026 is unavailable.",
            "xref": "paper",
            "yref": "paper",
            "x": 0,
            "y": -0.25,
            "showarrow": False,
            "font": {"size": 11, "color": "#666666"}
        }]
    )

    # CAS Food CPI: retain the missing May 2020 observation.
    fig_cpi = go.Figure()

    fig_cpi.add_trace(go.Scatter(
        x=chart_macro["month"],
        y=chart_macro["food_cpi_index"],
        name="CAS Food CPI",
        mode="lines",
        connectgaps=False,
        line={"width": 2.5},
        hovertemplate="%{x|%b %Y}<br>"
                      "Food CPI: %{y:,.2f}"
                      "<extra></extra>"
    ))

    fig_cpi.update_layout(
        title="CAS Food Consumer Price Index — Lebanon",
        xaxis_title="Month",
        yaxis_title="Food CPI index",
        template="plotly_white",
        hovermode="x unified",
        showlegend=False,
        margin={"l": 65, "r": 25, "t": 80, "b": 65},
        annotations=[{
            "text": "May 2020 CPI unavailable; no interpolation.",
            "xref": "paper",
            "yref": "paper",
            "x": 0,
            "y": -0.25,
            "showarrow": False,
            "font": {"size": 11, "color": "#666666"}
        }]
    )

    fig_coverage = px.bar(
        coverage,
        x="year",
        y="markets_covered",
        title="Number of markets represented by year",
        labels={
            "year": "Year",
            "markets_covered": "Markets"
        }
    )

    fig_coverage.update_layout(template="plotly_white")

    return fig_fx, fig_cpi, fig_coverage


if __name__ == "__main__":
    app.run(debug=False, port=8060, jupyter_mode="inline")
