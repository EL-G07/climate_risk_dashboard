# app.py - Works without geopandas

import os
import sys
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from dash import Dash, html, dcc, Input, Output, State, callback_context
import json
import requests
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

print("="*60)
print("🌍 CLIMATE RISK DASHBOARD")
print("="*60)

# ===== RENDER CONFIGURATION =====
IS_RENDER = os.environ.get('RENDER', False)
PORT = int(os.environ.get('PORT', 8050))
DEBUG = False if IS_RENDER else True
HOST = '0.0.0.0' if IS_RENDER else '127.0.0.1'

# ===== FIX FOR INTERACTIVE ENVIRONMENTS =====
if not hasattr(sys.modules['__main__'], '__file__'):
    sys.modules['__main__'].__file__ = 'app.py'

os.environ['PLOTLY_OFFLINE_MODE'] = 'True'

# Try to import geopandas - optional
try:
    import geopandas as gpd
    import folium
    HAS_GEOPANDAS = True
    print("✅ Geopandas available")
except ImportError:
    HAS_GEOPANDAS = False
    print("⚠️ Geopandas not available - using fallback")

# ===== LOAD DATA =====
def load_data():
    """Load all data files"""
    try:
        climate = pd.read_csv("data/climate data set for climatic scoring project.csv")
        print(f"✅ Loaded climate data: {len(climate)} records")
    except:
        print("⚠️ Climate data not found, creating sample...")
        climate = pd.DataFrame({
            'Year': [2000, 2000, 2000, 2001, 2001],
            'disaster': ['Drought', 'Flood', 'Riverine Flood', 'Drought', 'Riverine Flood'],
            'Region/Area Affected in Tanzania': ['Dodoma', 'Dar es Salaam', 'Rufiji', 'Mwanza', 'Kilombero'],
            'Reporting source/Institution': ['PMO-DMD'] * 5,
            'gdploss': [185.0, 38.5, 42.1, 170.3, 35.8]
        })
    
    try:
        df = pd.read_csv("data/climate_risk_tier.csv")
        print(f"✅ Loaded risk data: {len(df)} banks")
    except:
        print("⚠️ Risk data not found, creating sample...")
        df = pd.DataFrame({
            'Institution': ['CRDB Bank', 'NBC Bank', 'NMB Bank', 'Stanbic Tanzania', 'Exim Bank',
                           'Azania Bank', 'DCB Bank', 'Mkombozi Bank', 'Akiba Commercial Bank', 'ABSA'],
            'agri_loan_pct': [18.9, 25.0, 32.5, 15.0, 30.0, 35.0, 18.0, 45.0, 60.0, 45.0],
            'coastal_branches_pct': [12.3, 22.1, 8.5, 18.4, 15.6, 5.2, 3.1, 0.0, 35.0, 20.0],
            'flood_zone_pct': [18.7, 25.4, 14.2, 12.1, 20.3, 28.9, 10.5, 35.6, 5.0, 15.0],
            'energy_sector_pct': [5.2, 3.8, 6.1, 9.7, 4.2, 2.1, 7.4, 1.8, 0.0, 20.0],
            'Climate_risk_tier': ['Low', 'Medium', 'Medium', 'Low', 'Medium', 'Medium', 
                                 'Low', 'Medium', 'High', 'High']
        })
    
    try:
        map_data = pd.read_csv("data/map_data.csv")
        print(f"✅ Loaded map data: {len(map_data)} regions")
    except:
        print("⚠️ Map data not found, creating sample...")
        map_data = pd.DataFrame({
            'Regions': ['Arusha', 'DaresSalaam', 'Dodoma', 'Kagera', 'Kilimanjaro', 
                       'Lindi', 'Manyara', 'Mara', 'Morogoro', 'Mtwara', 'Mwanza',
                       'Pwani', 'Shinyanga', 'Simiyu', 'Singida', 'Tabora', 'Tanga',
                       'MjiniMagharibi'],
            'Weight': [0.5, 0.36, 0.5, 0.96, 0.66, 0.2, 0.5, 0.5, 0.8, 0.2, 0.66,
                      0.36, 0.5, 0.5, 0.5, 0.5, 0.36, 0.2]
        })
    
    return climate, df, map_data

climate, df, map_data = load_data()

# Clean map data
map_data = map_data.drop_duplicates(subset=['Regions'])
reg = map_data['Regions'].tolist()
weg = map_data['Weight'].tolist()

print(f"📊 Regions loaded: {len(reg)}")

# ===== CALCULATE WEIGHTS =====
total_gdp = round(climate['gdploss'].sum(), 2)

