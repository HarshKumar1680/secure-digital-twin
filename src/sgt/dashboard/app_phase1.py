"""
Phase 1 Dashboard: Topology, Telemetry, and Threat Model Simulation.
"""
import dash
import numpy as np
import networkx as nx
import plotly.graph_objs as go
from dash import dcc, html
from dash.dependencies import Input, Output, State

from sgt.grid.sim import GridSim
from sgt.sensors.models import SensorNetwork
from sgt.attacks.simulator import AttackSimulator
from sgt.attacks.models import CommandInjection, DoSAttack, FDIAttack, ReplayAttack

app = dash.Dash(__name__, title="Phase 1: Grid & Threat Model")

# --- Initialize Phase 1 Framework ---
grid = GridSim("case14")
sensors = SensorNetwork()
attacker = AttackSimulator([])
time_step = 0
last_clean_state = {}

# Generate consistent coordinates for the network graph
G = nx.Graph()
G.add_nodes_from(grid.net.bus.index)
edges = [(line.from_bus, line.to_bus) for _, line in grid.net.line.iterrows()]
# Add transformer edges as well to connect the full grid
trafos = [(trafo.hv_bus, trafo.lv_bus) for _, trafo in grid.net.trafo.iterrows()]
G.add_edges_from(edges + trafos)
pos = nx.kamada_kawai_layout(G)

DARK_BG = '#121212'
PANEL_BG = '#1e1e1e'
TEXT_COLOR = '#ffffff'

BTN_STYLE = {
    'marginRight': '10px',
    'marginBottom': '8px',
    'padding': '10px 16px',
    'color': 'white',
    'border': 'none',
    'borderRadius': '6px',
    'cursor': 'pointer',
    'fontSize': '0.9em',
    'fontWeight': '600',
    'transition': '0.3s'
}

app.layout = html.Div(style={'fontFamily': 'Inter, Roboto, sans-serif', 'padding': '20px', 'backgroundColor': DARK_BG, 'color': TEXT_COLOR, 'minHeight': '100vh', 'margin': '-8px'}, children=[
    
    html.Div([
        html.H1("Phase 1: Grid Topology & Cyber-Threat Simulation", style={'margin': '0', 'color': '#00d2ff', 'fontWeight': '400'}),
        html.P("Simulating IEEE 14-Bus physical power flows, noisy telemetry acquisition, and multi-vector cyber-attacks.", style={'color': '#888'})
    ], style={'paddingBottom': '20px', 'borderBottom': '1px solid #333', 'marginBottom': '20px'}),
    
    html.Div([
        html.Div(style={'display': 'flex', 'flexWrap': 'wrap', 'alignItems': 'center'}, children=[
            html.Button("🔥 Voltage FDI (+2.0 pu)", id="btn-fdi", n_clicks=0, style={**BTN_STYLE, 'backgroundColor': '#e74c3c'}),
            html.Button("⚡ Power FDI (+50 MW)", id="btn-p-fdi", n_clicks=0, style={**BTN_STYLE, 'backgroundColor': '#e67e22'}),
            html.Button("🔌 Denial of Service (DoS)", id="btn-dos", n_clicks=0, style={**BTN_STYLE, 'backgroundColor': '#f39c12'}),
            html.Button("🔄 Replay Attack", id="btn-replay", n_clicks=0, style={**BTN_STYLE, 'backgroundColor': '#9b59b6'}),
            html.Button("🔀 Command Spoofing", id="btn-cmd", n_clicks=0, style={**BTN_STYLE, 'backgroundColor': '#c0392b'}),
            html.Button("🔄 Restore Grid to Normal", id="btn-clear", n_clicks=0, style={**BTN_STYLE, 'backgroundColor': '#27ae60'}),
        ]),
        html.Div(id="attack-status-lbl", style={'color': '#888', 'fontSize': '0.9em', 'marginTop': '8px'}, children="Attack State: Injected attacks simulate continuously until stopped by 'Restore Grid to Normal'")
    ], style={'marginBottom': '25px'}),
    
    dcc.Interval(id='interval-component', interval=1000, n_intervals=0),
    html.Div(id='dummy', style={'display': 'none'}),
    
    html.Div([
        # Left Panel: Live Topology Graph
        html.Div([
            dcc.Graph(id='topology-graph', style={'height': '500px'})
        ], style={'width': '49%', 'display': 'inline-block', 'backgroundColor': PANEL_BG, 'borderRadius': '8px', 'padding': '15px', 'boxSizing': 'border-box'}),
        
        # Right Panel: Live Telemetry
        html.Div([
            dcc.Graph(id='telemetry-graph', style={'height': '500px'})
        ], style={'width': '49%', 'display': 'inline-block', 'float': 'right', 'backgroundColor': PANEL_BG, 'borderRadius': '8px', 'padding': '15px', 'boxSizing': 'border-box'}),
    ], style={'width': '100%'})
])

