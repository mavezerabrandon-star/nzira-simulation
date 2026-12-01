import streamlit as st
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

st.set_page_config(
    page_title="Nzira | Seke Road Corridor Simulation",
    page_icon="🛣️",
    layout="wide"
)

st.title("🛣️ Nzira: Equity-Weighted Dynamic Road Pricing Simulation")
st.markdown(
    "**Corridor:** Seke Road (Chitungwiza – Harare CBD) | "
    "**Framework:** Greenshields Traffic Flow & Social-Cost Pricing ($c_{s,t}$)"
)

st.sidebar.header("⚙️ Policy & Model Parameters")

time_of_day = st.sidebar.slider(
    "Time of Day (Hour)", min_value=5, max_value=21, value=7,
    help="7–9 AM and 4–6 PM represent peak commuter congestion on Seke Road."
)

st.sidebar.subheader("Social Cost Weights (λ)")
lambda_T = st.sidebar.slider("λ_T (Delay / Time Weight)", 0.0, 2.0, 1.0, 0.1)
lambda_H = st.sidebar.slider("λ_H (Health Exposure Weight)", 0.0, 2.0, 1.0, 0.1)
lambda_E = st.sidebar.slider("λ_E (Emissions Weight)", 0.0, 2.0, 1.0, 0.1)

st.sidebar.subheader("Corridor & Economic Constants")
vot = st.sidebar.number_input("Value of Time (VOT, USD/hr)", min_value=0.5, max_value=15.0, value=2.50, step=0.25)
corridor_length_km = st.sidebar.number_input("Corridor Length (km)", min_value=5.0, max_value=30.0, value=18.5, step=0.5)
free_flow_speed = 65.0
jam_density = 140.0

hourly_demand_profile = {
    5: 450, 6: 1100, 7: 1850, 8: 1950, 9: 1400, 10: 1050,
    11: 1000, 12: 1150, 13: 1100, 14: 1150, 15: 1350,
    16: 1800, 17: 2050, 18: 1750, 19: 1200, 20: 750, 21: 500
}
base_demand = hourly_demand_profile.get(time_of_day, 1000)

def compute_corridor_metrics(demand_factor, capacity_boost=1.0):
    effective_jam_density = jam_density * capacity_boost
    density = min(effective_jam_density * 0.92, (base_demand * demand_factor) / 28.0)
    speed = max(8.0, free_flow_speed * (1.0 - (density / effective_jam_density)))
    
    free_flow_time_hr = corridor_length_km / free_flow_speed
    actual_time_hr = corridor_length_km / speed
    delta_T_hr = max(0.0, actual_time_hr - free_flow_time_hr)
    
    tti = actual_time_hr / free_flow_time_hr
    
    congestion_ratio = density / effective_jam_density
    delta_H_usd = 0.45 * (congestion_ratio ** 1.8)
    delta_E_usd = 0.35 * (congestion_ratio ** 1.5)
    
    return {
        "Density (PCU/km/ln)": round(density, 1),
        "Avg Speed (km/h)": round(speed, 1),
        "Travel Time (min)": round(actual_time_hr * 60, 1),
        "TTI": round(tti, 2),
        "Delay (min)": round(delta_T_hr * 60, 1),
        "delta_T_hr": delta_T_hr,
        "delta_H_usd": delta_H_usd,
        "delta_E_usd": delta_E_usd,
        "PM2.5 Index": round(100 * (0.4 + 0.9 * congestion_ratio), 1)
    }

scenarios = {
    "1. No Pricing (Baseline)": {"demand_factor": 1.00, "capacity_boost": 1.00, "pricing_type": "none"},
    "2. Fixed Time-of-Day": {"demand_factor": 0.91, "capacity_boost": 1.00, "pricing_type": "fixed"},
    "3. Congestion-Only Dynamic": {"demand_factor": 0.84, "capacity_boost": 1.00, "pricing_type": "congestion"},
    "4. Nzira + Mobility Credits": {"demand_factor": 0.81, "capacity_boost": 1.05, "pricing_type": "nzira"},
    "5. Master Plan: Bus Lanes + Nzira": {"demand_factor": 0.74, "capacity_boost": 1.25, "pricing_type": "masterplan"}
}