flood_data = climate[climate["disaster"] == "Flood"]
total_flood_loss = flood_data["gdploss"].sum() if not flood_data.empty else 2260.3

drought_data = climate[climate["disaster"] == "Drought"]
total_drought_loss = round(drought_data["gdploss"].sum(), 2) if not drought_data.empty else 6986.4

riverine_flood_data = climate[climate["disaster"] == "Riverine Flood"]
total_riverine_flood_loss = round(riverine_flood_data["gdploss"].sum(), 2) if not riverine_flood_data.empty else 1990.0

cyclone_data = climate[climate["disaster"] == "Cyclone on Coastal Areas"]
total_cyclone_loss = cyclone_data["gdploss"].sum() if not cyclone_data.empty else 2784.8

w1 = round(total_flood_loss / total_gdp, 2) if total_gdp > 0 else 0.16
w2 = round(total_drought_loss / total_gdp, 2) if total_gdp > 0 else 0.50
w3 = round(total_riverine_flood_loss / total_gdp, 2) if total_gdp > 0 else 0.14
w4 = round(total_cyclone_loss / total_gdp, 2) if total_gdp > 0 else 0.20

agri_w = w1 + w2 + w3
cst_w = w1 + w3 + w4
fld_w = w1 + w3
en_w = w2 + w1 + w3
total_w = w1 + w2 + w3 + w4

print(f"📊 Weights - Flood: {w1}, Drought: {w2}, Riverine: {w3}, Cyclone: {w4}")

# ===== GENERATE MAP =====
def create_fallback_map():
    """Create simple HTML map (works without geopandas)"""
    html_content = """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Tanzania Risk Map</title>
        <style>
            body { 
                font-family: Arial, sans-serif; 
                background: #0d1117; 
                color: #f0f6fc; 
                padding: 20px; 
                text-align: center; 
            }
            .container { 
                max-width: 900px; 
                margin: 0 auto; 
                background: #161b22; 
                padding: 30px; 
                border-radius: 10px; 
                border: 1px solid #00c853; 
            }
            h1 { color: #00c853; }
            .subtitle { color: #8b949e; margin-bottom: 20px; }
            .legend { margin: 20px 0; }
            .legend-item { display: inline-block; margin: 0 15px; }
            .low { color: #2ECC71; }
            .medium { color: #F1C40F; }
            .high { color: #E74C3C; }
            .no-data { color: #8b949e; }
            .region-grid {
                display: grid;
                grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
                gap: 10px;
                padding: 10px;
            }
            .region-card {
                background: #0d1117;
                padding: 12px;
                border-radius: 8px;
                border: 1px solid #00c85333;
                transition: transform 0.2s;
            }
            .region-card:hover {
                transform: scale(1.05);
                border-color: #00c853;
            }
            .region-name { font-weight: bold; font-size: 14px; }
            .region-score { font-size: 16px; font-weight: bold; margin-top: 5px; }
            .legend-dot { display: inline-block; width: 12px; height: 12px; border-radius: 50%; margin-right: 5px; }
            .stats { color: #8b949e; font-size: 12px; margin-top: 20px; border-top: 1px solid #00c85333; padding-top: 20px; }
    """
    
    html_content += """
        </style>
    </head>
    <body>
        <div class="container">
            <h1>🗺️ Tanzania Climate Risk Map</h1>
            <p class="subtitle">Regions and their climate risk scores</p>
            
            <div class="legend">
                <span class="legend-item">
                    <span class="legend-dot" style="background: #2ECC71;"></span>
                    <span class="low">Low Risk (0-0.33)</span>
                </span>
                <span class="legend-item">
                    <span class="legend-dot" style="background: #F1C40F;"></span>
                    <span class="medium">Medium Risk (0.33-0.66)</span>
                </span>
                <span class="legend-item">
                    <span class="legend-dot" style="background: #E74C3C;"></span>
                    <span class="high">High Risk (0.66-1.0)</span>
                </span>
                <span class="legend-item">
                    <span class="legend-dot" style="background: #8b949e;"></span>
                    <span class="no-data">No Data</span>
                </span>
            </div>
            
            <div class="region-grid">
    """
    
    # Add regions
    for r, w in zip(reg, weg):
        if pd.isna(w):
            color = "#8b949e"
            score_text = "No Data"
            bg_color = "#0d1117"
        elif w < 0.33:
            color = "#2ECC71"
            score_text = f"{w:.2f}"
            bg_color = "#0d1117"
        elif w < 0.66:
            color = "#F1C40F"
            score_text = f"{w:.2f}"
            bg_color = "#0d1117"
        else:
            color = "#E74C3C"
            score_text = f"{w:.2f}"
            bg_color = "#0d1117"
        
        html_content += f"""
                <div class="region-card" style="border-color: {color};">
                    <div class="region-name">{r}</div>
                    <div class="region-score" style="color: {color};">{score_text}</div>
                </div>
        """
    
    html_content += f"""
            </div>
            <div class="stats">
                <span>🏦 {len(df)} Banks</span>
                <span style="margin: 0 15px;">|</span>
                <span>🗺️ {len(reg)} Regions</span>
                <span style="margin: 0 15px;">|</span>
                <span>📊 {risk_counts['Climate_risk_tier'].value_counts().idxmax()} Risk</span>
            </div>
        </div>
    </body>
    </html>
    """
    
    os.makedirs('static', exist_ok=True)
    with open('static/tanzania_interactive.html', 'w') as f:
        f.write(html_content)
    print("✅ Fallback map created")