@app.callback(
    Output('dummy', 'children'),
    [
        Input('btn-fdi', 'n_clicks'),
        Input('btn-p-fdi', 'n_clicks'),
        Input('btn-dos', 'n_clicks'),
        Input('btn-replay', 'n_clicks'),
        Input('btn-cmd', 'n_clicks'),
        Input('btn-clear', 'n_clicks'),
    ],
    prevent_initial_call=True
)
def trigger_attacks(fdi_clicks: int, p_fdi_clicks: int, dos_clicks: int, replay_clicks: int, cmd_clicks: int, clear_clicks: int) -> str:
    ctx = dash.callback_context
    if not ctx.triggered:
        return ""
    button_id = ctx.triggered[0]['prop_id'].split('.')[0]
    global time_step, last_clean_state
    ATTACK_DURATION = 999999
    if button_id == "btn-fdi":
        attacker.attacks.append(FDIAttack(start_time=time_step, duration=ATTACK_DURATION, targets={"bus_vm_pu": [2, 3]}, magnitude=2.0))
    elif button_id == "btn-p-fdi":
        attacker.attacks.append(FDIAttack(start_time=time_step, duration=ATTACK_DURATION, targets={"bus_p_mw": [2]}, magnitude=1.5))
    elif button_id == "btn-dos":
        attacker.attacks.append(DoSAttack(start_time=time_step, duration=ATTACK_DURATION, targets={"bus_vm_pu": [4, 5]}))
    elif button_id == "btn-replay":
        replay_buf = {k: v.copy() for k, v in last_clean_state.items()} if last_clean_state else {}
        attacker.attacks.append(ReplayAttack(start_time=time_step, duration=ATTACK_DURATION, targets={"bus_vm_pu": [6, 9]}, replay_buffer=replay_buf))
    elif button_id == "btn-cmd":
        attacker.attacks.append(CommandInjection(start_time=time_step, duration=ATTACK_DURATION, line_idx=1))
    elif button_id == "btn-clear":
        attacker.attacks.clear()
    return ""

@app.callback(
    [Output('topology-graph', 'figure'),
     Output('telemetry-graph', 'figure')],
    [Input('interval-component', 'n_intervals')]
)
def update_dashboard(n: int) -> tuple:
    global time_step, last_clean_state
    time_step += 1
    
    # 1. Physical Grid Physics
    load_mult = 1.0 + 0.05 * np.sin(time_step / 5.0)
    grid.step(np.ones(grid.get_num_loads()) * load_mult)
    true_state = grid.get_state()
    
    # 2. Add Sensor Noise
    noisy_state = sensors.read_measurements(true_state)
    if not attacker.attacks:
        for k, v in noisy_state.items():
            last_clean_state[k] = v.copy()
    
    # 3. Apply Cyber-Attacks
    perceived_state, labels = attacker.apply_attacks(time_step, noisy_state)
    
    buses = list(range(14))
    plot_perceived = np.nan_to_num(perceived_state["bus_vm_pu"], nan=0.0)
    
    is_attack_active = any(np.isnan(perceived_state["bus_vm_pu"])) or max(plot_perceived) > 1.5
    
    layout_base = dict(
        template='plotly_dark',
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        margin=dict(l=40, r=20, t=40, b=30),
        font=dict(color='#ccc')
    )
    
    # --- TOPOLOGY GRAPH ---
    edge_x = []
    edge_y = []
    for edge in G.edges():
        x0, y0 = pos[edge[0]]
        x1, y1 = pos[edge[1]]
        edge_x.extend([x0, x1, None])
        edge_y.extend([y0, y1, None])
        
    edge_trace = go.Scatter(
        x=edge_x, y=edge_y,
        line=dict(width=2, color='#555'),
        hoverinfo='none',
        mode='lines'
    )
    
    node_x = []
    node_y = []
    node_color = []
    node_text = []
    
    for node in G.nodes():
        x, y = pos[node]
        node_x.append(x)
        node_y.append(y)
        node_text.append(f"Bus {node}<br>Volts: {plot_perceived[node]:.3f} pu")
        
        # Color red if attacked, else cyan
        if labels.get("bus_vm_pu", np.zeros(14))[node] == 1 or np.isnan(perceived_state["bus_vm_pu"][node]):
            node_color.append('#e74c3c') # Red
        else:
            node_color.append('#00d2ff') # Cyan
            
    node_trace = go.Scatter(
        x=node_x, y=node_y,
        mode='markers+text',
        text=[str(n) for n in G.nodes()],
        textposition="bottom center",
        hoverinfo='text',
        hovertext=node_text,
        marker=dict(
            showscale=False,
            color=node_color,
            size=20,
            line_width=2
        )
    )
    
    fig_topo = go.Figure(data=[edge_trace, node_trace],
                         layout=go.Layout(
                             **layout_base,
                             title="Live IEEE 14-Bus Topology (Interactive)",
                             showlegend=False,
                             hovermode='closest',
                             xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
                             yaxis=dict(showgrid=False, zeroline=False, showticklabels=False)
                         ))
    
    # --- TELEMETRY GRAPH ---
    fig_telemetry = go.Figure()
    # Plot true physics
    fig_telemetry.add_trace(go.Bar(x=buses, y=true_state["bus_vm_pu"], name='True Physics', marker_color='#2ecc71', opacity=0.5))
    # Plot what control center receives
    color_perceived = '#e74c3c' if is_attack_active else '#3498db'
    fig_telemetry.add_trace(go.Scatter(x=buses, y=plot_perceived, mode='markers', name='Received Telemetry', marker=dict(color=color_perceived, size=12, symbol='x')))
    
    y_max = max(1.2, float(np.max(plot_perceived)) * 1.1)
    y_min = min(0.8, float(np.min(plot_perceived)) - 0.1)
    title = f"Live SCADA Telemetry (Timestep: {time_step})"
    if is_attack_active:
        title = f"⚠️ CRITICAL: TELEMETRY CORRUPTED (Timestep: {time_step})"
        
    fig_telemetry.update_layout(**layout_base, title=title, yaxis=dict(range=[y_min, y_max]), barmode='overlay')
    
    return fig_topo, fig_telemetry

def run_app() -> None:
    app.run(debug=False, port=8051) # Run on 8051 so it doesn't clash with main app

if __name__ == '__main__':
    run_app()