peak_hours = set((7, 8, 9, 16, 17, 18))
results = list()

for name, cfg in scenarios.items():
    m = compute_corridor_metrics(cfg["demand_factor"], cfg["capacity_boost"])
    
    if cfg["pricing_type"] == "none":
        charge = 0.0
        credit = 0.0
    elif cfg["pricing_type"] == "fixed":
        charge = 1.50 if time_of_day in peak_hours else 0.50
        credit = 0.0
    elif cfg["pricing_type"] == "congestion":
        charge = lambda_T * m["delta_T_hr"] * vot
        credit = 0.0
    elif cfg["pricing_type"] == "nzira":
        charge = (lambda_T * m["delta_T_hr"] * vot) + (lambda_H * m["delta_H_usd"]) + (lambda_E * m["delta_E_usd"])
        credit = 0.65 * charge
    elif cfg["pricing_type"] == "masterplan":
        charge = (lambda_T * m["delta_T_hr"] * vot) + (lambda_H * m["delta_H_usd"]) + (lambda_E * m["delta_E_usd"])
        credit = 0.80 * charge

    results.append({
        "Scenario": name,
        "Avg Speed (km/h)": m["Avg Speed (km/h)"],
        "Travel Time (min)": m["Travel Time (min)"],
        "TTI": m["TTI"],
        "Private Car Charge ($)": round(charge, 2),
        "Transit/Active Credit ($)": round(credit, 2),
        "PM2.5 Exposure Index": m["PM2.5 Index"],
        "Delay Component ($)": round(lambda_T * m["delta_T_hr"] * vot, 2),
        "Health Component ($)": round(lambda_H * m["delta_H_usd"], 2),
        "Emissions Component ($)": round(lambda_E * m["delta_E_usd"], 2),
    })

df_results = pd.DataFrame(results)

base_row = results.__getitem__(0)
nzira_row = results.__getitem__(3)

col1, col2, col3, col4 = st.columns(4)
col1.metric(
    "Nzira Corridor Speed",
    f"{nzira_row.get('Avg Speed (km/h)')} km/h",
    f"+{round(nzira_row.get('Avg Speed (km/h)') - base_row.get('Avg Speed (km/h)'), 1)} km/h vs Baseline"
)
col2.metric(
    "Travel Time Index (TTI)",
    f"{nzira_row.get('TTI')}",
    f"{round(nzira_row.get('TTI') - base_row.get('TTI'), 2)} vs Baseline",
    delta_color="inverse"
)
col3.metric(
    "Dynamic Car Charge (c_s,t)",
    f"${nzira_row.get('Private Car Charge ($)'):.2f}",
    f"Credit Pool: ${nzira_row.get('Transit/Active Credit ($)'):.2f}/trip"
)
col4.metric(
    "Roadside PM2.5 Index",
    f"{nzira_row.get('PM2.5 Exposure Index')}",
    f"{round(nzira_row.get('PM2.5 Exposure Index') - base_row.get('PM2.5 Exposure Index'), 1)} vs Baseline",
    delta_color="inverse"
)

st.divider()

tab1, tab2, tab3, tab4 = st.tabs((
    "📱 Driver & Commuter Phone View",
    "📊 5-Scenario Comparison",
    "🧮 Transparent Charge Breakdown",
    "⚖️ Equity & Income Impact"
))