# Check if we have risk_counts for stats
risk_counts = df['Climate_risk_tier'].value_counts()

# Generate map
create_fallback_map()

# ===== DASH APP =====
app = Dash(__name__, title="Climate Risk Dashboard", suppress_callback_exceptions=True)

# Dark theme
DARK_BG = '#0d1117'
CARD_BG = '#161b22'
GREEN_ACCENT = '#00c853'
GREEN_GLOW = '#00e676'
TEXT_LIGHT = '#f0f6fc'
TEXT_MUTED = '#8b949e'

# Colors
zone_labels = {
    'agri_loan_pct': 'Agriculture',
    'coastal_branches_pct': 'Coastal',
    'flood_zone_pct': 'Flood',
    'energy_sector_pct': 'Energy'
}
zone_colors = {
    'agri_loan_pct': '#2E86AB',
    'coastal_branches_pct': '#A23B72',
    'flood_zone_pct': '#F18F01',
    'energy_sector_pct': '#73AB84'
}
risk_colors = {
    'Low': '#2ECC71',
    'Medium': '#F1C40F',
    'High': '#E74C3C'
}

zones = ['agri_loan_pct', 'coastal_branches_pct', 'flood_zone_pct', 'energy_sector_pct']

def load_map_html():
    try:
        with open('static/tanzania_interactive.html', 'r', encoding='utf-8') as f:
            return f.read()
    except:
        return """
        <div style="padding: 40px; color: #f0f6fc; text-align: center; background: #161b22; border-radius: 10px;">
            <h2 style="color: #ff6b6b;">⚠️ Map Not Available</h2>
            <p style="color: #8b949e;">Map data could not be loaded.</p>
        </div>
        """

def create_speedometer(risk_score, risk_tier, color, height=300):
    return go.Figure(go.Indicator(
        mode="gauge+number",
        value=risk_score * 100,
        title={"text": f"<b>{risk_tier} Risk</b>", "font": {"size": 20, "color": color}},
        number={"suffix": "%", "valueformat": ".1f", "font": {"size": 35, "color": color}},
        gauge={
            "axis": {"range": [0, 100], "tickmode": "array", "tickvals": [0, 25, 50, 75, 100],
                    "ticktext": ["0", "25", "50", "75", "100"], "tickfont": {"size": 12, "color": "#f0f6fc"}},
            "bar": {"color": color, "thickness": 0.2},
            "bgcolor": "rgba(0,0,0,0)",
            "steps": [
                {"range": [0, 33], "color": "rgba(46, 204, 113, 0.3)"},
                {"range": [33, 66], "color": "rgba(241, 196, 15, 0.3)"},
                {"range": [66, 100], "color": "rgba(231, 76, 60, 0.3)"},
            ],
            "threshold": {"line": {"color": "black", "width": 4}, "thickness": 0.6, "value": risk_score * 100}
        }
    )).update_layout(
        height=height, margin=dict(t=50, b=30, l=30, r=30),
        paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
        font={'color': '#f0f6fc'}
    )

# ===== PAGES =====
def render_home():
    return html.Div([
        html.H1("🏠 Welcome to Climate Risk Dashboard", style={'color': TEXT_LIGHT, 'fontWeight': '300', 'marginTop': '0px'}),
        html.P("Monitor, visualize, and calculate climate risk across financial institutions in Tanzania.", 
               style={'color': TEXT_MUTED, 'fontSize': '18px'}),
        html.Div([
            html.Div("✅ Real-time risk monitoring", style={'color': GREEN_ACCENT, 'padding': '15px', 
                     'borderBottom': f'1px solid {GREEN_ACCENT}33'}),
            html.Div("✅ Interactive mapping", style={'color': GREEN_ACCENT, 'padding': '15px',
                     'borderBottom': f'1px solid {GREEN_ACCENT}33'}),
            html.Div("✅ Bank risk scoring engine", style={'color': GREEN_ACCENT, 'padding': '15px'}),
            html.Div("✅ Personal investment risk calculator", style={'color': GREEN_ACCENT, 'padding': '15px'})
        ], style={'backgroundColor': CARD_BG, 'borderRadius': '12px', 'padding': '10px 20px', 'marginTop': '30px',
                 'maxWidth': '600px', 'border': f'1px solid {GREEN_ACCENT}33'})
    ])

