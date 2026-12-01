import dash
from dash import dcc, html
from dash.dependencies import Input, Output
import numpy as np

app = dash.Dash(__name__, title="MitM Attack Visualization")

DARK_BG = '#121212'
PANEL_BG = '#1e1e1e'
TEXT_COLOR = '#ffffff'
GREEN = '#2ecc71'
RED = '#e74c3c'
BLUE = '#3498db'

# Simple simulated values
true_voltage_base = 1.01

app.layout = html.Div(style={'fontFamily': 'Inter, Roboto, sans-serif', 'padding': '40px', 'backgroundColor': DARK_BG, 'color': TEXT_COLOR, 'minHeight': '100vh', 'margin': '-8px'}, children=[
    
    html.Div([
        html.H1("Man-in-the-Middle (MitM) Attack Simulation", style={'margin': '0', 'color': '#00d2ff', 'fontWeight': '400', 'textAlign': 'center'}),
        html.P("Visualizing how hackers intercept and modify sensor data in transit.", style={'color': '#888', 'textAlign': 'center'})
    ], style={'paddingBottom': '40px'}),
    
    dcc.Interval(id='clock', interval=1000, n_intervals=0),
    
    # The Pipeline Container
    html.Div(style={'display': 'flex', 'justifyContent': 'space-between', 'alignItems': 'flex-start', 'marginTop': '50px'}, children=[
        
        # 1. Physical Sensor
        html.Div(style={'width': '28%', 'backgroundColor': PANEL_BG, 'padding': '30px', 'borderRadius': '10px', 'border': f'2px solid {BLUE}', 'textAlign': 'center'}, children=[
            html.H3("1. Substation RTU", style={'color': BLUE}),
            html.P("Reads physical power flow.", style={'color': '#888'}),
            html.Hr(style={'borderColor': '#333'}),
            html.H2("True Voltage:", style={'fontSize': '1.2em'}),
            html.H1(id="true-voltage", style={'color': GREEN, 'fontSize': '2.5em'})
        ]),
        
        # Arrow 1
        html.H1("➔", style={'color': '#555', 'fontSize': '3em', 'marginTop': '60px'}),
        
        # 2. Communication Network (The Attacker)
        html.Div(id="network-box", style={'width': '33%', 'backgroundColor': PANEL_BG, 'padding': '30px', 'borderRadius': '10px', 'border': f'2px solid {GREEN}', 'textAlign': 'center', 'transition': '0.3s'}, children=[
            html.H3("2. SCADA Network", style={'color': '#ccc'}),
            html.P("Transmitting data packets...", style={'color': '#888'}),
            html.Hr(style={'borderColor': '#333'}),
            html.Button("⚠️ Intercept & Modify Data (MitM)", id="btn-hack", n_clicks=0, style={'padding': '15px 20px', 'backgroundColor': RED, 'color': 'white', 'border': 'none', 'borderRadius': '4px', 'cursor': 'pointer', 'fontSize': '1.1em', 'fontWeight': 'bold', 'width': '100%', 'marginTop': '10px'}),
            html.H3(id="attack-status", children="Status: Secure", style={'color': GREEN, 'marginTop': '20px'})
        ]),
        
        # Arrow 2
        html.H1("➔", style={'color': '#555', 'fontSize': '3em', 'marginTop': '60px'}),
        
        # 3. Control Center
        html.Div(style={'width': '28%', 'backgroundColor': PANEL_BG, 'padding': '30px', 'borderRadius': '10px', 'border': f'2px solid {BLUE}', 'textAlign': 'center'}, children=[
            html.H3("3. Control Center", style={'color': BLUE}),
            html.P("Makes physical grid decisions.", style={'color': '#888'}),
            html.Hr(style={'borderColor': '#333'}),
            html.H2("Perceived Voltage:", style={'fontSize': '1.2em'}),
            html.H1(id="perceived-voltage", style={'color': GREEN, 'fontSize': '2.5em'})
        ]),
        
    ])
])

@app.callback(
    [Output("true-voltage", "children"),
     Output("perceived-voltage", "children"),
     Output("perceived-voltage", "style"),
     Output("network-box", "style"),
     Output("attack-status", "children"),
     Output("attack-status", "style")],
    [Input("clock", "n_intervals"),
     Input("btn-hack", "n_clicks")]
)
def update_pipeline(n, hack_clicks):
    # Simulate slight fluctuation in physics
    fluctuation = np.sin(n / 2.0) * 0.005
    true_val = true_voltage_base + fluctuation
    
    is_hacked = hack_clicks > 0
    
    if is_hacked:
        # Attacker intercepts and adds 2.0
        perceived_val = true_val + 2.0
        
        perceived_style = {'color': RED, 'fontSize': '2.5em', 'fontWeight': 'bold'}
        box_style = {'width': '33%', 'backgroundColor': '#2a0a0a', 'padding': '30px', 'borderRadius': '10px', 'border': f'3px solid {RED}', 'textAlign': 'center', 'transition': '0.3s'}
        status_text = "⚠️ DATA CORRUPTED (+2.0 pu)"
        status_style = {'color': RED, 'marginTop': '20px', 'fontWeight': 'bold'}
        
    else:
        perceived_val = true_val
        
        perceived_style = {'color': GREEN, 'fontSize': '2.5em'}
        box_style = {'width': '33%', 'backgroundColor': PANEL_BG, 'padding': '30px', 'borderRadius': '10px', 'border': f'2px solid {GREEN}', 'textAlign': 'center', 'transition': '0.3s'}
        status_text = "Status: Secure"
        status_style = {'color': GREEN, 'marginTop': '20px'}
        
    return (f"{true_val:.3f} pu", 
            f"{perceived_val:.3f} pu", 
            perceived_style, 
            box_style, 
            status_text, 
            status_style)

def run_app():
    app.run(debug=False, port=8052)

if __name__ == '__main__':
    run_app()