with tab1:
    st.subheader("Live Smartphone App Preview (What Everyday Users See)")
    st.caption("Instead of complex traffic formulas, the Nzira phone app translates corridor math into simple traffic-light alerts, offline-ready receipts, and instant EcoCash/USSD credits.")
    
    user_role = st.radio(
        "Select Phone User Mode:",
        ("🚗 Private Car Driver (Seke Road)", "🚌 Kombi / Bus Commuter & Walker"),
        horizontal=True
    )
    
    charge_val = nzira_row.get("Private Car Charge ($)")
    credit_val = nzira_row.get("Transit/Active Credit ($)")
    delay_val = nzira_row.get("Delay Component ($)")
    health_val = nzira_row.get("Health Component ($)")
    emiss_val = nzira_row.get("Emissions Component ($)")
    
    if user_role.startswith("🚗"):
        offline_mode = st.toggle("Simulate No Mobile Data (Offline Mode)", value=True)
        
        if charge_val >= 0.50:
            st.error(f"🔴 **PEAK RUSH HOUR ACTIVE ({time_of_day:02d}:00) — Current Rate: ${charge_val:.2f}**\n\nHeavy congestion & high exhaust near Mbudzi. Consider traveling 30 mins later or taking a credited kombi/bus.")
        elif charge_val >= 0.30:
            st.warning(f"🟡 **MODERATE TRAFFIC ({time_of_day:02d}:00) — Current Rate: ${charge_val:.2f}**\n\nTraffic building along Seke Road inbound.")
        else:
            st.success(f"🟢 **OFF-PEAK CLEAR ROAD ({time_of_day:02d}:00) — Low Rate: ${charge_val:.2f}**\n\nSeke Road is flowing smoothly. Lowest dynamic tariff active.")
        
        if offline_mode:
            st.info("📡 **Offline Mode Active:** Virtual Gantry 2 crossed. Trip fee calculated locally on phone with Anonymous ID `#ZW3829` and queued for sync.")
        else:
            st.success("📶 **Online Synced:** Virtual Gantry 2 receipt verified via GNSS (DOP 1.8) & synced with Anonymous ID `#ZW3829`.")
        
        st.markdown("#### 🧾 Plain-English Trip Receipt")
        r1, r2, r3 = st.columns(3)
        r1.metric("Traffic Delay Fee", f"${delay_val:.2f}")
        r2.metric("Air Quality (Fumes) Fee", f"${health_val:.2f}")
        r3.metric("Emissions Fee", f"${emiss_val:.2f}")
        
        st.success(f"💡 **Community Impact:** **${credit_val:.2f}** of your **${charge_val:.2f}** trip fee directly funded EcoCash travel credits for kombi and bus commuters on Seke Road today.")
    else:
        st.success(f"🎉 **You Earned +${credit_val * 0.5:.2f} in Mobility Credits on This Trip!**")
        c_col1, c_col2 = st.columns(2)
        c_col1.metric("Weekly Credit Wallet", f"${credit_val * 5:.2f}", "+10 Trips Verified")
        c_col2.metric("Today's Fare Discount", f"-${credit_val * 0.5:.2f}", "Funded by Peak Car Fees")
        st.info("📲 **No Smartphone or Data?** Commuters with basic phones can dial **`*151*88#`** (USSD) at any time to claim credits directly to EcoCash, OneMoney, or InnBucks.")

with tab2:
    st.subheader(f"Scenario Performance at {time_of_day:02d}:00")
    st.dataframe(df_results.iloc[:, :7], use_container_width=True, hide_index=True)
    
    c1, c2 = st.columns(2)
    with c1:
        fig_speed = px.bar(
            df_results, x="Scenario", y="Avg Speed (km/h)",
            color="Scenario", title="Average Corridor Speed by Scenario"
        )
        fig_speed.update_layout(showlegend=False)
        st.plotly_chart(fig_speed, use_container_width=True)
    with c2:
        fig_pm = px.bar(
            df_results, x="Scenario", y="PM2.5 Exposure Index",
            color="Scenario", title="Roadside PM2.5 Exposure Index (Lower is Better)"
        )
        fig_pm.update_layout(showlegend=False)
        st.plotly_chart(fig_pm, use_container_width=True)

with tab3:
    st.subheader("Social-Cost Formula Decomposition: $c_{s,t} = \\lambda_T \\Delta T_{s,t} \\text{VOT} + \\lambda_H \\Delta H_{s,t} + \\lambda_E \\Delta E_{s,t}$")
    fig_stack = go.Figure(data=(
        go.Bar(name="Delay Cost (λ_T·ΔT·VOT)", x=df_results["Scenario"], y=df_results["Delay Component ($)"]),
        go.Bar(name="Health Exposure (λ_H·ΔH)", x=df_results["Scenario"], y=df_results["Health Component ($)"]),