def render_map():
    return html.Div([
        html.H1("🗺️ Tanzania Climate Risk Map", style={'color': TEXT_LIGHT, 'fontWeight': '300', 'marginTop': '0px', 'marginBottom': '20px'}),
        html.Div([
            html.Iframe(
                srcDoc=load_map_html(),
                style={'width': '100%', 'height': '700px', 'border': f'2px solid {GREEN_ACCENT}33',
                       'borderRadius': '12px', 'backgroundColor': CARD_BG}
            )
        ], style={'backgroundColor': CARD_BG, 'borderRadius': '12px', 'padding': '10px', 'border': f'1px solid {GREEN_ACCENT}33'})
    ])

def render_risk_calculator():
    # Table
    table_header = html.Tr([
        html.Th('Bank', style={'padding': '12px', 'backgroundColor': GREEN_ACCENT, 'color': DARK_BG, 'fontWeight': 'bold'}),
        html.Th('Agriculture %', style={'padding': '12px', 'backgroundColor': GREEN_ACCENT, 'color': DARK_BG, 'fontWeight': 'bold'}),
        html.Th('Coastal %', style={'padding': '12px', 'backgroundColor': GREEN_ACCENT, 'color': DARK_BG, 'fontWeight': 'bold'}),
        html.Th('Flood %', style={'padding': '12px', 'backgroundColor': GREEN_ACCENT, 'color': DARK_BG, 'fontWeight': 'bold'}),
        html.Th('Energy %', style={'padding': '12px', 'backgroundColor': GREEN_ACCENT, 'color': DARK_BG, 'fontWeight': 'bold'}),
        html.Th('Risk Tier', style={'padding': '12px', 'backgroundColor': GREEN_ACCENT, 'color': DARK_BG, 'fontWeight': 'bold'})
    ])
    
    table_rows = []
    for _, row in df.iterrows():
        table_rows.append(html.Tr([
            html.Td(row['Institution'], style={'padding': '10px', 'color': TEXT_LIGHT, 'borderBottom': '1px solid #00c85333'}),
            html.Td(f"{row['agri_loan_pct']:.1f}%", style={'padding': '10px', 'color': TEXT_LIGHT, 'borderBottom': '1px solid #00c85333'}),
            html.Td(f"{row['coastal_branches_pct']:.1f}%", style={'padding': '10px', 'color': TEXT_LIGHT, 'borderBottom': '1px solid #00c85333'}),
            html.Td(f"{row['flood_zone_pct']:.1f}%", style={'padding': '10px', 'color': TEXT_LIGHT, 'borderBottom': '1px solid #00c85333'}),
            html.Td(f"{row['energy_sector_pct']:.1f}%", style={'padding': '10px', 'color': TEXT_LIGHT, 'borderBottom': '1px solid #00c85333'}),
            html.Td(row['Climate_risk_tier'], style={'padding': '10px', 'fontWeight': 'bold',
                     'color': risk_colors.get(row['Climate_risk_tier'], 'white'), 'borderBottom': '1px solid #00c85333'})
        ]))
    
    # Charts
    risk_counts = df['Climate_risk_tier'].value_counts()
    fig_dist = go.Figure(data=[
        go.Bar(x=risk_counts.index, y=risk_counts.values,
               marker_color=[risk_colors.get(tier, '#888') for tier in risk_counts.index],
               text=risk_counts.values, textposition='outside')
    ])
    fig_dist.update_layout(title="Distribution of Banks by Risk Tier", xaxis_title="Risk Tier", yaxis_title="Number of Banks",
                          plot_bgcolor='rgba(0,0,0,0)', paper_bgcolor='rgba(0,0,0,0)', font={'color': TEXT_LIGHT}, height=350)
    
    fig_stack = go.Figure()
    for zone in zones:
        fig_stack.add_trace(go.Bar(name=zone_labels[zone], x=df['Institution'], y=df[zone],
                                  marker_color=zone_colors[zone]))
    fig_stack.update_layout(barmode='stack', title="Investment Distribution by Bank and Sector",
                           xaxis={'title': 'Bank Name', 'tickangle': -45, 'color': TEXT_LIGHT},
                           yaxis={'title': 'Investment Percentage (%)', 'range': [0, 100], 'color': TEXT_LIGHT},
                           height=400, plot_bgcolor='rgba(0,0,0,0)', paper_bgcolor='rgba(0,0,0,0)',
                           font={'color': TEXT_LIGHT})
    
    return html.Div([
        html.H1("📊 Risk Calculator Dashboard", style={'color': TEXT_LIGHT, 'fontWeight': '300', 'marginTop': '0px', 'marginBottom': '30px'}),
        html.Div([
            html.H3("Bank Risk Summary", style={'color': GREEN_ACCENT, 'marginBottom': '20px'}),
            html.Div([html.Table([table_header] + table_rows, style={'width': '100%', 'borderCollapse': 'collapse',
                     'fontFamily': 'Segoe UI, Arial, sans-serif', 'backgroundColor': CARD_BG, 'borderRadius': '8px',
                     'overflow': 'hidden'})], style={'overflowX': 'auto', 'padding': '20px', 'backgroundColor': CARD_BG,
                     'borderRadius': '10px', 'border': f'1px solid {GREEN_ACCENT}', 'marginBottom': '30px'})
        ]),
        html.Div([
            html.Div([html.H3("Risk Distribution", style={'color': GREEN_ACCENT, 'marginBottom': '20px'}),
                     dcc.Graph(figure=fig_dist, config={'displayModeBar': True})],
                    style={'width': '48%', 'display': 'inline-block', 'padding': '20px', 'backgroundColor': CARD_BG,
                          'borderRadius': '10px', 'border': f'1px solid {GREEN_ACCENT}', 'verticalAlign': 'top', 'marginRight': '2%'}),
            html.Div([html.H3("Investment Distribution", style={'color': GREEN_ACCENT, 'marginBottom': '20px'}),
                     dcc.Graph(figure=fig_stack, config={'displayModeBar': True})],
                    style={'width': '48%', 'display': 'inline-block', 'padding': '20px', 'backgroundColor': CARD_BG,
                          'borderRadius': '10px', 'border': f'1px solid {GREEN_ACCENT}', 'verticalAlign': 'top'})
        ], style={'marginBottom': '30px'}),
        # Calculator
        html.Div([
            html.H3("Investment Portfolio Risk Calculator", style={'color': GREEN_ACCENT, 'marginBottom': '20px'}),
            html.Div([
                html.Div([
                    html.Div([html.Label("Agriculture (%):", style={'color': TEXT_LIGHT, 'display': 'block', 'marginBottom': '5px'}),
                             dcc.Input(id="user-agri", type="number", value=25, min=0, max=100,
                                      style={'width': '100%', 'padding': '8px', 'borderRadius': '5px',
                                            'border': f'1px solid {GREEN_ACCENT}', 'backgroundColor': CARD_BG, 'color': TEXT_LIGHT})],
                            style={'width': '22%', 'display': 'inline-block', 'marginRight': '2%'}),
                    html.Div([html.Label("Coastal (%):", style={'color': TEXT_LIGHT, 'display': 'block', 'marginBottom': '5px'}),
                             dcc.Input(id="user-coastal", type="number", value=25, min=0, max=100,
                                      style={'width': '100%', 'padding': '8px', 'borderRadius': '5px',
                                            'border': f'1px solid {GREEN_ACCENT}', 'backgroundColor': CARD_BG, 'color': TEXT_LIGHT})],
                            style={'width': '22%', 'display': 'inline-block', 'marginRight': '2%'}),
                    html.Div([html.Label("Flood (%):", style={'color': TEXT_LIGHT, 'display': 'block', 'marginBottom': '5px'}),
                             dcc.Input(id="user-flood", type="number", value=25, min=0, max=100,
                                      style={'width': '100%', 'padding': '8px', 'borderRadius': '5px',
                                            'border': f'1px solid {GREEN_ACCENT}', 'backgroundColor': CARD_BG, 'color': TEXT_LIGHT})],
                            style={'width': '22%', 'display': 'inline-block', 'marginRight': '2%'}),
                    html.Div([html.Label("Energy (%):", style={'color': TEXT_LIGHT, 'display': 'block', 'marginBottom': '5px'}),
                             dcc.Input(id="user-energy", type="number", value=25, min=0, max=100,
                                      style={'width': '100%', 'padding': '8px', 'borderRadius': '5px',
                                            'border': f'1px solid {GREEN_ACCENT}', 'backgroundColor': CARD_BG, 'color': TEXT_LIGHT})],
                            style={'width': '22%', 'display': 'inline-block'})
                ], style={'marginBottom': '15px'}),
                html.Div([
                    html.Button("Calculate", id="calculate-button", n_clicks=0,
                               style={'backgroundColor': GREEN_ACCENT, 'color': DARK_BG, 'padding': '10px 30px',
                                     'border': 'none', 'borderRadius': '5px', 'fontSize': '16px', 'cursor': 'pointer',
                                     'fontWeight': 'bold'}),
                    html.Button("Reset", id="reset-button", n_clicks=0,
                               style={'backgroundColor': '#95a5a6', 'color': 'white', 'padding': '10px 30px',
                                     'border': 'none', 'borderRadius': '5px', 'fontSize': '16px', 'cursor': 'pointer',
                                     'fontWeight': 'bold', 'marginLeft': '10px'})
                ], style={'textAlign': 'center', 'marginBottom': '20px'}),
                html.Div(id="user-results", style={'padding': '20px', 'backgroundColor': CARD_BG,
                         'borderRadius': '10px', 'border': f'2px dashed {GREEN_ACCENT}', 'color': TEXT_LIGHT})
            ], style={'padding': '20px', 'backgroundColor': CARD_BG, 'borderRadius': '10px', 'border': f'1px solid {GREEN_ACCENT}'})
        ])
    ])

# ===== LAYOUT =====
app.layout = html.Div([
    html.Div([
        html.Div("⚡ CLIMATE RISK", style={'color': GREEN_ACCENT, 'fontWeight': 'bold', 'fontSize': '22px',
                 'letterSpacing': '1px', 'textAlign': 'center', 'paddingBottom': '20px',
                 'borderBottom': f'1px solid {GREEN_ACCENT}', 'marginBottom': '20px'}),
        html.Div("🏠 HOME", id='btn-home', className='side-btn', n_clicks=0,
                style={'padding': '14px 20px', 'margin': '8px 0', 'color': DARK_BG,
                      'backgroundColor': GREEN_ACCENT, 'borderRadius': '10px', 'cursor': 'pointer',
                      'fontSize': '16px', 'fontWeight': '600', 'transition': 'all 0.3s ease',
                      'border': f'1px solid {GREEN_GLOW}', 'textAlign': 'center',
                      'boxShadow': f'0 0 20px {GREEN_GLOW}55'}),
        html.Div("🗺️ MAP", id='btn-map', className='side-btn', n_clicks=0,
                style={'padding': '14px 20px', 'margin': '8px 0', 'color': TEXT_LIGHT,
                      'backgroundColor': CARD_BG, 'borderRadius': '10px', 'cursor': 'pointer',
                      'fontSize': '16px', 'fontWeight': '500', 'transition': 'all 0.3s ease',
                      'border': '1px solid transparent', 'textAlign': 'center'}),
        html.Div("📊 RISK CALC", id='btn-risk-calc', className='side-btn', n_clicks=0,
                style={'padding': '14px 20px', 'margin': '8px 0', 'color': TEXT_LIGHT,
                      'backgroundColor': CARD_BG, 'borderRadius': '10px', 'cursor': 'pointer',
                      'fontSize': '16px', 'fontWeight': '500', 'transition': 'all 0.3s ease',
                      'border': '1px solid transparent', 'textAlign': 'center'}),
        html.Hr(style={'borderColor': '#00c85333', 'margin': '20px 0'}),
        html.Div([
            html.P(f"🏦 {len(df)} Banks", style={'color': TEXT_MUTED, 'fontSize': '12px', 'textAlign': 'center'}),
            html.P(f"🗺️ {len(reg)} Regions", style={'color': TEXT_MUTED, 'fontSize': '12px', 'textAlign': 'center'}),
        ]),
        html.P("Click to navigate", style={'color': TEXT_MUTED, 'fontSize': '12px', 'textAlign': 'center',
                 'marginTop': '40px', 'fontStyle': 'italic'})
    ], style={'width': '200px', 'height': '100vh', 'backgroundColor': CARD_BG, 'padding': '30px 20px',
             'borderRight': f'2px solid {GREEN_ACCENT}', 'display': 'flex', 'flexDirection': 'column',
             'position': 'fixed', 'top': 0, 'left': 0, 'bottom': 0,
             'boxShadow': f'4px 0 20px {GREEN_GLOW}22', 'overflowY': 'auto', 'zIndex': 1000}),
    html.Div(id='main-content', style={'marginLeft': '200px', 'padding': '40px 50px',
             'backgroundColor': DARK_BG, 'minHeight': '100vh', 'width': 'calc(100% - 200px)',
             'position': 'absolute', 'top': 0, 'right': 0, 'bottom': 0, 'overflowY': 'auto'})
], style={'margin': '0', 'padding': '0', 'width': '100vw', 'height': '100vh', 'position': 'fixed',
          'top': 0, 'left': 0, 'overflow': 'hidden', 'backgroundColor': DARK_BG})

# ===== CALLBACKS =====
@app.callback(
    [Output('btn-home', 'style'), Output('btn-map', 'style'), Output('btn-risk-calc', 'style'), Output('main-content', 'children')],
    [Input('btn-home', 'n_clicks'), Input('btn-map', 'n_clicks'), Input('btn-risk-calc', 'n_clicks')],
    prevent_initial_call=False
)
def navigate(home_clicks, map_clicks, risk_calc_clicks):
    ctx = callback_context
    default_style = {'padding': '14px 20px', 'margin': '8px 0', 'color': TEXT_LIGHT,
                    'backgroundColor': CARD_BG, 'borderRadius': '10px', 'cursor': 'pointer',
                    'fontSize': '16px', 'fontWeight': '500', 'transition': 'all 0.3s ease',
                    'border': '1px solid transparent', 'textAlign': 'center'}
    active_style = {'padding': '14px 20px', 'margin': '8px 0', 'color': DARK_BG,
                   'backgroundColor': GREEN_ACCENT, 'borderRadius': '10px', 'cursor': 'pointer',
                   'fontSize': '16px', 'fontWeight': '600', 'transition': 'all 0.3s ease',
                   'border': f'1px solid {GREEN_GLOW}', 'textAlign': 'center',
                   'boxShadow': f'0 0 20px {GREEN_GLOW}55'}
    
    if not ctx.triggered:
        return active_style, default_style, default_style, render_home()
    
    button_id = ctx.triggered[0]['prop_id'].split('.')[0]
    if button_id == 'btn-home':
        return active_style, default_style, default_style, render_home()
    elif button_id == 'btn-map':
        return default_style, active_style, default_style, render_map()
    elif button_id == 'btn-risk-calc':
        return default_style, default_style, active_style, render_risk_calculator()
    return default_style, default_style, default_style, render_home()

@app.callback(
    Output("user-results", "children"),
    [Input("calculate-button", "n_clicks"), Input("reset-button", "n_clicks")],
    [State("user-agri", "value"), State("user-coastal", "value"), State("user-flood", "value"), State("user-energy", "value")]
)
def calculate_user_risk(calc_clicks, reset_clicks, agri, coastal, flood, energy):
    ctx = callback_context
    if not ctx.triggered:
        return html.P("Enter investments and click 'Calculate'", style={'color': TEXT_MUTED})
    
    button_id = ctx.triggered[0]['prop_id'].split('.')[0]
    if button_id == "reset-button":
        return html.P("Reset complete! Enter new values and calculate.", style={'color': TEXT_MUTED})
    
    if button_id == "calculate-button":
        if any(v is None or v == '' for v in [agri, coastal, flood, energy]):
            return html.P("Please enter valid numbers for all fields.", style={'color': '#E74C3C', 'fontWeight': 'bold'})
        
        agri, coastal, flood, energy = float(agri), float(coastal), float(flood), float(energy)
        total = agri + coastal + flood + energy
        if total > 100:
            return html.P(f"Total must be 100%. Current: {total}%", style={'color': '#E74C3C', 'fontWeight': 'bold'})
        
        risk_score = (agri_w * agri + cst_w * coastal + fld_w * flood + en_w * energy) / (total_w * 100)
        if risk_score < 0.33:
            risk_tier, color = "Low", "#2ECC71"
        elif risk_score < 0.66:
            risk_tier, color = "Medium", "#F1C40F"
        else:
            risk_tier, color = "High", "#E74C3C"
        
        user_gauge = create_speedometer(risk_score, risk_tier, color, height=280)
        
        return html.Div([
            html.H4("Your Risk Assessment", style={'color': GREEN_ACCENT, 'marginBottom': '15px'}),
            html.Div([
                html.Div([
                    html.Strong("Portfolio:", style={'display': 'block', 'fontSize': '16px', 'marginBottom': '10px', 'color': TEXT_LIGHT}),
                    html.Div([html.Span(f"Agriculture: {agri}%", style={'display': 'block', 'marginBottom': '5px', 'color': TEXT_LIGHT}),
                             html.Span(f"Coastal: {coastal}%", style={'display': 'block', 'marginBottom': '5px', 'color': TEXT_LIGHT}),
                             html.Span(f"Flood: {flood}%", style={'display': 'block', 'marginBottom': '5px', 'color': TEXT_LIGHT}),
                             html.Span(f"Energy: {energy}%", style={'display': 'block', 'marginBottom': '5px', 'color': TEXT_LIGHT})]),
                    html.Hr(style={'borderColor': '#00c85333'}),
                    html.Div([html.Span(f"Risk Score: {(risk_score*100):.1f}%", style={'fontSize': '18px', 'fontWeight': 'bold', 'display': 'block', 'color': TEXT_LIGHT}),
                             html.Span("Risk Tier: ", style={'display': 'inline', 'fontSize': '16px', 'color': TEXT_LIGHT}),
                             html.Span(risk_tier, style={'color': color, 'fontWeight': 'bold', 'fontSize': '20px', 'display': 'inline'})])
                ], style={'width': '45%', 'display': 'inline-block', 'verticalAlign': 'top', 'padding': '15px',
                         'backgroundColor': DARK_BG, 'borderRadius': '8px', 'border': '1px solid #00c85333'}),
                html.Div([dcc.Graph(id='user-gauge-display', figure=user_gauge, config={'displayModeBar': False})],
                        style={'width': '50%', 'display': 'inline-block', 'verticalAlign': 'top', 'padding': '10px'})
            ], style={'display': 'flex', 'flexWrap': 'wrap'}),
            html.Div([
                html.H5("How You Compare:", style={'marginTop': '20px', 'color': GREEN_ACCENT}),
                html.Div([html.Span(f"Your Risk: {risk_tier} ({(risk_score*100):.1f}%)", style={'fontWeight': 'bold', 'color': color, 'marginRight': '20px'}),
                         html.Span("Bank Average: ", style={'fontWeight': 'bold', 'color': TEXT_LIGHT}),
                         html.Span(f"{df['Climate_risk_tier'].value_counts().idxmax()} Risk", style={'color': risk_colors.get(df['Climate_risk_tier'].value_counts().idxmax(), 'white')})])
            ], style={'marginTop': '20px', 'padding': '15px', 'backgroundColor': DARK_BG, 'borderRadius': '8px', 'border': '1px solid #00c85333'})
        ])
    return html.Div()

# ===== CSS =====
app.index_string = '''
<!DOCTYPE html>
<html>
    <head>
        {%metas%}
        <title>Climate Risk Dashboard</title>
        {%favicon%}
        {%css%}
        <style>
            * { margin: 0; padding: 0; box-sizing: border-box; }
            html, body { margin: 0 !important; padding: 0 !important; width: 100% !important; height: 100% !important; overflow: hidden !important; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background: #0d1117; }
            #react-entry { width: 100%; height: 100%; }
            .side-btn:hover { background-color: #00c853 !important; color: #0d1117 !important; border-color: #00e676 !important; box-shadow: 0 0 20px #00e67655 !important; transform: translateX(6px) scale(1.02); font-weight: 600 !important; }
            .side-btn:active { transform: scale(0.97); }
            ::-webkit-scrollbar { width: 8px; }
            ::-webkit-scrollbar-track { background: #0d1117; }
            ::-webkit-scrollbar-thumb { background: #00c853; border-radius: 4px; }
            ::-webkit-scrollbar-thumb:hover { background: #00e676; }
            .leaflet-container { background: #0d1117 !important; }
            .leaflet-popup-content-wrapper { background: #161b22 !important; color: #f0f6fc !important; border-radius: 8px !important; border: 1px solid #00c853 !important; }
            .leaflet-popup-tip { background: #161b22 !important; }
            input[type="number"] { background-color: #161b22 !important; color: #f0f6fc !important; border: 1px solid #00c853 !important; border-radius: 5px !important; padding: 8px !important; }
            input[type="number"]:focus { outline: none !important; border-color: #00e676 !important; box-shadow: 0 0 10px #00e67644 !important; }
            button:hover { transform: scale(1.03); box-shadow: 0 0 20px #00e67655 !important; }
        </style>
    </head>
    <body>
        {%app_entry%}
        <footer>
            {%config%}
            {%scripts%}
            {%renderer%}
        </footer>
    </body>
</html>
'''

# ===== SERVER =====
server = app.server

# ===== RUN =====
if __name__ == '__main__':
    print(f"""
╔══════════════════════════════════════════════════════════════╗
║  🚀 Climate Risk Dashboard                                  ║
╠══════════════════════════════════════════════════════════════╣
║  URL: http://{'0.0.0.0' if IS_RENDER else '127.0.0.1'}:{PORT}  ║
║  Banks: {len(df)} | Regions: {len(reg)}                     ║
╚══════════════════════════════════════════════════════════════╝
    """)
    app.run(debug=DEBUG, host=HOST, port=PORT)